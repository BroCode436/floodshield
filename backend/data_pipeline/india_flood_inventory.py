"""India Flood Inventory (IFI-Impacts v3, 1967-2023) data loader and analytics.

Source:
- Zenodo Record 16994648 (https://zenodo.org/records/16994648)
- GitHub: https://github.com/hydrosenselab/India-Flood-Inventory
- Citation: Saharia et al., Nat Hazards 108, 619-633 (2021)
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd


class IndiaFloodInventoryLoader:
    """Loads and summarizes the locally downloaded India Flood Inventory CSVs."""

    def __init__(self, data_dir: str | Path = "datasets/india_flood_inventory") -> None:
        self.data_dir = Path(data_dir)
        self.events_path = self.data_dir / "India_Flood_Inventory_v3.csv"
        self.dfsi_path = self.data_dir / "DFSI.csv"
        self.impact_path = self.data_dir / "District_FloodImpact.csv"
        self.area_path = self.data_dir / "District_FloodedArea.csv"

        self._events_df: pd.DataFrame | None = None
        self._dfsi_df: pd.DataFrame | None = None
        self._impact_df: pd.DataFrame | None = None
        self._area_df: pd.DataFrame | None = None

    def is_available(self) -> bool:
        return self.events_path.exists()

    def load(self) -> None:
        if not self.is_available():
            raise FileNotFoundError(
                f"India Flood Inventory not found in {self.data_dir}. "
                "Download from https://zenodo.org/records/16994648."
            )
        df = pd.read_csv(self.events_path)
        df.columns = [c.strip() for c in df.columns]
        # Parse Start Date (dd-mm-YYYY HH:MM)
        df["start_dt"] = pd.to_datetime(df["Start Date"], dayfirst=True, errors="coerce")
        df["year"] = df["start_dt"].dt.year
        df["month"] = df["start_dt"].dt.month
        for num_col in ["Duration(Days)", "Human fatality", "Human injured", "Human Displaced", "Latitude", "Longitude"]:
            if num_col in df.columns:
                df[num_col] = pd.to_numeric(df[num_col], errors="coerce")
        self._events_df = df

        if self.dfsi_path.exists():
            dfsi = pd.read_csv(self.dfsi_path)
            if "Unnamed: 0" in dfsi.columns:
                dfsi = dfsi.rename(columns={"Unnamed: 0": "District"})
            self._dfsi_df = dfsi

        if self.impact_path.exists():
            self._impact_df = pd.read_csv(self.impact_path)

        if self.area_path.exists():
            self._area_df = pd.read_csv(self.area_path)

    @property
    def events(self) -> pd.DataFrame:
        if self._events_df is None:
            self.load()
        assert self._events_df is not None
        return self._events_df

    @property
    def dfsi(self) -> pd.DataFrame:
        if self._dfsi_df is None:
            self.load()
        return self._dfsi_df if self._dfsi_df is not None else pd.DataFrame()

    @property
    def district_impact(self) -> pd.DataFrame:
        if self._impact_df is None:
            self.load()
        return self._impact_df if self._impact_df is not None else pd.DataFrame()

    @property
    def district_area(self) -> pd.DataFrame:
        if self._area_df is None:
            self.load()
        return self._area_df if self._area_df is not None else pd.DataFrame()

    def get_statistics(self) -> dict[str, Any]:
        """Return actual computed statistics from the IFI CSVs."""
        ev = self.events
        dfsi = self.dfsi
        imp = self.district_impact
        area = self.district_area

        years = ev["year"].dropna()
        causes = (
            ev["Main Cause"]
            .dropna()
            .str.strip()
            .str.lower()
            .value_counts()
            .head(8)
            .to_dict()
        )
        top_states = (
            ev["State"]
            .dropna()
            .str.split(",")
            .explode()
            .str.strip()
            .value_counts()
            .head(10)
            .to_dict()
        )

        top_dfsi = []
        if not dfsi.empty:
            top_dfsi = (
                dfsi.sort_values("DFSI", ascending=False)
                .head(15)
                .rename(columns={"State_Name": "state", "DFSI": "dfsi", "District": "district"})
                .to_dict(orient="records")
            )

        yearly_counts = (
            ev.dropna(subset=["year"])
            .groupby("year")
            .size()
            .reset_index(name="events")
        )
        yearly_series = [
            {"year": int(r["year"]), "events": int(r["events"])}
            for _, r in yearly_counts.iterrows()
        ]

        return {
            "source": "India Flood Inventory-Impacts (IFI-Impacts v3, Zenodo 16994648)",
            "provenance": "HISTORICAL_RISK",
            "total_events": int(len(ev)),
            "year_range": [int(years.min()), int(years.max())] if len(years) else None,
            "total_fatalities_recorded": int(ev["Human fatality"].fillna(0).sum()),
            "total_displaced_recorded": int(ev["Human Displaced"].fillna(0).sum()),
            "mean_duration_days": round(float(ev["Duration(Days)"].dropna().mean()), 2),
            "geolocated_events": int(ev["Latitude"].notna().sum()),
            "dfsi_districts_count": int(len(dfsi)),
            "impact_districts_count": int(len(imp)),
            "flooded_area_districts_count": int(len(area)),
            "top_causes": causes,
            "top_states_by_events": top_states,
            "top_dfsi_districts": top_dfsi,
            "yearly_events": yearly_series,
        }

    def query_districts(
        self,
        state: str | None = None,
        search: str | None = None,
        limit: int = 50,
    ) -> list[dict[str, Any]]:
        """Merge DFSI, District_FloodImpact, and District_FloodedArea for district risk lookup."""
        dfsi = self.dfsi.copy()
        if dfsi.empty:
            return []

        merged = dfsi.rename(columns={"District": "district", "State_Name": "state", "DFSI": "dfsi"})
        if not self.district_impact.empty:
            merged = merged.merge(
                self.district_impact,
                left_on="district",
                right_on="Dist_Name",
                how="left",
            )
        if not self.district_area.empty:
            merged = merged.merge(
                self.district_area,
                left_on="district",
                right_on="Dist_Name",
                how="left",
                suffixes=("", "_area"),
            )

        if state:
            merged = merged[merged["state"].astype(str).str.lower() == state.strip().lower()]
        if search:
            q = search.strip().lower()
            merged = merged[
                merged["district"].astype(str).str.lower().str.contains(q, na=False)
                | merged["state"].astype(str).str.lower().str.contains(q, na=False)
            ]

        merged = merged.sort_values("dfsi", ascending=False).head(limit)
        records = []
        for _, row in merged.iterrows():
            records.append(
                {
                    "district": str(row.get("district", "")),
                    "state": str(row.get("state", "")),
                    "dfsi": round(float(row["dfsi"]), 3) if pd.notna(row.get("dfsi")) else None,
                    "human_fatality": int(row["Human_fatality"]) if pd.notna(row.get("Human_fatality")) else None,
                    "human_injured": int(row["Human_injured"]) if pd.notna(row.get("Human_injured")) else None,
                    "population": int(row["Population"]) if pd.notna(row.get("Population")) else None,
                    "mean_flood_duration_days": round(float(row["Mean_Flood_Duration"]), 2)
                    if pd.notna(row.get("Mean_Flood_Duration"))
                    else None,
                    "corrected_percent_flooded_area": round(float(row["Corrected_Percent_Flooded_Area"]), 2)
                    if pd.notna(row.get("Corrected_Percent_Flooded_Area"))
                    else None,
                    "provenance": "HISTORICAL_RISK",
                }
            )
        return records

    def query_events(
        self,
        state: str | None = None,
        year_from: int | None = None,
        year_to: int | None = None,
        limit: int = 100,
    ) -> list[dict[str, Any]]:
        ev = self.events.copy()
        if state:
            ev = ev[ev["State"].astype(str).str.lower().str.contains(state.strip().lower(), na=False)]
        if year_from is not None:
            ev = ev[ev["year"] >= year_from]
        if year_to is not None:
            ev = ev[ev["year"] <= year_to]

        ev = ev.sort_values("start_dt", ascending=False).head(limit)
        out = []
        for _, r in ev.iterrows():
            out.append(
                {
                    "uei": str(r.get("UEI", "")),
                    "start_date": str(r.get("Start Date", "")),
                    "end_date": str(r.get("End Date", "")),
                    "duration_days": float(r["Duration(Days)"]) if pd.notna(r.get("Duration(Days)")) else None,
                    "main_cause": str(r.get("Main Cause", "")) if pd.notna(r.get("Main Cause")) else None,
                    "state": str(r.get("State", "")) if pd.notna(r.get("State")) else None,
                    "districts": str(r.get("Districts", "")) if pd.notna(r.get("Districts")) else None,
                    "latitude": float(r["Latitude"]) if pd.notna(r.get("Latitude")) else None,
                    "longitude": float(r["Longitude"]) if pd.notna(r.get("Longitude")) else None,
                    "severity": str(r.get("Severity", "")) if pd.notna(r.get("Severity")) else None,
                    "human_fatality": int(r["Human fatality"]) if pd.notna(r.get("Human fatality")) else None,
                    "provenance": "HISTORICAL_RISK",
                }
            )
        return out
