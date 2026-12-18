"""Train the eyelid finder on the manual EYES-DEFY outlines. Hb is never used here.

Five cross-fitted copies outline the training photos, so that no person's colors come
from a network that saw their outline. One copy trained on everybody serves the app.
"""

import argparse
import csv
import json
from pathlib import Path

import cv2
import numpy as np
import torch
from torch.nn import functional as F

from ..anemia.image_quality import read_image
from ..anemia.lid_finder import FILE, HEIGHT, WIDTH, LidFinder, LidNet
from ..config import BASE
from .dataset_loader import EYES
from .prepare_dataset import read_mask

FOLDS, EPOCHS, BATCH = 5, 45, 12
RATES = [4e-4, 3e-3]  # encoder, decoder


def fold_ids(count: int) -> np.ndarray:
    """One photo per person in EYES, so rows are people."""
    return np.random.default_rng(0).permutation(count) % FOLDS


def fold_path(root: Path, fold: int) -> Path:
    return root / f"lid_finder_fold{fold}.pt"


def load(rows: list[dict]) -> tuple[np.ndarray, np.ndarray]:
    photos, outlines = [], []
    for row in rows:
        photo, mask = read_image(row["image_path"]), read_mask(row["mask_path"])
        if mask.dtype == np.uint16:
            mask = mask // 257
        lid = mask[:, :, :3].min(2) < 245
        if mask.shape[2] == 4:
            lid &= mask[:, :, 3] > 127
        ratio = photo.shape[0] / photo.shape[1] - lid.shape[0] / lid.shape[1]
        if not 0 < lid.mean() < 0.5 or abs(ratio) > 0.02:
            raise ValueError(f"Unusable outline for {row['sample_id']}")
        size = (WIDTH, HEIGHT)
        photos.append(cv2.resize(photo, size, interpolation=cv2.INTER_AREA))
        outlines.append(
            cv2.resize(lid.astype(np.uint8), size, interpolation=cv2.INTER_NEAREST)
        )
    return np.array(photos), np.array(outlines)


def augment(photo, lid, rng):
    """Phone-like framing, light, blur and noise."""
    matrix = cv2.getRotationMatrix2D(
        (WIDTH / 2, HEIGHT / 2), rng.uniform(-15, 15), rng.uniform(0.8, 1.6)
    )
    matrix[:, 2] += rng.uniform(-0.12, 0.12, 2) * (WIDTH, HEIGHT)
    size = (WIDTH, HEIGHT)
    photo = cv2.warpAffine(photo, matrix, size, borderMode=cv2.BORDER_REFLECT)
    lid = cv2.warpAffine(lid, matrix, size, flags=cv2.INTER_NEAREST)
    if rng.random() < 0.5:
        photo, lid = photo[:, ::-1], lid[:, ::-1]
    photo = (photo / 255.0) ** rng.uniform(0.7, 1.4)
    photo = photo * np.exp(rng.normal(0, [0.12, 0.06, 0.15])) * rng.uniform(0.75, 1.25)
    if rng.random() < 0.3:
        photo = cv2.GaussianBlur(photo, (0, 0), rng.uniform(0.5, 1.5))
    photo = np.clip(photo + rng.normal(0, 0.01, photo.shape), 0, 1)
    return photo.astype(np.float32), lid.copy()


def train(photos, outlines, index, seed: int) -> LidNet:
    torch.manual_seed(seed)
    rng = np.random.default_rng(seed)
    net = LidNet(pretrained=True).train()
    optimizer = torch.optim.AdamW(
        [
            {"params": net.encoder.parameters(), "lr": RATES[0]},
            {"params": [*net.decoder.parameters(), *net.head.parameters()]},
        ],
        lr=RATES[1],
        weight_decay=1e-3,
    )
    batches = len(index) // BATCH
    schedule = torch.optim.lr_scheduler.OneCycleLR(
        optimizer, RATES, total_steps=EPOCHS * batches
    )
    for _ in range(EPOCHS):
        order = rng.permutation(index)
        for b in range(batches):
            picked = order[b * BATCH : (b + 1) * BATCH]
            pairs = [augment(photos[i], outlines[i], rng) for i in picked]
            x = torch.from_numpy(np.stack([p for p, _ in pairs])).permute(0, 3, 1, 2)
            y = torch.from_numpy(np.stack([m for _, m in pairs])).float()
            logits = net(x)
            p = logits.sigmoid()
            dice = (2 * (p * y).sum((1, 2)) + 1) / (p.sum((1, 2)) + y.sum((1, 2)) + 1)
            loss = F.binary_cross_entropy_with_logits(logits, y) + 1 - dice.mean()
            optimizer.zero_grad()
            loss.backward()
            optimizer.step()
            schedule.step()
    return net.eval()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--resume", action="store_true", help="Keep fold copies that already exist"
    )
    args = parser.parse_args()
    root = BASE / "results" / EYES
    root.mkdir(parents=True, exist_ok=True)
    with (BASE / "datasets" / "manifest.csv").open(encoding="utf8") as f:
        rows = [r for r in csv.DictReader(f) if r["dataset_name"] == EYES]
    if len({r["split_group"] for r in rows}) != len(rows):
        raise ValueError("Expected one photo per person")
    photos, outlines = load(rows)
    folds, overlap = fold_ids(len(rows)), np.zeros(len(rows))
    for k in range(FOLDS):
        path = fold_path(root, k)
        if not (args.resume and path.exists()):
            net = train(photos, outlines, np.flatnonzero(folds != k), k)
            torch.save(net.state_dict(), path)
        finder = LidFinder(path)
        for i in np.flatnonzero(folds == k):
            found, truth = finder.probability(photos[i]) > 0.5, outlines[i] > 0
            overlap[i] = (found & truth).sum() / (found | truth).sum()
        print("Fold", k, "IoU", overlap[folds == k].mean().round(3), flush=True)
    (root / "lid_finder.json").write_text(
        json.dumps({"people": len(rows), "held_out_iou": float(overlap.mean())})
    )
    net = train(photos, outlines, np.arange(len(rows)), FOLDS)
    torch.save(net.state_dict(), BASE / "models" / FILE)
    print("Saved", FILE, "held-out IoU", overlap.mean().round(3))


if __name__ == "__main__":
    main()
