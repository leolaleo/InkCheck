# Sources and run history

## Newsprint

[Neal Caren, newspaper-ocr-gold](https://huggingface.co/datasets/NealCaren/newspaper-ocr-gold/tree/9700e3156359271a63da8357603118fce842ab1b), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The original notebook checks the source archive hashes. Grayscale crops are resized to 48 pixels in height. References use NFC and collapsed whitespace. The bundled evaluation tables combine normalized reference text with model outputs. The full corpus is separate.

The supplied Parquet file has SHA-256 `3151f0fd787273f49e87ef30702eea0f296542f0f65039e6da9b6132694c5b23`. Notebook 02 checks this hash when the original file is available. Otherwise it uses the pinned training and validation archives, sorting by page and line within each split to reproduce the sampling order.

## Directory

Morrison & Fourmy, [General Directory of the City of Galveston, 1899 to 1900](https://texashistory.unt.edu/ark:/67531/metapth894022/). University of North Texas Libraries, The Portal to Texas History. Credit to Rosenberg Library. Accessed December 26, 2026. The samples are small cropped portions of scans 113, 131, 148, 164, 179 and 197. The column example uses scan 131, pixels (141, 242) to (730, 345). These historical listings preserve period terminology. A scan ID can differ from a printed page number.

## Weights and execution

- The three base readers and the Mixed replay checkpoint come from the supplied Colab runs of 01 and 02. The source notebooks are provided without saved cell outputs. The tables in reports/original and reports/replay retain the evaluated predictions.
- The supplied 03 digit layer recorded Noise parent b0f97304a4616af3f309fa6b1bec14bcffcd9a5e2002587fc93e1a2d1701e1bf. Its historical results are in reports/digit_run_colab. That layer is excluded from the live readers.
- The packaged digit layer was trained on CPU with notebook 03 and parent 224a019fe5802489340f8ab32b0387f9f04bcee3f6e56cb70839829782950a84. See models/hashes.json and reports/numbers. The generated crops can vary across font libraries.
- Galveston results were recomputed with the packaged Python models and Tesseract 5.5.0 in English mode, page segmentation mode 7. Each directory crop is linked to its source in samples/galveston.csv.
- The standalone HTML includes the model weights and precomputed examples. Uploads run the CNN, bidirectional LSTMs and CTC decoding locally using WebAssembly and JavaScript. On the 57 sample PNGs, all 188 reader transcriptions in the corresponding modes matched Python in the Chromium check. Scores can differ slightly.
- Local testing used Python 3.12 and Chromium on Linux. Windows batch files were not tested on a Windows laptop. See tested-linux.txt for the Python test environment.
