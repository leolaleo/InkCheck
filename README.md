# InkCheck

**Historical OCR with a place to check the reading.** Open a scan, compare the drafts, and keep a record of every correction.

[Download the offline reader](https://github.com/leolaleo/InkCheck/raw/refs/heads/main/InkCheck.html) · [Training notebooks](notebooks/) · [Evaluation](docs/evaluation.md) · [Run locally](docs/running.md)

## Was it 2801 Broadway?

In an 1899 Galveston directory, two readers gave me `280l Broadway`. The last character was a lowercase L. A third reader got the address right and dropped the parentheses earlier in the same line. Picking one of the three drafts would have left an error either way.

![InkCheck open to Julia Kirby’s listing on scan 164, with the printed address above three OCR readings](docs/broadway.png)

I checked the print and saved `Kirby Julia (c), r. 2801 Broadway.` The [review record](reports/manual_review/lines-final.json) keeps the scan number, box coordinates, original OCR and accepted transcription together. The next person who questions that address can go straight back to the [printed line](samples/galveston/164_09_line.png).

### Try the same correction

1. Download the [single HTML file](https://github.com/leolaleo/InkCheck/raw/refs/heads/main/InkCheck.html) and open it in Chrome or Edge. The file includes the model weights and runs offline.
2. Under **Directory lines**, select **09** in source order. Compare the last digit and the parenthesized letter with the scan. Edit the draft, then choose **Accept & next**.
3. Choose **Export → JSON** and compare `original` with `transcript`. CSV and plain text exports are available too.

The examples open with saved readings. For a fresh prediction, choose **Open scan**, load [this four-line image](samples/one-column.png), select **Single column** and click **Read selection**. The browser processes the image locally. The [Python edition](docs/running.md) also opens PDFs.

## How much did review change?

I reviewed 20 lines from six Galveston scans. The Scan model matched **10 of 20** reference lines on its own. After human review, **18 of 20** matched. The three remaining character edits are concentrated in two words.

| Galveston pilot | Exact lines | Exact-line accuracy | Character error rate | Pending |
| --- | ---: | ---: | ---: | ---: |
| Scan model alone | 10/20 | 50% | 1.88% | 20 |
| First review | 17/20 | 85% | 0.50% | 1 |
| Final human-assisted transcription | 18/20 | 90% | 0.38% | 0 |

<details>
<summary><strong>Read the two disputed words against the scans</strong></summary>

#### Line 06 · Frankovich’s grocery listing

![Scan 113, line 06](samples/galveston/113_06_line.png)

My reading was `Leer`. The project reference gives `beer`.

#### Line 20 · Mitchell’s occupation

![Scan 197, line 20](samples/galveston/197_20_line.png)

I kept `vegetal le`. The project reference gives `vegetable`. The print is difficult to resolve in both examples, so I left the disagreements in the export and counted them in the score.

</details>

The final exports contain [20 lines](reports/manual_review/lines-final.json), [20 surnames](reports/manual_review/fields-final.json) and [17 numbers](reports/manual_review/numbers-final.json). All 57 were accepted. Some crops come from the same entry, and the examples informed development. The 90% figure describes this review session. An independent Houston directory evaluation is still open. [Scoring details](reports/manual_review/summary.json) · [Source scans and credits](docs/sources.md)

## If I can check one line in five, where do I start?

I tested that question on a separate newspaper benchmark. The test set contains **1,216 lines from nine pages**. Of those, 337 had at least one error in the Scan transcription. I gave each review strategy the same 243 slots.

| Which lines get checked first? | Imperfect lines found |
| --- | ---: |
| Lowest Scan scores | **195** |
| Largest disagreement between Scan and Tesseract | 150 |
| Random selection, expected | 67.3 |

Low scores put an error in front of the reviewer about four times out of five. The other side of that result matters for archival work. **142 imperfect lines still fell outside the queue.** This simulation measures how well the queue locates errors. A reviewer would still have to catch and correct them. [Queue calculations](reports/original/budget.csv)

### What the models learned

The convolutional network reads a grayscale crop 48 pixels high. It produces one feature vector for roughly every four pixels across the line. Two bidirectional LSTM layers use the surrounding print to interpret each position. CTC training allows the model to learn from line transcriptions without a box around each character. [PyTorch implementation](inkcheck/ocr.py) · [Browser implementation](portable/)

```mermaid
flowchart TD
    A["Printed line or field"] --> B["Grayscale crop, 48 px high"]
    B --> C["Convolutional features and two bidirectional LSTM layers"]
    C --> D["Text reader"]
    C --> E["Digit layer for isolated numbers"]
    D --> F["CTC decoding"]
    E --> F
    F --> G["Compare drafts with the scan"]
    G --> H["Export original and reviewed text"]
```

I trained Print on generated text and adapted the same starting weights to newspaper pages twice. Scan used the original crops. Noise added distortion. The split kept entire pages together, with 79 for training, 10 for validation and nine for testing.

| Newspaper reader | Character error rate | Word error rate | Exact lines | All number groups correct |
| --- | ---: | ---: | ---: | ---: |
| Tesseract | 4.605% | 15.904% | 552/1,216 | **36/47** |
| Scan | 2.283% | 8.441% | 879/1,216 | 30/47 |
| Noise | **2.096%** | **7.627%** | **887/1,216** | 29/47 |

Scan won on validation character error rate, so I kept it as the default for lines. Noise edged ahead on the test pages. Tesseract preserved complete number groups more often than either learned reader. Only 47 test lines contained digits, which led me to try a separate experiment. [Full comparison, including Print and page sensitivity](docs/evaluation.md)

### Why the digit reader is optional

Mixing isolated fields into training raised exact house-number matches from 19 to 94 out of 100 generated examples. It also increased the number of newspaper validation lines with invented digits from 8 to 53 out of 1,003 digit-free lines.

I froze the Noise encoder and trained a separate 2,827-parameter output layer. On 300 degraded number crops in an unseen font, Noise read 36 correctly. Restricting the alphabet raised that to 115. Training the new layer raised it to **204**. The remaining 96 misses are why the app shows the original crop. Use **Digits only** for an isolated integer and **Single line** for an address with letters or fractions. [Field replay](reports/replay/) · [Digit predictions](reports/numbers/stress.csv)

## Reproduce the work

| Experiment | Code | Saved evidence |
| --- | --- | --- |
| Train and select the line reader | [01 · Train](notebooks/01_Train.ipynb) | [Learning histories, predictions and review queues](reports/original/) |
| Measure what changes after field practice | [02 · Replay](notebooks/02_Replay.ipynb) | [Matched comparisons and seeds](reports/replay/) |
| Train a digit layer on the frozen encoder | [03 · Numbers](notebooks/03_Numbers.ipynb) | [Packaged run](reports/numbers/) · [Earlier Colab run](reports/digit_run_colab/) |
| Audit the manual corrections | [Scoring script](tools/review_results.py) | [Exports and differences](reports/manual_review/) |

For a quick audit, only RapidFuzz is needed. Run these commands in a Python 3.12 environment.

```bash
git clone https://github.com/leolaleo/InkCheck.git
cd InkCheck
python -m pip install "rapidfuzz>=3.10,<5"
python -m tools.review_results
```

For the Python app and full checks, continue in the same directory.

```bash
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
python -m tools.check_reports
python -m inkcheck
```

The app opens on localhost. The [setup guide](docs/running.md) covers custom weights, the offline build and browser tests. The [experiment walkthrough](docs/walkthrough.md) maps each result to its notebook section.

**Abhirami Kathirvel** · [Portfolio](https://abhirami-kathirvel.netlify.app/) · [Datasets and attribution](docs/sources.md)
