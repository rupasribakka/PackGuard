# Research pipeline

Everything here runs offline and never executes a sample.

| Step | Command | Output |
| --- | --- | --- |
| 1. Download samples (zipped, password `infected`) | `python research/01_download_dataset.py --per-family 150` | `research/data/zips/<family>/<sha256>.zip`, `manifest.csv` |
| 2. IPMs and 48 static features | `python research/02_build_features.py` | `research/data/dataset.npz`, `features.csv` |
| 3. Train and evaluate (hold-out) | `python research/03_train_and_evaluate.py --install` | `research/outputs/<run>/` and `engine/artifacts/` |
| 3b. 5-fold cross-validation (Review 2) | `python research/03_train_and_evaluate.py --folds 5` | mean and std per metric in `metrics.json` |
| 4. Show results in the app | `python manage.py register_models` | Model performance page, admin registry |

- Step 3 on a GPU: open `train_on_colab.ipynb` in Google Colab and upload the project zip plus `dataset.npz`.
- Step 1 needs `MB_AUTH_KEY` in `.env` (free key: https://auth.abuse.ch/).
- `make_packed_demo.py` makes a SAFE packed-looking copy of a benign file for demos (`samples_demo/`).
- `02_build_features.py --augment-packed 0.3` adds packed-looking copies to training only, if real packed samples are too few. Say so in the report.

What step 3 compares on the same test files: baseline MCPDS (IPM, CNN, SVM), static features only, and the proposed fusion, each on all, packed and unpacked test files.
