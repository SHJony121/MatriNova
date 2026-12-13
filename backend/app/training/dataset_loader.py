"""Index source rows without inventing labels or treating masks as independent eyes."""

import argparse
import csv
import math
import re
from dataclasses import asdict, dataclass
from pathlib import Path

from openpyxl import load_workbook

from ..config import BASE

EYES = "EYES-DEFY-ANEMIA"
CP = "CP-AnemiC"
ARCHIVE = BASE.parent / "anemia_resource" / "archive" / "dataset anemia"


@dataclass
class Sample:
    sample_id: str
    patient_id: str
    dataset_name: str
    cohort: str
    image_path: str
    hb_g_dl: float | None
    anemia_label: int | None
    age: str
    sex: str
    split_group: str
    mask_path: str = ""


def number(value) -> float | None:
    if value is None or str(value).strip().lower() in {"", "_", "na", "n/a", "-"}:
        return None
    hb = float(str(value).strip().replace(",", "."))
    if not math.isfinite(hb) or hb <= 0:
        raise ValueError("Invalid lab Hb")
    return hb


def cell(value) -> str:
    if value is None:
        return ""
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value).strip()


def records(path: Path):
    if path.suffix.lower() == ".csv":
        with path.open(encoding="utf-8-sig", newline="") as f:
            yield from csv.DictReader(f)
    else:
        wb = load_workbook(path, read_only=True, data_only=True)
        try:
            rows = iter(wb.active.values)
            keys = [cell(k) for k in next(rows)]
            for row in rows:
                if any(cell(v) for v in row):
                    yield dict(zip(keys, row))
        finally:
            wb.close()


def eyes(root: Path):
    for country in ("India", "Italy"):
        folder = root / country
        for row in records(folder / f"{country}.xlsx"):
            pid = cell(row["Number"])
            if not pid.isdigit():
                raise ValueError("Missing or invalid Number in EYES workbook")
            jpgs = list((folder / pid).glob("*.jpg"))
            masks = [
                p
                for p in (folder / pid).glob("*.png")
                if re.search(
                    r"_(palpebral|papebral|palplebral)\.png$", p.name, re.IGNORECASE
                )
                and "forniceal" not in p.name.lower()
            ]
            if len(jpgs) != 1 or len(masks) > 1:
                raise ValueError(f"Ambiguous or missing image for {country}/{pid}")
            hb = number(row["Hgb"])
            key = f"{country}-{pid}"
            yield Sample(
                key,
                pid,
                EYES,
                country,
                str(jpgs[0].resolve()),
                hb,
                None if hb is None else int(hb <= 10.5),
                cell(row["Age"]),
                cell(row["Gender"]),
                f"{EYES}/{key}",
                str(masks[0].resolve()) if masks else "",
            )


def cp_anemic(root: Path, metadata: Path):
    """Require a documented subject key. IMAGE_ID alone does not establish identity."""
    images = {}
    for file in root.rglob("*"):
        if file.suffix.lower() == ".png":
            images.setdefault(file.stem.lower(), []).append(file)
    for row in records(metadata):
        cols = {
            re.sub("[^a-z0-9]", "", k.lower()): cell(v) for k, v in row.items() if k
        }

        def get(*keys, fields=cols):
            return next((fields[k] for k in keys if fields.get(k)), "")

        pid = get("patientid", "participantid", "subjectid")
        filename = get("imagepath", "imageid", "image", "filename", "imagename")
        candidates = images.get(Path(filename).stem.lower(), [])
        if not pid or not filename or len(candidates) != 1:
            raise ValueError(
                "CP requires a verified patient_id and unique image filename per row"
            )
        if not any(
            k in cols
            for k in ("hb", "hgb", "hbgdl", "hblevel", "hblevelgdl", "hemoglobingdl")
        ):
            raise ValueError("Missing Hb column in CP metadata")
        hb = number(get("hb", "hgb", "hbgdl", "hblevel", "hblevelgdl", "hemoglobingdl"))
        path = candidates[0]
        yield Sample(
            path.stem,
            pid,
            CP,
            "Ghana",
            str(path.resolve()),
            hb,
            None if hb is None else int(hb < 11),
            get("age", "agemonths", "ageinmonths"),
            get("gender", "sex"),
            f"{CP}/{pid}",
        )


def write_rows(path: Path, rows: list[dict]) -> None:
    if not rows:
        raise ValueError(f"No rows for {path.name}")
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def manifest(data: list[Sample], path: Path) -> None:
    if len({(s.dataset_name, s.sample_id) for s in data}) != len(data):
        raise ValueError("Duplicate sample ID")
    write_rows(path, [asdict(s) for s in data])


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--eyes", type=Path, default=ARCHIVE)
    parser.add_argument("--cp", type=Path)
    parser.add_argument("--metadata", type=Path)
    args = parser.parse_args()
    samples = list(eyes(args.eyes))
    if args.cp:
        samples.extend(
            cp_anemic(
                args.cp, args.metadata or args.cp / "Anemia_Data_Collection_Sheet.xlsx"
            )
        )
    manifest(samples, BASE / "datasets" / "manifest.csv")
    for cohort in sorted({s.cohort for s in samples}):
        rows = [s for s in samples if s.cohort == cohort]
        print(
            cohort,
            len(rows),
            "Hb missing",
            sum(s.hb_g_dl is None for s in rows),
            "benchmark positives",
            sum(s.anemia_label == 1 for s in rows),
        )
