import json
import pandas as pd
import plotly.express as px
import streamlit as st

st.set_page_config(
    page_title="Smart Food Packaging & Shelf-Life Analytics",
    page_icon="📦",
    layout="wide",
)

# Load dataset
@st.cache_data
def load_data():
    with open("api_data.json", "r", encoding="utf-8") as f:
        data = json.load(f)
    return pd.DataFrame(data), data

df, raw_json = load_data()

# Header
st.title("📦 Smart Food Packaging & Shelf-Life Analytics System")
st.caption("Dynamic shelf-life tracking, cold-chain anomaly detection, and waste-reduction alerts.")

# Sidebar Filters
st.sidebar.header("Filter Inventory")
selected_category = st.sidebar.multiselect(
    "Food Category",
    options=sorted(df["category"].unique()),
    default=sorted(df["category"].unique()),
)
selected_packaging = st.sidebar.multiselect(
    "Packaging Type",
    options=sorted(df["packaging_type"].unique()),
    default=sorted(df["packaging_type"].unique()),
)
selected_risk = st.sidebar.multiselect(
    "Spoilage Risk Tier",
    options=["Critical", "Moderate", "Safe"],
    default=["Critical", "Moderate", "Safe"],
)

filtered_df = df[
    (df["category"].isin(selected_category))
    & (df["packaging_type"].isin(selected_packaging))
    & (df["spoilage_risk"].isin(selected_risk))
]

# Top KPI Cards
total_batches = len(filtered_df)
critical_count = len(filtered_df[filtered_df["spoilage_risk"] == "Critical"])
moderate_count = len(filtered_df[filtered_df["spoilage_risk"] == "Moderate"])
avg_remaining = filtered_df["actual_remaining_days"].mean() if total_batches > 0 else 0
waste_prevented_pct = round(((critical_count + moderate_count) / total_batches) * 100, 1) if total_batches > 0 else 0

kpi1, kpi2, kpi3, kpi4 = st.columns(4)
kpi1.metric("Total Batches Tracked", f"{total_batches}")
kpi2.metric("Critical Spoilage Alerts", f"{critical_count}", delta="Immediate Action", delta_color="inverse")
kpi3.metric("Avg Remaining Shelf Life", f"{avg_remaining:.1f} Days")
kpi4.metric("At-Risk Stock Flagged Early", f"{waste_prevented_pct}%")

st.divider()

# Charts Section
col_left, col_right = st.columns(2)

with col_left:
    st.subheader("Packaging Performance: Avg Remaining Shelf Life")
    pkg_perf = (
        filtered_df.groupby("packaging_type", as_index=False)["actual_remaining_days"]
        .mean()
        .round(2)
    )
    fig_bar = px.bar(
        pkg_perf,
        x="packaging_type",
        y="actual_remaining_days",
        color="packaging_type",
        text="actual_remaining_days",
        labels={"packaging_type": "Packaging Type", "actual_remaining_days": "Avg Days Left"},
        color_discrete_sequence=["#ef4444", "#f59e0b", "#10b981"],
    )
    fig_bar.update_layout(showlegend=False)
    st.plotly_chart(fig_bar, use_container_width=True)

with col_right:
    st.subheader("Inventory Spoilage Risk Distribution")
    risk_counts = filtered_df["spoilage_risk"].value_counts().reset_index()
    risk_counts.columns = ["spoilage_risk", "count"]
    fig_pie = px.pie(
        risk_counts,
        names="spoilage_risk",
        values="count",
        hole=0.45,
        color="spoilage_risk",
        color_discrete_map={"Safe": "#10b981", "Moderate": "#f59e0b", "Critical": "#ef4444"},
    )
    st.plotly_chart(fig_pie, use_container_width=True)

st.divider()

# Actionable Spoilage Alerts Table
st.subheader("🚨 Actionable Spoilage Alerts & Dynamic Markdown Recommendations")
alerts_df = filtered_df[filtered_df["spoilage_risk"].isin(["Critical", "Moderate"])].sort_values(
    by="actual_remaining_days"
)

display_cols = [
    "batch_id",
    "food_item",
    "category",
    "packaging_type",
    "seal_integrity",
    "storage_temp_c",
    "ideal_max_temp_c",
    "spoilage_speed_multiplier",
    "actual_remaining_days",
    "spoilage_risk",
    "recommended_action",
]
st.dataframe(alerts_df[display_cols], use_container_width=True, hide_index=True)

st.divider()

# Interactive What-If Shelf-Life Simulator
st.subheader("🧪 Interactive 'What-If' Shelf-Life Simulator")
sim_c1, sim_c2, sim_c3 = st.columns(3)

with sim_c1:
    sim_base_days = st.slider("Nominal Days Remaining (Printed - Transit)", 1, 20, 7)
    sim_ideal_temp = st.number_input("Ideal Max Storage Temp (°C)", value=4.0, step=0.5)
with sim_c2:
    sim_storage_temp = st.slider("Simulated Storage Temp (°C)", 0.0, 18.0, 7.0, step=0.5)
    sim_humidity = st.slider("Humidity (%)", 40, 100, 85)
with sim_c3:
    sim_pkg = st.selectbox("Packaging Technology", ["Standard Plastic", "Vacuum Sealed", "MAP (Modified Atmosphere)"])
    sim_seal = st.selectbox("Seal Integrity", ["Intact", "Damaged"])

pkg_factors = {"Standard Plastic": 1.00, "Vacuum Sealed": 0.80, "MAP (Modified Atmosphere)": 0.70}
temp_pen = (sim_storage_temp - sim_ideal_temp) * 0.25 if sim_storage_temp > sim_ideal_temp else 0.0
hum_pen = 0.20 if sim_humidity > 90 else (0.15 if sim_humidity < 60 else 0.0)
seal_pen = 1.00 if sim_seal == "Damaged" else 0.0

sim_multiplier = round(1.0 + ((temp_pen + hum_pen + seal_pen) * pkg_factors[sim_pkg]), 2)
sim_actual_days = round(max(0.2, sim_base_days / sim_multiplier), 1)

res1, res2, res3 = st.columns(3)
res1.metric("Spoilage Speed Multiplier", f"{sim_multiplier}x")
res2.metric("True Remaining Shelf Life", f"{sim_actual_days} Days", delta=f"{round(sim_actual_days - sim_base_days, 1)} Days vs Printed")
if sim_actual_days < 1.0 or sim_seal == "Damaged":
    res3.error("CRITICAL: 50% Clearance Discount / Donate")
elif sim_actual_days <= 2.0:
    res3.error("CRITICAL: Apply 40% Dynamic Discount")
elif sim_actual_days <= 4.0:
    res3.warning("MODERATE: 20% Discount / Reroute Nearby")
else:
    res3.success("SAFE: Normal Retail Pricing")

# API Payload Inspector (for Demo Video requirement)
with st.expander("🔌 View Live JSON API Response Payload (GET /api/v1/alerts)"):
    critical_payload = [row for row in raw_json if row["spoilage_risk"] == "Critical"][:5]
    st.json({"status": "200 OK", "endpoint": "/api/v1/alerts", "critical_sample": critical_payload})
