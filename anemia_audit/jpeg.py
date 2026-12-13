"""Compare training decode with full-resolution JPEG decode. Keep the annotated geometry fixed."""

import numpy as np
import pandas as pd
from PIL import Image, ImageOps

from backend.app.anemia.feature_extraction import extract
from backend.app.anemia.image_quality import read_image

from .core import MAN, A, csv, read
from .vision_helpers import reference_mask

stats = []
for i, row in read(MAN[A]).iterrows():
    actual = read_image(row.image_path)
    with Image.open(row.image_path) as im:
        ref = ImageOps.exif_transpose(im).convert("RGB")
        w, h = ref.size
        ref.thumbnail((960, 960), Image.Resampling.LANCZOS)
        ref = np.asarray(ref)
    assert actual.shape == ref.shape
    mask, hw = reference_mask(row.mask_path, actual)
    a = extract(actual, mask, {})
    b = extract(ref, mask, {})
    stats.append(
        dict(
            aspect_delta=abs(w / h - hw[1] / hw[0]),
            roi_rgb_mad=np.abs(actual[mask].astype(float) - ref[mask]).mean(),
            **{
                key: abs(a[key] - b[key])
                for key in [
                    "ei_mean",
                    "lab_a_mean",
                    "lab_b_mean",
                    "hhr",
                    "red_chroma_mean",
                ]
            },
        )
    )
d = pd.DataFrame(stats)
summary = d.describe(percentiles=[0.5, 0.95]).T.reset_index()
csv("jpeg", summary)
print(summary.to_string(index=False))
