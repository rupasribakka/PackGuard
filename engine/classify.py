"""Stage 6 - classification (baseline MCPDS SVM and proposed fused SVM).

Artifacts (written by research/03_train_and_evaluate.py) in engine/artifacts/:
    cnn_full.keras        trained CNN with softmax head (Grad-CAM uses it)
    svm_baseline.joblib   Pipeline(StandardScaler, SVC)   on 32,768-d CNN features
    fusion.joblib         dict(img_scaler, pca, static_scaler)
    svm_fused.joblib      SVC on [PCA(256) of CNN feature  +  48 static features]
    families.json         class index -> family name
    background.npy        mean fused vector of the training set (XAI reference)
    metrics.json          evaluation summary shown on the Model performance page
The loader caches everything after the first call.
"""
from __future__ import annotations

import json
import os
from functools import lru_cache

import numpy as np

ARTIFACT_DIR = os.environ.get("PACKGUARD_ARTIFACTS", os.path.join(os.path.dirname(__file__), "artifacts"))
REQUIRED = ["cnn_full.keras", "svm_baseline.joblib", "fusion.joblib", "svm_fused.joblib", "families.json"]


def artifacts_ready() -> bool:
    return all(os.path.exists(os.path.join(ARTIFACT_DIR, f)) for f in REQUIRED)


def missing_artifacts() -> list[str]:
    return [f for f in REQUIRED if not os.path.exists(os.path.join(ARTIFACT_DIR, f))]


@lru_cache(maxsize=1)
def load_models() -> dict:
    import joblib
    from .cnn import feature_extractor, load_model

    p = lambda name: os.path.join(ARTIFACT_DIR, name)  # noqa: E731
    cnn = load_model(p("cnn_full.keras"))
    with open(p("families.json"), encoding="utf-8") as fh:
        families = json.load(fh)
    bg = np.load(p("background.npy")) if os.path.exists(p("background.npy")) else None
    return {
        "cnn": cnn,
        "extractor": feature_extractor(cnn),
        "svm_baseline": joblib.load(p("svm_baseline.joblib")),
        "fusion": joblib.load(p("fusion.joblib")),
        "svm_fused": joblib.load(p("svm_fused.joblib")),
        "families": families,
        "background": bg,
    }


def fuse(img_features: np.ndarray, static_features: np.ndarray, fusion: dict) -> np.ndarray:
    """[PCA(scaled CNN feature)] + [scaled static features]  ->  fused vectors."""
    img = fusion["pca"].transform(fusion["img_scaler"].transform(img_features))
    sta = fusion["static_scaler"].transform(static_features)
    return np.hstack([img, sta]).astype(np.float32)


def _top3(probs: np.ndarray, families: list[str]) -> list[dict]:
    order = np.argsort(probs)[::-1][:3]
    return [{"family": families[i], "probability": float(probs[i])} for i in order]


def predict(ipm: np.ndarray, static_vec: np.ndarray) -> dict:
    from .cnn import to_input

    m = load_models()
    fam = m["families"]
    img_feat = m["extractor"].predict(to_input(ipm), verbose=0)
    base_p = m["svm_baseline"].predict_proba(img_feat)[0]
    fused = fuse(img_feat, static_vec[None, :], m["fusion"])
    fused_p = m["svm_fused"].predict_proba(fused)[0]
    return {
        "family": fam[int(np.argmax(fused_p))],
        "confidence": float(fused_p.max()),
        "top3": _top3(fused_p, fam),
        "baseline_family": fam[int(np.argmax(base_p))],
        "baseline_confidence": float(base_p.max()),
        "baseline_top3": _top3(base_p, fam),
        "_fused_vector": fused[0],
        "_class_index": int(np.argmax(fused_p)),
    }
