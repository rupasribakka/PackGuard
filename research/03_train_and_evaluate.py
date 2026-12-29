"""Step 3: train the CNN, the three SVMs, evaluate, and write the app's artifacts.

Models compared (same split, same test files):
    baseline  MCPDS: IPM -> shallow CNN -> 32,768-d feature -> RBF SVM
    static    48 static features -> RBF SVM                 (ablation)
    proposed  [PCA(256) of the CNN feature + 48 static features] -> RBF SVM
Each is scored on all test files, packed test files and unpacked test files
(accuracy, macro precision, recall, F1, as in the MCPDS paper).

    python research/03_train_and_evaluate.py                     # hold-out 80/20, for Review 1
    python research/03_train_and_evaluate.py --folds 5           # stratified 5-fold, for Review 2
    python research/03_train_and_evaluate.py --epochs 10 --quick  # smoke test

Outputs go to research/outputs/<run>/ ; with --install they are also copied
into engine/artifacts/ so the web app uses them (then run
python manage.py register_models). Runs on CPU; use the Colab notebook for a GPU.
"""
import argparse
import json
import os
import shutil
import sys
import time
from datetime import datetime
from pathlib import Path

import warnings

import numpy as np

warnings.filterwarnings("ignore", category=FutureWarning)
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "2")

from engine.cnn import build_cnn, compile_cnn, feature_extractor, to_input  # noqa: E402
from engine.static_features import FEATURE_NAMES  # noqa: E402

KINDS = ["baseline", "static", "proposed"]
INK, PAPER = "#16181D", "#F1F2F4"


# ------------------------------------------------------------------ helpers
def metrics(y_true, y_pred, labels):
    from sklearn.metrics import accuracy_score, precision_recall_fscore_support
    if len(y_true) == 0:
        return {"n": 0}
    p, r, f, _ = precision_recall_fscore_support(y_true, y_pred, labels=labels, average="macro", zero_division=0)
    return {"n": int(len(y_true)), "accuracy": float(accuracy_score(y_true, y_pred)),
            "macro_precision": float(p), "macro_recall": float(r), "macro_f1": float(f)}


def svm_grid(X, y, seed, quick=False):
    from sklearn.model_selection import GridSearchCV, StratifiedKFold
    from sklearn.svm import SVC
    grid = {"C": [1, 10] if quick else [1, 10, 100], "gamma": ["scale"]}
    folds = max(2, min(3, int(np.bincount(y).min())))
    gs = GridSearchCV(SVC(kernel="rbf", probability=True, class_weight="balanced", random_state=seed), grid,
                      cv=StratifiedKFold(folds, shuffle=True, random_state=seed), scoring="f1_macro", n_jobs=-1)
    gs.fit(X, y)
    return gs.best_estimator_, gs.best_params_


def confusion_png(y_true, y_pred, names, path, title):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.colors import LinearSegmentedColormap
    from sklearn.metrics import confusion_matrix
    cm = confusion_matrix(y_true, y_pred, labels=range(len(names)))
    cmap = LinearSegmentedColormap.from_list("ps", [PAPER, "#7A8290", INK])
    fig, ax = plt.subplots(figsize=(1.1 + 0.62 * len(names), 0.9 + 0.55 * len(names)), dpi=150)
    ax.imshow(cm, cmap=cmap)
    ax.set_xticks(range(len(names)), names, rotation=45, ha="right", fontsize=8)
    ax.set_yticks(range(len(names)), names, fontsize=8)
    ax.set_xlabel("Predicted", fontsize=9)
    ax.set_ylabel("True", fontsize=9)
    ax.set_title(title, fontsize=10, loc="left")
    thr = cm.max() / 2 if cm.max() else 1
    for i in range(len(names)):
        for j in range(len(names)):
            if cm[i, j]:
                ax.text(j, i, cm[i, j], ha="center", va="center", fontsize=8, color=PAPER if cm[i, j] > thr else INK)
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)
    return cm.tolist()


def curve_png(history, path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, axes = plt.subplots(1, 2, figsize=(9, 3.2), dpi=150)
    for ax, key, title in [(axes[0], "loss", "Loss"), (axes[1], "accuracy", "Accuracy")]:
        ax.plot(history[key], color=INK, label="train")
        if f"val_{key}" in history:
            ax.plot(history[f"val_{key}"], color="#9A4A06", label="validation")
        ax.set_title(title, fontsize=10, loc="left")
        ax.set_xlabel("Epoch", fontsize=9)
        ax.legend(fontsize=8, frameon=False)
        for s in ("top", "right"):
            ax.spines[s].set_visible(False)
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


# ------------------------------------------------------------------ one split
def run_split(d, train_idx, test_idx, args, out_dir: Path, save_models: bool):
    import joblib
    import tensorflow as tf
    from sklearn.decomposition import PCA
    from sklearn.model_selection import train_test_split
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler
    from sklearn.utils.class_weight import compute_class_weight

    tf.keras.utils.set_random_seed(args.seed)
    y, names = d["y"], d["names"]
    n_cls = len(names)

    # ---- CNN (validation split inside train for early stopping)
    tr, va = train_test_split(train_idx, test_size=0.12, stratify=y[train_idx], random_state=args.seed)
    model = compile_cnn(build_cnn(n_cls), lr=args.lr)
    cw = compute_class_weight("balanced", classes=np.arange(n_cls), y=y[tr])
    t0 = time.time()
    hist = model.fit(to_input(d["ipm"][tr]), y[tr], validation_data=(to_input(d["ipm"][va]), y[va]),
                     epochs=args.epochs, batch_size=args.batch, verbose=2, class_weight=dict(enumerate(cw)),
                     callbacks=[tf.keras.callbacks.EarlyStopping(monitor="val_loss", patience=args.patience,
                                                                 restore_best_weights=True)])
    cnn_seconds = time.time() - t0
    extractor = feature_extractor(model)

    def feats(idx):
        return extractor.predict(to_input(d["ipm"][idx]), batch_size=64, verbose=0)

    F_tr, F_te = feats(train_idx), feats(test_idx)
    S_tr, S_te = d["static"][train_idx], d["static"][test_idx]
    y_tr, y_te = y[train_idx], y[test_idx]

    # ---- baseline MCPDS
    t0 = time.time()
    scaler_b = StandardScaler().fit(F_tr)
    svm_b, pb = svm_grid(scaler_b.transform(F_tr), y_tr, args.seed, args.quick)
    baseline = make_pipeline(scaler_b, svm_b)
    # ---- static only
    scaler_s0 = StandardScaler().fit(S_tr)
    svm_s, ps = svm_grid(scaler_s0.transform(S_tr), y_tr, args.seed, args.quick)
    static_only = make_pipeline(scaler_s0, svm_s)
    # ---- proposed fusion
    img_scaler = StandardScaler().fit(F_tr)
    n_comp = int(min(args.pca, len(train_idx) - 1, F_tr.shape[1]))
    pca = PCA(n_components=n_comp, random_state=args.seed).fit(img_scaler.transform(F_tr))
    static_scaler = StandardScaler().fit(S_tr)
    fusion = {"img_scaler": img_scaler, "pca": pca, "static_scaler": static_scaler}

    def fuse(F, S):
        return np.hstack([pca.transform(img_scaler.transform(F)), static_scaler.transform(S)]).astype(np.float32)

    Z_tr, Z_te = fuse(F_tr, S_tr), fuse(F_te, S_te)
    svm_f, pf = svm_grid(Z_tr, y_tr, args.seed, args.quick)
    svm_seconds = time.time() - t0

    preds = {"baseline": baseline.predict(F_te), "static": static_only.predict(S_te), "proposed": svm_f.predict(Z_te)}
    packed_te = d["packed"][test_idx]
    labels = list(range(n_cls))
    result = {"best_params": {"baseline": pb, "static": ps, "proposed": pf},
              "cnn_epochs_run": len(hist.history["loss"]), "cnn_seconds": round(cnn_seconds, 1),
              "svm_seconds": round(svm_seconds, 1), "pca_components": n_comp,
              "pca_variance_kept": float(pca.explained_variance_ratio_.sum()), "models": {}}
    for k in KINDS:
        p = preds[k]
        result["models"][k] = {"subsets": {
            "all": metrics(y_te, p, labels),
            "packed": metrics(y_te[packed_te], p[packed_te], labels),
            "unpacked": metrics(y_te[~packed_te], p[~packed_te], labels)}}

    if save_models:
        out_dir.mkdir(parents=True, exist_ok=True)
        model.save(out_dir / "cnn_full.keras")
        joblib.dump(baseline, out_dir / "svm_baseline.joblib")
        joblib.dump(static_only, out_dir / "svm_static.joblib")
        joblib.dump(fusion, out_dir / "fusion.joblib")
        joblib.dump(svm_f, out_dir / "svm_fused.joblib")
        np.save(out_dir / "background.npy", Z_tr.mean(axis=0).astype(np.float32))
        with open(out_dir / "families.json", "w", encoding="utf-8") as fh:
            json.dump(list(names), fh)
        curve_png(hist.history, out_dir / "training_curve.png")
        titles = {"baseline": "Baseline MCPDS", "static": "Static features only", "proposed": "Proposed fusion"}
        for k in KINDS:
            img = f"cm_{k}.png"
            result["models"][k]["confusion_matrix"] = img
            result["models"][k]["confusion_counts"] = confusion_png(y_te, preds[k], names, out_dir / img,
                                                                    f"{titles[k]}, all test files")
    return result


# ------------------------------------------------------------------ main
def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data", default=str(ROOT / "research" / "data" / "dataset.npz"))
    ap.add_argument("--out", default=None)
    ap.add_argument("--folds", type=int, default=0, help="0 = hold-out split; 5 = stratified 5-fold")
    ap.add_argument("--test-size", type=float, default=0.2)
    ap.add_argument("--epochs", type=int, default=50)
    ap.add_argument("--patience", type=int, default=8)
    ap.add_argument("--batch", type=int, default=32)
    ap.add_argument("--lr", type=float, default=1e-4)
    ap.add_argument("--pca", type=int, default=256)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--quick", action="store_true", help="smaller SVM grid")
    ap.add_argument("--install", action="store_true", help="copy artifacts into engine/artifacts/")
    args = ap.parse_args()

    from sklearn.model_selection import StratifiedKFold, train_test_split

    raw = np.load(args.data, allow_pickle=False)
    names = sorted(set(raw["labels"].tolist()))
    y = np.array([names.index(l) for l in raw["labels"]], dtype=np.int64)
    aug = raw["augmented"] if "augmented" in raw.files else np.zeros(len(y), bool)
    d = {"ipm": raw["ipm"], "static": raw["static"], "y": y, "names": names, "packed": raw["packed"]}
    assert list(raw["feature_names"]) == FEATURE_NAMES, "feature order changed: rebuild the dataset"

    run = datetime.now().strftime("run-%Y%m%d-%H%M")
    out_dir = Path(args.out or ROOT / "research" / "outputs" / run)
    real = np.where(~aug)[0]
    counts = {n: int((y[~aug] == i).sum()) for i, n in enumerate(names)}
    print(f"{len(y)} samples ({int(aug.sum())} augmented), {len(names)} families, "
          f"{int(d['packed'][~aug].sum())} real packed files")

    summary = {"run_name": run, "created": datetime.now().isoformat(timespec="seconds"), "families": names,
               "family_counts": counts, "n_samples": int(len(real)), "n_augmented": int(aug.sum()),
               "n_packed_real": int(d["packed"][~aug].sum()), "feature_names": FEATURE_NAMES,
               "hyperparameters": {k: getattr(args, k) for k in ("epochs", "patience", "batch", "lr", "pca", "seed")}}

    if args.folds and args.folds > 1:
        summary["protocol"] = f"stratified {args.folds}-fold cross-validation (augmented copies only in training)"
        per_fold = []
        skf = StratifiedKFold(args.folds, shuffle=True, random_state=args.seed)
        for k, (tr_r, te_r) in enumerate(skf.split(real, y[real]), 1):
            print(f"\n===== fold {k}/{args.folds}")
            tr_idx = np.concatenate([real[tr_r], np.where(aug)[0]])
            res = run_split(d, tr_idx, real[te_r], args, out_dir / f"fold{k}", save_models=(k == args.folds))
            per_fold.append(res)
        summary["folds"] = per_fold
        summary["models"] = {}
        for kind in KINDS:
            subs = {}
            for sub in ("all", "packed", "unpacked"):
                vals = [f["models"][kind]["subsets"][sub] for f in per_fold if f["models"][kind]["subsets"][sub].get("n")]
                if not vals:
                    subs[sub] = {"n": 0}
                    continue
                m = {"n": int(sum(v["n"] for v in vals))}
                for key in ("accuracy", "macro_precision", "macro_recall", "macro_f1"):
                    arr = np.array([v[key] for v in vals])
                    m[key], m[key + "_std"] = float(arr.mean()), float(arr.std())
                subs[sub] = m
            summary["models"][kind] = {"subsets": subs,
                                       "confusion_matrix": per_fold[-1]["models"][kind].get("confusion_matrix")}
        for f in ("cnn_full.keras", "svm_baseline.joblib", "svm_static.joblib", "fusion.joblib", "svm_fused.joblib",
                  "background.npy", "families.json", "training_curve.png", "cm_baseline.png", "cm_static.png", "cm_proposed.png"):
            src = out_dir / f"fold{args.folds}" / f
            if src.exists():
                shutil.copy2(src, out_dir / f)
    else:
        summary["protocol"] = f"stratified hold-out, {int((1 - args.test_size) * 100)}/{int(args.test_size * 100)} (augmented copies only in training)"
        tr_r, te_r = train_test_split(np.arange(len(real)), test_size=args.test_size, stratify=y[real], random_state=args.seed)
        tr_idx = np.concatenate([real[tr_r], np.where(aug)[0]])
        res = run_split(d, tr_idx, real[te_r], args, out_dir, save_models=True)
        summary.update(res)

    out_dir.mkdir(parents=True, exist_ok=True)
    with open(out_dir / "metrics.json", "w", encoding="utf-8") as fh:
        json.dump(summary, fh, indent=2)

    print(f"\n{'model':<10}{'subset':<10}{'n':>5}{'acc':>9}{'P':>9}{'R':>9}{'F1':>9}")
    for kind in KINDS:
        for sub in ("all", "packed", "unpacked"):
            m = summary["models"][kind]["subsets"][sub]
            if m.get("n"):
                print(f"{kind:<10}{sub:<10}{m['n']:>5}{m['accuracy']:>9.4f}{m['macro_precision']:>9.4f}"
                      f"{m['macro_recall']:>9.4f}{m['macro_f1']:>9.4f}")
    print(f"\nSaved to {out_dir}")

    if args.install:
        art = ROOT / "engine" / "artifacts"
        art.mkdir(parents=True, exist_ok=True)
        for f in out_dir.iterdir():
            if f.is_file():
                shutil.copy2(f, art / f.name)
        print(f"Installed into {art}. Now run: python manage.py register_models")


if __name__ == "__main__":
    main()
