# Deployment Guide — Project FORESIGHT

The original `DEPLOYMENT.md` in the repo cuts off mid-instruction (ends inside an unclosed code
block after step 1). This guide replaces it with complete, verified steps.

Two things worth knowing before you deploy, both verified against the actual code:

1. **The live app doesn't need the heavy ML stack.** `requirements.txt` lists 20 packages
   including `torch`, `prophet`, `pytorch-lightning`, `mlflow`, `evidently`, and
   `great-expectations` — but those are only used by the notebooks. The Streamlit app itself
   imports just `streamlit`, `pandas`, `numpy`, `plotly`, `scikit-learn`, and `reportlab`.
   A separate `requirements-app.txt` (included) has been tested end-to-end in an isolated
   virtual environment and confirmed to run all six pages with zero errors. **Use it for
   deployment** — it installs in a fraction of the time and avoids resource-limit failures on
   free-tier hosts.
2. **The app only reads 6 of the ~11 data files.** It touches `data/raw/churn_labels.csv`,
   `data/raw/customers_master.csv`, `data/raw/products_master.csv`,
   `data/processed/timeseries_daily.csv`, `data/processed/inventory_recommendations.csv`, and
   `data/processed/customer_segments.csv` — about **7.6 MB total**, versus 138 MB for the full
   `data/` folder (which also holds `sales_transactions.csv`, `master_dataset.csv`, and
   `sales_cleaned.csv` — only needed to *re-run the notebooks*, not to serve the dashboard).

---

## Option A — Streamlit Community Cloud (recommended, free, matches the repo's existing setup)

**1. Push the repository to GitHub**

```bash
cd retailpulse-main
git init                                  # skip if already a git repo
git add .
git commit -m "Project FORESIGHT — submission release"
git branch -M main
git remote add origin https://github.com/<your-username>/retailpulse-foresight.git
git push -u origin main
```

If GitHub rejects the push for size, it's almost always `data/raw/master_dataset.csv` or
`sales_cleaned.csv` — see "Trimming for deploy" below.

**2. Create the app on Streamlit Community Cloud**

- Go to https://share.streamlit.io and sign in with GitHub.
- Click **New app** → select your repo and the `main` branch.
- **Main file path:** `app/main.py`
- Under **Advanced settings → Requirements file**, point it at `requirements-app.txt`
  instead of the default `requirements.txt`.
- Click **Deploy**.

Your app will be live at a URL matching the pattern:
`https://<app-name>-<your-username>.streamlit.app`

**3. Verify**

Click through all six sidebar pages once on the live URL — this is exactly what the
`AppTest`-based checks did locally, and it's the fastest way to confirm the deployed
environment matches what was tested.

**4. Auto-redeploy**

Every push to `main` triggers an automatic redeploy — no extra CI config needed for this path.

---

## Option B — Docker (for the k8s manifest already in the repo, or any container host)

The repo includes a `Dockerfile` and `k8s/deployment.yaml`. To build and run locally:

```bash
docker build -t retailpulse-foresight .
docker run -p 8501:8501 retailpulse-foresight
```

Then open `http://localhost:8501`. If you hit a slow build or a resource-constrained CI runner,
edit the `Dockerfile`'s `pip install` line to use `requirements-app.txt` for the same reason as
Option A — the image will be dramatically smaller and faster to build without `torch`/`prophet`.

To deploy the built image to Kubernetes, `k8s/deployment.yaml` is already set up — apply it with:

```bash
kubectl apply -f k8s/deployment.yaml
```

---

## Option C — Render / Railway / Fly.io (alternative free/low-cost hosts)

All three auto-detect a `Dockerfile` or a `requirements.txt` + start command. If deploying this
way:

- **Start command:** `streamlit run app/main.py --server.port $PORT --server.address 0.0.0.0`
- **Requirements file:** point the build at `requirements-app.txt`.

---

## Trimming the repo for deployment (optional, if you hit size/time limits)

Since the app only reads the 6 files listed above, a deploy-only branch can drop the rest:

```bash
git checkout -b deploy-lite
git rm data/raw/sales_transactions.csv data/raw/inventory_daily.csv \
       data/processed/sales_cleaned.csv data/processed/master_dataset.csv \
       data/processed/rfm_features.csv
git commit -m "Trim notebook-only data files for lightweight deployment"
git push origin deploy-lite
```

Then point Streamlit Community Cloud at the `deploy-lite` branch instead of `main`. Keep `main`
intact with the full dataset for anyone who wants to re-run the notebooks.

---

## Post-deploy checklist

- [ ] All 6 sidebar pages load without an error banner
- [ ] Forecasting page's SKU dropdown is populated (confirms `timeseries_daily.csv` loaded)
- [ ] Inventory page's "Download PDF" button produces a file (confirms `reportlab` installed)
- [ ] Note the live URL — needed for the "Live Deployment" submission item and the demo video
