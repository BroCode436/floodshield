"""STURM-Flood local dataset ingestion adapter.

Source:
- Zenodo Record 12748983 (https://zenodo.org/records/12748983)
- File: Dataset.zip (~3.98 GB) containing 128x128 Sentinel-1 & Sentinel-2 GeoTIFF chips
  and Copernicus EMS water masks named EMSRCODE_AOICODE_*.tif.

This module inspects locally downloaded STURM-Flood files (either extracted directory
or Dataset.zip) without fabricating any samples if not downloaded locally.
"""

from __future__ import annotations

import re
import zipfile
from pathlib import Path
from typing import Any


EMSR_PATTERN = re.compile(r"(EMSR\d+)_([A-Za-z0-9]+)_")


class STURMFloodIngestor:
    """Ingests locally available STURM-Flood GeoTIFFs or reports download instructions."""

    def __init__(self, data_dir: str | Path = "datasets/sturm_flood") -> None:
        self.data_dir = Path(data_dir)
        self.zip_path = self.data_dir / "Dataset.zip"

    def status(self) -> dict[str, Any]:
        tif_files = list(self.data_dir.rglob("*.tif")) if self.data_dir.exists() else []
        zip_exists = self.zip_path.exists()
        events = set()
        for f in tif_files:
            m = EMSR_PATTERN.search(f.name)
            if m:
                events.add(m.group(1))

        if not tif_files and not zip_exists:
            return {
                "dataset": "STURM-Flood",
                "zenodo_record": "https://zenodo.org/records/12748983",
                "available_locally": False,
                "reason": (
                    "Dataset.zip (3.98 GB) is not downloaded locally to conserve bandwidth/storage. "
                    "To ingest STURM-Flood, download Dataset.zip from Zenodo 12748983 and place it "
                    f"in {self.data_dir.as_posix()}/ (extracted or as Dataset.zip)."
                ),
                "expected_format": "128x128 GeoTIFF tiles (10m resolution), EMSRCODE_AOICODE_*.tif",
                "tif_count": 0,
                "event_count": 0,
            }

        zip_entries = 0
        if zip_exists and not tif_files:
            try:
                with zipfile.ZipFile(self.zip_path, "r") as zf:
                    tifs = [n for n in zf.namelist() if n.lower().endswith(".tif")]
                    zip_entries = len(tifs)
                    for n in tifs[:500]:
                        m = EMSR_PATTERN.search(Path(n).name)
                        if m:
                            events.add(m.group(1))
            except zipfile.BadZipFile:
                zip_entries = 0

        return {
            "dataset": "STURM-Flood",
            "zenodo_record": "https://zenodo.org/records/12748983",
            "available_locally": True,
            "extracted_tif_count": len(tif_files),
            "zip_tif_count": zip_entries,
            "unique_emsr_events_detected": sorted(events),
            "expected_format": "128x128 GeoTIFF tiles (10m resolution), EMSRCODE_AOICODE_*.tif",
        }
