"""Stage 7 - explainable AI.

* SHAP (KernelExplainer) on the fused SVM. The 256 PCA components of the CNN
  feature are treated as ONE group ("IPM visual pattern"), each of the 48
  static features is its own group, so the explanation has 49 readable parts.
  A part that is "switched off" is replaced by the training-set mean
  (background.npy).
* Grad-CAM on residual block 4 of the CNN, drawn over the IPM. Hot cells are
  mapped back to byte pairs (row byte -> next byte).
If SHAP is not installed, an occlusion fallback (same groups, one at a time)
is used so the page still explains the prediction.
"""
from __future__ import annotations

import numpy as np

from .static_features import FEATURE_LABELS, FEATURE_NAMES

N_IMG = 256  # PCA components in the fused vector
GROUP_NAMES = ["ipm_visual_pattern"] + FEATURE_NAMES
GROUP_LABELS = {"ipm_visual_pattern": "IPM visual pattern (CNN)", **FEATURE_LABELS}


def _group_slices(n_img: int):
    return [slice(0, n_img)] + [slice(n_img + i, n_img + i + 1) for i in range(len(FEATURE_NAMES))]


def explain_prediction(svm, fused_vec: np.ndarray, background: np.ndarray | None, class_index: int,
                       static_raw: np.ndarray, nsamples: int = 300) -> dict:
    n_img = fused_vec.shape[0] - len(FEATURE_NAMES)
    slices = _group_slices(n_img)
    ref = background if background is not None else np.zeros_like(fused_vec)

    def f(masks: np.ndarray) -> np.ndarray:
        X = np.repeat(ref[None, :], masks.shape[0], axis=0)
        for g, sl in enumerate(slices):
            on = masks[:, g] > 0.5
            X[on, sl] = fused_vec[sl]
        return svm.predict_proba(X)[:, class_index]

    method = "SHAP (KernelExplainer)"
    try:
        import shap
        explainer = shap.KernelExplainer(f, np.zeros((1, len(slices))))
        vals = np.asarray(explainer.shap_values(np.ones((1, len(slices))), nsamples=nsamples, silent=True)).reshape(-1)
        base_value = float(np.asarray(explainer.expected_value).reshape(-1)[0])
    except Exception:
        method = "Occlusion (SHAP unavailable)"
        full = f(np.ones((1, len(slices))))[0]
        vals = np.zeros(len(slices))
        for g in range(len(slices)):
            m = np.ones((1, len(slices)))
            m[0, g] = 0
            vals[g] = full - f(m)[0]
        base_value = float(f(np.zeros((1, len(slices))))[0])

    rows = []
    for g, name in enumerate(GROUP_NAMES):
        value = None if g == 0 else float(static_raw[g - 1])
        rows.append({"feature": name, "label": GROUP_LABELS[name], "value": value, "contribution": float(vals[g])})
    rows.sort(key=lambda r: abs(r["contribution"]), reverse=True)
    for rank, r in enumerate(rows, 1):
        r["rank"] = rank
    return {"method": method, "base_value": base_value, "contributions": rows}


def shap_bar_png(contributions: list[dict], path: str, family: str, top: int = 10) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    rows = contributions[:top][::-1]
    fig, ax = plt.subplots(figsize=(7.2, 0.42 * len(rows) + 1.0), dpi=150)
    colours = ["#A1213A" if r["contribution"] > 0 else "#3B5872" for r in rows]  # --color-threat / --color-info
    ax.barh([r["label"] for r in rows], [r["contribution"] for r in rows], color=colours, height=0.6)
    ax.axvline(0, color="#4A4F5A", linewidth=0.8)
    ax.set_xlabel(f"Contribution to P({family})", fontsize=9, color="#4A4F5A")
    ax.tick_params(labelsize=8.5, colors="#16181D")
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_color("#D5D8DE")
    fig.patch.set_facecolor("#FBFBFC")
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def gradcam_overlay_png(ipm: np.ndarray, cam: np.ndarray, path: str, scale: int = 2) -> list[dict]:
    """Save Grad-CAM over the IPM; return the 8 hottest byte transitions present in the file."""
    from PIL import Image

    from .ipm import colourise, enlarge_dots

    base = colourise(enlarge_dots(ipm)).astype(np.float32)
    heat = np.zeros_like(base)
    heat[..., 0] = 0xE8   # evidence-tape yellow, --color-accent
    heat[..., 1] = 0xB9
    heat[..., 2] = 0x0C
    alpha = (cam * 0.65)[..., None]
    out = (base * (1 - alpha) + heat * alpha).astype(np.uint8)
    img = Image.fromarray(out)
    if scale > 1:
        img = img.resize((256 * scale, 256 * scale), Image.NEAREST)
    img.save(path)

    present = ipm > 0
    score = np.where(present, cam, -1)
    flat = np.argsort(score.ravel())[::-1][:8]
    return [{"from_byte": f"{i // 256:02X}", "to_byte": f"{i % 256:02X}", "weight": round(float(cam.ravel()[i]), 3)}
            for i in flat if present.ravel()[i]]
