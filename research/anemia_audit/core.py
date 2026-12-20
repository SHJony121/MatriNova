r"""Run modules from repository root with .venv\Scripts\python -B -m anemia_audit.<module>."""

import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
BASE = HERE.parent
OUT = HERE / "tables"
PLOTS = HERE / "plots"
TMP = BASE / "tmp" / "anemia_audit_review"
for d in (OUT, PLOTS, TMP):
    d.mkdir(exist_ok=True, parents=True)
A = "Adult"
P = "Pediatric"
RES = BASE / "backend" / "results"
AD = RES / "EYES-DEFY-ANEMIA"
CP = RES / "CP-AnemiC-hospital"
CPS = BASE / "anemia_resource" / "CP-AnemiC dataset"
DSETS = {A: AD, P: CP}
MAN = {A: BASE / "backend/datasets/manifest.csv", P: CP / "manifest.csv"}
PRIMARY = {A: "lightgbm", P: "hybrid"}
BANDS = ["<7", "7 to <9", "9 to <11", "11 to <13", "13+"]


def binned(y):
    return pd.cut(y, [-np.inf, 7, 9, 11, 13, np.inf], right=False, labels=BANDS)


def read(p):
    return pd.read_csv(p, index_col="sample_id", float_precision="round_trip")


def obj(p):
    return json.loads(p.read_text(encoding="utf8"))


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def csv(name, data):
    pd.DataFrame(data).to_csv(OUT / (name + ".csv"), index=False, float_format="%.9g")


def fingerprint():
    roots = [
        BASE / "backend" / n for n in ["app", "tests", "datasets", "results", "models"]
    ] + [BASE / "src", BASE / "anemia_resource"]
    rows = []
    for d in roots:
        files = sorted(
            p for p in d.rglob("*") if p.is_file() and "__pycache__" not in p.parts
        )
        sig = hashlib.sha256()
        for p in files:
            sig.update((p.relative_to(d).as_posix() + "\0" + sha(p) + "\n").encode())
        rows.append(
            dict(
                tree=d.relative_to(BASE).as_posix(),
                files=len(files),
                sha256=sig.hexdigest(),
            )
        )
    for p in [BASE / "backend" / f for f in ["REPORT.md", "CP_REPORT.md", "README.md"]]:
        rows.append(dict(tree=p.relative_to(BASE).as_posix(), files=1, sha256=sha(p)))
    return pd.DataFrame(rows)


if __name__ == "__main__":
    f = fingerprint()
    dest = OUT / "integrity.csv"
    if dest.exists():
        pd.testing.assert_frame_equal(f, pd.read_csv(dest))
        print("All source, data, report, result and checkpoint digests still match.")
    else:
        csv("integrity", f)
    print(f.to_string(index=False))
