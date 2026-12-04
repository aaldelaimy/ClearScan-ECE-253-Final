"""Render the printable test pages + exact ground-truth text (proposal Sec. 4).

Output (data/pages/):
  p01.png ... p10.png   US-letter pages at 300 dpi
  p01.txt ... p10.txt   ground-truth text in reading order
  pages_to_print.pdf    print this (100% scale, no "fit to page")
  splits.json           page -> tune/test (pages are never shared between splits)
  pages.json            page -> split and body font size (pt), used for character height in pixels

Each page has a heading, body paragraphs, a subheading, a table, and small (8 pt) print.
Fonts rotate across pages (serif / sans / mono) so methods are not tuned to one typeface.
"""
from __future__ import annotations

import json
import random
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "pages"
DPI = 300
W, H = int(8.5 * DPI), int(11 * DPI)
MARGIN = int(1.0 * DPI)
FONT_DIR = Path("/System/Library/Fonts/Supplemental")
FAMILIES = [
    ("Times New Roman.ttf", "Times New Roman Bold.ttf"),
    ("Arial.ttf", "Arial Bold.ttf"),
    ("Georgia.ttf", "Georgia Bold.ttf"),
    ("Verdana.ttf", "Verdana Bold.ttf"),
    ("Courier New.ttf", "Courier New Bold.ttf"),
]
N_PAGES = 10
TUNE_PAGES = {"p01", "p02", "p03"}  # tuning only; p04-p10 are held-out test pages

TITLES = [
    "Notes on Campus Water Use", "Quarterly Lab Equipment Report", "A Short Guide to Bicycle Repair",
    "Library Hours and Study Spaces", "Field Trip Planning Checklist", "Introduction to Signal Sampling",
    "Community Garden Annual Summary", "Shipping and Returns Policy", "Weekly Seminar Schedule",
    "Kitchen Inventory and Budget",
]
SUBHEADS = [
    "Summary of Measurements", "Costs and Quantities", "Items Recorded This Month", "Schedule Overview",
    "Totals by Category", "Observed Values", "Parts and Prices", "Reading Room Capacity",
    "Equipment Status", "Expenses by Week",
]
PARAGRAPHS = [
    "The north building uses most of its water in the early morning, when the cooling towers start and the cafeteria begins preparing breakfast. Meter readings were collected every fifteen minutes for six weeks, and the largest daily peak occurred on a Tuesday after a long weekend.",
    "Before replacing a bicycle chain, measure how far it has stretched. A worn chain wears the rear cogs quickly, so checking it every few months can save money. Clean the drivetrain with a dry rag first, then apply a small amount of oil to each roller and wipe away the excess.",
    "Students may reserve group study rooms up to seven days in advance. Each reservation lasts at most three hours, and rooms that remain empty for twenty minutes are released to the next person in line. Quiet floors do not allow phone calls or video meetings.",
    "When a continuous signal is sampled, the sampling rate must exceed twice the highest frequency present, or aliasing will fold high frequencies onto lower ones. In practice, an analog low-pass filter is placed before the converter to remove energy above the Nyquist frequency.",
    "The garden produced more tomatoes than any previous year, largely because volunteers installed drip irrigation in April. Squash and beans did well along the fence, while the lettuce beds struggled during the hot weeks of July and were replanted in early September.",
    "Items may be returned within thirty days of delivery if they are unused and in their original packaging. Refunds are issued to the original payment method within five business days after the package arrives at our warehouse. Shipping charges are not refundable.",
    "Each seminar begins at four in the afternoon and lasts about one hour, including questions. Speakers are asked to send their slides by noon on the day of the talk so that the room computer can be tested. Light refreshments are served in the hallway afterward.",
    "The kitchen budget was reduced by twelve percent this quarter, so bulk purchases of rice, flour, and dried beans were moved to a cheaper supplier. Fresh produce is still ordered twice a week, but the delivery window has shifted from Monday to Wednesday.",
    "The oscilloscope in room 214 was recalibrated after students reported a small offset on channel two. Three function generators were sent for repair, and two new power supplies were added to the shared bench. All equipment must be returned to the cabinet before six.",
    "Bring a printed copy of the permission form, a refillable water bottle, and comfortable shoes for walking on uneven ground. The bus leaves the main entrance at eight sharp and will not wait for late arrivals. Lunch is provided, but please report any food allergies in advance.",
    "Light from a desk lamp falls off quickly with distance, so the near edge of a page can appear much brighter than the far edge. A camera exposes for the average brightness of the scene, which can leave dark regions underexposed and bright regions close to saturation.",
    "A homography is a projective transformation that maps points on one plane to points on another. Four point correspondences are enough to determine it, as long as no three of the points lie on a single line. Straight lines remain straight after the mapping.",
    "Shot noise comes from the random arrival of photons at the sensor. Its variance equals the expected number of photons, so the relative noise is larger in dark regions. Read noise is added by the electronics and is roughly constant for every pixel.",
    "Our committee met on the second Thursday of each month to review requests for new tools and supplies. Requests under fifty dollars were approved immediately, while larger purchases required two quotes and a short written justification signed by the lab manager.",
    "Recycling bins were added to every floor in March, and the amount of paper sent to the landfill dropped by almost a third. Glass and metal are collected on Fridays. Please rinse containers before placing them in the bin, and flatten all cardboard boxes.",
    "The parking structure on the east side will close for repairs from the first of June until the end of August. During this period, visitors should use the west lot and take the free shuttle, which runs every ten minutes from seven in the morning until nine at night.",
    "To measure the temperature of the sample accurately, wait until the reading has been stable for at least two minutes. Record the value to one decimal place, along with the time and the name of the person who took the measurement, in the shared notebook.",
    "Thresholding converts a grayscale image into black and white by comparing each pixel with a threshold value. A single global threshold works well when the lighting is uniform, but a local threshold that adapts to nearby pixels is better for uneven illumination.",
    "Please label every container with the date it was opened and the initials of the person who opened it. Chemicals without a label will be removed during the weekly inspection. Waste must be placed in the correct bin and never poured down the sink.",
    "The orchestra rehearses on Monday and Wednesday evenings in the music hall. New members are welcome at the start of each term and do not need to audition, although they should be able to read sheet music and attend at least three rehearsals each month.",
    "During the winter break, the building will be open from nine to five on weekdays only. Card access will be disabled on weekends, and the heating will be reduced to save energy. Anyone who needs to work late should contact the facilities office in advance.",
    "The survey received four hundred and twelve responses, roughly half from undergraduate students. Most respondents said they would prefer longer library hours during exam weeks, and many asked for more power outlets near the tables on the second floor.",
    "Perspective distortion makes the far edge of a page look shorter than the near edge, so a rectangular sheet appears as a trapezoid. Correcting it requires locating the corners of the page and warping the image so that those corners map to a rectangle.",
    "A good backup plan keeps three copies of important files on at least two different kinds of storage, with one copy kept off site. Test the backups regularly by restoring a few files, because a backup that cannot be restored is not really a backup at all.",
]
SMALL_PRINT = [
    "Prices and schedules are subject to change without notice. This document is provided for planning purposes only and does not constitute a contract. Questions should be sent to the front office during regular business hours.",
    "Measurements were taken with calibrated instruments; reported values are rounded and may differ slightly from the original logs. Missing entries indicate that no reading was recorded on that day.",
    "Fine print test: small characters occupy very few pixels in a distant photograph, which makes them sensitive to noise, blur, and resampling during perspective correction.",
]
TABLE_ITEMS = ["Paper", "Toner", "Cables", "Batteries", "Gloves", "Pipettes", "Resistors", "Markers",
               "Filters", "Labels", "Folders", "Clamps", "Sensors", "Tape", "Lenses", "Fuses"]
TABLE_HEADERS = [["Item", "Qty", "Unit", "Total"], ["Name", "Count", "Price", "Amount"],
                 ["Part", "Units", "Cost", "Sum"]]


def font(name, pt):
    return ImageFont.truetype(str(FONT_DIR / name), int(round(pt * DPI / 72)))


def wrap(text, f, width):
    words, lines, cur = text.split(), [], ""
    for w in words:
        t = (cur + " " + w).strip()
        if f.getlength(t) <= width:
            cur = t
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def draw_par(d, y, text, f, width, x=MARGIN, spacing=1.3):
    lh = int(f.size * spacing)
    lines = wrap(text, f, width)
    for ln in lines:
        d.text((x, y), ln, font=f, fill=0)
        y += lh
    return y, lines


def make_page(i: int, rng: random.Random):
    pid = f"p{i:02d}"
    reg, bold = FAMILIES[i % len(FAMILIES)]
    body_pt = 11 if "Courier" not in reg else 10
    img = Image.new("L", (W, H), 255)
    d = ImageDraw.Draw(img)
    width = W - 2 * MARGIN
    y = MARGIN
    gt = []

    # heading
    title = TITLES[(i - 1) % len(TITLES)]
    fh = font(bold, 18)
    d.text((MARGIN, y), title, font=fh, fill=0)
    gt.append(title)
    y += int(fh.size * 1.8)

    pars = rng.sample(PARAGRAPHS, 6)
    fb = font(reg, body_pt)
    for p in pars[:2]:
        y, lines = draw_par(d, y, p, fb, width)
        gt.append(" ".join(lines))
        y += int(fb.size * 0.8)

    # subheading + table
    sub = SUBHEADS[(i - 1) % len(SUBHEADS)]
    fs = font(bold, 13)
    y += int(fs.size * 0.4)
    d.text((MARGIN, y), sub, font=fs, fill=0)
    gt.append(sub)
    y += int(fs.size * 1.7)

    ft, ftb = font(reg, 10), font(bold, 10)
    header = TABLE_HEADERS[i % len(TABLE_HEADERS)]
    rows = [header]
    for item in rng.sample(TABLE_ITEMS, 5):
        q, u = rng.randint(2, 240), rng.randint(1, 9999) / 100
        rows.append([item, str(q), f"{u:.2f}", f"{q * u:.2f}"])
    col_x = [MARGIN + int(width * c) for c in (0.0, 0.35, 0.55, 0.78)]
    rh = int(ft.size * 1.6)
    d.line([(MARGIN, y - 10), (W - MARGIN, y - 10)], fill=0, width=4)
    for r, row in enumerate(rows):
        for c, cell in enumerate(row):
            d.text((col_x[c], y), cell, font=ftb if r == 0 else ft, fill=0)
        y += rh
        if r == 0:
            d.line([(MARGIN, y - 12), (W - MARGIN, y - 12)], fill=0, width=2)
        gt.append(" ".join(row))
    d.line([(MARGIN, y), (W - MARGIN, y)], fill=0, width=4)
    y += int(ft.size * 1.4)

    # more body text while it fits (leave room for small print)
    small = font(reg, 8)
    reserve = int(small.size * 1.3) * 6 + 60
    for p in pars[2:]:
        lines = wrap(p, fb, width)
        if y + len(lines) * int(fb.size * 1.3) > H - MARGIN - reserve:
            break
        y, lines = draw_par(d, y, p, fb, width)
        gt.append(" ".join(lines))
        y += int(fb.size * 0.8)

    # small print
    y += 20
    sp = SMALL_PRINT[i % len(SMALL_PRINT)]
    y, lines = draw_par(d, y, sp, small, width)
    gt.append(" ".join(lines))

    # page id footer (also in GT so every page is uniquely identifiable)
    ff = font(reg, 9)
    footer = f"Page ID {pid}"
    d.text((MARGIN, H - MARGIN + 40), footer, font=ff, fill=0)
    gt.append(footer)

    return pid, img, "\n".join(gt) + "\n", body_pt


def main(n=N_PAGES):
    OUT.mkdir(parents=True, exist_ok=True)
    rng = random.Random(253)
    imgs, splits, info = [], {}, {}
    for i in range(1, n + 1):
        pid, img, gt, body_pt = make_page(i, rng)
        info[pid] = {"split": "tune" if pid in TUNE_PAGES else "test", "body_pt": body_pt}
        img.save(OUT / f"{pid}.png", dpi=(DPI, DPI))
        (OUT / f"{pid}.txt").write_text(gt)
        imgs.append(img.convert("RGB"))
        splits[pid] = "tune" if pid in TUNE_PAGES else "test"
        print("wrote", pid)
    imgs[0].save(OUT / "pages_to_print.pdf", save_all=True, append_images=imgs[1:], resolution=DPI)
    (OUT / "splits.json").write_text(json.dumps(splits, indent=2))
    (OUT / "pages.json").write_text(json.dumps(info, indent=2))  # body font size -> char height
    print("PDF:", OUT / "pages_to_print.pdf")


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else N_PAGES)
