"""Frozen ImageNet encoder. Inference loads only a local state dict."""

from pathlib import Path

import cv2
import numpy as np


class Encoder:
    def __init__(self, checkpoint: Path | None = None):
        import torch
        from torchvision.models import MobileNet_V3_Small_Weights, mobilenet_v3_small

        torch.set_num_threads(min(4, torch.get_num_threads()))
        weights = MobileNet_V3_Small_Weights.IMAGENET1K_V1
        self.model = mobilenet_v3_small(weights=None if checkpoint else weights)
        self.model.classifier = torch.nn.Identity()
        if checkpoint:
            self.model.load_state_dict(
                torch.load(checkpoint, map_location="cpu", weights_only=True)
            )
        self.model.eval().requires_grad_(False)

    def save(self, checkpoint: Path) -> None:
        import torch

        torch.save(self.model.state_dict(), checkpoint)

    def embed(self, crops: list[np.ndarray]) -> np.ndarray:
        import torch

        # Preserve the shape of the curved strip, and exclude everything outside it.
        batch = np.zeros((len(crops), 224, 224, 3), dtype=np.float32)
        for tile, crop in zip(batch, crops):
            h, w = crop.shape[:2]
            s = 224 / max(h, w)
            h, w = max(1, round(h * s)), max(1, round(w * s))
            y, x = (224 - h) // 2, (224 - w) // 2
            tile[y : y + h, x : x + w] = cv2.resize(
                crop, (w, h), interpolation=cv2.INTER_AREA
            )
        batch /= 255.0
        batch -= [0.485, 0.456, 0.406]
        batch /= [0.229, 0.224, 0.225]
        with torch.inference_mode():
            return self.model(torch.from_numpy(batch).permute(0, 3, 1, 2)).numpy()
