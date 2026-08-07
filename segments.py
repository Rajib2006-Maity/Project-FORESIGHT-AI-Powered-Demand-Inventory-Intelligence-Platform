
import streamlit as st
import pandas as pd
import numpy as np
import plotly.express as px

from sklearn.decomposition import PCA

SEGMENTS_PATH = "data/processed/customer_segments.csv"

# ============================================================
# LOAD REAL SEGMENT DATA (mock fallback if file is missing)
# ============================================================

@st.cache_data
def load_segments():
    try:
        df = pd.read_csv(SEGMENTS_PATH)
        df = df.rename(columns={"Persona": "Segment"})
        return df
    except Exception:
        np.random.seed(42)
        n = 300
        return pd.DataFrame({
            "Recency": np.random.randint(1, 200, n),
            "Frequency": np.random.randint(1, 50, n),
            "Monetary": np.random.randint(100, 5000, n),
            "Segment": np.random.choice(
                ["Champions", "Loyal", "At Risk", "Potential", "Hibernating", "New"], n
            ),
        })


def compute_silhouette(df):
    try:
        from sklearn.metrics import silhouette_score
        features = df[["Recency", "Frequency", "Monetary"]].dropna()
        labels = df.loc[features.index, "Segment_KMeans"] if "Segment_KMeans" in df.columns else None
        if labels is None or labels.nunique() < 2 or len(features) < 10:
            return None
        # sample for speed on large customer bases
        if len(features) > 2000:
            sample_idx = features.sample(2000, random_state=42).index
            features = features.loc[sample_idx]
            labels = labels.loc[sample_idx]
        return silhouette_score(features, labels)
    except Exception:
        return None


# ============================================================
# PAGE
# ============================================================

def render():

    st.title("👥 Customer Segmentation")
    st.caption("K-Means / RFM customer clustering with PCA visualization")

    df = load_segments()
    silhouette = compute_silhouette(df)

    # ========================================================
    # KPI STRIP
    # ========================================================

    k1, k2, k3 = st.columns(3)
    k1.metric("Total Customers", f"{len(df):,}")
    k2.metric("Segments", df["Segment"].nunique())
    k3.metric("Silhouette Score", f"{silhouette:.2f}" if silhouette is not None else "n/a")

    st.divider()

    # ========================================================
    # PCA (computed live on real RFM features)
    # ========================================================

    features = df[["Recency", "Frequency", "Monetary"]].fillna(0)
    pca = PCA(n_components=2)
    comps = pca.fit_transform(features)
    df = df.copy()
    df["PCA1"] = comps[:, 0]
    df["PCA2"] = comps[:, 1]

    # sample for chart responsiveness if the base is large
    plot_df = df.sample(min(len(df), 3000), random_state=42) if len(df) > 3000 else df

    # ========================================================
    # PLOT
    # ========================================================

    st.subheader("📊 Customer Segment Visualization")

    fig = px.scatter(
        plot_df,
        x="PCA1",
        y="PCA2",
        color="Segment",
        title="Customer Segments (PCA Projection)",
        hover_data=[c for c in ["Recency", "Frequency", "Monetary", "AOV"] if c in plot_df.columns],
    )
    st.plotly_chart(fig, width='stretch')

    # ========================================================
    # KPI TABLE
    # ========================================================

    st.subheader("📋 Segment KPI Summary")

    agg_cols = {c: "mean" for c in ["Recency", "Frequency", "Monetary", "AOV"] if c in df.columns}
    summary = df.groupby("Segment").agg(agg_cols).round(2)
    summary["CustomerCount"] = df.groupby("Segment").size()
    st.dataframe(summary, width='stretch')
