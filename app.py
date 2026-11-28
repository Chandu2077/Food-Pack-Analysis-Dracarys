import json
import numpy as np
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
    df = pd.DataFrame(data)
    df["temp_excess_c"] = (df["storage_temp_c"] - df["ideal_max_temp_c"]).round(2)
    return df, data

df, raw_json = load_data()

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

# --- NON-CLUMSY STORE MANAGER NOTIFICATION ---
if "alerts_acknowledged" not in st.session_state:
    st.session_state.alerts_acknowledged = False

critical_df = filtered_df[filtered_df["spoilage_risk"] == "Critical"].sort_values(
    by="actual_remaining_days"
)

if len(critical_df) > 0 and not st.session_state.alerts_acknowledged:
    # 1. Subtle corner toast (auto-fades without blocking charts)
    if "toast_shown" not in st.session_state:
        st.toast(
            f"🚨 Store Manager Alert: {len(critical_df)} critical batches require immediate markdown!",
            icon="📦",
        )
        st.session_state.toast_shown = True

    # 2. On-demand modal popup for urgent triage
    @st.dialog("🚨 Urgent Store Manager Action Required")
    def manager_triage_modal():
        st.write(
            f"**{len(critical_df)} batches** have breached cold-chain thresholds and require immediate clearance pricing:"
        )
        st.dataframe(
            critical_df[
                ["batch_id", "food_item", "packaging_type", "actual_remaining_days", "recommended_action"]
            ].head(6),
            use_container_width=True,
            hide_index=True,
        )
        col_m1, col_m2 = st.columns(2)
        if col_m1.button("✅ Approve Markdowns & Dismiss", type="primary", use_container_width=True):
            st.session_state.alerts_acknowledged = True
            st.rerun()
        if col_m2.button("Remind Me Later", use_container_width=True):
            st.rerun()

    alert_col1, alert_col2 = st.columns([4, 1])
    alert_col1.error(
        f"**Store Manager Notice:** {len(critical_df)} critical batches detected "
        f"(fastest expiring: **{critical_df.iloc[0]['food_item']}** in **{critical_df.iloc[0]['actual_remaining_days']} days**)."
    )
    if alert_col2.button("Review & Approve", use_container_width=True):
        manager_triage_modal()

# Top KPI Cards
total_batches = len(filtered_df)
critical_count = len(filtered_df[filtered_df["spoilage_risk"] == "Critical"])
moderate_count = len(filtered_df[filtered_df["spoilage_risk"] == "Moderate"])
avg_remaining = filtered_df["actual_remaining_days"].mean() if total_batches > 0 else 0
waste_prevented_pct = (
    round(((critical_count + moderate_count) / total_batches) * 100, 1)
    if total_batches > 0
    else 0
)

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
    "🧪 Interactive Shelf-Life Simulator",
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
        y_max = max(1.4, float(pkg_perf["spoilage_speed_multiplier"].max()) + 0.1) if len(pkg_perf) > 0 else 1.5
        fig_bar.update_yaxes(range=[0.8, y_max])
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
        st.json({
            "status": "200 OK",
            "endpoint": "/api/v1/alerts",
            "total_critical": critical_count,
            "critical_sample": critical_payload,
        })

# --- TAB 3: INTERACTIVE SIMULATOR ---
with tab3:
    st.subheader("🧪 Interactive 'What-If' Shelf-Life & Decay Simulator")
    st.caption("Adjust transit conditions below to test how temperature spikes, seal damage, and packaging tiers impact shelf life.")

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

    pkg_factors = {"Standard Plastic": 1.00, "Vacuum Sealed": 0.80, "MAP (Modified Atmosphere)": 0.70}
    temp_pen = (sim_storage_temp - sim_ideal_temp) * 0.25 if sim_storage_temp > sim_ideal_temp else 0.0
    hum_pen = 0.20 if sim_humidity > 90 else (0.15 if sim_humidity < 60 else 0.0)
    seal_pen = 1.00 if sim_seal == "Damaged" else 0.0

    sim_multiplier = round(1.0 + ((temp_pen + hum_pen + seal_pen) * pkg_factors[sim_pkg]), 2)
    sim_actual_days = round(max(0.2, sim_base_days / sim_multiplier), 1)
    spoilage_prob = min(
        99.5,
        round(
            float(
                np.clip(
                    (1.0 - (sim_actual_days / max(1.0, sim_base_days))) * 100
                    + (25 if sim_seal == "Damaged" else 0),
                    5.0,
                    99.5,
                )
            ),
            1,
        ),
    )

    res1, res2, res3, res4 = st.columns(4)
    res1.metric("Spoilage Speed Multiplier", f"{sim_multiplier}x")
    res2.metric(
        "True Remaining Shelf Life",
        f"{sim_actual_days} Days",
        delta=f"{round(sim_actual_days - sim_base_days, 1)} Days vs Printed",
    )
    res3.metric("Spoilage Risk Probability", f"{spoilage_prob}%")

    if sim_actual_days < 1.0 or sim_seal == "Damaged":
        res4.error("CRITICAL: 50% Clearance Discount / Donate")
    elif sim_actual_days <= 2.0:
        res4.error("CRITICAL: Apply 40% Dynamic Discount")
    elif sim_actual_days <= 4.0:
        res4.warning("MODERATE: 20% Discount / Reroute Nearby")
    else:
        res4.success("SAFE: Normal Retail Pricing")
