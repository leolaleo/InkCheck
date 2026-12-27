# Running InkCheck

From the repository root, follow the steps below.

## Try it

Open the downloaded **InkCheck.html** in Chrome or Edge. It runs locally with the trained weights embedded. The sample entries open immediately. For a first upload, choose **Open scan**, select `samples/one-column.png`, set **Single column** and click **Read selection**. Look for four lines. Edit a draft, press Ctrl+Enter and export the result as CSV, JSON or text.

| Input | Setting | First reader |
|---|---|---|
| One printed line or full street address | Single line | Scan |
| One column with separated lines | Single column | Scan |
| Name or word | Printed field | Noise |
| A cropped integer such as 903 | Digits only | Digits |

The browser accepts PNG, JPEG and WebP up to 16 MB. Crop tightly and keep one column in view. Include letters, fractions and punctuation in a line crop. The digit reader will discard them. Save an export before moving the file or clearing browser storage. Use JSON to preserve leading zeros when importing numerical text elsewhere.

### Optional PDF reader

Extract the entire folder. Run `Start_PDF_Windows.bat` or `python start.py` using 64-bit Python 3.12 or 3.11. The first launch downloads the CPU dependencies. A FastAPI server on this computer opens a local address. If a tab does not appear, copy the address from the terminal. See `inkcheck-start.log` for setup errors. Stop the server with Ctrl+C.

## Reproduce or extend

The three notebooks are clean copies for reruns. The app opens without running them.

1. `notebooks/01_Train.ipynb` trains Print, Scan and Noise. Keep the best checkpoints together.
2. `notebooks/02_Replay.ipynb` compares field rehearsal and newspaper-only updates using Noise.
3. `notebooks/03_Numbers.ipynb` freezes the same Noise encoder and trains an 11-class output layer. Check the Noise file before running. Use a clean session when switching experiments.

For custom Python weights, use the complete `readers.zip` produced by notebook 03. Extract its contents under `custom_models/` and run `python start.py --custom`. The standalone HTML keeps its embedded weights until rebuilt.

Run these checks from the project folder in a Python environment with `requirements.txt` installed.

```sh
python -m unittest discover -s tests -v
python -m tools.check_reports
python -m tools.review_results
```

The browser build uses the same model parameters. To rebuild it, run `python portable/build.py` with the included WebAssembly module. Only changes to `portable/reader.c` require recompiling with Zig via `sh portable/build.sh`. For the optional browser checks install Playwright and Chromium, then run `python portable/smoke.py`, `python portable/parity.py` and `python tools/browser_check.py`. The parity check compares fresh image reads with saved Python text on the bundled examples.
