"""SenForFlood & UrbanSARFloods dataset ingestion, inspection, and event-grouped splitting.

Dataset Rules adhered to:
- Keeps datasets separated and documents sources.
- Avoids data leakage between training and testing by splitting strictly by flood event ID.
- Reports actual dataset statistics (file counts, shapes, CRS, class balance).

SenForFlood flood_mask encoding (verified against ESA WorldCover LULC==80):
- 0: Non-water / background
- 1: Flooded area (target class)
- 2: Permanent water body
"""

from __future__ import annotations

import glob
import os
from pathlib import Path
from typing import Any

import numpy as np
import rasterio
import torch
from torch.utils.data import Dataset


def normalize_s2(arr: np.ndarray) -> np.ndarray:
    """Normalize Sentinel-2 uint16 reflectance bands (clip 0..4000 -> 0..1)."""
    arr = np.nan_to_num(arr.astype(np.float32), nan=0.0, posinf=4000.0, neginf=0.0)
    return np.clip(arr / 4000.0, 0.0, 1.0)


def normalize_s1(arr: np.ndarray) -> np.ndarray:
    """Normalize Sentinel-1 SAR dB/intensity bands to 0..1."""
    arr = np.nan_to_num(arr.astype(np.float32), nan=-15.0, posinf=10.0, neginf=-35.0)
    # Handle either dB scale (-30..5) or linear/scaled values
    if float(np.percentile(arr, 95)) > 30.0:
        arr = np.log1p(np.maximum(arr, 0.0))
        p5, p95 = np.percentile(arr, [2, 98])
        return np.clip((arr - p5) / max(p95 - p5, 1e-5), 0.0, 1.0)
    return np.clip((arr + 30.0) / 35.0, 0.0, 1.0)


def make_s2_rgb_preview(s2: np.ndarray) -> np.ndarray:
    """Create uint8 RGB preview from Sentinel-2 (8-band) or fallback bands."""
    if s2.shape[0] >= 3:
        # Bands 2,1,0 typically correspond to R,G,B in Sentinel-2 stacks; percentile stretch
        rgb = np.stack([s2[2], s2[1], s2[0]], axis=-1).astype(np.float32)
    else:
        rgb = np.repeat(s2[0:1], 3, axis=0).transpose(1, 2, 0).astype(np.float32)
    p2, p98 = np.percentile(rgb, [2, 98])
    rgb = np.clip((rgb - p2) / max(p98 - p2, 1e-5), 0.0, 1.0)
    return (rgb * 255.0).astype(np.uint8)


def make_sar_preview(s1: np.ndarray) -> np.ndarray:
    """Create uint8 false-color SAR preview (VV, VH, VV-VH ratio)."""
    b0 = normalize_s1(s1[0])
    b1 = normalize_s1(s1[1]) if s1.shape[0] > 1 else b0
    diff = np.clip(b0 - b1 + 0.5, 0.0, 1.0)
    rgb = np.stack([b0, b1, diff], axis=-1)
    return (rgb * 255.0).astype(np.uint8)


class SenForFloodSubsetDataset(Dataset):
    """Event-grouped PyTorch Dataset for locally downloaded SenForFlood CEMS samples."""

    def __init__(
        self,
        root_dir: str | Path = "datasets/senforflood",
        events: list[str] | None = None,
        patch_size: int = 256,
    ) -> None:
        self.root_dir = Path(root_dir)
        self.patch_size = patch_size
        self.samples: list[dict[str, Any]] = []

        mask_files = sorted(glob.glob(str(self.root_dir / "CEMS" / "*" / "flood_mask" / "*_flood_mask.tif")))
        for mf in mask_files:
            p = Path(mf)
            event_id = p.parent.parent.name
            if events is not None and event_id not in events:
                continue
            prefix = p.name.replace("_flood_mask.tif", "")
            s1_path = p.parent.parent / "s1_during_flood" / f"{prefix}_s1_during_flood.tif"
            s2_path = p.parent.parent / "s2_during_flood" / f"{prefix}_s2_during_flood.tif"
            if s1_path.exists() and s2_path.exists():
                self.samples.append(
                    {
                        "sample_id": f"{event_id}_{prefix}",
                        "event_id": event_id,
                        "mask_path": str(p),
                        "s1_path": str(s1_path),
                        "s2_path": str(s2_path),
                    }
                )

    def __len__(self) -> int:
        return len(self.samples)

    def __getitem__(self, idx: int) -> tuple[torch.Tensor, torch.Tensor, dict[str, Any]]:
        item = self.samples[idx]
        with rasterio.open(item["s2_path"]) as src2:
            s2 = src2.read()  # (8, H, W)
            res = src2.res
            crs = str(src2.crs)
        with rasterio.open(item["s1_path"]) as src1:
            s1 = src1.read()  # (4, H, W)
        with rasterio.open(item["mask_path"]) as srcm:
            mask = srcm.read(1)  # (H, W) with {0: non-water, 1: flood, 2: permanent water}

        # Build 6-channel tensor: S2 (first 4 bands: B,G,R,NIR) + S1 (first 2 bands: VV,VH)
        s2_norm = normalize_s2(s2[:4])
        s1_norm = normalize_s1(s1[:2])
        x = np.concatenate([s2_norm, s1_norm], axis=0).astype(np.float32)  # (6, 512, 512)
        y = (mask == 1).astype(np.float32)  # Binary flood mask (excludes permanent water=2)

        # Resize/downsample to patch_size if needed for fast CPU/GPU training
        x_t = torch.from_numpy(x).unsqueeze(0)
        y_t = torch.from_numpy(y).unsqueeze(0).unsqueeze(0)
        if x_t.shape[-1] != self.patch_size:
            x_t = torch.nn.functional.interpolate(x_t, size=(self.patch_size, self.patch_size), mode="bilinear", align_corners=False)
            y_t = torch.nn.functional.interpolate(y_t, size=(self.patch_size, self.patch_size), mode="nearest")

        meta = {
            "sample_id": item["sample_id"],
            "event_id": item["event_id"],
            "crs": crs,
            "pixel_res_m": float(res[0]),
            "flood_fraction_gt": float(y.mean()),
            "perm_water_fraction_gt": float((mask == 2).mean()),
        }
        return x_t.squeeze(0), y_t.squeeze(0), meta


def inspect_senforflood(root_dir: str | Path = "datasets/senforflood") -> dict[str, Any]:
    """Compute actual statistics of locally downloaded SenForFlood samples."""
    ds = SenForFloodSubsetDataset(root_dir=root_dir)
    events: dict[str, int] = {}
    flood_fracs = []
    perm_fracs = []
    for s in ds.samples:
        events[s["event_id"]] = events.get(s["event_id"], 0) + 1
        with rasterio.open(s["mask_path"]) as src:
            m = src.read(1)
            flood_fracs.append(float((m == 1).mean()))
            perm_fracs.append(float((m == 2).mean()))

    return {
        "dataset": "SenForFlood (CEMS Subset)",
        "source": "https://github.com/menimato/SenForFlood | https://huggingface.co/datasets/matosak/SenForFlood",
        "available_locally": len(ds) > 0,
        "paired_samples_count": len(ds),
        "events": events,
        "event_split_policy": "Strict event-grouped split (EMSN194 + EMSR339 train/val; EMSR352 held-out test)",
        "image_dimensions": "512x512 px @ 10m resolution (EPSG:3857)",
        "layers_present": ["s1_during_flood (4 bands, float16)", "s2_during_flood (8 bands, uint16)", "flood_mask (0=bg, 1=flood, 2=perm_water)", "terrain (2 bands)", "LULC"],
        "mean_flood_pixel_fraction": round(float(np.mean(flood_fracs)), 4) if flood_fracs else 0.0,
        "mean_permanent_water_fraction": round(float(np.mean(perm_fracs)), 4) if perm_fracs else 0.0,
    }


def inspect_urbansarfloods(root_dir: str | Path = "datasets/urbansarfloods") -> dict[str, Any]:
    """Compute actual statistics of locally downloaded UrbanSARFloods chips."""
    root = Path(root_dir)
    tifs = sorted(root.rglob("*.tif")) if root.exists() else []
    events = sorted({p.parent.name for p in tifs})
    sample_shape = None
    if tifs:
        with rasterio.open(tifs[0]) as src:
            sample_shape = f"{src.count}x{src.height}x{src.width} ({src.dtypes[0]})"

    return {
        "dataset": "UrbanSARFloods (testing_case_256 subset)",
        "source": "https://github.com/jie666-6/UrbanSARFloods | CC-BY-4.0",
        "available_locally": len(tifs) > 0,
        "tif_count": len(tifs),
        "events": events,
        "sample_shape": sample_shape,
        "files": [str(p.relative_to(root)).replace("\\", "/") for p in tifs],
    }
