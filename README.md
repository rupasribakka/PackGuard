# PackGuard

**Adaptive Malware Classification for Packed Executables Using PE Metadata and Explainable AI**

PackGuard is a Django-based academic project that performs **static analysis** of Windows Portable Executable (PE) files. It inspects PE metadata without executing the uploaded file, evaluates packing-related indicators, generates an Image-based PE Metadata (IPM) representation, extracts static features, and—when trained model artifacts are available—performs malware-family classification with explainability.

## Project team

**Team 10 — IV B.Tech, Computer Science and Engineering**  
**Vasireddy Venkatadri Institute of Technology (VVIT)**  
**Project Guide:** Dr. M. R. N. Tagore  
**Academic Year:** 2026–2027

| Name | Responsibility |
|---|---|
| B. Rupasri | Team Lead |
| K. Sereena Josephine | Team Member |
| I. Krishna Sri | Team Member |
| K. Venkata Jhansi | Team Member |

> GitHub's automatic **Contributors** section is generated from actual commits. Listing names in this README does not automatically add someone to that section. See [CONTRIBUTING.md](CONTRIBUTING.md) for the team workflow.

## What the system does

1. Parses PE headers and section metadata.
2. Applies packing-detection rules and reports indicators.
3. Generates a 256 × 256 IPM representation from PE metadata.
4. Extracts 48 static features.
5. Uses CNN-derived image features and SVM-based classification when the trained artifacts are installed.
6. Provides SHAP and Grad-CAM explanations when the required model artifacts are available.

**Safety note:** The analysis pipeline is designed for static inspection; it does not intentionally execute uploaded PE files. Do not upload real malware to a public/demo deployment. Use a controlled, isolated lab environment for any malware research.

## Current repository status

The ZIP supplied for this repository contains the application source and research scripts, but **does not contain the trained model files**. The `engine/artifacts/` directory therefore contains an instructions file only.

- **Static-analysis mode:** available without trained model artifacts. It can show PE parsing, packing indicators, sections/imports, IPM, and static features.
- **Full classification + explainability mode:** requires the trained artifacts listed in [`engine/artifacts/README.md`](engine/artifacts/README.md). Until those files are supplied/generated and installed, family prediction and SHAP/Grad-CAM output will not be available.

Do not describe the full ML classification pipeline as operational until the artifacts are present and the model-backed workflow has been tested.

## Tech stack

- Python 3.11 (64-bit)
- Django 5.2
- PE parsing: `pefile`
- Image/data processing: NumPy, Pillow, Matplotlib
- Machine learning: TensorFlow/Keras, scikit-learn, joblib
- Explainability: SHAP and Grad-CAM
- Database: SQLite for local development

## Repository structure

```text
PackGuard/
├── accounts/       # Authentication, OTP, user and activity features
├── adminconsole/   # Admin dashboard and model/evaluation management
├── core/           # Main pages and shared application logic
├── engine/         # PE parser, packing analysis, IPM, features, CNN/SVM, XAI
│   └── artifacts/  # Trained model artifacts (not included in this source ZIP)
├── reports/        # Model registry and evaluation views
├── research/       # Dataset preparation, feature building and training scripts
├── scans/          # Upload, scan workflow, results and history
├── packguard/      # Django project settings and URL configuration
├── templates/      # Django HTML templates
├── static/         # CSS, JavaScript, images and fonts
├── manage.py
├── requirements.txt
├── requirements-demo.txt
├── .env.example
├── setup_project.ps1
└── README.md
```

## Run locally on Windows

### Prerequisites

- Windows 10/11
- Python **3.11, 64-bit**
- Git (optional for downloading/cloning)
- Internet connection for installing Python packages

TensorFlow and other scientific Python packages can take time and disk space to install. If you only need to demonstrate the static-analysis stages, use the lighter `requirements-demo.txt` option below.

### Option A — Full Python environment

Open PowerShell in the repository root (the folder containing `manage.py`) and run:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
Copy-Item .env.example .env
python manage.py migrate
python manage.py load_families
python manage.py create_demo_users --password "ChooseYourOwnStrongPassword123!"
python manage.py runserver
```

If PowerShell blocks activation, run this once in that PowerShell window and activate again:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1
```

Open **http://127.0.0.1:8000/** in your browser.

The demo command creates:
- `admin@packguard.local` — admin account
- `analyst@packguard.local` — analyst account

Both accounts use the password supplied to `--password`. Choose your own password; do not publish it. If SMTP credentials are not configured in `.env`, OTP messages are printed in the PowerShell terminal where Django is running.

### Option B — Lightweight static-analysis demo

This avoids installing TensorFlow/SHAP and is intended for running the non-model stages:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements-demo.txt
Copy-Item .env.example .env
python manage.py migrate
python manage.py load_families
python manage.py create_demo_users --password "ChooseYourOwnStrongPassword123!"
python manage.py runserver
```

Open **http://127.0.0.1:8000/**.

### Stop the server

Press `Ctrl + C` in the terminal running `runserver`.

## Environment configuration

The `.env.example` file is a template. Copy it to `.env` for local use and update values only on your machine.

- `SECRET_KEY`: replace the development placeholder with a private random value.
- `DEBUG`: keep `True` only for local development.
- `ALLOWED_HOSTS`: local hostnames for development.
- `EMAIL_HOST_USER` and `EMAIL_HOST_PASSWORD`: optional Gmail SMTP settings for email OTP. Without them, OTP emails use Django's console email backend.
- `MB_AUTH_KEY`: optional MalwareBazaar API key used by the research download script, not needed to run the web app.

**Never commit `.env`, passwords, app passwords, API keys, or other credentials.** `.gitignore` excludes `.env`.

## Trained model artifacts

The expected artifacts and training instructions are documented in [`engine/artifacts/README.md`](engine/artifacts/README.md) and [`research/README.md`](research/README.md).

At minimum, the application classifier expects:
- `cnn_full.keras`
- `svm_baseline.joblib`
- `fusion.joblib`
- `svm_fused.joblib`
- `families.json`

The XAI reference data may also include `background.npy`; evaluation outputs may include `metrics.json` and plots. Confirm the exact outputs from the current training script before copying artifacts into the app.

Model files are intentionally not bundled in this repository because they were absent from the supplied ZIP and may be large. Ask the teammate responsible for training to provide the generated files, then place them in `engine/artifacts/` and run:

```powershell
python manage.py register_models
```

Do not create dummy model files or claim that predictions/metrics are real if training has not completed.

## Research workflow

See [`research/README.md`](research/README.md) for the detailed pipeline. The documented stages are:

1. Download the research dataset (requires a MalwareBazaar API key in `.env`).
2. Build IPM and static-feature data.
3. Train/evaluate the CNN/SVM models, locally or using the supplied Google Colab notebook.
4. Install/register the resulting model artifacts with the Django application.

Research datasets, generated outputs, and executable samples should not be committed to the public source repository.

## Run tests

With the full dependencies installed and the virtual environment activated:

```powershell
python manage.py test
```

Run this after setup and before submitting changes. Record the actual test result in your project report; do not claim tests passed unless the command completes successfully.

## GitHub team collaboration

1. The repository owner creates the GitHub repository and pushes the project.
2. Open **Settings → Collaborators** (or **Collaborators and teams**) and invite each teammate by their GitHub username.
3. Each teammate accepts the invitation.
4. Each teammate clones the repository, creates a branch, makes their own contribution, commits using their own GitHub account, and pushes the branch.
5. Open a Pull Request to merge the contribution into `main`.

GitHub's automatic Contributors graph/profile is based on commit attribution. Teammates should configure Git with the email address verified on their own GitHub account. Do not make commits from one shared account or manually fake contributor attribution.

See [`CONTRIBUTING.md`](CONTRIBUTING.md) for commands.

## Deployment

This repository is documented for local development first. Do not deploy the malware-upload workflow publicly as-is. Before any public deployment, review upload validation, storage isolation, file-size limits, authentication, rate limiting, secrets, logging, resource limits, and sandboxing. Use a dedicated isolated analysis environment; never execute uploaded samples on the web server.

## Acknowledgements

Base paper: Zhao et al., “MCPDS: image-based malware classification method using PE metadata alone,” *Cybersecurity*, 9:34 (2026). Verify the full bibliographic details against the paper copy used by the team before final academic submission.
