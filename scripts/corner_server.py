"""Browser-based corner selection (same output as select_corners.py: <data>/corners.json).

  python scripts/corner_server.py --data data/real      # then open http://localhost:8253

Click the 4 page corners on each photo (any order). Keys: r = restart, s = skip,
b = back, a / Enter = accept the automatic (blue) outline. Each photo is saved as soon as its 4th corner is clicked.
"""
from __future__ import annotations

import argparse
import json
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote

import cv2

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from docenh.dataset import load, read_image  # noqa: E402
from docenh.perspective import detect_corners, order_corners  # noqa: E402

MAX_SIDE = 1800
LOCK = threading.Lock()

PAGE = r"""<!doctype html><html><head><meta charset="utf-8"><title>Corner Picker</title>
<style>
 body{margin:0;font:14px -apple-system,system-ui,sans-serif;background:#1d1f23;color:#e8e8e8}
 #bar{display:flex;gap:12px;align-items:center;padding:8px 14px;background:#2a2d33;position:sticky;top:0}
 button{background:#3b6fd6;color:#fff;border:0;border-radius:6px;padding:6px 12px;font-size:13px;cursor:pointer}
 button.g{background:#555}
 #name{font-weight:600} #msg{color:#f4c06b}
 #wrap{position:relative;display:inline-block;margin:10px} canvas{cursor:crosshair;display:block}
</style></head><body>
<div id="bar"><span id="prog"></span><span id="name"></span>
<button class="g" onclick="back()">Back (b)</button><button class="g" onclick="restart()">Restart (r)</button>
<button onclick="accept()">Blue outline is correct (a / Enter)</button><button class="g" onclick="skip()">Skip (s)</button><span id="msg"></span></div>
<div id="wrap"><canvas id="c"></canvas></div>
<script>
let items=[],i=0,pts=[],meta=null,img=new Image(),scale=1;
const c=document.getElementById('c'),x=c.getContext('2d');
async function init(){items=await (await fetch('/list')).json();
 i=items.findIndex(t=>!t.done); if(i<0)i=items.length; show();}
async function show(){pts=[];
 const done=items.filter(t=>t.done).length;
 document.getElementById('prog').textContent=`${done} / ${items.length} done`;
 if(i>=items.length){document.getElementById('name').textContent='All photos visited. You can close this tab.';
   c.width=0;return;}
 const it=items[i]; document.getElementById('name').textContent=it.name+(it.done?'  (already saved; click 4 to redo)':'');
 document.getElementById('msg').textContent='loading...';
 meta=await (await fetch('/meta/'+encodeURIComponent(it.name))).json();
 img=new Image(); img.onload=()=>{fit();draw();document.getElementById('msg').textContent='click the 4 page corners';};
 img.src='/img/'+encodeURIComponent(it.name);}
function fit(){const W=window.innerWidth-30,H=window.innerHeight-70;
 scale=Math.min(W/img.width,H/img.height,1); c.width=img.width*scale; c.height=img.height*scale;}
function draw(){x.drawImage(img,0,0,c.width,c.height);
 const k=scale*meta.disp;
 if(meta.auto){x.strokeStyle='#4f8ff7';x.lineWidth=1.5;x.beginPath();
  meta.auto.forEach((p,j)=>j?x.lineTo(p[0]*k,p[1]*k):x.moveTo(p[0]*k,p[1]*k));x.closePath();x.stroke();}
 x.fillStyle='#ff7a2f';pts.forEach(p=>{x.beginPath();x.arc(p[0]*k,p[1]*k,6,0,7);x.fill();});}
async function save(p){await fetch('/save',{method:'POST',body:JSON.stringify({name:items[i].name,corners:p})});
 items[i].done=true;i++;show();}
c.onclick=e=>{const r=c.getBoundingClientRect(),k=scale*meta.disp;
 pts.push([(e.clientX-r.left)/k,(e.clientY-r.top)/k]);draw();
 if(pts.length==4)save(pts);};
function accept(){if(meta&&meta.auto)save(meta.auto);else document.getElementById('msg').textContent='no blue outline here: click the 4 corners';}
function restart(){pts=[];draw();} function skip(){i++;show();} function back(){if(i>0){i--;show();}}
document.onkeydown=e=>{if(e.key=='r')restart();if(e.key=='s')skip();if(e.key=='b')back();if(e.key=='a'||e.key=='Enter')accept();};
window.onresize=()=>{if(img.width){fit();draw();}};
init();
</script></body></html>"""


def make_handler(root: Path):
    df, _ = load(root)
    names = list(df.image)
    cache: dict[str, tuple[bytes, dict]] = {}

    def corners():
        p = root / "corners.json"
        return json.loads(p.read_text()) if p.exists() else {}

    def prepare(name):
        if name not in cache:
            img = read_image(root, name)
            h, w = img.shape[:2]
            s = min(1.0, MAX_SIDE / max(h, w))
            small = cv2.resize(img, (int(w * s), int(h * s)), interpolation=cv2.INTER_AREA)
            auto = detect_corners(img)
            ok, buf = cv2.imencode(".jpg", small, [cv2.IMWRITE_JPEG_QUALITY, 90])
            cache[name] = (buf.tobytes(), {"disp": s, "w": w, "h": h,
                                           "auto": None if auto is None else auto.tolist()})
        return cache[name]

    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def send(self, body: bytes, ctype: str):
            self.send_response(200)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            p = unquote(self.path)
            if p == "/":
                self.send(PAGE.encode(), "text/html; charset=utf-8")
            elif p == "/list":
                c = corners()
                self.send(json.dumps([{"name": n, "done": n in c} for n in names]).encode(), "application/json")
            elif p.startswith("/meta/") and p[6:] in names:
                self.send(json.dumps(prepare(p[6:])[1]).encode(), "application/json")
            elif p.startswith("/img/") and p[5:] in names:
                self.send(prepare(p[5:])[0], "image/jpeg")
            else:
                self.send_error(404)

        def do_POST(self):
            if self.path != "/save":
                return self.send_error(404)
            d = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            if d.get("name") not in names or len(d.get("corners", [])) != 4:
                return self.send_error(400)
            with LOCK:
                c = corners()
                c[d["name"]] = order_corners(d["corners"]).tolist()
                (root / "corners.json").write_text(json.dumps(c, indent=1))
            self.send(b"ok", "text/plain")

    return H


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default=str(ROOT / "data/real"))
    ap.add_argument("--port", type=int, default=8253)
    a = ap.parse_args()
    srv = ThreadingHTTPServer(("127.0.0.1", a.port), make_handler(Path(a.data)))
    print(f"open http://localhost:{a.port}", flush=True)
    srv.serve_forever()


if __name__ == "__main__":
    main()
