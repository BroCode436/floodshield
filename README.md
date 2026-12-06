# FloodShield AI

**AI-Powered Flood Intelligence, Satellite Segmentation & Urban Road-Risk Platform**

FloodShield AI combines multi-modal Earth Observation (Sentinel-1 SAR & Sentinel-2 Optical), historical flood records (India Flood Inventory 1967–2023), urban terrain/drainage susceptibility modeling, and crowdsourced citizen reports into a unified decision-support platform.

## Epistemic Honesty & Data Provenance
FloodShield AI **never claims accurate street-level flood prediction without sufficient local sensor/observation data**. Every signal in the UI and API is explicitly tagged with its provenance:
- `OBSERVED_FLOODING`: Satellite-derived or reference ground-truth flood extent
- `HISTORICAL_RISK`: District-level historical severity & impact from India Flood Inventory (DFSI)
- `MODEL_ESTIMATE`: Terrain, underpass, drainage, and rainfall susceptibility estimate
- `USER_REPORT`: Crowdsourced citizen waterlogging reports

## Datasets Integrated
1. **SenForFlood** (`datasets/senforflood/`): Manageable CEMS subset (12 multi-layer 512×512 @ 10m samples across `EMSN194`, `EMSR339`, `EMSR352`). Strictly split by flood event (`EMSN194`, `EMSR339` train; `EMSR352` held-out test) to prevent data leakage. Mask encoding verified against ESA WorldCover LULC=80 (`0`: background, `1`: floodwater, `2`: permanent water).
2. **India Flood Inventory (IFI-Impacts v3, 1967–2023)** (`datasets/india_flood_inventory/`): Full CSV suite from Zenodo `16994648` (`India_Flood_Inventory_v3.csv` — 6,876 events, `DFSI.csv` — 744 districts, `District_FloodImpact.csv`, `District_FloodedArea.csv`).
3. **UrbanSARFloods** (`datasets/urbansarfloods/`): Real 256×256 Sentinel-1 SAR test chips from `20210727_Weihui` (`testing_case_256`).
4. **STURM-Flood** (`datasets/sturm_flood/`): Local ingestion adapter (`STURMFloodIngestor`) ready for Zenodo `12748983` `Dataset.zip` (3.98 GB) without fabricating samples.

## Running Locally

### 1. Backend (FastAPI + PyTorch U-Net)
```bash
uvicorn backend.main:app --host 127.0.0.1 --port 8000 --reload
```

### 2. Frontend (React + Vite + Tailwind)
```bash
cd frontend
npm install
npm run dev
```
Open `http://localhost:5173`.
