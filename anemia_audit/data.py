"""Independent workbook reconciliation and replay of the CP release grouping."""

import hashlib
from pathlib import Path

import numpy as np
import pandas as pd
from PIL import Image

from backend.app.training.cp_mirror import load_rgba, photo_groups
from backend.app.training.dataset_loader import ARCHIVE

from .core import AD, BANDS, CP, CPS, MAN, A, P, binned, csv, obj, read, sha

dist = []
duplicates = []


def tally(d, s, v):
    x = v.dropna()
    dist.append(
        dict(
            dataset=d,
            subset=s,
            records=len(v),
            missing=len(v) - len(x),
            labeled=len(x),
            mean=x.mean(),
            sd=x.std(),
            minimum=x.min(),
            maximum=x.max(),
            **{k: int((binned(x) == k).sum()) for k in BANDS},
            lt7=(x < 7).sum(),
            lt9=(x < 9).sum(),
            le10_5=(x <= 10.5).sum(),
            lt11=(x < 11).sum(),
        )
    )


def dup(d, kind, g, y, site):
    z = pd.DataFrame(dict(g=g, hb=y, site=site))
    s = z.groupby("g").agg(
        n=("hb", "size"),
        diff=("hb", "nunique"),
        ns=("site", "nunique"),
        lo=("hb", "min"),
        hi=("hb", "max"),
    )
    reps = s.n > 1
    bad = s["diff"] > 1
    duplicates.append(
        dict(
            dataset=d,
            method=kind,
            files=len(y),
            distinct=len(s),
            singletons=(~reps).sum(),
            repeat_groups=reps.sum(),
            files_in_repeats=s.n[reps].sum(),
            hb_conflict_groups=bad.sum(),
            files_in_conflicts=s.n[bad].sum(),
            cross_lt11_groups=((s.lo < 11) & (s.hi >= 11)).sum(),
            cross_site_groups=(s.ns > 1).sum(),
            max_delta=(s.hi - s.lo).max(),
            max_copies=s.n.max(),
        )
    )


m = read(MAN[A]).join(read(AD / "quality.csv"))
assert len(m) == len(list(ARCHIVE.rglob("*.jpg"))) == m.index.nunique()
assert (
    m.split_group.nunique() == len(m)
    and not m.duplicated(["cohort", "patient_id"]).any()
)
for c in ["India", "Italy"]:
    book = pd.read_excel(ARCHIVE / c / (c + ".xlsx")).set_index("Number")
    y = pd.to_numeric(book.Hgb.astype(str).str.replace(",", ".").replace("_", np.nan))
    t = m[m.cohort == c]
    assert len(t) == len(book) and book.index.is_unique
    np.testing.assert_allclose(y.loc[t.patient_id], t.hb_g_dl, equal_nan=True)
    for i, r in t.iterrows():
        assert (
            Path(r.image_path).parent
            == ARCHIVE / c / str(r.patient_id)
            == Path(r.mask_path).parent
        )
        assert (
            i == c + "-" + str(r.patient_id)
            and r.split_group == "EYES-DEFY-ANEMIA/" + i
        )
        assert (r.sex, int(r.age)) == (
            book.loc[r.patient_id, "Gender"],
            int(book.loc[r.patient_id, "Age"]),
        )
    print(
        c,
        t.age.min(),
        t.age.max(),
        t.sex.value_counts().to_dict(),
        t[t.status == "accepted"].sex.value_counts().to_dict(),
    )
known = m.hb_g_dl.notna()
assert (m[known].anemia_label == (m[known].hb_g_dl <= 10.5)).all()
print(
    "Missing Hb",
    m.index[~known].tolist(),
    "derivatives",
    len(list(ARCHIVE.rglob("*.png"))),
)
dup(A, "JPEG SHA256", m.image_path.map(lambda p: sha(Path(p))), m.hb_g_dl, m.cohort)


def pixel(p):
    with Image.open(p) as im:
        return hashlib.sha256(
            str(im.size).encode() + im.convert("RGB").tobytes()
        ).hexdigest()


dup(A, "decoded RGB", m.image_path.map(pixel), m.hb_g_dl, m.cohort)
for c, z in [("all", m), *m.groupby("cohort")]:
    tally(A, c + " source", z.hb_g_dl)
    for key, k in z.groupby("status"):
        tally(A, c + " " + key, k.hb_g_dl)
    tally(A, c + " rejected ROI", z[z.status.str.startswith("roi")].hb_g_dl)
for sex, z in m[m.status == "accepted"].groupby("sex"):
    tally(A, sex + " accepted", z.hb_g_dl)
w = pd.read_excel(next(CPS.glob("*.xlsx"))).set_index("IMAGE_ID")
assert w.index.is_unique and w.HB_LEVEL.notna().all()
source = obj(CPS / "source_manifest.json")
assert all(sha(CPS / k) == v["sha256"] for k, v in source["files"].items())
paths = {p.stem: p for p in CPS.glob("*/*.png")}
assert (
    len(paths)
    == len(list(CPS.glob("*/*.png")))
    == sum(k.endswith(".png") for k in source["files"])
)
ids = sorted(paths)
print("Missing images", set(w.index) - set(ids), flush=True)
z = w.loc[ids]
assert (z.HB_LEVEL.lt(11) == [paths[i].parent.name == "Anemic" for i in ids]).all()
assert (w.HB_LEVEL.lt(11) == w.REMARK.eq("Anemic")).all()
site = z.HOSPITAL.str.strip().str.casefold()
images = [load_rgba(paths[i]) for i in ids]
dup(P, "file SHA256", [sha(paths[i]) for i in ids], z.HB_LEVEL, site)
dup(
    P,
    "decoded RGBA",
    [(a.shape, hashlib.sha256(a.tobytes()).digest()) for a in images],
    z.HB_LEVEL,
    site,
)
print(duplicates, flush=True)
g, stats = photo_groups(images)
assert all(v == obj(CP / "audit.json")[k] for k, v in stats.items())
dup(P, "mirror components", g, z.HB_LEVEL, site)
audit = read(CP / "photo_audit.csv")
assert set(audit.index) == set(w.index) and audit.index.is_unique
np.testing.assert_array_equal(audit.loc[ids, "photo_group"], g)
dup_n = z.HB_LEVEL.groupby(g).transform("size")
conf = z.HB_LEVEL.groupby(g).transform("nunique") > 1
expect = np.where(
    conf, "conflicting_hb", np.where(dup_n > 1, "repeated_photo", "eligible")
)
np.testing.assert_array_equal(audit.loc[ids, "status"], expect)
assert (audit.loc[w.index.difference(ids), "status"] == "missing_image").all()
t = read(MAN[P])
assert (
    set(t.index) == set(z.index[dup_n == 1])
    and t.patient_id.isna().all()
    and t.index.is_unique
)
np.testing.assert_allclose(t.hb_g_dl, w.loc[t.index, "HB_LEVEL"])
assert (t.anemia_label == t.hb_g_dl.lt(11)).all()
assert (t.age == w.loc[t.index, "Age(Months)"]).all() and (
    t.sex == w.loc[t.index, "GENDER"]
).all()
assert all(Path(r.image_path) == paths[i] for i, r in t.iterrows())
assert (
    site.loc[t.index].groupby(t.split_group).nunique().max() == 1
    and t.split_group.groupby(site.loc[t.index]).nunique().max() == 1
)
tally(P, "workbook", w.HB_LEVEL)
tally(P, "available", z.HB_LEVEL)
for s, q in audit.groupby("status"):
    tally(P, s, w.loc[q.index, "HB_LEVEL"])
for age, q in t.groupby(
    pd.cut(t.age, [0, 23, 59, 60], labels=["6-23", "24-59", "60"]), observed=True
):
    tally(P, "eligible months " + str(age), q.hb_g_dl)
for site, q in t.groupby("split_group"):
    tally(P, site, q.hb_g_dl)
for sex, q in t.groupby("sex"):
    tally(P, sex + " eligible", q.hb_g_dl)
print(
    "Age 60 all",
    sum(w["Age(Months)"] == 60),
    "in 10.5-11 eligible <24m",
    sum((t.age <= 23) & (t.hb_g_dl >= 10.5) & (t.hb_g_dl < 11)),
)
csv("hb_distribution", dist)
csv("duplicates", duplicates)
print(pd.DataFrame(duplicates).to_string(index=False), stats)
