import json
import os

import pandas as pd
import streamlit as st

import pipeline

st.set_page_config(page_title="Data Quality Pipeline", page_icon="🛡️", layout="wide")

# Build all layers on first start (e.g. on Streamlit Cloud) if outputs are missing.
gold_file = os.path.join(pipeline.GOLD_PATH, "analytics_summary.parquet")
if not (os.path.exists(gold_file) and os.path.exists(pipeline.REPORT_PATH)):
    pipeline.run()


@st.cache_data
def load():
    gold = pd.read_parquet(gold_file)
    quarantine = pd.read_parquet(
        os.path.join(pipeline.QUARANTINE_PATH, "quarantine_records.parquet")
    )
    with open(pipeline.REPORT_PATH) as f:
        report = json.load(f)
    return gold, quarantine, report


df, quarantine, report = load()

st.title("🛡️ Data Quality Pipeline with Quarantine Layer")
st.markdown(
    "Synthetic e-commerce transactions with a seeded share of defects, routed "
    "through Bronze → Silver / Quarantine → Gold. Personal portfolio project."
)

# ---- Data quality ----
st.subheader("📊 Data quality")
c1, c2, c3, c4 = st.columns(4)
c1.metric("Bronze records", f"{report['total_records']:,}")
c2.metric("Passed to Silver", f"{report['silver_records']:,}")
c3.metric(
    "Quarantined",
    f"{report['quarantined_records']:,}",
    f"{report['quarantine_pct']}% of input",
    delta_color="off",
)
if report["healthy"]:
    c4.metric("Run status", "🟢 Within threshold",
              f"limit {report['alert_threshold_pct']}%", delta_color="off")
else:
    c4.metric("Run status", "🔴 Above threshold",
              f"limit {report['alert_threshold_pct']}%", delta_color="off")

left, right = st.columns(2)
with left:
    st.markdown("**Quarantined rows by failed rule**")
    st.bar_chart(pd.Series(report["by_rule"], name="rows"))
with right:
    st.markdown("**Sample of quarantined rows**")
    st.dataframe(quarantine.head(50), width="stretch", height=260)

st.divider()

# ---- Business metrics (Gold) ----
st.sidebar.header("🔍 Filters")
countries = sorted(df["country"].unique())
categories = sorted(df["category"].unique())
sel_countries = st.sidebar.multiselect("Countries", countries, default=countries)
sel_categories = st.sidebar.multiselect("Categories", categories, default=categories)
filtered = df[df["country"].isin(sel_countries) & df["category"].isin(sel_categories)]

st.subheader("📈 Gold layer metrics")
k1, k2, k3 = st.columns(3)
if filtered.empty:
    st.warning("No rows match the current filters.")
else:
    weighted_avg = (
        (filtered["avg_product_price"] * filtered["total_transactions"]).sum()
        / filtered["total_transactions"].sum()
    )
    k1.metric("Revenue", f"${filtered['total_revenue'].sum():,.2f}")
    k2.metric("Transactions", f"{filtered['total_transactions'].sum():,}")
    k3.metric("Avg product price", f"${weighted_avg:,.2f}")

    g1, g2 = st.columns(2)
    with g1:
        st.markdown("**Revenue by category**")
        st.bar_chart(filtered.groupby("category")["total_revenue"].sum())
    with g2:
        st.markdown("**Transactions by country**")
        st.bar_chart(filtered.groupby("country")["total_transactions"].sum())

    st.dataframe(filtered, width="stretch")
    st.download_button(
        "📥 Download as CSV",
        filtered.to_csv(index=False).encode("utf-8"),
        file_name="gold_layer_analytics.csv",
        mime="text/csv",
    )
