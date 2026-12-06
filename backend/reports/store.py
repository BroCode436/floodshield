"""JSON-persisted crowdsourced flood reporting and emergency priority queue."""

from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


DEFAULT_SEED_REPORTS = [
    {
        "id": "rep-seed-001",
        "locality": "Bellandur",
        "segment_id": "seg_hsr_bel",
        "road_name": "ORR - Agara to Bellandur",
        "water_depth_cm": 45,
        "severity": "severe",
        "description": "Knee-deep waterlogging near Ecospace service road; two-wheelers stalled.",
        "reporter_type": "Citizen",
        "upvotes": 7,
        "timestamp": "2026-11-28T18:30:00Z",
        "provenance": "USER_REPORT",
    },
    {
        "id": "rep-seed-002",
        "locality": "Silk Board / Madiwala",
        "segment_id": "seg_kor_silk",
        "road_name": "Hosur Rd - Silk Board",
        "water_depth_cm": 35,
        "severity": "severe",
        "description": "Underpass approach accumulating runoff; single-lane movement.",
        "reporter_type": "Traffic Volunteer",
        "upvotes": 5,
        "timestamp": "2026-11-28T19:05:00Z",
        "provenance": "USER_REPORT",
    },
    {
        "id": "rep-seed-003",
        "locality": "Ejipura",
        "segment_id": "seg_dom_eji",
        "road_name": "Inner Ring Rd - Ejipura",
        "water_depth_cm": 22,
        "severity": "moderate",
        "description": "Drainage overflow near signal, slow traffic.",
        "reporter_type": "Citizen",
        "upvotes": 3,
        "timestamp": "2026-11-28T19:20:00Z",
        "provenance": "USER_REPORT",
    },
]


class ReportStore:
    """Stores citizen flood reports and computes emergency response priority."""

    def __init__(self, store_path: str | Path = "data/reports.json") -> None:
        self.store_path = Path(store_path)
        self.store_path.parent.mkdir(parents=True, exist_ok=True)
        if not self.store_path.exists():
            self._write(DEFAULT_SEED_REPORTS)

    def _read(self) -> list[dict[str, Any]]:
        try:
            with open(self.store_path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return list(DEFAULT_SEED_REPORTS)

    def _write(self, items: list[dict[str, Any]]) -> None:
        with open(self.store_path, "w", encoding="utf-8") as f:
            json.dump(items, f, indent=2)

    def list_reports(self) -> list[dict[str, Any]]:
        items = self._read()
        return sorted(items, key=lambda x: x.get("timestamp", ""), reverse=True)

    def add_report(
        self,
        locality: str,
        segment_id: str,
        road_name: str,
        water_depth_cm: int,
        severity: str,
        description: str,
        reporter_type: str = "Citizen",
    ) -> dict[str, Any]:
        items = self._read()
        report = {
            "id": f"rep-{uuid.uuid4().hex[:8]}",
            "locality": locality,
            "segment_id": segment_id,
            "road_name": road_name,
            "water_depth_cm": int(water_depth_cm),
            "severity": severity.lower(),
            "description": description.strip(),
            "reporter_type": reporter_type,
            "upvotes": 1,
            "timestamp": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "provenance": "USER_REPORT",
        }
        items.append(report)
        self._write(items)
        return report

    def upvote_report(self, report_id: str) -> dict[str, Any] | None:
        items = self._read()
        for item in items:
            if item["id"] == report_id:
                item["upvotes"] = int(item.get("upvotes", 1)) + 1
                self._write(items)
                return item
        return None

    def compute_emergency_priorities(
        self,
        network_state: dict[str, Any],
    ) -> list[dict[str, Any]]:
        """Rank road segments/localities for emergency dispatch."""
        reports = self._read()
        reports_by_seg: dict[str, list[dict[str, Any]]] = {}
        for r in reports:
            reports_by_seg.setdefault(r.get("segment_id", ""), []).append(r)

        node_lookup = {n["id"]: n for n in network_state.get("nodes", [])}
        queue = []
        for seg in network_state.get("segments", []):
            seg_reps = reports_by_seg.get(seg["id"], [])
            corroboration = sum(r.get("upvotes", 1) for r in seg_reps)
            max_depth = max((r.get("water_depth_cm", 0) for r in seg_reps), default=0)

            crit_bonus = 0.25 if seg["road_class"] == "hospital_corridor" else (0.15 if seg["is_underpass"] else 0.05)
            pop_u = node_lookup.get(seg["u"], {}).get("population_density", 18000)
            pop_v = node_lookup.get(seg["v"], {}).get("population_density", 18000)
            pop_factor = min(1.0, ((pop_u + pop_v) / 2.0) / 26000.0)

            urgency = (
                0.45 * seg["composite_risk"]
                + 0.20 * min(1.0, corroboration / 10.0)
                + 0.15 * min(1.0, max_depth / 60.0)
                + 0.10 * pop_factor
                + crit_bonus
            )
            urgency_score = round(min(100.0, urgency * 100.0), 1)
            if urgency_score >= 45 or seg_reps:
                queue.append(
                    {
                        "segment_id": seg["id"],
                        "road_name": seg["name"],
                        "locality": node_lookup.get(seg["v"], {}).get("locality", "Urban Corridor"),
                        "urgency_score": urgency_score,
                        "priority_tier": "P1_CRITICAL" if urgency_score >= 70 else ("P2_HIGH" if urgency_score >= 52 else "P3_MONITOR"),
                        "composite_risk": seg["composite_risk"],
                        "road_class": seg["road_class"],
                        "is_underpass": seg["is_underpass"],
                        "corroborating_reports": len(seg_reps),
                        "total_upvotes": corroboration,
                        "max_reported_depth_cm": max_depth,
                        "provenance": seg["provenance"],
                        "recommended_action": (
                            "Deploy pump unit & barricade underpass"
                            if seg["is_underpass"] and urgency_score >= 65
                            else "Dispatch traffic diversion & drainage inspection"
                        ),
                    }
                )
        return sorted(queue, key=lambda x: x["urgency_score"], reverse=True)
