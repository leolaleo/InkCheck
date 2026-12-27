# Reading the evidence

## 1. A whole line can fail on one digit

A character error rate of 2% can coexist with many imperfect lines. CER divides total character edits by total reference characters. WER does the same with words. Exact match requires the entire normalized string, including punctuation and case. Blank predictions count as deletions.

For lines that contain digits, digit CER compares the concatenated digits. Ordered number-group exact match preserves grouping, so `1 02` differs from `102`. A separate count records how often a reader adds a digit to a line with no digits. Field exact match rejects an extra letter even if the digits are right.

## 2. Newspaper lines

The split keeps pages together. After filtering, 79 training pages supplied 11,015 lines, 10 validation pages supplied 1,107 lines and 9 test pages supplied 1,216 lines. Scan and Noise both start from Print. Noise adds image distortion. Selection used validation CER, with 2.294% for Scan and 2.322% for Noise.

| Reader | Test CER | Test WER | Exact lines | Number groups correct |
|---|---:|---:|---:|---:|
| Print | 74.329% | 119.650% | 0 | 0/47 |
| Scan | 2.283% | 8.441% | 879 | 30/47 |
| Noise | 2.096% | 7.627% | 887 | 29/47 |
| Tesseract | 4.605% | 15.904% | 552 | 36/47 |

Noise needed fewer edits overall. Removing one test page at a time leaves a gap of 0.05 to 0.33 percentage points in its favour. That checks sensitivity to these nine pages. Both readers used one base training seed, so the variation between full training runs is unknown. Earlier versions also used this corpus. Treat this comparison as a repeated benchmark.

### Review budget

With 243 inspections, the lowest Scan scores found 195 of 337 imperfect lines (80.2% precision, 57.9% recall). Disagreement with Tesseract found 150. Random selection would find about 67 on average. There were still 142 imperfect lines outside the low-score queue. This simulation assumes a reviewer spots each selected error. It measures prioritisation. Review time and correction quality remain unmeasured.

## 3. Why keep a separate number reader?

On the generated fields in 01, Noise read 18 of 100 house numbers exactly. Notebook 02 uses a different generated set. There, Noise read 19 of 100 numbers and 71 of 100 surnames. Mixed replay raised those to 94 and 89 at seed 137. The cost was clear on newspaper validation. The number of digit-free lines with invented digits rose from 8 to 53 out of 1,003. Mixed therefore remains an alternative reading.

## 4. Digit experiment

Notebook 03 keeps the Noise encoder fixed. Its new layer has 2,827 parameters, one row for each digit and a CTC blank. The experiment uses 1,800 generated training strings, 300 validation strings and 300 degraded strings in a separate font. The three groups have disjoint text. The stress set changes both font and degradation, so it cannot isolate the effect of either one.

| Reader on the stress set | Packaged run | Earlier encoder in the uploaded Colab run |
|---|---:|---:|
| Noise | 36/300 | 59/300 |
| Restrict the alphabet | 115/300 | 134/300 |
| Train the layer, seed 61 | 204/300 | 220/300 |
| Seed 62 | 205/300 | 223/300 |
| Seed 63 | 197/300 | 224/300 |

Seed 61 was specified before scoring the stress set. The packaged reader reached 300/300 on validation at epoch 2, then 204/300 on the stress set. It still missed 96 numbers. Only compare variants within a column. The two runs use different parent weights and execution environments.

The Galveston pilot covers 20 lines, 20 surnames and 17 number crops from six scans. The digit reader matched 17/17 and Tesseract 13/17. Crops overlap, names repeat and the selected examples informed development. The references were transcribed with assistant support and have no independent human verification. The pilot demonstrates the workflow. It cannot establish performance on new directory pages.

## 5. Run an independent Houston evaluation

1. Pick pages before seeing predictions. For a first study, assign four complete pages to development and eight different pages to testing. Record the source, year, reading order, inclusion rules and illegible items.
2. Under `samples/houston`, store cropped images by split, unique source page and type. Examples include `dev/1900_p012/line/001.png` and `test/1900_p097/number/003.png`. Use `line`, `number` or `surname`. Keep all related crops on their original page.
3. Run `python -m tools.holdout prepare samples/houston`. Fill the reference column in `labels.csv` as literal text before inspecting predictions. Preserve full raw addresses. Have a second reader resolve uncertain characters independently. Avoid spreadsheet number conversion.
4. Run `python -m tools.holdout dev samples/houston` to review development errors. Freeze the models, crop rules, thresholds and primary measure before testing.
5. Run `python -m tools.holdout test samples/houston --tesseract` once, omitting the last option if unavailable. The output includes a model and label receipt. Report per-page results and counts. A separate layout study would have to count missed or merged lines as well.

The helper detects identical crops, changed files and page IDs shared between splits. It cannot detect an incorrect page ID, a related crop with a different ID, a biased sampling frame or an inaccurate transcription. Review edits from the app are unsuitable for blind references.
