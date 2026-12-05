# Results (test pages only)

Failed outputs are included with CER = 1. Real photos and simulations are reported separately.

## shadow (real photos)

| config              |   mean CER |   median CER |   images |   failed |   time (s) |
|:--------------------|-----------:|-------------:|---------:|---------:|-----------:|
| unprocessed         |     0.3627 |       0.3243 |       16 |        0 |     0.0026 |
| otsu                |     0.4526 |       0.4175 |       16 |        0 |     0.0035 |
| adaptive            |     0.0418 |       0.0389 |       16 |        0 |     0.0056 |
| normalized_adaptive |     0.0446 |       0.0424 |       16 |        0 |     0.0145 |

## noise (real photos)

| config       |   mean CER |   median CER |   images |   failed |   time (s) |
|:-------------|-----------:|-------------:|---------:|---------:|-----------:|
| unprocessed  |     0.2615 |       0.1377 |       16 |        0 |     0.0015 |
| gaussian     |     0.3089 |       0.2955 |       16 |        0 |     0.002  |
| nlm          |     0.1752 |       0.0837 |       16 |        0 |     0.2581 |
| adaptive_nlm |     0.1669 |       0.0766 |       16 |        0 |     0.2678 |

## perspective (real photos)

| config      |   mean CER |   median CER |   images |   failed |   time (s) |
|:------------|-----------:|-------------:|---------:|---------:|-----------:|
| unprocessed |     0.4407 |       0.4983 |       18 |        0 |     0.0029 |
| affine      |     0.3143 |       0.3047 |       18 |        0 |     0.0202 |
| homography  |     0.0841 |       0.062  |       18 |        0 |     0.0213 |
| auto        |     0.099  |       0.0515 |       18 |        0 |     0.0809 |

## noise (simulated noise (Poisson–Gaussian))

| config       |   mean CER |   median CER |   images |   failed |   time (s) |
|:-------------|-----------:|-------------:|---------:|---------:|-----------:|
| unprocessed  |     0.3679 |       0.1019 |       12 |        0 |     0.0135 |
| gaussian     |     0.3044 |       0.1029 |       12 |        0 |     0.0219 |
| nlm          |     0.285  |       0.0655 |       12 |        0 |     1.7247 |
| adaptive_nlm |     0.1669 |       0.0342 |       12 |        0 |     1.7032 |

## perspective (synthetic perspective warps)

| config      |   mean CER |   median CER |   images |   failed |   time (s) |
|:------------|-----------:|-------------:|---------:|---------:|-----------:|
| unprocessed |     0.5718 |       0.6686 |       12 |        0 |     0.002  |
| affine      |     0.2708 |       0.1958 |       12 |        0 |     0.013  |
| homography  |     0.0876 |       0.0458 |       12 |        0 |     0.014  |
| auto        |     0.109  |       0.0543 |       12 |        0 |     0.0496 |

## combined (real shadow photos + synthetic warp + simulated noise)

| config              |   mean CER |   median CER |   images |   failed |   time (s) |
|:--------------------|-----------:|-------------:|---------:|---------:|-----------:|
| unprocessed         |     0.5801 |       0.5483 |       32 |        0 |     0.0005 |
| omit_perspective    |     0.6458 |       0.6603 |       32 |        0 |     1.0613 |
| omit_denoise        |     0.6712 |       0.8533 |       32 |        0 |     0.0324 |
| omit_illum_binarize |     0.4244 |       0.3938 |       32 |        0 |     0.513  |
| order_D_P_B         |     0.2074 |       0.1162 |       32 |        0 |     1.078  |
| full                |     0.1841 |       0.1499 |       32 |        0 |     0.5589 |

## combined (real photos, from the distance study, all distances pooled)

| config              |   mean CER |   median CER |   images |   failed |   time (s) |
|:--------------------|-----------:|-------------:|---------:|---------:|-----------:|
| unprocessed         |     0.551  |       0.6954 |        6 |        0 |     0.003  |
| omit_perspective    |     0.8584 |       1      |        6 |        0 |     6.0873 |
| omit_denoise        |     0.5231 |       0.503  |        6 |        0 |     0.1673 |
| omit_illum_binarize |     0.3937 |       0.4688 |        6 |        0 |     3.2281 |
| order_D_P_B         |     0.2966 |       0.2545 |        6 |        0 |     5.9237 |
| full                |     0.2941 |       0.2578 |        6 |        0 |     3.1298 |

### shadow: CER per document (real photos)

| page_id   |   unprocessed |   otsu |   adaptive |   normalized_adaptive |
|:----------|--------------:|-------:|-----------:|----------------------:|
| p04       |         0.453 |  0.539 |      0.038 |                 0.043 |
| p05       |         0.2   |  0.291 |      0.042 |                 0.045 |
| p06       |         0.385 |  0.483 |      0.034 |                 0.033 |
| p07       |         0.413 |  0.497 |      0.054 |                 0.058 |

### shadow: CER per capture condition (real photos)

| condition                       |   unprocessed |   otsu |   adaptive |   normalized_adaptive |
|:--------------------------------|--------------:|-------:|-----------:|----------------------:|
| shadow half | angle  | ISO      |         0.593 |  0.687 |      0.063 |                 0.067 |
| shadow lamp-side | angle  | ISO |         0.262 |  0.358 |      0.024 |                 0.028 |
| shadow most | angle  | ISO      |         0.456 |  0.569 |      0.041 |                 0.045 |
| shadow small | angle  | ISO     |         0.14  |  0.196 |      0.04  |                 0.038 |

### noise: CER per document (real photos)

| page_id   |   unprocessed |   gaussian |   nlm |   adaptive_nlm |
|:----------|--------------:|-----------:|------:|---------------:|
| p05       |         0.28  |      0.376 | 0.142 |          0.136 |
| p08       |         0.243 |      0.241 | 0.208 |          0.198 |

### noise: CER per capture condition (real photos)

| condition             |   unprocessed |   gaussian |   nlm |   adaptive_nlm |
|:----------------------|--------------:|-----------:|------:|---------------:|
| level1 | angle  | ISO |         0.282 |      0.393 | 0.277 |          0.262 |
| level2 | angle  | ISO |         0.055 |      0.105 | 0.028 |          0.031 |
| level3 | angle  | ISO |         0.155 |      0.249 | 0.071 |          0.073 |
| level4 | angle  | ISO |         0.554 |      0.488 | 0.324 |          0.302 |

### perspective: CER per document (real photos)

| page_id   |   unprocessed |   affine |   homography |   auto |
|:----------|--------------:|---------:|-------------:|-------:|
| p04       |         0.562 |    0.373 |        0.128 |  0.137 |
| p05       |         0.439 |    0.336 |        0.024 |  0.025 |
| p06       |         0.455 |    0.303 |        0.092 |  0.071 |
| p08       |         0.232 |    0.332 |        0.117 |  0.202 |
| p09       |         0.515 |    0.347 |        0.088 |  0.098 |
| p10       |         0.441 |    0.195 |        0.055 |  0.061 |

### perspective: CER per capture condition (real photos)

| condition                |   unprocessed |   affine |   homography |   auto |
|:-------------------------|--------------:|---------:|-------------:|-------:|
| | angle 15.0 | ISO 200.0 |         0.205 |    0.15  |        0.064 |  0.017 |
| | angle 15.0 | ISO 250.0 |         0.078 |    0.054 |        0.051 |  0.044 |
| | angle 15.0 | ISO 320.0 |         0.234 |    0.171 |        0.034 |  0.039 |
| | angle 30.0 | ISO 200.0 |         0.119 |    0.291 |        0.108 |  0.198 |
| | angle 30.0 | ISO 320.0 |         0.634 |    0.344 |        0.064 |  0.068 |
| | angle 45.0 | ISO 250.0 |         0.373 |    0.553 |        0.179 |  0.391 |
| | angle 45.0 | ISO 320.0 |         0.73  |    0.486 |        0.151 |  0.167 |
| | angle 45.0 | ISO 400.0 |         0.509 |    0.433 |        0.093 |  0.065 |

## noise: PSNR / SSIM against the clean reference (simulated noise)

| config       |   psnr |   ssim |
|:-------------|-------:|-------:|
| unprocessed  | 29.979 |  0.606 |
| gaussian     | 31.484 |  0.796 |
| nlm          | 31.798 |  0.679 |
| adaptive_nlm | 35.785 |  0.91  |

Noise estimate vs known simulated noise: r = 0.991.

## automatic corner detection (manual = detection failed and manual corners were used)

|                                               |   auto |   manual |
|:----------------------------------------------|-------:|---------:|
| ('real', 'auto')                              |     17 |        1 |
| ('real', 'full')                              |      5 |        1 |
| ('real', 'omit_denoise')                      |      5 |        1 |
| ('real', 'omit_illum_binarize')               |      5 |        1 |
| ('real', 'order_D_P_B')                       |      5 |        1 |
| ('simulated_combined', 'full')                |     31 |        1 |
| ('simulated_combined', 'omit_denoise')        |     31 |        1 |
| ('simulated_combined', 'omit_illum_binarize') |     31 |        1 |
| ('simulated_combined', 'order_D_P_B')         |     30 |        2 |
| ('simulated_warp', 'auto')                    |     11 |        1 |

Synthetic warps: median corner error 5.6 px; 1 of 12 above 15 px.

## distance study (native resolution, no upscaling)

Approximate character height in pixels: 20 cm = 50.4, 35 cm = 35.9, 50 cm = 24.8

|                                                   |   20.0 |   35.0 |   50.0 |
|:--------------------------------------------------|-------:|-------:|-------:|
| ('clean', 'adaptive')                             | 0.0686 | 0.0157 | 0.0122 |
| ('clean', 'normalized_adaptive')                  | 0.2202 | 0.0298 | 0.0165 |
| ('clean', 'normalized_adaptive_distance_windows') | 0.1585 | 0.0298 | 0.0172 |
| ('clean', 'otsu')                                 | 0.0035 | 0.019  | 0.0157 |
| ('clean', 'unprocessed')                          | 0.0179 | 0.0527 | 0.0271 |
| ('combined', 'full')                              | 0.4675 | 0.0515 | 0.3633 |
| ('combined', 'full_distance_windows')             | 0.6059 | 0.0816 | 0.3816 |
| ('combined', 'omit_denoise')                      | 0.8129 | 0.2781 | 0.4782 |
| ('combined', 'omit_denoise_distance_windows')     | 0.6857 | 0.2721 | 0.4751 |
| ('combined', 'omit_illum_binarize')               | 0.5774 | 0.2296 | 0.3741 |
| ('combined', 'omit_perspective')                  | 0.5752 | 1      | 1      |
| ('combined', 'omit_perspective_distance_windows') | 0.8062 | 1      | 1      |
| ('combined', 'order_D_P_B')                       | 0.4817 | 0.0338 | 0.3743 |
| ('combined', 'order_D_P_B_distance_windows')      | 0.5902 | 0.1028 | 0.3517 |
| ('combined', 'unprocessed')                       | 0.4217 | 0.4017 | 0.8295 |

`*_distance_windows`: same method with filter windows tuned for that distance on the tuning pages.

## processing time per stage (seconds, mean, same computer)

|                                   |   t_perspective |   t_denoise |   t_binarize |   t_ocr |
|:----------------------------------|----------------:|------------:|-------------:|--------:|
| ('noise', 'adaptive_nlm')         |           0.002 |       0.266 |        0     |   0.936 |
| ('noise', 'gaussian')             |           0.002 |       0     |        0     |   1.16  |
| ('noise', 'nlm')                  |           0.002 |       0.256 |        0     |   0.94  |
| ('noise', 'unprocessed')          |           0.001 |       0     |        0     |   1.13  |
| ('perspective', 'affine')         |           0.018 |       0.002 |        0     |   1.313 |
| ('perspective', 'auto')           |           0.079 |       0.001 |        0     |   1.175 |
| ('perspective', 'homography')     |           0.02  |       0.002 |        0     |   1.17  |
| ('perspective', 'unprocessed')    |           0     |       0.003 |        0     |   1.105 |
| ('shadow', 'adaptive')            |           0.003 |       0     |        0.003 |   0.802 |
| ('shadow', 'normalized_adaptive') |           0.003 |       0     |        0.012 |   0.784 |
| ('shadow', 'otsu')                |           0.003 |       0     |        0     |   0.644 |
| ('shadow', 'unprocessed')         |           0.002 |       0     |        0     |   0.725 |
