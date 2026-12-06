"""Urban Road-Risk & Safe Routing Engine for FloodShield AI.

Clearly separates:
- HISTORICAL_RISK: District-level historical flood severity from India Flood Inventory (IFI-Impacts v3)
- MODEL_ESTIMATE: Terrain/underpass/drainage + rainfall susceptibility estimate (NOT street-level ground truth)
- OBSERVED_FLOODING: Satellite/sensor-observed flood extent when available
- USER_REPORT: Crowdsourced citizen waterlogging reports
"""

from __future__ import annotations

import math
from dataclasses import dataclass, asdict
from typing import Any

import networkx as nx


@dataclass
class RoadNode:
    id: str
    name: str
    lat: float
    lon: float
    elevation_m: float
    locality: str
    population_density: int  # approx per sq km for emergency prioritization


@dataclass
class RoadSegment:
    id: str
    name: str
    u: str
    v: str
    length_km: float
    base_time_min: float
    is_underpass: bool
    drainage_capacity: float  # 0.0 (poor) to 1.0 (good)
    road_class: str  # arterial, underpass, collector, hospital_corridor
    historical_waterlogging_freq: float  # 0.0 to 1.0 prior


def _build_bengaluru_network() -> tuple[dict[str, RoadNode], list[RoadSegment]]:
    nodes = {
        "majestic": RoadNode("majestic", "Majestic / Kempegowda Bus Station", 12.9767, 77.5713, 912.0, "Central Bengaluru", 24000),
        "mg_road": RoadNode("mg_road", "MG Road / Trinity", 12.9756, 77.6066, 918.0, "CBD", 18000),
        "indiranagar": RoadNode("indiranagar", "Indiranagar 100ft Rd", 12.9784, 77.6408, 905.0, "Indiranagar", 19500),
        "domlur": RoadNode("domlur", "Domlur Flyover", 12.9610, 77.6387, 892.0, "Domlur", 17000),
        "koramangala": RoadNode("koramangala", "Koramangala 4th Block", 12.9352, 77.6245, 885.0, "Koramangala", 22000),
        "ejipura": RoadNode("ejipura", "Ejipura Signal", 12.9426, 77.6265, 881.0, "Ejipura", 23000),
        "silk_board": RoadNode("silk_board", "Silk Board Junction", 12.9177, 77.6238, 874.0, "Silk Board / Madiwala", 26000),
        "hsr": RoadNode("hsr", "HSR Layout 27th Main", 12.9121, 77.6446, 882.0, "HSR Layout", 20000),
        "bellandur": RoadNode("bellandur", "Bellandur / Ecospace ORR", 12.9279, 77.6762, 872.0, "Bellandur", 25000),
        "marathahalli": RoadNode("marathahalli", "Marathahalli Bridge", 12.9591, 77.6974, 884.0, "Marathahalli", 21000),
        "kr_puram": RoadNode("kr_puram", "KR Puram Hanging Bridge", 13.0012, 77.6956, 896.0, "KR Puram", 19000),
        "whitefield": RoadNode("whitefield", "Whitefield / ITPL", 12.9850, 77.7366, 902.0, "Whitefield", 18500),
        "hebbal": RoadNode("hebbal", "Hebbal Flyover", 13.0358, 77.5970, 916.0, "Hebbal", 17500),
        "jayanagar": RoadNode("jayanagar", "Jayanagar 4th Block", 12.9299, 77.5824, 908.0, "Jayanagar", 21000),
        "ecity": RoadNode("ecity", "Electronic City Phase 1", 12.8452, 77.6602, 888.0, "Electronic City", 19000),
    }

    segments = [
        RoadSegment("seg_maj_mg", "Kasturba Rd - MG Rd", "majestic", "mg_road", 4.1, 14.0, False, 0.72, "arterial", 0.15),
        RoadSegment("seg_maj_jay", "Lalbagh Rd - Jayanagar", "majestic", "jayanagar", 5.8, 18.0, False, 0.68, "hospital_corridor", 0.22),
        RoadSegment("seg_maj_heb", "Bellary Rd - Hebbal", "majestic", "hebbal", 7.6, 20.0, False, 0.64, "arterial", 0.28),
        RoadSegment("seg_mg_ind", "Old Madras Rd - Indiranagar", "mg_road", "indiranagar", 4.2, 13.0, False, 0.70, "arterial", 0.20),
        RoadSegment("seg_mg_dom", "Victoria Rd - Domlur", "mg_road", "domlur", 4.0, 12.0, False, 0.65, "collector", 0.25),
        RoadSegment("seg_ind_krp", "Old Madras Rd - KR Puram", "indiranagar", "kr_puram", 6.9, 19.0, False, 0.58, "arterial", 0.35),
        RoadSegment("seg_ind_mar", "HAL Airport Rd - Marathahalli", "indiranagar", "marathahalli", 7.2, 22.0, True, 0.42, "underpass", 0.55),
        RoadSegment("seg_dom_eji", "Inner Ring Rd - Ejipura", "domlur", "ejipura", 2.4, 9.0, False, 0.38, "collector", 0.68),
        RoadSegment("seg_dom_mar", "HAL Old Airport Rd", "domlur", "marathahalli", 6.8, 20.0, False, 0.55, "arterial", 0.38),
        RoadSegment("seg_eji_kor", "80ft Rd - Koramangala", "ejipura", "koramangala", 1.5, 6.0, False, 0.35, "collector", 0.72),
        RoadSegment("seg_kor_silk", "Hosur Rd - Silk Board", "koramangala", "silk_board", 2.6, 11.0, True, 0.28, "underpass", 0.85),
        RoadSegment("seg_jay_silk", "Bannerghatta - BTM - Silk Board", "jayanagar", "silk_board", 5.1, 16.0, False, 0.56, "hospital_corridor", 0.34),
        RoadSegment("seg_silk_hsr", "ORR - HSR Sector 1", "silk_board", "hsr", 2.7, 9.0, False, 0.45, "arterial", 0.58),
        RoadSegment("seg_hsr_bel", "ORR - Agara to Bellandur", "hsr", "bellandur", 4.3, 14.0, True, 0.24, "underpass", 0.88),
        RoadSegment("seg_bel_mar", "ORR - Bellandur to Marathahalli", "bellandur", "marathahalli", 4.8, 16.0, True, 0.30, "underpass", 0.82),
        RoadSegment("seg_mar_whf", "ITPL Main Rd - Whitefield", "marathahalli", "whitefield", 6.2, 18.0, False, 0.52, "arterial", 0.40),
        RoadSegment("seg_krp_whf", "Hoodi - Whitefield Rd", "kr_puram", "whitefield", 5.9, 17.0, False, 0.60, "arterial", 0.30),
        RoadSegment("seg_heb_krp", "ORR North - Hebbal to KR Puram", "hebbal", "kr_puram", 11.5, 24.0, False, 0.66, "arterial", 0.24),
        RoadSegment("seg_silk_ecity", "Elevated Expressway - Electronic City", "silk_board", "ecity", 9.8, 17.0, False, 0.78, "arterial", 0.14),
        RoadSegment("seg_hsr_ecity", "Haralur - Kudlu - Electronic City", "hsr", "ecity", 10.4, 25.0, False, 0.50, "collector", 0.42),
    ]
    return nodes, segments


class UrbanRoadRiskEngine:
    """Computes road-segment flood risk estimates and safe alternative routes."""

    def __init__(self, district_dfsi: float = 4.2) -> None:
        self.nodes, self.segments = _build_bengaluru_network()
        self.district_dfsi = district_dfsi
        self.graph = nx.Graph()
        for nid, node in self.nodes.items():
            self.graph.add_node(nid, **asdict(node))
        for seg in self.segments:
            self.graph.add_edge(seg.u, seg.v, segment=seg)

    def _compute_segment_risk(
        self,
        seg: RoadSegment,
        rainfall_mm_hr: float,
        user_reports_by_seg: dict[str, list[dict[str, Any]]],
        observed_flood_ratio: float = 0.0,
    ) -> dict[str, Any]:
        u_elev = self.nodes[seg.u].elevation_m
        v_elev = self.nodes[seg.v].elevation_m
        min_elev = min(u_elev, v_elev)
        # Low-lying penalty relative to city median (~895m)
        elev_factor = max(0.0, min(1.0, (905.0 - min_elev) / 35.0))
        rain_factor = max(0.0, min(1.0, rainfall_mm_hr / 80.0))
        underpass_bonus = 0.24 if seg.is_underpass else 0.0
        drainage_deficit = 1.0 - seg.drainage_capacity

        # Model-generated susceptibility estimate (explicitly marked as MODEL_ESTIMATE)
        model_risk = (
            0.35 * rain_factor
            + 0.25 * drainage_deficit * (0.4 + 0.6 * rain_factor)
            + 0.20 * elev_factor
            + 0.20 * seg.historical_waterlogging_freq
            + underpass_bonus * rain_factor
        )
        if observed_flood_ratio > 0:
            model_risk = min(1.0, model_risk + 0.35 * observed_flood_ratio)
        model_risk = round(max(0.02, min(0.99, model_risk)), 3)

        reports = user_reports_by_seg.get(seg.id, [])
        report_boost = 0.0
        if reports:
            sev_map = {"low": 0.25, "moderate": 0.55, "severe": 0.85, "impassable": 1.0}
            avg_sev = sum(sev_map.get(r.get("severity", "moderate"), 0.5) for r in reports) / len(reports)
            report_boost = min(0.4, 0.25 * avg_sev + 0.05 * len(reports))

        composite_risk = round(min(1.0, max(model_risk, model_risk * 0.7 + report_boost)), 3)

        if composite_risk >= 0.72:
            status = "HIGH_RISK"
        elif composite_risk >= 0.42:
            status = "MODERATE_RISK"
        else:
            status = "LOW_RISK"

        # Primary provenance tag
        if observed_flood_ratio >= 0.15:
            primary_provenance = "OBSERVED_FLOODING"
        elif reports:
            primary_provenance = "USER_REPORT"
        else:
            primary_provenance = "MODEL_ESTIMATE"

        return {
            "id": seg.id,
            "name": seg.name,
            "u": seg.u,
            "v": seg.v,
            "u_name": self.nodes[seg.u].name,
            "v_name": self.nodes[seg.v].name,
            "u_coords": [self.nodes[seg.u].lat, self.nodes[seg.u].lon],
            "v_coords": [self.nodes[seg.v].lat, self.nodes[seg.v].lon],
            "length_km": seg.length_km,
            "base_time_min": seg.base_time_min,
            "is_underpass": seg.is_underpass,
            "road_class": seg.road_class,
            "drainage_capacity": seg.drainage_capacity,
            "historical_waterlogging_prior": seg.historical_waterlogging_freq,
            "model_estimated_risk": model_risk,
            "composite_risk": composite_risk,
            "status": status,
            "user_reports_count": len(reports),
            "provenance": primary_provenance,
            "disclaimer": (
                "Street-level risk is a model estimate combining terrain, drainage, rainfall, "
                "and crowdsourced reports unless marked OBSERVED_FLOODING."
            ),
        }

    def get_network_state(
        self,
        rainfall_mm_hr: float = 35.0,
        user_reports: list[dict[str, Any]] | None = None,
        observed_flood_ratio: float = 0.0,
    ) -> dict[str, Any]:
        by_seg: dict[str, list[dict[str, Any]]] = {}
        for r in user_reports or []:
            sid = r.get("segment_id")
            if sid:
                by_seg.setdefault(sid, []).append(r)

        evaluated = [
            self._compute_segment_risk(seg, rainfall_mm_hr, by_seg, observed_flood_ratio)
            for seg in self.segments
        ]
        high = sum(1 for s in evaluated if s["status"] == "HIGH_RISK")
        mod = sum(1 for s in evaluated if s["status"] == "MODERATE_RISK")

        return {
            "city": "Bengaluru (Urban Flood Digital Twin)",
            "rainfall_mm_hr": rainfall_mm_hr,
            "district_dfsi_reference": self.district_dfsi,
            "nodes": [asdict(n) for n in self.nodes.values()],
            "segments": evaluated,
            "summary": {
                "total_segments": len(evaluated),
                "high_risk_segments": high,
                "moderate_risk_segments": mod,
                "low_risk_segments": len(evaluated) - high - mod,
            },
        }

    def find_routes(
        self,
        origin: str,
        destination: str,
        rainfall_mm_hr: float = 35.0,
        user_reports: list[dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        if origin not in self.nodes or destination not in self.nodes:
            raise ValueError(f"Unknown origin '{origin}' or destination '{destination}'")

        state = self.get_network_state(rainfall_mm_hr=rainfall_mm_hr, user_reports=user_reports)
        seg_lookup = {s["id"]: s for s in state["segments"]}

        # Build weighted graphs
        g_fast = nx.Graph()
        g_safe = nx.Graph()
        for s in state["segments"]:
            # Fastest route: base time + minor congestion for severe flooding
            fast_w = s["base_time_min"] * (1.0 + 0.3 * s["composite_risk"])
            # Safest route: heavily penalize high flood risk and underpasses
            risk_penalty = 45.0 * (s["composite_risk"] ** 2) + (12.0 if s["is_underpass"] and rainfall_mm_hr >= 25 else 0.0)
            safe_w = s["base_time_min"] + risk_penalty
            g_fast.add_edge(s["u"], s["v"], weight=fast_w, seg_id=s["id"])
            g_safe.add_edge(s["u"], s["v"], weight=safe_w, seg_id=s["id"])

        fast_nodes = nx.shortest_path(g_fast, origin, destination, weight="weight")
        safe_nodes = nx.shortest_path(g_safe, origin, destination, weight="weight")

        def summarize_path(node_list: list[str], label: str) -> dict[str, Any]:
            segs = []
            total_km = 0.0
            total_min = 0.0
            max_risk = 0.0
            warnings = []
            for a, b in zip(node_list[:-1], node_list[1:]):
                sid = g_fast[a][b]["seg_id"]
                s = seg_lookup[sid]
                segs.append(s)
                total_km += s["length_km"]
                total_min += s["base_time_min"] * (1.0 + 0.45 * s["composite_risk"])
                max_risk = max(max_risk, s["composite_risk"])
                if s["status"] == "HIGH_RISK":
                    warnings.append(
                        f"High flood risk on {s['name']} ({int(s['composite_risk']*100)}% est. risk, {s['provenance']})"
                    )
            avg_risk = sum(s["composite_risk"] for s in segs) / max(1, len(segs))
            return {
                "route_type": label,
                "node_ids": node_list,
                "node_names": [self.nodes[n].name for n in node_list],
                "coordinates": [[self.nodes[n].lat, self.nodes[n].lon] for n in node_list],
                "segments": segs,
                "total_distance_km": round(total_km, 2),
                "estimated_time_min": round(total_min, 1),
                "max_segment_risk": round(max_risk, 3),
                "mean_segment_risk": round(avg_risk, 3),
                "warnings": warnings,
            }

        fastest = summarize_path(fast_nodes, "fastest")
        safest = summarize_path(safe_nodes, "safest")

        return {
            "origin": origin,
            "destination": destination,
            "rainfall_mm_hr": rainfall_mm_hr,
            "routes_differ": fast_nodes != safe_nodes,
            "fastest_route": fastest,
            "safest_route": safest,
            "provenance_note": "Route safety scores use MODEL_ESTIMATE + USER_REPORT + HISTORICAL_RISK priors.",
        }
