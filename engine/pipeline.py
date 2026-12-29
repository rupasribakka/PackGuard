"""PackGuard analysis pipeline: one call, seven static stages.

    result = analyse("sample.exe", out_dir="media/analyses/42")

Nothing here executes the file. Stages 5-7 run only when trained artifacts
exist; otherwise the result says which files are missing and the static
stages (1-4) are still returned.
"""
from __future__ import annotations

import os
import time

import numpy as np

from . import classify
from .ipm import generate_ipm, save_ipm_png
from .packing import analyse_packing
from .pe_parser import parse_pe
from .static_features import FEATURE_LABELS, FEATURE_NAMES, extract_static_features, imports_summary

STAGES = [
    (1, "Parse PE", "Header and section table read"),
    (2, "Packing analysis", "Six packing rules checked"),
    (3, "IPM generation", "256 x 256 Markov image built"),
    (4, "Static features", "48 features extracted"),
    (5, "CNN features", "32,768-d image feature"),
    (6, "Fusion + SVM", "Family predicted"),
    (7, "Explanation", "SHAP and Grad-CAM"),
]


def analyse(path: str, out_dir: str | None = None, explain: bool = True) -> dict:
    timings: dict[str, float] = {}

    def tick(name, t0):
        timings[name] = round((time.perf_counter() - t0) * 1000, 1)

    t = time.perf_counter()
    parsed = parse_pe(path)
    tick("parse", t)

    t = time.perf_counter()
    packing = analyse_packing(parsed)
    tick("packing", t)

    t = time.perf_counter()
    ipm = generate_ipm(parsed["metadata_bytes"])
    tick("ipm", t)

    t = time.perf_counter()
    static_vec = extract_static_features(parsed, packing)
    tick("static_features", t)

    result = {
        "sha256": parsed["sha256"],
        "size_bytes": parsed["size_bytes"],
        "metadata_len": parsed["metadata_len"],
        "header": parsed["header"],
        "sections": parsed["sections"],
        "imports": imports_summary(parsed),
        "packing": packing,
        "static_features": {n: float(v) for n, v in zip(FEATURE_NAMES, static_vec)},
        "static_labels": FEATURE_LABELS,
        "ipm_nonzero": int((ipm > 0).sum()),
        "ipm_cells": [[int(r), int(c), int(ipm[r, c])] for r, c in zip(*np.nonzero(ipm))],
        "metadata_hex": parsed["metadata_bytes"][:2048].hex(),
        "prediction": None,
        "explanation": None,
        "model_ready": classify.artifacts_ready(),
        "missing_artifacts": classify.missing_artifacts(),
        "images": {},
        "timings_ms": timings,
    }

    if out_dir:
        os.makedirs(out_dir, exist_ok=True)
        p = os.path.join(out_dir, "ipm.png")
        save_ipm_png(ipm, p)
        result["images"]["ipm"] = p

    if not result["model_ready"]:
        timings["total"] = round(sum(timings.values()), 1)
        return result

    t = time.perf_counter()
    pred = classify.predict(ipm, static_vec)
    tick("cnn_svm", t)
    fused_vec, cls = pred.pop("_fused_vector"), pred.pop("_class_index")
    result["prediction"] = pred

    if explain:
        from .xai import explain_prediction, gradcam_overlay_png, shap_bar_png

        models = classify.load_models()
        t = time.perf_counter()
        exp = explain_prediction(models["svm_fused"], fused_vec, models["background"], cls, static_vec)
        cam_pairs = []
        if out_dir:
            p = os.path.join(out_dir, "shap.png")
            shap_bar_png(exp["contributions"], p, pred["family"])
            result["images"]["shap"] = p
            try:
                from .cnn import grad_cam
                cam, _ = grad_cam(models["cnn"], ipm)
                p = os.path.join(out_dir, "gradcam.png")
                cam_pairs = gradcam_overlay_png(ipm, cam, p)
                result["images"]["gradcam"] = p
            except Exception as exc:  # Grad-CAM is a bonus, never block the result
                exp["gradcam_error"] = str(exc)
        exp["gradcam_pairs"] = cam_pairs
        result["explanation"] = exp
        tick("xai", t)

    timings["total"] = round(sum(v for k, v in timings.items() if k != "total"), 1)
    return result


def analyse_for_dataset(path: str | None = None, data: bytes | None = None) -> tuple[np.ndarray, np.ndarray, dict]:
    """Research helper: (ipm uint8, 48 static features, small info dict). Accepts a path or bytes."""
    parsed = parse_pe(path, data=data)
    packing = analyse_packing(parsed)
    return (generate_ipm(parsed["metadata_bytes"]), extract_static_features(parsed, packing),
            {"sha256": parsed["sha256"], "is_packed": packing["is_packed"], "packing_score": packing["score"],
             "packer_hint": packing["packer_hint"], "metadata_len": parsed["metadata_len"],
             "is_dotnet": parsed["header"]["is_dotnet"]})
