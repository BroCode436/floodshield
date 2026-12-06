"""Pretrained U-Net Flood Segmentation Model with TTA Uncertainty Estimation.

Architecture:
- segmentation_models_pytorch.Unet(encoder_name="resnet34", encoder_weights="imagenet", in_channels=6, classes=1)
- Trained on event-grouped SenForFlood CEMS subset (strictly separating train/val events from test events).
- Supports inference on:
  1. Paired SenForFlood samples (6-ch S2+S1)
  2. Single uploaded GeoTIFF (.tif) or standard RGB image (.png/.jpg)
  3. UrbanSARFloods Sentinel-1 SAR chips (adapted cleanly to 6-ch input)
- Computes:
  - Flood probability mask (0..1)
  - Binary flood mask (threshold 0.5)
  - Epistemic/TTA uncertainty map (std across 4-way geometric TTA)
  - Overall confidence score & flooded-area percentage (+ km² when CRS/resolution available)
"""

from __future__ import annotations

import base64
import io
from pathlib import Path
from typing import Any

import numpy as np
import rasterio
import segmentation_models_pytorch as smp
import torch
import torch.nn as nn
from PIL import Image

from backend.data_pipeline.senforflood_loader import (
    SenForFloodSubsetDataset,
    make_s2_rgb_preview,
    make_sar_preview,
    normalize_s1,
    normalize_s2,
)


MODEL_WEIGHTS_PATH = Path("models/floodshield_unet_resnet34.pt")


def build_unet(in_channels: int = 6, pretrained: bool = True) -> nn.Module:
    """Create U-Net with ResNet-34 encoder."""
    return smp.Unet(
        encoder_name="resnet34",
        encoder_weights="imagenet" if pretrained else None,
        in_channels=in_channels,
        classes=1,
    )


def _tensor_to_b64_png(rgb_uint8: np.ndarray) -> str:
    img = Image.fromarray(rgb_uint8)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode("ascii")


def _prob_to_heatmap_b64(prob: np.ndarray, colormap: str = "flood") -> str:
    """Convert (H, W) float in [0,1] to RGBA/RGB PNG base64."""
    h, w = prob.shape
    rgb = np.zeros((h, w, 3), dtype=np.uint8)
    p = np.clip(prob, 0.0, 1.0)
    if colormap == "flood":
        # Dark slate -> cyan -> bright electric blue
        rgb[..., 0] = (15 * (1 - p) + 34 * p).astype(np.uint8)
        rgb[..., 1] = (23 * (1 - p) + 211 * p).astype(np.uint8)
        rgb[..., 2] = (42 * (1 - p) + 238 * p).astype(np.uint8)
    else:
        # Uncertainty: dark -> amber -> rose
        rgb[..., 0] = (15 * (1 - p) + 245 * p).astype(np.uint8)
        rgb[..., 1] = (23 * (1 - p) + 158 * p * (1 - 0.5 * p)).astype(np.uint8)
        rgb[..., 2] = (42 * (1 - p) + 11 * p).astype(np.uint8)
    return _tensor_to_b64_png(rgb)


def _overlay_mask_b64(base_rgb: np.ndarray, prob: np.ndarray, threshold: float = 0.5) -> str:
    """Overlay predicted flood mask onto satellite RGB/SAR image."""
    base = base_rgb.astype(np.float32)
    alpha = np.where(prob >= threshold, 0.55 * np.clip(prob, 0.4, 1.0), 0.0)[..., None]
    flood_color = np.array([0.0, 212.0, 255.0], dtype=np.float32)
    blended = base * (1.0 - alpha) + flood_color * alpha
    return _tensor_to_b64_png(np.clip(blended, 0, 255).astype(np.uint8))


def train_flood_unet(
    epochs: int = 12,
    patch_size: int = 256,
    save_path: Path = MODEL_WEIGHTS_PATH,
) -> dict[str, Any]:
    """Train U-Net on event-grouped SenForFlood subset (EMSN194 + EMSR339 -> train, EMSR352 -> test)."""
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    train_ds = SenForFloodSubsetDataset(events=["EMSN194", "EMSR339"], patch_size=patch_size)
    test_ds = SenForFloodSubsetDataset(events=["EMSR352"], patch_size=patch_size)

    if len(train_ds) == 0:
        raise RuntimeError("No SenForFlood training samples found.")

    model = build_unet(in_channels=6, pretrained=True).to(device)
    optimizer = torch.optim.AdamW(model.parameters(), lr=3e-4, weight_decay=1e-4)
    bce = nn.BCEWithLogitsLoss()
    dice = smp.losses.DiceLoss(mode="binary")

    train_loader = torch.utils.data.DataLoader(train_ds, batch_size=2, shuffle=True)

    history = []
    model.train()
    for epoch in range(1, epochs + 1):
        epoch_loss = 0.0
        for x, y, _ in train_loader:
            x, y = x.to(device), y.to(device)
            optimizer.zero_grad()
            logits = model(x)
            loss = 0.5 * bce(logits, y) + 0.5 * dice(logits, y)
            loss.backward()
            optimizer.step()
            epoch_loss += float(loss.item()) * x.size(0)
        history.append({"epoch": epoch, "train_loss": round(epoch_loss / len(train_ds), 4)})

    # Evaluate on strictly held-out flood event EMSR352
    test_ious = []
    if len(test_ds) > 0:
        model.eval()
        with torch.no_grad():
            for x, y, _ in torch.utils.data.DataLoader(test_ds, batch_size=1):
                x, y = x.to(device), y.to(device)
                probs = torch.sigmoid(model(x))
                preds = (probs >= 0.5).float()
                inter = float((preds * y).sum())
                union = float(((preds + y) > 0).float().sum())
                if union > 0:
                    test_ious.append(inter / union)

    save_path.parent.mkdir(parents=True, exist_ok=True)
    metrics = {
        "architecture": "U-Net (ResNet-34 ImageNet encoder)",
        "device": str(device),
        "train_events": ["EMSN194", "EMSR339"],
        "held_out_test_events": ["EMSR352"],
        "train_samples": len(train_ds),
        "test_samples": len(test_ds),
        "epochs": epochs,
        "final_train_loss": history[-1]["train_loss"],
        "held_out_test_mean_iou": round(float(np.mean(test_ious)), 4) if test_ious else None,
        "history": history,
    }
    torch.save({"state_dict": model.state_dict(), "metrics": metrics}, save_path)
    return metrics


class FloodDetectorService:
    """Runs flood segmentation inference with 4-way TTA uncertainty quantification."""

    def __init__(self, weights_path: Path = MODEL_WEIGHTS_PATH) -> None:
        self.device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        self.weights_path = weights_path
        self.model = build_unet(in_channels=6, pretrained=not weights_path.exists()).to(self.device)
        self.training_metrics: dict[str, Any] = {}
        if weights_path.exists():
            ckpt = torch.load(weights_path, map_location=self.device, weights_only=False)
            self.model.load_state_dict(ckpt["state_dict"])
            self.training_metrics = ckpt.get("metrics", {})
        self.model.eval()

    @torch.no_grad()
    def predict_tensor(
        self,
        x_6ch: torch.Tensor,
        preview_rgb: np.ndarray,
        pixel_res_m: float | None = 10.0,
        crs: str | None = None,
        gt_mask: np.ndarray | None = None,
        sample_meta: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Run 4-way TTA inference on (1, 6, H, W) tensor and return visual + numeric outputs."""
        x = x_6ch.to(self.device)
        if x.shape[-1] != 256 or x.shape[-2] != 256:
            x_in = torch.nn.functional.interpolate(x, size=(256, 256), mode="bilinear", align_corners=False)
        else:
            x_in = x

        # 4-way geometric TTA for uncertainty estimation
        tta_probs = []
        aug_ops = [
            (lambda t: t, lambda t: t),
            (lambda t: torch.flip(t, dims=[-1]), lambda t: torch.flip(t, dims=[-1])),
            (lambda t: torch.flip(t, dims=[-2]), lambda t: torch.flip(t, dims=[-2])),
            (lambda t: torch.rot90(t, k=1, dims=[-2, -1]), lambda t: torch.rot90(t, k=3, dims=[-2, -1])),
        ]
        for fwd, inv in aug_ops:
            logits = self.model(fwd(x_in))
            p = torch.sigmoid(inv(logits))
            tta_probs.append(p.squeeze(0).squeeze(0).cpu().numpy())

        stack = np.stack(tta_probs, axis=0)  # (4, 256, 256)
        mean_prob = stack.mean(axis=0)
        std_unc = stack.std(axis=0)

        binary_mask = (mean_prob >= 0.5).astype(np.float32)
        flooded_pct = round(float(binary_mask.mean() * 100.0), 2)
        mean_uncertainty = float(std_unc.mean())
        confidence_score = round(max(0.0, min(1.0, 1.0 - 2.5 * mean_uncertainty)) * 100.0, 1)

        # Resize preview to 256x256 to align with masks
        prev_img = Image.fromarray(preview_rgb).resize((256, 256), Image.Resampling.BILINEAR)
        prev_arr = np.array(prev_img)

        flooded_area_km2 = None
        if pixel_res_m is not None and pixel_res_m > 0:
            # Original 512x512 @ 10m -> scale factor if downsampled to 256
            orig_h = sample_meta.get("orig_height", 512) if sample_meta else 512
            scale = (orig_h / 256.0)
            pixel_area_m2 = (pixel_res_m * scale) ** 2
            flooded_area_km2 = round(float(binary_mask.sum() * pixel_area_m2 / 1e6), 3)

        iou_score = None
        gt_b64 = None
        if gt_mask is not None:
            gt_resized = np.array(
                Image.fromarray((gt_mask > 0).astype(np.uint8) * 255).resize((256, 256), Image.Resampling.NEAREST)
            ) > 127
            inter = float((binary_mask.astype(bool) & gt_resized).sum())
            union = float((binary_mask.astype(bool) | gt_resized).sum())
            iou_score = round(inter / union, 3) if union > 0 else 1.0
            gt_b64 = _prob_to_heatmap_b64(gt_resized.astype(np.float32), colormap="flood")

        return {
            "provenance": "OBSERVED_FLOODING" if sample_meta and sample_meta.get("has_gt") else "MODEL_ESTIMATE",
            "flooded_area_percent": flooded_pct,
            "flooded_area_km2": flooded_area_km2,
            "confidence_percent": confidence_score,
            "mean_tta_uncertainty": round(mean_uncertainty, 4),
            "crs": crs,
            "pixel_resolution_m": pixel_res_m,
            "iou_vs_ground_truth": iou_score,
            "images": {
                "original_b64": _tensor_to_b64_png(prev_arr),
                "probability_mask_b64": _prob_to_heatmap_b64(mean_prob, colormap="flood"),
                "overlay_b64": _overlay_mask_b64(prev_arr, mean_prob),
                "uncertainty_b64": _prob_to_heatmap_b64(np.clip(std_unc * 4.0, 0, 1), colormap="uncertainty"),
                "ground_truth_b64": gt_b64,
            },
            "sample_meta": sample_meta or {},
        }

    def predict_senforflood_sample(self, sample_id: str) -> dict[str, Any]:
        ds = SenForFloodSubsetDataset(patch_size=256)
        for idx, s in enumerate(ds.samples):
            if s["sample_id"] == sample_id:
                x, y, meta = ds[idx]
                with rasterio.open(s["s2_path"]) as src2:
                    s2 = src2.read()
                    orig_h = src2.height
                preview = make_s2_rgb_preview(s2)
                gt_mask = y.squeeze(0).numpy()
                meta["has_gt"] = True
                meta["orig_height"] = orig_h
                meta["split"] = "held_out_test" if s["event_id"] == "EMSR352" else "train"
                return self.predict_tensor(
                    x.unsqueeze(0),
                    preview,
                    pixel_res_m=meta["pixel_res_m"],
                    crs=meta["crs"],
                    gt_mask=gt_mask,
                    sample_meta=meta,
                )
        raise ValueError(f"SenForFlood sample '{sample_id}' not found.")

    def predict_uploaded_bytes(self, filename: str, content: bytes) -> dict[str, Any]:
        """Run inference on an uploaded GeoTIFF (.tif/.tiff) or RGB image (.png/.jpg)."""
        lower = filename.lower()
        if lower.endswith((".tif", ".tiff")):
            with rasterio.MemoryFile(content) as memfile:
                with memfile.open() as src:
                    arr = src.read()
                    crs = str(src.crs) if src.crs else None
                    res = float(src.res[0]) if src.res else None
                    orig_h = src.height
            c = arr.shape[0]
            if c >= 6:
                s2 = normalize_s2(arr[:4])
                s1 = normalize_s1(arr[4:6])
                x = np.concatenate([s2, s1], axis=0)
                preview = make_s2_rgb_preview(arr)
            elif c >= 3:
                s2 = normalize_s2(arr[:4]) if arr.max() > 255 else arr[:3].astype(np.float32) / 255.0
                if s2.shape[0] == 3:
                    s2 = np.concatenate([s2, s2[2:3]], axis=0)
                s1 = np.zeros((2, arr.shape[1], arr.shape[2]), dtype=np.float32)
                x = np.concatenate([s2, s1], axis=0)
                preview = make_s2_rgb_preview(arr)
            else:
                # 1-2 band SAR GeoTIFF (e.g. UrbanSARFloods)
                s1 = normalize_s1(arr[:2])
                if s1.shape[0] == 1:
                    s1 = np.repeat(s1, 2, axis=0)
                s2_proxy = np.repeat(s1[0:1], 4, axis=0)
                x = np.concatenate([s2_proxy, s1], axis=0)
                preview = make_sar_preview(arr)

            x_t = torch.from_numpy(x.astype(np.float32)).unsqueeze(0)
            return self.predict_tensor(
                x_t,
                preview,
                pixel_res_m=res,
                crs=crs,
                sample_meta={"filename": filename, "bands": c, "orig_height": orig_h, "has_gt": False},
            )
        else:
            img = Image.open(io.BytesIO(content)).convert("RGB")
            arr = np.array(img).astype(np.float32) / 255.0  # (H, W, 3)
            rgb_chw = arr.transpose(2, 0, 1)
            s2_proxy = np.concatenate([rgb_chw, rgb_chw[2:3]], axis=0)
            s1_proxy = np.zeros((2, arr.shape[0], arr.shape[1]), dtype=np.float32)
            x = np.concatenate([s2_proxy, s1_proxy], axis=0)
            x_t = torch.from_numpy(x.astype(np.float32)).unsqueeze(0)
            return self.predict_tensor(
                x_t,
                np.array(img),
                pixel_res_m=None,
                crs=None,
                sample_meta={"filename": filename, "bands": 3, "orig_height": arr.shape[0], "has_gt": False},
            )
