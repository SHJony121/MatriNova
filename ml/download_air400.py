"""Download a balanced real-infant benchmark subset of AIR-400 (.mp4 + .hdf5).

Source: https://coe.northeastern.edu/Research/AClab/AIR-400/
"""

from __future__ import annotations

import argparse
import pathlib
import re
import urllib.parse
import urllib.request

BASE_URL = "https://coe.northeastern.edu/Research/AClab/AIR-400/"


def _fetch_text(url: str) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": "MatriNova-Research/1.0"})
    with urllib.request.urlopen(req, timeout=20) as resp:
        return resp.read().decode("utf-8", errors="ignore")


def _download_file(url: str, dest: pathlib.Path) -> int:
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists() and dest.stat().st_size > 0:
        return dest.stat().st_size
    tmp = dest.with_suffix(dest.suffix + ".part")
    req = urllib.request.Request(url, headers={"User-Agent": "MatriNova-Research/1.0"})
    with urllib.request.urlopen(req, timeout=60) as resp, tmp.open("wb") as out:
        while True:
            chunk = resp.read(1024 * 128)
            if not chunk:
                break
            out.write(chunk)
    tmp.replace(dest)
    return dest.stat().st_size


def download_air400_sample(out_dir: pathlib.Path, per_subject: int = 3) -> None:
    root_html = _fetch_text(BASE_URL)
    subjects = sorted(set(re.findall(r'href="(S\d+/)"', root_html)))
    print(f"Found subjects on AIR-400 server: {subjects}")

    downloaded_pairs = 0
    total_bytes = 0

    for subj_href in subjects:
        subj = subj_href.rstrip("/")
        subj_url = urllib.parse.urljoin(BASE_URL, subj_href)
        try:
            subj_html = _fetch_text(subj_url)
            out_html = _fetch_text(urllib.parse.urljoin(subj_url, "out/"))
        except Exception as e:
            print(f"[SKIP] {subj}: {e}")
            continue

        mp4s = re.findall(r'href="([^"]+\.mp4)"', subj_html, flags=re.IGNORECASE)
        h5s = set(re.findall(r'href="([^"]+\.hdf5)"', out_html, flags=re.IGNORECASE))

        # Match stems that have BOTH .mp4 and out/<stem>.hdf5
        matched = []
        for mp4 in mp4s:
            stem = pathlib.Path(urllib.parse.unquote(mp4)).stem
            h5_name = f"{stem}.hdf5"
            if h5_name in h5s:
                matched.append((mp4, h5_name))

        # Sort numerically if stems are integers
        def _sort_key(pair: tuple[str, str]) -> tuple[int, str]:
            st = pathlib.Path(pair[0]).stem
            return (0, f"{int(st):05d}") if st.isdigit() else (1, st)

        matched.sort(key=_sort_key)
        chosen = matched[:per_subject]
        print(f"{subj}: {len(matched)} paired clips available -> downloading {len(chosen)}")

        for mp4_name, h5_name in chosen:
            mp4_url = urllib.parse.urljoin(subj_url, mp4_name)
            h5_url = urllib.parse.urljoin(subj_url, f"out/{h5_name}")
            mp4_dest = out_dir / subj / urllib.parse.unquote(mp4_name)
            h5_dest = out_dir / subj / "out" / urllib.parse.unquote(h5_name)
            try:
                b1 = _download_file(mp4_url, mp4_dest)
                b2 = _download_file(h5_url, h5_dest)
                downloaded_pairs += 1
                total_bytes += b1 + b2
                print(f"  OK {subj}/{mp4_dest.name} ({b1 / (1024 * 1024):.1f} MB) + {h5_dest.name}")
            except Exception as e:
                print(f"  ERR {subj}/{mp4_name}: {e}")

    print(f"Done: {downloaded_pairs} real infant clips ready ({total_bytes / (1024 * 1024):.1f} MB total).")


def main() -> None:
    parser = argparse.ArgumentParser(description="Download AIR-400 benchmark subset.")
    parser.add_argument("--out-dir", type=pathlib.Path, default=pathlib.Path("data/air400"))
    parser.add_argument("--per-subject", type=int, default=3)
    args = parser.parse_args()
    download_air400_sample(args.out_dir, per_subject=args.per_subject)


if __name__ == "__main__":
    main()
