# A five-minute walkthrough

| Question | Where to look | What matters |
|---|---|---|
| Why use a sequence model? | 01, sections 05 and 06 | Width varies. The CNN reduces it by four. Two bidirectional LSTMs use context on both sides. |
| How does the model learn without boxes? | 01, section 06 | CTC sums over alignments. A blank separates repeated digits. The shortest path for 111 needs five frames. |
| How do I know it trains? | 01, sections 06 through 09 | Memorize four strings, discard those weights, train from scratch, plot losses, save and reload the best validation checkpoint. |
| Where could labels leak? | 01, sections 02 and 11 | Keep pages intact. Build the alphabet from training. Rank with predictions only. Join references after selecting the queue. |
| Did augmentation win? | `reports/original/page_sensitivity.csv` | The CER difference is small. Scan won on validation. Noise won on test CER, with one page accounting for much of the difference. |
| Why keep the original reader? | 02, sections 05 and 06 | Rehearsal helped isolated numbers and inserted new digits into prose. Check both effects. |
| Did the digit layer only ban letters? | 03, section 05 | Compare the copied digit weights before training with the trained head on exactly the same images. |
| Why did this run so quickly? | 03, sections 03 and 04 | Cache the frozen encoder once. Each subsequent epoch updates only the 2,827 output parameters. |
| What would I demo? | `web/app.js` and `inkcheck/app.py` | Check the first address against the image, then open a line with a disagreement. Accept an edit. Show the review log and the untouched original. |
| What is still open? | `tools/holdout.py` | Independently transcribe a representative Houston sample, preserve page boundaries and report number errors alongside prose CER. |

## Files to open during a live review

- `inkcheck/ocr.py` holds checkpoint validation, frame lengths, variable-width batching and greedy CTC decoding.
- `inkcheck/pages.py` renders one PDF page or image, applies the selected region and finds line breaks from ink density.
- `tools/check_reports.py` rebuilds the headline metrics from stored predictions. `tools/parity.py` replays the original Noise checkpoint from the source images.
- `reports/numbers/history.csv` contains every epoch. `reports/numbers/stress.csv` keeps every prediction, including errors.
- `portable/parity.py` reads PNGs with the offline browser reader and compares the text with the saved Python predictions.
