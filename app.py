import json
import numpy as np
import pandas as pd
import plotly.express as px
import streamlit as st
from sklearn.ensemble import RandomForestClassifier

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
    df = pd.DataFrame(data)
    df["temp_excess_c"] = (df["storage_temp_c"] - df["ideal_max_temp_c"]).round(2)
    return df, data

df, raw_json = load_data()

# Train lightweight ML classifier on telemetry features
@st.cache_resource
def train_risk_model(data_df):
    features = pd.get_dummies(
        data_df[["storage_temp_c", "ideal_max_temp_c", "humidity_percent", "co2_level_percent", "days_in_transit", "packaging_type", "seal_integrity"]],
        drop_first=False,
    )
    target = data_df["spoilage_risk"]
    model = RandomForestClassifier(n_estimators=80, random_state=42)
    model.fit(features, target)
    return model, list(features.columns)

rf_model, model_columns = train_risk_model(df)

# Header
st.title("📦 Smart Food Packaging & Shelf-Life Analytics System")
st.caption("Team dracarys.exe • Real-Time IoT Telemetry, Decay Modeling & Dynamic Waste Prevention")

# Sidebar Filters
st.sidebar.header("🔍 Filter Inventory")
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
kpi2.metric("Critical Spoilage Alerts", f"{critical_count}", delta="Immediate Markdown", delta_color="inverse")
kpi3.metric("Avg Remaining Shelf Life", f"{avg_remaining:.1f} Days")
kpi4.metric("At-Risk Stock Flagged Early", f"{waste_prevented_pct}%")

st.divider()

# Navigation Tabs
tab1, tab2, tab3 = st.tabs([
    "📊 Executive Analytics",
    "🚨 Spoilage Alerts & Live API",
    "🤖 ML Risk Predictor & Simulator"
])

# --- TAB 1: EXECUTIVE ANALYTICS ---
with tab1:
    col_left, col_right = st.columns(2)

    with col_left:
        st.subheader("Packaging Protection: Avg Spoilage Speed Multiplier")
        st.caption("Lower multiplier = slower spoilage & better cold-chain protection")
        pkg_perf = (
            filtered_df.groupby("packaging_type", as_index=False)["spoilage_speed_multiplier"]
            .mean()
            .round(3)
            .sort_values(by="spoilage_speed_multiplier", ascending=False)
        )
        fig_bar = px.bar(
            pkg_perf,
            x="packaging_type",
            y="spoilage_speed_multiplier",
            color="packaging_type",
            text="spoilage_speed_multiplier",
            labels={"packaging_type": "Packaging Tier", "spoilage_speed_multiplier": "Avg Decay Multiplier (x)"},
            color_discrete_map={
                "Standard Plastic": "#ef4444",
                "Vacuum Sealed": "#f59e0b",
                "MAP (Modified Atmosphere)": "#10b981",
            },
        )
        fig_bar.update_yaxes(range=[0.8, max(1.4, pkg_perf["spoilage_speed_multiplier"].max() + 0.1)] if len(pkg_perf) > 0 else [0.8, 1.5])
        fig_bar.update_layout(showlegend=False)
        st.plotly_chart(fig_bar, use_container_width=True)

    with col_right:
        st.subheader("Inventory Spoilage Risk Breakdown")
        st.caption("Distribution of tracked batches across action tiers")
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

    st.subheader("Cold-Chain Anomaly Map: Temperature Deviation vs. Remaining Shelf Life")
    fig_scatter = px.scatter(
        filtered_df,
        x="temp_excess_c",
        y="actual_remaining_days",
        color="spoilage_risk",
        symbol="packaging_type",
        hover_data=["batch_id", "food_item", "spoilage_speed_multiplier", "recommended_action"],
        labels={
            "temp_excess_c": "Temperature Above Ideal Limit (°C)",
            "actual_remaining_days": "True Remaining Shelf Life (Days)",
            "spoilage_risk": "Risk Tier",
        },
        color_discrete_map={"Safe": "#10b981", "Moderate": "#f59e0b", "Critical": "#ef4444"},
    )
    fig_scatter.add_vline(x=0, line_dash="dash", line_color="#6b7280", annotation_text="Ideal Temp Threshold")
    st.plotly_chart(fig_scatter, use_container_width=True)

# --- TAB 2: SPOILAGE ALERTS & LIVE API ---
with tab2:
    st.subheader("🚨 Actionable Spoilage Alerts & Dynamic Markdown Queue")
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

    csv_export = alerts_df[display_cols].to_csv(index=False).encode("utf-8")
    st.download_button(
        label="⬇️ Export Priority Action List (CSV)",
        data=csv_export,
        file_name="priority_spoilage_alerts.csv",
        mime="text/csv",
    )

    st.divider()
    with st.expander("🔌 View Live JSON API Response Payload (GET /api/v1/alerts)", expanded=True):
        critical_payload = [row for row in raw_json if row["spoilage_risk"] == "Critical"][:5]
        st.json({"status": "200 OK", "endpoint": "/api/v1/alerts", "total_critical": critical_count, "critical_sample": critical_payload})

# --- TAB 3: ML RISK PREDICTOR & SIMULATOR ---
with tab3:
    st.subheader("🧪 Interactive Shelf-Life & ML Risk Simulator")
    st.caption("Adjust transit conditions below to compare our deterministic decay formula against a Random Forest ML classifier.")

    sim_c1, sim_c2, sim_c3 = st.columns(3)
    with sim_c1:
        sim_base_days = st.slider("Nominal Days Remaining (Printed - Transit)", 1, 20, 7)
        sim_ideal_temp = st.number_input("Ideal Max Storage Temp (°C)", value=4.0, step=0.5)
    with sim_c2:
        sim_storage_temp = st.slider("Simulated Storage Temp (°C)", 0.0, 18.0, 7.5, step=0.5)
        sim_humidity = st.slider("Humidity (%)", 40, 100, 88)
    with sim_c3:
        sim_pkg = st.selectbox("Packaging Technology", ["Standard Plastic", "Vacuum Sealed", "MAP (Modified Atmosphere)"])
        sim_seal = st.selectbox("Seal Integrity", ["Intact", "Damaged"])

    # Deterministic Formula Calculation
    pkg_factors = {"Standard Plastic": 1.00, "Vacuum Sealed": 0.80, "MAP (Modified Atmosphere)": 0.70}
    temp_pen = (sim_storage_temp - sim_ideal_temp) * 0.25 if sim_storage_temp > sim_ideal_temp else 0.0
    hum_pen = 0.20 if sim_humidity > 90 else (0.15 if sim_humidity < 60 else 0.0)
    seal_pen = 1.00 if sim_seal == "Damaged" else 0.0

    sim_multiplier = round(1.0 + ((temp_pen + hum_pen + seal_pen) * pkg_factors[sim_pkg]), 2)
    sim_actual_days = round(max(0.2, sim_base_days / sim_multiplier), 1)

    # Random Forest ML Prediction
    input_row = pd.DataFrame([{
        "storage_temp_c": sim_storage_temp,
        "ideal_max_temp_c": sim_ideal_temp,
        "humidity_percent": sim_humidity,
        "co2_level_percent": 11.5 if sim_storage_temp > sim_ideal_temp + 2 else 6.5,
        "days_in_transit": max(1, 10 - sim_base_days),
        "packaging_type": sim_pkg,
        "seal_integrity": sim_seal,
    }])
    input_encoded = pd.get_dummies(input_row).reindex(columns=model_columns, fill_value=0)
    ml_pred = rf_model.predict(input_encoded)[0]
    ml_probs = rf_model.predict_proba(input_encoded)[0]
    ml_confidence = round(float(np.max(ml_probs)) * 100, 1)

    res1, res2, res3, res4 = st.columns(4)
    res1.metric("Spoilage Speed Multiplier", f"{sim_multiplier}x")
    res2.metric("True Remaining Shelf Life", f"{sim_actual_days} Days", delta=f"{round(sim_actual_days - sim_base_days, 1)} Days vs Printed")
    res3.metric("Random Forest ML Risk", f"{ml_pred}", delta=f"{ml_confidence}% Confidence")

    if sim_actual_days < 1.0 or sim_seal == "Damaged":
        res4.error("CRITICAL: 50% Clearance Discount / Donate")
    elif sim_actual_days <= 2.0:
        res4.error("CRITICAL: Apply 40% Dynamic Discount")
    elif sim_actual_days <= 4.0:
        res4.warning("MODERATE: 20% Discount / Reroute Nearby")
    else:
        res4.success("SAFE: Normal Retail Pricing")
