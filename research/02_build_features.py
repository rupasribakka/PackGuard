"""Step 2: turn every sample into an IPM and 48 static features.

Reads samples straight from the MalwareBazaar zips (in memory, password
"infected"), or from a folder of raw files arranged as <dir>/<family>/<file>.
Writes research/data/dataset.npz and research/data/features.csv.

    python research/02_build_features.py
    python research/02_build_features.py --raw-dir path/to/family_folders
    python research/02_build_features.py --augment-packed 0.3   # optional, see below

--augment-packed adds packed-looking copies of a share of the samples (made in
memory with research/make_packed_demo.make_bytes). Use it only if the real
dataset has too few packed files, and say so in the report: these rows are
marked augmented=1 and are never in the test split of the main results.
"""
import argparse
import csv
import io
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "research"))

from engine.pe_parser import InvalidPEError  # noqa: E402
from engine.pipeline import analyse_for_dataset  # noqa: E402
from engine.static_features import FEATURE_NAMES  # noqa: E402


def iter_zips(zip_dir: Path):
    import pyzipper
    for fam_dir in sorted(p for p in zip_dir.iterdir() if p.is_dir()):
        for z in sorted(fam_dir.glob("*.zip")):
            try:
                with pyzipper.AESZipFile(z) as zf:
                    zf.setpassword(b"infected")
                    for name in zf.namelist():
                        yield fam_dir.name, name, zf.read(name)
            except Exception as exc:
                print(f"  cannot open {z.name}: {exc}")


def iter_raw(raw_dir: Path):
    for fam_dir in sorted(p for p in raw_dir.iterdir() if p.is_dir()):
        for f in sorted(p for p in fam_dir.rglob("*") if p.is_file()):
            yield fam_dir.name, f.name, f.read_bytes()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--zip-dir", default=str(ROOT / "research" / "data" / "zips"))
    ap.add_argument("--raw-dir", default=None)
    ap.add_argument("--out", default=str(ROOT / "research" / "data" / "dataset.npz"))
    ap.add_argument("--min-per-family", type=int, default=20, help="drop families with fewer valid samples")
    ap.add_argument("--augment-packed", type=float, default=0.0)
    args = ap.parse_args()

    source = iter_raw(Path(args.raw_dir)) if args.raw_dir else iter_zips(Path(args.zip_dir))
    rows = defaultdict(list)
    seen, skipped = set(), Counter()
    rng = np.random.default_rng(42)
    make_bytes = None
    if args.augment_packed > 0:
        from make_packed_demo import make_bytes

    for fam, name, data in source:
        try:
            ipm, static, info = analyse_for_dataset(data=data)
        except InvalidPEError:
            skipped["not a PE"] += 1
            continue
        except Exception as exc:  # malformed beyond pefile's tolerance
            skipped[type(exc).__name__] += 1
            continue
        if info["sha256"] in seen:
            skipped["duplicate"] += 1
            continue
        seen.add(info["sha256"])
        rows[fam].append((ipm, static, info, 0))
        if make_bytes and not info["is_packed"] and rng.random() < args.augment_packed:
            try:
                ipm2, static2, info2 = analyse_for_dataset(data=make_bytes(data))
                info2["sha256"] = info["sha256"] + "-aug"
                rows[fam].append((ipm2, static2, info2, 1))
            except Exception:
                skipped["augment failed"] += 1

    keep = {f: r for f, r in rows.items() if sum(1 for x in r if not x[3]) >= args.min_per_family}
    dropped = sorted(set(rows) - set(keep))
    if not keep:
        sys.exit("No family has enough samples. Lower --min-per-family or download more.")

    ipms, statics, labels, shas, packed, scores, dotnet, aug = [], [], [], [], [], [], [], []
    for fam in sorted(keep):
        for ipm, static, info, is_aug in keep[fam]:
            ipms.append(ipm); statics.append(static); labels.append(fam); shas.append(info["sha256"])
            packed.append(info["is_packed"]); scores.append(info["packing_score"]); dotnet.append(info["is_dotnet"])
            aug.append(is_aug)

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(out, ipm=np.stack(ipms).astype(np.uint8), static=np.stack(statics).astype(np.float32),
                        labels=np.array(labels), sha256=np.array(shas), packed=np.array(packed, bool),
                        packing_score=np.array(scores, np.int16), dotnet=np.array(dotnet, bool),
                        augmented=np.array(aug, bool), feature_names=np.array(FEATURE_NAMES))
    with open(out.with_name("features.csv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["sha256", "family", "packed", "packing_score", "augmented"] + FEATURE_NAMES)
        for i in range(len(labels)):
            w.writerow([shas[i], labels[i], int(packed[i]), scores[i], aug[i]] + [f"{v:.5g}" for v in statics[i]])

    print(f"\nWrote {out} with {len(labels)} samples, {len(keep)} families")
    print(f"{'family':<18}{'samples':>8}{'packed':>8}{'.NET':>6}{'aug':>6}")
    for fam in sorted(keep):
        idx = [i for i, l in enumerate(labels) if l == fam]
        print(f"{fam:<18}{len(idx):>8}{sum(packed[i] for i in idx):>8}{sum(dotnet[i] for i in idx):>6}{sum(aug[i] for i in idx):>6}")
    if dropped:
        print("Dropped (too few samples):", ", ".join(dropped))
    if skipped:
        print("Skipped:", dict(skipped))
    print("Next: python research/03_train_and_evaluate.py")


if __name__ == "__main__":
    main()
