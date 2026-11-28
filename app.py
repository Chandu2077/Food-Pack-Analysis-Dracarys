import json
import os
from datetime import datetime
import numpy as np
import pandas as pd
import plotly.express as px
import streamlit as st

st.set_page_config(
    page_title="Smart Food Packaging & Shelf-Life Analytics",
    page_icon="📦",
    layout="wide",
)

DATA_FILE = "api_data.json"
BACKUP_FILE = "api_data_backup.json"
LOG_FILE = "movement_log.json"
MANAGER_PIN = "2077"

# Initialize session auth & alert states
if "is_manager" not in st.session_state:
    st.session_state.is_manager = False
if "alerts_acknowledged" not in st.session_state:
    st.session_state.alerts_acknowledged = False
if "just_logged_in" not in st.session_state:
    st.session_state.just_logged_in = False

# Create a one-time clean backup of the original 450 rows for the Reset button
def init_storage():
    with open(DATA_FILE, "r", encoding="utf-8") as f:
        current_data = json.load(f)
    if not os.path.exists(BACKUP_FILE):
        with open(BACKUP_FILE, "w", encoding="utf-8") as f:
            json.dump(current_data, f, indent=2)
    return current_data

def load_live_df():
    data = init_storage()
    df = pd.DataFrame(data)
    df["temp_excess_c"] = (df["storage_temp_c"] - df["ideal_max_temp_c"]).round(2)
    return df

def save_live_df(df):
    cols_to_save = [c for c in df.columns if c != "temp_excess_c"]
    records = df[cols_to_save].to_dict(orient="records")
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(records, f, indent=2)

def load_movement_log():
    if os.path.exists(LOG_FILE):
        with open(LOG_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return []

def save_movement_log(log_list):
    with open(LOG_FILE, "w", encoding="utf-8") as f:
        json.dump(log_list, f, indent=2)

df = load_live_df()
movement_log = load_movement_log()

# Helper to compute shelf-life metrics for Stock-In & Simulator
def evaluate_batch(food_item, category, packaging_type, seal_integrity, storage_temp, ideal_temp, humidity, nominal_days):
    pkg_factors = {"Standard Plastic": 1.00, "Vacuum Sealed": 0.80, "MAP (Modified Atmosphere)": 0.70}
    temp_pen = (storage_temp - ideal_temp) * 0.25 if storage_temp > ideal_temp else 0.0
    hum_pen = 0.20 if humidity > 90 else (0.15 if humidity < 60 else 0.0)
    seal_pen = 1.00 if seal_integrity == "Damaged" else 0.0

    multiplier = round(1.0 + ((temp_pen + hum_pen + seal_pen) * pkg_factors[packaging_type]), 2)
    actual_days = round(max(0.2, nominal_days / multiplier), 1)

    if actual_days < 1.0 or seal_integrity == "Damaged":
        risk = "Critical"
        action = "Apply 50% Clearance Discount / Donate Immediately"
    elif actual_days <= 2.0:
        risk = "Critical"
        action = "Apply 40% Dynamic Discount"
    elif actual_days <= 4.0:
        risk = "Moderate"
        action = "Apply 20% Markdown / Reroute Nearby"
    else:
        risk = "Safe"
        action = "Maintain Standard Retail Pricing"

    return multiplier, actual_days, risk, action

# Header
st.title("📦 Smart Food Packaging & Shelf-Life Analytics System")
st.caption("Team dracarys.exe • Real-Time IoT Telemetry, Decay Modeling & Role-Protected Inventory Operations")

# --- SIDEBAR: STORE MANAGER AUTH & FILTERS ---
st.sidebar.header("🔐 Store Manager Access")
if not st.session_state.is_manager:
    st.sidebar.info("Role: **Public Viewer (Read-Only)**")
    with st.sidebar.form("manager_login_form", enter_to_submit=False):
        entered_pin = st.text_input("Enter Store Manager PIN", type="password", placeholder="Demo PIN: 2077")
        if st.form_submit_button("🔓 Unlock Manager Controls", use_container_width=True):
            if entered_pin == MANAGER_PIN:
                st.session_state.is_manager = True
                st.session_state.just_logged_in = True
                st.rerun()
            else:
                st.error("Invalid PIN. Access denied.")
else:
    st.sidebar.success("Role: **Store Manager (Authenticated)**")
    if st.sidebar.button("🔒 Lock / Logout Manager", use_container_width=True):
        st.session_state.is_manager = False
        st.session_state.just_logged_in = False
        st.rerun()

st.sidebar.divider()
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

# Manager-only Reset Button
if st.session_state.is_manager:
    st.sidebar.divider()
    if st.sidebar.button("🔄 Reset Demo Inventory (450 Batches)", use_container_width=True):
        if os.path.exists(BACKUP_FILE):
            with open(BACKUP_FILE, "r", encoding="utf-8") as f:
                orig_data = json.load(f)
            with open(DATA_FILE, "w", encoding="utf-8") as f:
                json.dump(orig_data, f, indent=2)
        save_movement_log([])
        st.session_state.alerts_acknowledged = False
        st.session_state.just_logged_in = True
        st.rerun()

filtered_df = df[
    (df["category"].isin(selected_category))
    & (df["packaging_type"].isin(selected_packaging))
    & (df["spoilage_risk"].isin(selected_risk))
]

# --- STORE MANAGER POPUP & APPROVAL (ONLY AFTER MANAGER LOGS IN) ---
critical_df = filtered_df[filtered_df["spoilage_risk"] == "Critical"].sort_values(
    by="actual_remaining_days"
)

if st.session_state.is_manager and len(critical_df) > 0 and not st.session_state.alerts_acknowledged:
    @st.dialog("🚨 Urgent Store Manager Action Required")
    def manager_triage_modal():
        st.write(
            f"**{len(critical_df)} batches** have breached cold-chain thresholds. "
            "Select the urgent batches below to approve immediate dynamic markdowns:"
        )
        triage_view = critical_df[
            ["batch_id", "food_item", "packaging_type", "actual_remaining_days", "recommended_action"]
        ].head(8).copy()
        triage_view.insert(0, "Approve", True)

        edited_triage = st.data_editor(
            triage_view,
            use_container_width=True,
            hide_index=True,
            disabled=["batch_id", "food_item", "packaging_type", "actual_remaining_days", "recommended_action"],
        )

        approved_count = int(edited_triage["Approve"].sum())
        col_m1, col_m2 = st.columns(2)
        if col_m1.button(f"✅ Approve Selected ({approved_count}) & Dismiss", type="primary", use_container_width=True):
            st.session_state.alerts_acknowledged = True
            movement_log.insert(0, {
                "Time": datetime.now().strftime("%H:%M:%S"),
                "Authorized By": "Store Manager",
                "Type": "✅ MARKDOWN APPROVED",
                "Batch ID": f"{approved_count} Batches",
                "Item": "Critical Spoilage Queue",
                "Status / Reason": f"Approved dynamic markdowns for {approved_count} urgent batches",
            })
            save_movement_log(movement_log)
            st.rerun()
        if col_m2.button("Review Later", use_container_width=True):
            st.rerun()

    # Auto-pop the modal immediately upon Store Manager login
    if st.session_state.just_logged_in:
        st.session_state.just_logged_in = False
        st.toast(f"🚨 Store Manager Alert: {len(critical_df)} critical batches need approval!", icon="📦")
        manager_triage_modal()

    # Persistent sleek top banner so manager can reopen anytime before approval
    alert_col1, alert_col2 = st.columns([4, 1])
    alert_col1.error(
        f"**Store Manager Notice:** {len(critical_df)} critical batches detected "
        f"(fastest expiring: **{critical_df.iloc[0]['food_item']}** in **{critical_df.iloc[0]['actual_remaining_days']} days**)."
    )
    if alert_col2.button("Select & Approve", type="primary", use_container_width=True):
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
kpi1.metric("Active Batches in Stock", f"{total_batches}")
kpi2.metric("Critical Spoilage Alerts", f"{critical_count}", delta="Immediate Markdown", delta_color="inverse")
kpi3.metric("Avg Remaining Shelf Life", f"{avg_remaining:.1f} Days")
kpi4.metric("At-Risk Stock Flagged Early", f"{waste_prevented_pct}%")

st.divider()

# Navigation Tabs
tab1, tab2, tab3, tab4 = st.tabs([
    "📊 Executive Analytics",
    "🚨 Spoilage Alerts & Live API",
    "📦 Daily Stock In/Out",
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
        critical_payload = alerts_df[alerts_df["spoilage_risk"] == "Critical"].head(5).to_dict(orient="records")
        st.json({
            "status": "200 OK",
            "endpoint": "/api/v1/alerts",
            "total_critical": critical_count,
            "critical_sample": critical_payload,
        })

# --- TAB 3: DAILY STOCK IN / OUT (RESTRICTED TO STORE MANAGER) ---
with tab3:
    st.subheader("📋 Store Manager Daily Stock Operations (Restricted Access)")

    if not st.session_state.is_manager:
        st.error("🔒 **Restricted Access:** Only an authorized Store Manager can log Stock-In arrivals or Stock-Out dispatches.")
        st.info("👈 Open the left sidebar under **Store Manager Access** and enter PIN **`2077`** to unlock inventory controls.")
    else:
        st.caption("Authenticated as Store Manager • Changes save directly to api_data.json and persist across refreshes.")
        op_col1, op_col2 = st.columns(2)

        with op_col1:
            with st.form("stock_in_form", clear_on_submit=True, enter_to_submit=False):
                st.markdown("#### 📥 Log Daily Stock-In (New Arrival)")
                in_item = st.text_input("Food Item Name", placeholder="e.g., Fresh Greek Yogurt")
                c_in1, c_in2 = st.columns(2)
                in_cat = c_in1.selectbox("Category", sorted(df["category"].unique()))
                in_pkg = c_in2.selectbox("Packaging", ["MAP (Modified Atmosphere)", "Vacuum Sealed", "Standard Plastic"])
                c_in3, c_in4, c_in5 = st.columns(3)
                in_temp = c_in3.number_input("Storage Temp (°C)", value=4.0, step=0.5)
                in_ideal = c_in4.number_input("Ideal Max (°C)", value=4.0, step=0.5)
                in_days = c_in5.number_input("Printed Days", min_value=1, max_value=30, value=7)
                in_seal = st.selectbox("Receiving Seal Check", ["Intact", "Damaged"])

                if st.form_submit_button("➕ Save Batch to Dataset", type="primary", use_container_width=True):
                    if in_item.strip():
                        new_id = f"BATCH-{1000 + len(df) + len(movement_log) + 1}"
                        mult, rem_days, risk, action = evaluate_batch(
                            in_item, in_cat, in_pkg, in_seal, in_temp, in_ideal, 80, in_days
                        )
                        new_row = {
                            "batch_id": new_id,
                            "food_item": in_item.strip(),
                            "category": in_cat,
                            "packaging_type": in_pkg,
                            "seal_integrity": in_seal,
                            "storage_temp_c": in_temp,
                            "ideal_max_temp_c": in_ideal,
                            "humidity_percent": 80,
                            "co2_level_percent": 6.5,
                            "days_in_transit": 1,
                            "spoilage_speed_multiplier": mult,
                            "actual_remaining_days": rem_days,
                            "spoilage_risk": risk,
                            "recommended_action": action,
                        }
                        updated_df = pd.concat([pd.DataFrame([new_row]), df], ignore_index=True)
                        save_live_df(updated_df)
                        movement_log.insert(0, {
                            "Time": datetime.now().strftime("%H:%M:%S"),
                            "Authorized By": "Store Manager",
                            "Type": "📥 STOCK-IN",
                            "Batch ID": new_id,
                            "Item": in_item.strip(),
                            "Status / Reason": f"Saved ({risk} Risk • {rem_days}d left)",
                        })
                        save_movement_log(movement_log)
                        st.rerun()

        with op_col2:
            with st.form("stock_out_form", enter_to_submit=False):
                st.markdown("#### 📤 Log Daily Stock-Out (Sold / Cleared / Donated)")
                batch_options = [
                    f"{row['batch_id']} — {row['food_item']} ({row['spoilage_risk']}, {row['actual_remaining_days']}d)"
                    for _, row in df.iterrows()
                ]
                selected_batch_label = st.selectbox("Select Active Batch to Dispatch", options=batch_options)
                out_reason = st.selectbox(
                    "Dispatch Reason",
                    [
                        "Sold at Regular Retail Price",
                        "Cleared via Dynamic Discount",
                        "Rerouted to High-Demand Store",
                        "Donated to Local Food Bank",
                        "Spoiled / Discarded",
                    ],
                )
                st.write("")
                st.write("")
                if st.form_submit_button("✅ Confirm Stock-Out & Save Dataset", use_container_width=True):
                    if selected_batch_label:
                        target_id = selected_batch_label.split(" — ")[0]
                        target_row = df[df["batch_id"] == target_id].iloc[0]
                        updated_df = df[df["batch_id"] != target_id].reset_index(drop=True)
                        save_live_df(updated_df)
                        movement_log.insert(0, {
                            "Time": datetime.now().strftime("%H:%M:%S"),
                            "Authorized By": "Store Manager",
                            "Type": "📤 STOCK-OUT",
                            "Batch ID": target_id,
                            "Item": target_row["food_item"],
                            "Status / Reason": out_reason,
                        })
                        save_movement_log(movement_log)
                        st.rerun()

    st.divider()
    if movement_log:
        st.markdown("##### 🕒 Store Manager Audit Log (Read-Only for Public Viewers)")
        st.dataframe(pd.DataFrame(movement_log), use_container_width=True, hide_index=True)
    else:
        st.info("No stock movements logged yet.")

# --- TAB 4: INTERACTIVE SIMULATOR ---
with tab4:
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

    sim_multiplier, sim_actual_days, _, sim_action = evaluate_batch(
        "Simulated Batch", "Dairy", sim_pkg, sim_seal, sim_storage_temp, sim_ideal_temp, sim_humidity, sim_base_days
    )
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

    if sim_actual_days <= 2.0 or sim_seal == "Damaged":
        res4.error(f"CRITICAL: {sim_action}")
    elif sim_actual_days <= 4.0:
        res4.warning(f"MODERATE: {sim_action}")
    else:
        res4.success(f"SAFE: {sim_action}")
