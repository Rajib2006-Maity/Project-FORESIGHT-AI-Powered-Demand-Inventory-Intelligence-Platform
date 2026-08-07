
import streamlit as st
import pandas as pd
import numpy as np
import plotly.graph_objects as go

# ============================================================
# DATA LOADERS (real data, with mock fallback if files are missing)
# ============================================================

TS_PATH = "data/processed/timeseries_daily.csv"
PRODUCTS_PATH = "data/raw/products_master.csv"


@st.cache_data
def load_products():
    try:
        prod = pd.read_csv(PRODUCTS_PATH)
        return prod[["StockCode", "Description", "Category"]]
    except Exception:
        return pd.DataFrame({
            "StockCode": ["SKU10105", "SKU10114", "SKU10100", "SKU10045", "SKU10108"],
            "Description": ["Bluetooth Speaker Portable", "LED Bulb Smart", "Belt Leather Black",
                             "Casserole Dish Oval", "Product 10108"],
            "Category": ["Electronics", "Electronics", "Apparel", "Kitchenware", "General"],
        })


@st.cache_data
def load_timeseries():
    try:
        ts = pd.read_csv(TS_PATH, parse_dates=["InvoiceDate"])
        return ts
    except Exception:
        return None


def load_top_skus(products_df, ts_df):
    if ts_df is not None:
        top = (
            ts_df.groupby("StockCode")["units_sold"].sum()
            .sort_values(ascending=False)
            .head(10)
            .index.tolist()
        )
        return top
    return products_df["StockCode"].head(10).tolist()


def sku_label(products_df, sku):
    row = products_df[products_df["StockCode"] == sku]
    if len(row):
        return f"{sku} — {row.iloc[0]['Description'].title()}"
    return sku


def build_forecast(ts_df, sku, horizon):
    """
    Builds a transparent seasonal-naive + moving-average baseline forecast
    from real historical daily sales for the selected SKU.

    NOTE: notebooks 05/06/08 (Prophet / LSTM / hybrid ensemble) develop the
    production forecasting models for this project, but their trained
    artifacts are not persisted for the app to load directly. This function
    is the app-side fallback baseline and the integration point where a
    saved model (e.g. `models/{sku}_prophet.pkl`) can be loaded instead —
    see the `# MODEL HOOK` comment below.
    """
    hist = ts_df[ts_df["StockCode"] == sku].sort_values("InvoiceDate").copy()

    if hist.empty or len(hist) < 14:
        # No usable history for this SKU — return an empty, clearly-labeled frame
        dates = pd.date_range(start=pd.Timestamp.today().normalize(), periods=horizon)
        empty = pd.DataFrame({"ds": dates, "actual": np.nan, "yhat": np.nan,
                               "yhat_upper": np.nan, "yhat_lower": np.nan})
        return empty, None

    # -------- MODEL HOOK --------
    # if os.path.exists(f"models/{sku}_prophet.pkl"): load & predict with it here.
    # Falling back to a 7/30-day blended moving average with weekly seasonality below.
    # -----------------------------

    last_date = hist["InvoiceDate"].max()
    recent = hist.tail(90).copy()

    # weekly seasonality profile: avg units sold by day-of-week, normalized
    recent["dow"] = recent["InvoiceDate"].dt.dayofweek
    dow_profile = recent.groupby("dow")["units_sold"].mean()
    dow_profile = dow_profile / dow_profile.mean() if dow_profile.mean() > 0 else dow_profile * 0 + 1

    base_level = 0.5 * recent["units_sold"].tail(7).mean() + 0.5 * recent["units_sold"].tail(30).mean()
    resid_std = recent["units_sold"].tail(30).std()
    if pd.isna(resid_std):
        resid_std = recent["units_sold"].std() if recent["units_sold"].std() > 0 else 1.0

    future_dates = pd.date_range(start=last_date + pd.Timedelta(days=1), periods=horizon)
    seasonal_mult = future_dates.dayofweek.map(lambda d: dow_profile.get(d, 1.0))
    yhat = np.maximum(base_level * np.array(seasonal_mult), 0)

    forecast = pd.DataFrame({
        "ds": future_dates,
        "actual": np.nan,
        "yhat": yhat,
        "yhat_upper": yhat + 1.28 * resid_std,   # ~80% interval
        "yhat_lower": np.maximum(yhat - 1.28 * resid_std, 0),
    })

    # prepend recent actual history for chart continuity
    hist_tail = hist.tail(30)[["InvoiceDate", "units_sold"]].rename(
        columns={"InvoiceDate": "ds", "units_sold": "actual"}
    )
    hist_tail["yhat"] = np.nan
    hist_tail["yhat_upper"] = np.nan
    hist_tail["yhat_lower"] = np.nan

    full = pd.concat([hist_tail, forecast], ignore_index=True)

    # simple backtest MAPE: naive-forecast (yesterday's 7d avg) vs actual, on last 14 real days
    bt = hist.tail(21).copy()
    bt["baseline"] = bt["units_sold"].rolling(7, min_periods=1).mean().shift(1)
    bt = bt.dropna(subset=["baseline"])
    bt = bt[bt["units_sold"] > 0]
    mape = (np.abs(bt["units_sold"] - bt["baseline"]) / bt["units_sold"]).mean() * 100 if len(bt) else np.nan

    return full, mape


# ============================================================
# PAGE
# ============================================================

def render():

    st.title("📈 Demand Forecasting")
    st.caption("SKU-level demand forecasting — moving-average + weekly-seasonality baseline over real sales history")

    products = load_products()
    ts = load_timeseries()

    if ts is None:
        st.warning(
            "Could not find data/processed/timeseries_daily.csv — run notebooks 02–04 to "
            "generate it, or launch the app from the project root so relative data paths resolve."
        )

    top_skus = load_top_skus(products, ts)

    # ========================================================
    # CONTROLS
    # ========================================================

    col1, col2, col3 = st.columns(3)

    sku = col1.selectbox("Select SKU", top_skus, format_func=lambda s: sku_label(products, s))
    horizon = col2.slider("Forecast Horizon (Days)", 7, 90, 30)
    promo = col3.slider("Promo Lift (%)", -20, 50, 0, help="Apply what-if demand adjustment")

    # ========================================================
    # LOAD DATA
    # ========================================================

    if ts is not None:
        fcst, mape = build_forecast(ts, sku, horizon)
    else:
        dates = pd.date_range(start=pd.Timestamp.today().normalize(), periods=horizon)
        fcst = pd.DataFrame({"ds": dates, "actual": np.nan, "yhat": np.nan,
                              "yhat_upper": np.nan, "yhat_lower": np.nan})
        mape = None

    fcst["yhat_adj"] = fcst["yhat"] * (1 + promo / 100)

    # ========================================================
    # KPI STRIP
    # ========================================================

    k1, k2, k3 = st.columns(3)
    k1.metric("Backtest MAPE (14d)", f"{mape:.2f}%" if mape is not None and not np.isnan(mape) else "n/a")
    k2.metric("Forecast Horizon", f"{horizon} Days")
    fcst_only = fcst[fcst["yhat"].notna()]
    k3.metric("Avg Forecast Demand", f"{fcst_only['yhat'].mean():.0f} units/day" if len(fcst_only) else "n/a")

    st.divider()

    # ========================================================
    # CHART
    # ========================================================

    st.subheader("📊 Forecast Visualization")

    fig = go.Figure()

    fig.add_trace(go.Scatter(x=fcst["ds"], y=fcst["actual"], name="Historical (actual)", mode="lines"))
    fig.add_trace(go.Scatter(x=fcst["ds"], y=fcst["yhat"], name="Forecast", mode="lines"))
    fig.add_trace(go.Scatter(x=fcst["ds"], y=fcst["yhat_upper"], line=dict(width=0), showlegend=False))
    fig.add_trace(go.Scatter(x=fcst["ds"], y=fcst["yhat_lower"], fill="tonexty",
                              name="~80% Interval", line=dict(width=0)))

    if promo != 0:
        fig.add_trace(go.Scatter(x=fcst["ds"], y=fcst["yhat_adj"], name=f"What-if ({promo:+}%)",
                                  line=dict(dash="dot")))

    st.plotly_chart(fig, width='stretch')

    # ========================================================
    # METRICS
    # ========================================================

    st.subheader("📈 Forecast Metrics")

    m1, m2, m3 = st.columns(3)
    m1.metric("Recent Avg Daily Demand (30d)", f"{fcst['actual'].mean():.0f} units" if fcst['actual'].notna().any() else "n/a")
    m2.metric("Forecast Avg Daily Demand", f"{fcst_only['yhat'].mean():.0f} units" if len(fcst_only) else "n/a")
    m3.metric("Total Forecast Volume", f"{fcst_only['yhat'].sum():.0f} units" if len(fcst_only) else "n/a")

    # ========================================================
    # RAW DATA
    # ========================================================

    st.subheader("📋 Forecast Data")
    st.dataframe(fcst, width='stretch')

    # ========================================================
    # DOWNLOAD
    # ========================================================

    csv = fcst.to_csv(index=False)
    st.download_button(
        label="📥 Download Forecast CSV",
        data=csv,
        file_name=f"{sku}_forecast.csv",
        mime="text/csv",
    )
