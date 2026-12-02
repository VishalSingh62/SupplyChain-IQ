# SupplyChain IQ — AI-Powered Supply Chain Optimization Platform

**SupplyChain IQ** is an enterprise-grade AI Logistics Control Tower that unifies **Machine Learning demand forecasting**, **inventory shortage prediction**, **SciPy replenishment optimization**, **shipment delay risk prediction**, **SHAP Explainable AI**, and an **interactive Leaflet logistics control map** on top of a **FastAPI + MySQL** backend and a **React + TypeScript + Tailwind CSS** executive UI.

---

## Key Features

- **Executive Control Tower Dashboard**: Real-time KPIs (Total Revenue, Total Orders, Inventory Value, Active Shipments, On-Time Delivery Rate, Predicted Stockouts, Average Delivery Time, Demand Forecast Accuracy) paired with 10 dynamic charts, alerts, and AI insights.
- **Multi-Model Demand Forecasting (7D / 30D / 90D)**: Chronological train/test benchmarking across **Prophet**, **XGBoost Regressor**, **HistGradientBoosting Regressor**, and **Sequential Neural MLP** with 90% confidence intervals and interactive filters (Product, Category, Warehouse, Horizon).
- **Inventory Intelligence & Shortage Prediction**: **XGBoost** & **Random Forest** classification scoring stockout probability, estimated stockout dates, ABC Pareto classification, turnover ratios, and excess inventory detection.
- **AI Replenishment & What-If Simulator**: **SciPy** continuous cost optimization (`minimize_scalar`) computing Safety Stock, Reorder Point (ROP), Economic Order Quantity (EOQ), holding vs. shortage cost curves, and live demand/lead-time shock simulations.
- **Interactive Shipment Tracking Map**: **Leaflet + OpenStreetMap** control map displaying global warehouse hubs, origin-destination lanes, at-risk/delayed shipments, and filters for status, carrier, region, and risk level.
- **Delivery Delay Predictor**: Compares **XGBoost Classifier**, **Random Forest Classifier**, and **Logistic Regression** to predict transit delay probability and expected delivery duration.
- **Explainable AI (SHAP)**: Global feature importance and per-prediction local SHAP contributions translated into plain-English business narratives.
- **Reports, Custom CSV Ingestion & RBAC**: JWT authentication with `Admin` and `Analyst` roles, downloadable ReportLab PDF executive briefs, CSV exports, custom M5/DataCo CSV dataset uploads, Dark/Light mode toggle, and real-time alert notifications.

---

## Screenshots

> Add UI screenshots in `docs/screenshots/` after running locally:
> - **Executive Control Tower** (`docs/screenshots/executive-dashboard.png`) — 8 live KPIs, demand forecast comparison, risk gauge, warehouse scorecards, and AI insights.
> - **Demand Forecasting & SHAP** (`docs/screenshots/demand-forecasting.png`) — 7/30/90-day projections with 90% confidence bands and SHAP feature attributions.
> - **Global Shipment Control Map** (`docs/screenshots/shipment-map.png`) — Leaflet OpenStreetMap routes with carrier & delay-risk filtering.
> - **AI Replenishment Simulator** (`docs/screenshots/replenishment-simulator.png`) — Interactive demand-shock sliders and SciPy EOQ cost curve.

---

## Technology Stack

| Layer | Technologies |
| :--- | :--- |
| **Frontend** | React 18, TypeScript, Tailwind CSS, Vite, Recharts, Framer Motion, Lucide React, React Router, Leaflet |
| **Backend** | Python 3.13, FastAPI, Uvicorn, Pydantic v2, SQLAlchemy 2.0, Alembic, PyMySQL, python-jose (JWT), passlib/bcrypt, ReportLab |
| **Machine Learning & OR** | XGBoost, Prophet, Scikit-Learn (`HistGradientBoosting`, `RandomForest`, `MLPRegressor`, `LogisticRegression`), SciPy (`optimize`, `stats`), SHAP, Pandas, NumPy, Joblib |
| **Database** | MySQL 8.0 (`utf8mb4`) |
| **Testing** | Pytest, FastAPI TestClient / HTTPX, Vitest, React Testing Library |

---

## System Architecture

```mermaid
flowchart LR
    UI["React + TypeScript Control Tower (:5173)"] -->|REST + JWT| API["FastAPI Backend (:8000)"]
    API --> ORM["SQLAlchemy + Alembic"]
    ORM --> DB[("MySQL 8.0: supplychain_iq")]
    API --> ML["ML & Optimization Engine"]
    ML --> A1["Demand Forecaster (Prophet / XGBoost / HistGB / MLP)"]
    ML --> A2["Inventory Classifier (XGBoost / Random Forest)"]
    ML --> A3["Delivery Delay Classifier (XGBoost / RF / LogReg)"]
    ML --> A4["SciPy EOQ & ROP Optimizer"]
    ML --> XAI["SHAP Tree & Linear Explainers"]
    ML <--> ART["Saved .joblib Artifacts"]
```

---

## Machine Learning Algorithms & Evaluation Results

All models are trained using dedicated dataset-specific preprocessing pipelines (`m5_pipeline.py`, `dataco_pipeline.py`, `inventory_pipeline.py`) and evaluated on chronological holdout splits. Pre-trained `.joblib` artifacts are saved in `backend/artifacts/`.

### Demand Forecasting (Regression Metrics)

| Model | Algorithm | MAE | RMSE | MAPE | Status |
| :--- | :--- | :---: | :---: | :---: | :--- |
| **Demand Forecaster - Prophet** | `Prophet` | **0.406** | **0.789** | **3.93%** | **Champion (Selected)** |
| Demand Forecaster - HistGB | `HistGradientBoosting Regressor` | 1.391 | 1.839 | 22.96% | Benchmarked |
| Demand Forecaster - XGBoost | `XGBoost Regressor` | 1.403 | 1.855 | 23.16% | Benchmarked |
| Demand Forecaster - Sequential MLP | `Sequential Neural MLP` | 1.485 | 1.932 | 26.60% | Benchmarked |

### Inventory Shortage & Delivery Delay (Classification Metrics)

| Model | Algorithm | F1 Score | ROC-AUC | Status |
| :--- | :--- | :---: | :---: | :--- |
| **Inventory Shortage - Random Forest** | `Random Forest Classifier` | **0.9346** | **0.9898** | **Champion (Selected)** |
| Inventory Shortage - XGBoost | `XGBoost Classifier` | 0.9259 | 0.9930 | Benchmarked |
| **Delivery Delay - Logistic Regression** | `Logistic Regression` | **0.5919** | **0.7014** | **Champion (Selected)** |
| Delivery Delay - Random Forest | `Random Forest Classifier` | 0.5877 | 0.6915 | Benchmarked |
| Delivery Delay - XGBoost | `XGBoost Classifier` | 0.5566 | 0.6655 | Benchmarked |

> **Data Provenance Note**: Synthetic demonstration datasets (`m5_synthetic_demand.csv`, `dataco_synthetic_shipments.csv`) are clearly labeled `"Synthetic Demonstration Dataset"` across the API and UI until custom Kaggle M5 or DataCo CSVs are uploaded via `/api/datasets/upload`.

---

## SHAP Explainability

SupplyChain IQ integrates `shap.TreeExplainer` and `shap.LinearExplainer` across demand forecasting, inventory stockout prediction, and shipment delay prediction:
- **Global Feature Importance**: Ranked `mean(|SHAP|)` contributions across lag features, promotional flags, days of supply, supplier lead-time exposure, warehouse processing hours, and shipping mode.
- **Local Prediction Explanations**: Clicking any inventory SKU, demand forecast, or simulated shipment renders per-feature positive/negative SHAP bars paired with plain-language executive explanations.

---

## Database Architecture (MySQL 8.0)

Managed via SQLAlchemy ORM and Alembic migrations (`backend/alembic/versions/001_initial_schema.py`):
- **Core Entities**: `users`, `categories`, `suppliers`, `warehouses`, `products`
- **Operations & Telemetry**: `inventory`, `orders`, `order_items`, `shipments`
- **Predictive ML & Governance**: `demand_history`, `demand_forecasts`, `replenishment_recommendations`, `model_performance`, `notifications`, `system_settings`

---

## Local Installation & Startup

### 1. Create MySQL Database
```sql
CREATE DATABASE IF NOT EXISTS supplychain_iq CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
```

### 2. Backend Setup
```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env
# Edit backend/.env with your MYSQL_USER, MYSQL_PASSWORD, and a strong JWT_SECRET_KEY
alembic upgrade head
uvicorn app.main:app --reload --port 8000
```
On startup, FastAPI verifies the schema, seeds initial reference & demonstration data if empty, loads/trains ML `.joblib` artifacts, and exposes interactive Swagger documentation at `http://127.0.0.1:8000/docs`.

### 3. React Frontend Setup
```powershell
cd frontend
copy .env.example .env
npm install
npm run dev
```
Open `http://localhost:5173`.

### 4. Streamlit Control Tower Setup (Alternative / Companion UI)
The Streamlit application ([streamlit_app.py](streamlit_app.py)) consumes the live FastAPI endpoints directly without duplicating ML logic.

```powershell
python -m venv .venv-streamlit
.\.venv-streamlit\Scripts\Activate.ps1
pip install -r requirements-streamlit.txt
copy .streamlit\secrets.toml.example .streamlit\secrets.toml
# Set API_BASE_URL in .streamlit/secrets.toml (defaults to http://127.0.0.1:8000)
streamlit run streamlit_app.py
```
Open `http://localhost:8501`.

Demo accounts seeded automatically:
- **Admin**: `admin@supplychainiq.ai` / `Admin@1234`
- **Analyst**: `analyst@supplychainiq.ai` / `Analyst@1234`

---

## API Documentation

Interactive OpenAPI/Swagger UI is available at `/docs` and ReDoc at `/redoc`. Core endpoints:

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `POST` | `/api/auth/login` & `/api/auth/register` | JWT authentication & Analyst registration |
| `GET` | `/api/dashboard/summary` | 8 live KPIs & 10 executive dashboard series |
| `GET` | `/api/demand/forecast` | Multi-horizon (7/30/90D) forecast + SHAP drivers |
| `POST` | `/api/demand/train` | Retrain demand forecasting models (Admin) |
| `GET` | `/api/inventory/overview` | Paginated inventory risk & ABC classification |
| `POST` | `/api/inventory/predict` | Retrain/score inventory & return local SHAP |
| `POST` | `/api/replenishment/optimize` | SciPy EOQ, ROP, Safety Stock & scenario simulation |
| `GET` | `/api/shipments` | Paginated shipments, warehouse coordinates & map filters |
| `POST` | `/api/shipments/predict-delay` | ML delay probability & SHAP contributing factors |
| `GET` | `/api/analytics/warehouse` & `/api/analytics/risk` | Hub scorecards, supplier reliability & risk index |
| `GET` | `/api/ai/insights` | Synthesized AI business recommendations & global SHAP |
| `POST` | `/api/datasets/upload` | Ingest custom M5/DataCo CSVs & optionally retrain |
| `GET` | `/api/models/performance` | Regression & classification validation benchmarks |
| `GET` | `/api/reports/export/csv` & `/api/reports/export/pdf` | Downloadable CSV registers & PDF executive brief |

---

## Testing

```powershell
# Backend tests (ML pipelines, SHAP, SciPy optimization, Alembic schema, API & RBAC)
cd backend
pytest -v

# Frontend build & component tests
cd frontend
npm run build
npm test
```

---

## Deployment

- **Backend + Free PostgreSQL + Streamlit (Render 1-Click Blueprint via [render.yaml](render.yaml))**:
  1. Open `https://render.com/deploy?repo=https://github.com/VishalSingh62/SupplyChain-IQ`.
  2. Render automatically provisions **Free PostgreSQL (`supplychain-iq-db`)**, **FastAPI (`supplychain-iq-api`)**, and **Streamlit (`supplychain-iq-streamlit`)** and wires `DATABASE_URL`, `JWT_SECRET_KEY`, `CORS_ORIGINS`, and `API_BASE_URL` automatically.
  3. Build & start commands:
     - API Build: `pip install --upgrade pip && pip install -r requirements.txt`
     - API Start: `alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port $PORT` (health check `/api/health`)
     - Streamlit Build: `pip install --upgrade pip && pip install -r requirements-streamlit.txt`
     - Streamlit Start: `streamlit run streamlit_app.py --server.port $PORT --server.address 0.0.0.0` (health check `/_stcore/health`)
- **Streamlit UI (Alternative: Streamlit Community Cloud)**:
  1. Go to [share.streamlit.io](https://share.streamlit.io) → **New app**.
  2. Select Repository: `VishalSingh62/SupplyChain-IQ`, Branch: `main`, Main file path: `streamlit_app.py`.
  3. Under **Advanced settings → Secrets**, add:
     ```toml
     API_BASE_URL = "https://supplychain-iq-api.onrender.com"
     ```
- **React Frontend (Vercel)**: Deploy `frontend/` with `VITE_API_BASE_URL` pointing to your Render backend URL (`frontend/vercel.json` handles SPA routing).
- **Databases Supported**: PostgreSQL (default on Render free tier) or MySQL 8.0 (local & hosted MySQL via `mysql://` or `mysql+pymysql://`).
