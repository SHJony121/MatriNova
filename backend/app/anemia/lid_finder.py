"""Small network that outlines the exposed inner lower eyelid. Local weights only."""

from functools import lru_cache
from pathlib import Path

import cv2
import numpy as np
import torch
from torch import nn
from torch.nn import functional as F
from torchvision.models import MobileNet_V3_Small_Weights, mobilenet_v3_small

HEIGHT, WIDTH = 320, 240
FILE = "lid_finder.pt"
SKIPS = {0: 16, 1: 16, 3: 24, 8: 48, 11: 96}  # encoder layer: channels


class LidNet(nn.Module):
    """MobileNetV3-Small encoder with a narrow U-Net decoder."""

    def __init__(self, pretrained: bool = False):
        super().__init__()
        weights = MobileNet_V3_Small_Weights.IMAGENET1K_V1 if pretrained else None
        self.encoder = mobilenet_v3_small(weights=weights).features[:12]
        *skips, channels = SKIPS.values()
        self.decoder = nn.ModuleList()
        for skip in reversed(skips):
            self.decoder.append(
                nn.Sequential(
                    nn.Conv2d(channels + skip, 48, 3, padding=1, bias=False),
                    nn.BatchNorm2d(48),
                    nn.ReLU(inplace=True),
                )
            )
            channels = 48
        self.head = nn.Conv2d(channels, 1, 1)
        self.register_buffer("mean", torch.tensor([0.485, 0.456, 0.406])[:, None, None])
        self.register_buffer("std", torch.tensor([0.229, 0.224, 0.225])[:, None, None])

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        size = x.shape[2:]
        x = (x - self.mean) / self.std
        kept = []
        for i, layer in enumerate(self.encoder):
            x = layer(x)
            if i in SKIPS:
                kept.append(x)
        x = kept.pop()
        for block in self.decoder:
            skip = kept.pop()
            x = F.interpolate(x, skip.shape[2:], mode="bilinear")
            x = block(torch.cat([x, skip], 1))
        return F.interpolate(self.head(x), size, mode="bilinear")[:, 0]


class LidFinder:
    def __init__(self, checkpoint: Path):
        self.net = LidNet()
        self.net.load_state_dict(
            torch.load(checkpoint, map_location="cpu", weights_only=True)
        )
        self.net.eval().requires_grad_(False)

    def probability(self, eye: np.ndarray) -> np.ndarray:
        h, w = eye.shape[:2]
        # Keep the eye's proportions: pad to the 3:4 shape the network was trained on.
        tall = max(h, round(w * HEIGHT / WIDTH))
        wide = max(w, round(h * WIDTH / HEIGHT))
        top, left = (tall - h) // 2, (wide - w) // 2
        padded = cv2.copyMakeBorder(
            eye, top, tall - h - top, left, wide - w - left, cv2.BORDER_REPLICATE
        )
        small = cv2.resize(padded, (WIDTH, HEIGHT), interpolation=cv2.INTER_AREA)
        x = torch.from_numpy(small).permute(2, 0, 1)[None].float() / 255
        with torch.inference_mode():
            p = self.net(x).sigmoid() + self.net(x.flip(3)).sigmoid().flip(2)
        full = cv2.resize(p[0].numpy() / 2, (wide, tall))
        return full[top : top + h, left : left + w]

    def __call__(self, eye: np.ndarray) -> np.ndarray:
        """Largest region, kept clear of its edge, glare and near-black pixels."""
        found = (self.probability(eye) > 0.5).astype(np.uint8)
        count, labels, stats, _ = cv2.connectedComponentsWithStats(found)
        if count < 2:
            return np.zeros(found.shape, bool)
        region = labels == 1 + stats[1:, cv2.CC_STAT_AREA].argmax()
        core = cv2.erode(region.astype(np.uint8), np.ones((7, 7), np.uint8)) > 0
        return core & (eye.max(2) < 251) & (eye.min(2) >= 12)


@lru_cache(maxsize=1)
def _load(path: Path, modified: int) -> LidFinder:
    return LidFinder(path)


def live_finder(directory: Path) -> LidFinder:
    path = directory / FILE
    return _load(path, path.stat().st_mtime_ns)
