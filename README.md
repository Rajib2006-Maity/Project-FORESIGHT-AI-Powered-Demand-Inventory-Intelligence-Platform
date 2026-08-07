# RetailPulse — Project FORESIGHT
### AI-Powered Demand & Inventory Intelligence Platform

An end-to-end retail analytics platform that forecasts SKU-level demand, flags stockout/overstock
risk, scores customer churn, and segments customers — surfaced through an interactive Streamlit
dashboard.

Built on a real dataset: **357,645 transactions**, **8,000 customers**, **150 SKUs**,
Jan 2023 – Dec 2024.

---

## Quick Start

```bash
pip install -r requirements-app.txt   # lightweight — just what the app needs to run
streamlit run app/main.py
```

For the full notebook pipeline (Prophet, LSTM, XGBoost, MLflow, etc.), use
`pip install -r requirements.txt` instead. See `DEPLOYMENT.md` for hosting options — the app
only needs 6 of the ~11 data files and none of the heavy ML libraries, which makes it much
lighter to deploy than the full repo suggests.

Run this from the **project root** (not from inside `app/`) — the data-loading code uses
relative paths like `data/processed/...` that resolve against the working directory.

The app opens with 6 pages, navigable from the sidebar:

| Page | What it shows |
|---|---|
| 🏠 Overview | Platform summary and headline KPIs |
| 📈 Demand Forecasting | Per-SKU demand forecast with confidence band and promo what-if slider |
| 👥 Customer Segments | RFM-based customer clustering, PCA visualization |
| ⚠️ Churn Risk | Customer churn risk scoring and ranked at-risk list |
| 📦 Inventory Optimizer | Reorder recommendations, safety stock, and investment needed |
| 🔬 Model Monitoring | Simulated live drift/stockout/churn alerting |

---

## Project Structure

```
├── app/                        # Streamlit application
│   ├── main.py                 # Entry point, sidebar navigation/routing
│   ├── pages/                  # One module per dashboard page
│   └── utils/export_utils.py   # PDF export helper (reportlab)
│
├── data/
│   ├── raw/                    # Source tables
│   │   ├── sales_transactions.csv     (357,645 rows)
│   │   ├── customers_master.csv       (8,000 rows)
│   │   ├── products_master.csv        (150 SKUs)
│   │   ├── inventory_daily.csv        (109,650 rows)
│   │   └── churn_labels.csv           (8,000 rows)
│   └── processed/               # Feature-engineered / ML-ready tables
│       ├── master_dataset.csv         # joined sales+customer+product+profit
│       ├── sales_cleaned.csv          # deduped transactions
│       ├── timeseries_daily.csv       # per-SKU daily series with rolling/lag features
│       ├── rfm_features.csv / customer_segments.csv
│       └── inventory_recommendations.csv  # EOQ, safety stock, reorder qty per SKU
│
├── 01_eda.ipynb … 27_day.ipynb  # Full analysis pipeline: EDA → cleaning → segmentation
│                                  → Prophet/LSTM/hybrid forecasting → XGBoost churn →
│                                  inventory optimization → Optuna tuning → drift monitoring
│
├── airflow/dags/                # Scheduled retraining DAG
├── monitoring/                  # Prometheus + Grafana config, metrics API
├── k8s/deployment.yaml          # Kubernetes deployment manifest
├── tests/load/locustfile.py     # Load testing
├── Dockerfile, DEPLOYMENT.md    # Container build + Streamlit Community Cloud deploy guide
└── reports/                     # Exported charts/summaries from the notebook pipeline
```

---

## What's real vs. simulated (read this before demoing)

This app was cleaned up to run on the **actual dataset** rather than placeholder numbers.
Being upfront about what's genuinely computed vs. illustrative:

**Computed live from real data:**
- Demand forecast baseline (weekly-seasonality + moving average over real per-SKU history)
- Backtest MAPE (naive 7-day-average baseline vs. real actuals, last 14 days)
- Customer segmentation (RFM features, PCA projection, silhouette score)
- Churn risk ranking and AUC (real `ChurnRiskScore` vs. real `Churned` label)
- Inventory reorder recommendations, safety stock, and £ investment needed (real `UnitCost` × `RecommendedQty`)

**Intentionally simulated:**
- 🔬 Model Monitoring page — drift/stockout/churn *alert thresholds* re-roll each page load,
  standing in for a live production metrics stream (there's no live traffic to monitor in a
  static submission). `monitoring/metrics_api.py` and the Grafana/Prometheus config show how
  this would plug into real infrastructure.

**Known gap / natural next step:**
The notebooks (`05_prophet_baseline`, `06_lstm_forecaster`, `08_hybrid_ensemble`) train the
project's actual forecasting models and report strong offline metrics, but the trained model
artifacts aren't currently persisted to disk for the app to load — so the Forecasting page
falls back to a transparent moving-average baseline (honestly reported MAPE, not the notebook's
tuned result). The hand-off point is marked with a `# MODEL HOOK` comment in
`app/pages/forecasting.py:build_forecast()` — saving the notebook's trained Prophet/LSTM model
to `models/{sku}_prophet.pkl` and loading it there would connect the two.

---

## Bugs fixed during cleanup

1. **App-breaking import bug**: `app/main.py` imported page modules as `from app.pages import X`,
   which fails under Streamlit's actual execution model (it adds the *script's own directory* —
   `app/` — to `sys.path`, not the repo root, so `app` isn't importable from inside itself).
   Every page except Overview crashed on click. Fixed to `from pages import X` to match how
   `app/pages/inventory.py` already imported `utils` correctly.
2. **Arrow serialization crash risk** in the Monitoring page: a table column mixed floats/ints
   with a formatted percent string (`"19%"`), which breaks `pyarrow`'s dataframe conversion.
   Split into a numeric `Value` column and a separate `Display` string column.
3. **Deprecated Streamlit API**: replaced `use_container_width=True` (removed after 2025-12-31)
   with `width='stretch'` across all pages.

Verified with Streamlit's `AppTest` framework — all 6 pages render with zero exceptions.

---

## Tech Stack

Streamlit · Prophet · PyTorch Lightning · XGBoost · scikit-learn · MLflow · Evidently AI ·
Great Expectations · Plotly · Docker · Kubernetes · Airflow · Prometheus/Grafana

See `DEPLOYMENT.md` for Streamlit Community Cloud deployment steps.
