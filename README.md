# Adaptive Malware Classification for Packed Executables Using PE Metadata and Explainable AI

A Django-based cybersecurity research project that performs static analysis of Windows Portable Executable (PE) files, detects packing-related indicators, and supports malware-family classification using machine learning and Explainable AI.

---

## 1. Project Overview

Malware authors often use executable packing techniques to hide or transform malicious code, making malware analysis and classification more challenging.

This project proposes an adaptive malware classification system that analyzes PE metadata without executing uploaded files. It combines PE structural analysis, packing detection, Image-based PE Metadata (IPM) generation, static feature extraction, deep learning, machine learning, and Explainable AI.

The system uses a Convolutional Neural Network (CNN) to extract image-based features and a Support Vector Machine (SVM) for malware-family classification. SHAP and Grad-CAM are incorporated to provide insights into the features and image regions influencing model predictions.

A Django-based web application provides an interface for uploading PE files, viewing analysis results, and managing scan history.

**Important:** The application is designed for static analysis. Uploaded PE files are not intentionally executed.

## 2. Problem Statement

Traditional malware analysis methods can become challenging when executable files are packed or obfuscated. Packing changes the structure and appearance of executable files, which can affect the reliability of malware analysis and classification.

Additionally, machine learning-based malware classifiers may produce predictions without clearly explaining the factors influencing their decisions.

This project addresses these challenges by combining PE metadata analysis, packing detection, image-based feature extraction, machine learning classification, and Explainable AI techniques.

## 3. Project Objectives

- Analyze Windows PE files using static analysis techniques.
- Extract PE headers, sections, imports, and structural metadata.
- Identify packing-related indicators using predefined rules.
- Generate IPM images from PE metadata.
- Extract static and image-based features.
- Apply CNN and SVM techniques for malware-family classification.
- Incorporate SHAP and Grad-CAM for prediction explainability.
- Develop a Django web application for interactive malware analysis.

## 4. System Architecture

The system consists of multiple interconnected modules that process an uploaded PE file and present the analysis results through a web interface.

### Overall Architecture

```text
                  USER
                    |
                    v
          DJANGO WEB APPLICATION
                    |
                    v
              PE FILE UPLOAD
                    |
                    v
             FILE VALIDATION
                    |
                    v
             PE METADATA PARSER
                    |
             +------+------+
             |             |
             v             v
       PACKING ANALYSIS   PE METADATA
             |             |
             v             v
       PACKING REPORT   IPM GENERATION
                           |
                           v
                     256 x 256 IMAGE
                           |
                           v
                    CNN FEATURE
                    EXTRACTION
                           |
                           |
                    STATIC FEATURE
                    EXTRACTION
                           |
                           v
                    FEATURE FUSION
                           |
                           v
                         SVM
                           |
                           v
                 MALWARE CLASSIFICATION
                           |
                    +------+------+
                    |             |
                    v             v
                   SHAP        GRAD-CAM
                    |             |
                    +------+------+
                           |
                           v
                    ANALYSIS RESULTS
                           |
                           v
                    DJANGO DASHBOARD
```

*Note: The diagram represents the intended complete model-backed workflow. Classification and explainability require compatible trained model artifacts.*

### Architecture Components

**1. Web Application Layer**

- Developed using Django.
- Handles authentication and user management.
- Provides PE file upload and analysis functionality.
- Displays analysis results and scan history.
- Supports administrative operations.

**2. PE Metadata Analysis Layer**

- Uses the `pefile` library to inspect PE files.
- Extracts PE headers, sections, imports, and other structural information.
- Performs static inspection without executing uploaded files.

**3. Packing Detection Layer**

- Uses predefined packing-detection rules.
- Evaluates packing-related characteristics.
- Calculates a packing score and reports packing indicators.
- Presents packing analysis separately from malware-family classification.

**4. IPM Generation Layer**

- Converts PE metadata into an Image-based PE Metadata representation.
- Generates a 256 × 256 image.
- Provides image input for CNN-based feature extraction.

**5. Feature Extraction Layer**

- Extracts 48 static features from PE metadata.
- Uses CNN-based processing to extract image features from IPM representations.
- Provides feature information for the classification pipeline.

**6. Classification Layer**

- Uses the configured CNN and SVM pipeline.
- Combines image-based and static feature representations.
- Applies PCA and SVM-based classification as configured in the implementation.
- Predicts a malware family when the required trained artifacts are available.

**7. Explainable AI Layer**

- **SHAP:** Helps explain the contribution of input features to model predictions.
- **Grad-CAM:** Highlights image regions that influence CNN-based predictions.
- Provides additional interpretability for model outputs.

**8. Results and Presentation Layer**

Displays relevant analysis information through the Django interface, including:

- PE file information.
- Packing indicators.
- Sections and imports.
- IPM representation.
- Extracted static features.
- Malware-family classification results, when available.
- Explainability visualizations, when available.

## 5. Project Workflow

The application follows these major steps:

1. **File Upload:** The user uploads a Windows PE file through the Django interface.
2. **File Validation:** The application validates the uploaded file format and size.
3. **PE Parsing:** The system extracts PE headers, sections, imports, and metadata.
4. **Packing Detection:** Predefined rules evaluate packing-related indicators.
5. **IPM Generation:** PE metadata is converted into a 256 × 256 image.
6. **Static Feature Extraction:** The system extracts 48 static features.
7. **CNN Feature Extraction:** The generated IPM is processed to obtain image-based features.
8. **Feature Fusion:** The relevant feature representations are combined through the configured pipeline.
9. **Classification:** The SVM model predicts a malware family when compatible trained models are installed.
10. **Explainability:** SHAP and Grad-CAM provide insights into model predictions.
11. **Result Presentation:** The Django application displays the available analysis results.

## 6. Key Features

- **PE File Analysis:** Extracts structural information from Windows executable files.
- **Packing Detection:** Identifies packing-related indicators using predefined rules.
- **IPM Generation:** Creates 256 × 256 image representations from PE metadata.
- **Static Feature Extraction:** Extracts 48 PE-based features.
- **CNN-Based Feature Extraction:** Learns image-based representations from IPM images.
- **SVM-Based Classification:** Supports malware-family prediction using trained models.
- **Explainable AI:** Incorporates SHAP and Grad-CAM.
- **User Authentication:** Provides login and email OTP functionality.
- **Scan Management:** Supports multiple file uploads, scan history, and result comparison.
- **Administrative Features:** Provides user and analysis management functionality.

## 7. Technologies Used

| Category | Technologies |
|---|---|
| Programming Language | Python 3.11 |
| Backend Framework | Django 5.2 |
| PE Analysis | pefile |
| Deep Learning | TensorFlow, Keras |
| Machine Learning | Scikit-learn, SVM |
| Feature Processing | NumPy, PCA |
| Image Processing | Pillow, Matplotlib |
| Explainable AI | SHAP, Grad-CAM |
| Database | SQLite |
| Frontend | HTML, CSS, JavaScript |
| Version Control | Git, GitHub |

## 8. Machine Learning and Explainable AI

### CNN

A Convolutional Neural Network is used to process IPM images and extract image-based feature representations.

### SVM

A Support Vector Machine is used in the classification pipeline to predict malware families based on the configured feature representations.

### PCA and Feature Fusion

Principal Component Analysis (PCA) and feature fusion are used in the configured classification pipeline to process and combine feature representations.

### SHAP

SHAP (SHapley Additive exPlanations) helps explain how input features contribute to individual model predictions.

### Grad-CAM

Gradient-weighted Class Activation Mapping (Grad-CAM) provides visual explanations by highlighting important regions in image-based model predictions.

## 9. Dataset and Training

The research workflow includes dataset preparation, PE metadata processing, feature extraction, model training, and evaluation.

The project includes research scripts for preparing the required data and training the machine learning models.

The research workflow is:

1. Obtain the required PE dataset.
2. Extract PE metadata.
3. Generate IPM images and static features.
4. Prepare training and evaluation data.
5. Train and evaluate the CNN and SVM models.
6. Save the generated model artifacts.
7. Integrate compatible artifacts into the Django application.

Dataset download and preparation may require a MalwareBazaar API key.

Refer to the `research/` directory for the available training scripts and documentation.

## 10. Trained Model Artifacts

The trained-model package supplied separately contains the following files:

| File | Description |
|---|---|
| `cnn_full.keras` | Trained CNN model |
| `svm_baseline.joblib` | Baseline SVM model artifact |
| `blend.joblib` | Trained blending model artifact |
| `families.json` | Malware-family information |
| `metrics.json` | Model evaluation information, if included |
| Confusion matrix images | Model evaluation visualizations, if included |
| Training curve image | Training visualization, if included |

**Model integration note:** The supplied training artifacts must be checked against the application's actual model-loading and prediction code. The original application documentation also references `fusion.joblib` and `svm_fused.joblib`. These filenames are not interchangeable with `blend.joblib`.

Only include artifacts that are compatible with the current application. Do not rename model files just to satisfy expected filenames or claim that the complete classification workflow is operational before testing it.

Refer to `engine/artifacts/README.md` for artifact placement and registration instructions.

## 11. Repository Structure

```text
Adaptive-Malware-Classification/
│
├── accounts/              # Authentication and user management
│
├── adminconsole/          # Administrative functionality
│
├── core/                  # Main application functionality
│
├── engine/                # PE analysis and ML pipeline
│   └── artifacts/         # Trained model artifacts
│
├── reports/               # Reports and evaluation functionality
│
├── research/              # Dataset preparation and training scripts
│
├── scans/                 # File scanning and analysis workflow
│
├── packguard/             # Django project configuration package
│
├── templates/             # HTML templates
│
├── static/                # CSS, JavaScript and static resources
│
├── manage.py              # Django management script
├── requirements.txt       # Full dependencies
├── requirements-demo.txt  # Lightweight dependencies
├── .env.example           # Environment configuration template
├── .gitignore             # Git ignored files
├── CONTRIBUTING.md        # Contribution guidelines
└── README.md              # Project documentation
```

*The `packguard/` directory name above refers to the existing internal Django configuration package. It does not change the GitHub repository name or project title.*

## 12. Installation and Setup

### Prerequisites

- Windows 10 or Windows 11.
- Python 3.11 (64-bit).
- Git (optional).
- Internet connection for installing dependencies.

### Step 1: Clone the Repository

```bash
git clone https://github.com/rupasribakka/Adaptive-Malware-Classification.git
cd Adaptive-Malware-Classification
```

### Step 2: Create a Virtual Environment

```powershell
py -3.11 -m venv .venv
```

### Step 3: Activate the Environment

```powershell
.\.venv\Scripts\Activate.ps1
```

If PowerShell blocks activation:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1
```

### Step 4: Install Dependencies

For the complete application:

```bash
python -m pip install --upgrade pip
pip install -r requirements.txt
```

For the lightweight static-analysis environment:

```bash
pip install -r requirements-demo.txt
```

The lightweight environment is intended for the non-model analysis stages. It does not provide the complete CNN/SVM and Explainable AI functionality.

### Step 5: Configure Environment Variables

Create a local `.env` file from the example:

```powershell
Copy-Item .env.example .env
```

Update the values according to your local environment.

### Step 6: Apply Database Migrations

```bash
python manage.py migrate
```

### Step 7: Load Malware Families

```bash
python manage.py load_families
```

### Step 8: Create Demo Users

```bash
python manage.py create_demo_users --password "ChooseYourOwnStrongPassword123!"
```

Use your own password. Do not publish demo credentials.

### Step 9: Start the Django Server

```bash
python manage.py runserver
```

Open the application in your browser:

http://127.0.0.1:8000/

Press `Ctrl + C` in the terminal to stop the server.

*Note: The commands above follow the project's documented setup workflow. Check that the corresponding management commands exist in the current source version before relying on them.*

## 13. Environment Configuration

The repository contains `.env.example` as a configuration template.

Important environment variables include:

| Variable | Purpose |
|---|---|
| `SECRET_KEY` | Django secret key |
| `DEBUG` | Development/debugging mode |
| `ALLOWED_HOSTS` | Allowed application hosts |
| `EMAIL_HOST` | SMTP server |
| `EMAIL_PORT` | SMTP port |
| `EMAIL_USE_TLS` | SMTP TLS configuration |
| `EMAIL_HOST_USER` | Email account |
| `EMAIL_HOST_PASSWORD` | Email app password |
| `MAX_UPLOAD_MB` | Maximum upload size |
| `DELETE_RAW_AFTER_ANALYSIS` | Raw-file retention setting |
| `MB_AUTH_KEY` | Optional MalwareBazaar API key for research scripts |

Never upload `.env`, passwords, API keys, Gmail app passwords, or other private credentials to GitHub.

Use `.env.example` to document the required configuration without exposing real secrets.

## 14. Testing

Run the Django test suite using:

```bash
python manage.py test
```

Test results should be recorded only after successfully executing the test suite.

The application should also be checked for:

- Valid PE file uploads.
- Invalid file rejection.
- File-size restrictions.
- PE metadata extraction.
- Packing analysis.
- IPM generation.
- Static feature extraction.
- Model loading and classification.
- Explainability output generation.
- Authentication and scan-history functionality.

## 15. Security Considerations

This project is intended for academic research and controlled malware analysis.

- Uploaded PE files are intended for static analysis and should not be executed.
- Do not upload real malware samples to a public demonstration server.
- Never expose environment secrets or API credentials.
- Validate file types and enforce upload-size restrictions.
- Use secure authentication and access controls.
- Use isolated environments for malware research.
- Apply appropriate storage restrictions and resource limits.
- Do not deploy the file-analysis workflow publicly without a thorough security review.

## 16. Future Enhancements

- Improve classification performance across different malware families.
- Expand the dataset with additional packed and unpacked PE samples.
- Improve packing detection for different packing techniques.
- Enhance the explainability and visualization features.
- Add additional model evaluation and comparison capabilities.
- Improve deployment security and isolated analysis infrastructure.

## 17. Project Team

**Team 10 — IV B.Tech, Computer Science and Engineering**

**College:** Vasireddy Venkatadri Institute of Technology (VVIT)

**Project Guide:** Dr. M. R. N. Tagore

**Academic Year:** 2026–2027

| Name | Responsibility |
|---|---|
| B. Rupasri | Team Lead |
| K. Sereena Josephine | Team Member |
| I. Krishna Sri | Team Member |
| K. Venkata Jhansi | Team Member |

## 18. References

- Research reference paper: *Image-Based Malware Classification Method Using PE Metadata Alone* (MCPDS).
- Official Django documentation: https://docs.djangoproject.com/
- TensorFlow documentation: https://www.tensorflow.org/
- Scikit-learn documentation: https://scikit-learn.org/
- SHAP documentation: https://shap.readthedocs.io/

Verify the complete bibliographic details of the reference paper against the original paper before academic submission.

---

**Project Title:** Adaptive Malware Classification for Packed Executables Using PE Metadata and Explainable AI

**Domain:** Cybersecurity, Machine Learning, Deep Learning and Explainable AI

**Repository:** Adaptive-Malware-Classification
