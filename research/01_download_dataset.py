"""Step 1: download the dataset from MalwareBazaar (abuse.ch).

Samples stay INSIDE their password-protected zips (password: infected).
Step 2 reads them from the zips in memory, so no raw malware file is ever
written to disk. Nothing is executed at any point.

Needs a free Auth-Key from https://auth.abuse.ch/ in .env as MB_AUTH_KEY.

    python research/01_download_dataset.py                      # default 8 families, 150 each
    python research/01_download_dataset.py --per-family 60      # quick set for Review 1
    python research/01_download_dataset.py --families AgentTesla Remcos --per-family 200

Safety: run this on a machine you can afford to have antivirus alerts on, ideally a VM.
"""
import argparse
import csv
import os
import sys
import time
from pathlib import Path

import requests
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")

API = "https://mb-api.abuse.ch/api/v1/"
DEFAULT_FAMILIES = ["AgentTesla", "Formbook", "RedLineStealer", "Remcos",
                    "AsyncRAT", "LummaStealer", "SnakeKeylogger", "GuLoader"]
PE_TYPES = {"exe", "dll"}


def post(session, data, stream=False):
    for attempt in range(4):
        try:
            r = session.post(API, data=data, timeout=90, stream=stream)
            if r.status_code == 200:
                return r
            print(f"  HTTP {r.status_code}, retrying")
        except requests.RequestException as exc:
            print(f"  network error ({exc}), retrying")
        time.sleep(3 * (attempt + 1))
    raise RuntimeError("MalwareBazaar did not answer after 4 tries")


def list_family(session, family, limit=1000):
    r = post(session, {"query": "get_siginfo", "signature": family, "limit": str(limit)})
    body = r.json()
    status = body.get("query_status")
    if status == "no_api_key" or status == "unknown_auth_key":
        sys.exit("MalwareBazaar refused the Auth-Key. Put a valid key in .env as MB_AUTH_KEY.")
    if status != "ok":
        print(f"  {family}: query_status={status}")
        return []
    return [s for s in body.get("data", []) if (s.get("file_type") or "").lower() in PE_TYPES]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--families", nargs="+", default=DEFAULT_FAMILIES)
    ap.add_argument("--per-family", type=int, default=150)
    ap.add_argument("--out", default=str(ROOT / "research" / "data" / "zips"))
    ap.add_argument("--delay", type=float, default=0.6, help="seconds between downloads (be polite)")
    args = ap.parse_args()

    key = os.getenv("MB_AUTH_KEY", "").strip()
    if not key:
        sys.exit("Set MB_AUTH_KEY in .env first (free key from https://auth.abuse.ch/).")

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    manifest = out.parent / "manifest.csv"
    new_file = not manifest.exists()
    session = requests.Session()
    session.headers.update({"Auth-Key": key, "User-Agent": "PackGuard-academic-dataset/1.0"})

    with open(manifest, "a", newline="", encoding="utf-8") as mf:
        w = csv.writer(mf)
        if new_file:
            w.writerow(["family", "sha256", "file_type", "file_size", "first_seen", "tags"])
        for fam in args.families:
            fam_dir = out / fam
            fam_dir.mkdir(exist_ok=True)
            have = {p.stem for p in fam_dir.glob("*.zip")}
            if len(have) >= args.per_family:
                print(f"{fam}: already have {len(have)}")
                continue
            candidates = list_family(session, fam)
            print(f"{fam}: {len(candidates)} PE samples listed, {len(have)} on disk")
            for s in candidates:
                if len(have) >= args.per_family:
                    break
                sha = s["sha256_hash"]
                if sha in have:
                    continue
                r = post(session, {"query": "get_file", "sha256_hash": sha})
                if r.headers.get("content-type", "").startswith("application/json"):
                    print(f"  skip {sha[:12]}: {r.json().get('query_status')}")
                    continue
                (fam_dir / f"{sha}.zip").write_bytes(r.content)
                have.add(sha)
                w.writerow([fam, sha, s.get("file_type"), s.get("file_size"), s.get("first_seen"),
                            ";".join(s.get("tags") or [])])
                mf.flush()
                print(f"  {len(have):>4}/{args.per_family} {sha[:16]}")
                time.sleep(args.delay)
    print(f"Done. Zips in {out}, list in {manifest}. Next: python research/02_build_features.py")


if __name__ == "__main__":
    main()
