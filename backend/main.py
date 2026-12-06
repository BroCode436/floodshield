"""FastAPI backend for FloodShield AI."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import rasterio
import torch
from fastapi import FastAPI, File, HTTPException, Query, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from backend.data_pipeline.india_flood_inventory import IndiaFloodInventoryLoader
from backend.data_pipeline.senforflood_loader import (
    SenForFloodSubsetDataset,
    inspect_senforflood,
    inspect_urbansarfloods,
    make_sar_preview,
    normalize_s1,
)
from backend.data_pipeline.sturm_flood import STURMFloodIngestor
from backend.ml.flood_unet import FloodDetectorService, MODEL_WEIGHTS_PATH
from backend.reports.store import ReportStore
from backend.routing.road_risk import UrbanRoadRiskEngine

app = FastAPI(
    title="FloodShield AI API",
    description="AI-powered flood intelligence, satellite segmentation, and urban road-risk prediction platform.",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Initialize core services
ifi_loader = IndiaFloodInventoryLoader()
sturm_ingestor = STURMFloodIngestor()
report_store = ReportStore()
road_engine = UrbanRoadRiskEngine(district_dfsi=4.2)

_detector: FloodDetectorService | None = None


def get_detector() -> FloodDetectorService:
    global _detector
    if _detector is None:
        _detector = FloodDetectorService(MODEL_WEIGHTS_PATH)
    return _detector


class FloodReportCreate(BaseModel):
    locality: str = Field(..., min_length=2, max_length=120)
    segment_id: str = Field(..., min_length=2, max_length=60)
    road_name: str = Field(..., min_length=2, max_length=160)
    water_depth_cm: int = Field(..., ge=1, le=500)
    severity: str = Field(..., pattern="^(low|moderate|severe|impassable)$")
    description: str = Field(..., min_length=3, max_length=500)
    reporter_type: str = Field(default="Citizen", max_length=60)


@app.get("/api/health")
def health() -> dict[str, Any]:
    det = get_detector()
    return {
        "status": "ok",
        "device": str(det.device),
        "weights_loaded": MODEL_WEIGHTS_PATH.exists(),
        "training_metrics": det.training_metrics,
        "ifi_available": ifi_loader.is_available(),
    }


@app.get("/api/datasets/summary")
def datasets_summary() -> dict[str, Any]:
    ifi_stats = ifi_loader.get_statistics() if ifi_loader.is_available() else {"available_locally": False}
    sen_stats = inspect_senforflood()
    urban_stats = inspect_urbansarfloods()
    sturm_stats = sturm_ingestor.status()
    return {
        "india_flood_inventory": ifi_stats,
        "senforflood": sen_stats,
        "urbansarfloods": urban_stats,
        "sturm_flood": sturm_stats,
    }


@app.get("/api/ifi/districts")
def get_ifi_districts(
    state: str | None = None,
    search: str | None = None,
    limit: int = Query(default=40, ge=1, le=200),
) -> dict[str, Any]:
    return {
        "provenance": "HISTORICAL_RISK",
        "districts": ifi_loader.query_districts(state=state, search=search, limit=limit),
    }


@app.get("/api/ifi/events")
def get_ifi_events(
    state: str | None = None,
    year_from: int | None = None,
    year_to: int | None = None,
    limit: int = Query(default=60, ge=1, le=250),
) -> dict[str, Any]:
    return {
        "provenance": "HISTORICAL_RISK",
        "events": ifi_loader.query_events(state=state, year_from=year_from, year_to=year_to, limit=limit),
    }


@app.get("/api/ml/samples")
def list_ml_samples() -> dict[str, Any]:
    ds = SenForFloodSubsetDataset(patch_size=256)
    sen_samples = [
        {
            "sample_id": s["sample_id"],
            "event_id": s["event_id"],
            "split": "held_out_test" if s["event_id"] == "EMSR352" else "train",
            "dataset": "SenForFlood",
        }
        for s in ds.samples
    ]
    urban_info = inspect_urbansarfloods()
    return {
        "senforflood_samples": sen_samples,
        "urbansarfloods_files": urban_info.get("files", []),
        "training_metrics": get_detector().training_metrics,
    }


@app.post("/api/ml/predict/sample/{sample_id}")
def predict_senforflood_sample(sample_id: str) -> dict[str, Any]:
    try:
        return get_detector().predict_senforflood_sample(sample_id)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@app.post("/api/ml/predict/urbansar")
def predict_urbansar_chip(rel_path: str = Query(...)) -> dict[str, Any]:
    target = Path("datasets/urbansarfloods") / rel_path
    if not target.exists() or not target.is_file():
        raise HTTPException(status_code=404, detail=f"UrbanSARFloods chip not found: {rel_path}")
    content = target.read_bytes()
    res = get_detector().predict_uploaded_bytes(target.name, content)
    res["sample_meta"]["dataset"] = "UrbanSARFloods (20210727_Weihui)"
    return res


@app.post("/api/ml/predict/upload")
async def predict_uploaded_image(file: UploadFile = File(...)) -> dict[str, Any]:
    content = await file.read()
    if not content:
        raise HTTPException(status_code=400, detail="Empty file uploaded.")
    try:
        return get_detector().predict_uploaded_bytes(file.filename or "upload.tif", content)
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Failed to process image: {e}")


@app.get("/api/roads/network")
def get_road_network(
    rainfall_mm_hr: float = Query(default=35.0, ge=0.0, le=200.0),
    observed_flood_ratio: float = Query(default=0.0, ge=0.0, le=1.0),
) -> dict[str, Any]:
    reports = report_store.list_reports()
    return road_engine.get_network_state(
        rainfall_mm_hr=rainfall_mm_hr,
        user_reports=reports,
        observed_flood_ratio=observed_flood_ratio,
    )


@app.get("/api/roads/route")
def get_safe_route(
    origin: str = Query(...),
    destination: str = Query(...),
    rainfall_mm_hr: float = Query(default=35.0, ge=0.0, le=200.0),
) -> dict[str, Any]:
    reports = report_store.list_reports()
    try:
        return road_engine.find_routes(
            origin=origin,
            destination=destination,
            rainfall_mm_hr=rainfall_mm_hr,
            user_reports=reports,
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.get("/api/reports")
def list_reports() -> dict[str, Any]:
    return {"reports": report_store.list_reports()}


@app.post("/api/reports")
def create_report(payload: FloodReportCreate) -> dict[str, Any]:
    report = report_store.add_report(
        locality=payload.locality,
        segment_id=payload.segment_id,
        road_name=payload.road_name,
        water_depth_cm=payload.water_depth_cm,
        severity=payload.severity,
        description=payload.description,
        reporter_type=payload.reporter_type,
    )
    return {"report": report}


@app.post("/api/reports/{report_id}/upvote")
def upvote_report(report_id: str) -> dict[str, Any]:
    updated = report_store.upvote_report(report_id)
    if not updated:
        raise HTTPException(status_code=404, detail="Report not found")
    return {"report": updated}


@app.get("/api/emergency/priorities")
def emergency_priorities(
    rainfall_mm_hr: float = Query(default=35.0, ge=0.0, le=200.0),
) -> dict[str, Any]:
    reports = report_store.list_reports()
    net = road_engine.get_network_state(rainfall_mm_hr=rainfall_mm_hr, user_reports=reports)
    return {
        "rainfall_mm_hr": rainfall_mm_hr,
        "priorities": report_store.compute_emergency_priorities(net),
    }
