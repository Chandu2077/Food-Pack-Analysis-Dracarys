# 📦 Smart Food Packaging & Shelf-Life Analytics System

**Team:** `dracarys.exe` | **Members:** 1.Chandu 2.Suraj 3.Johnson | **Track:** Data Analytics | **Event:** Codegnan 12-Hour Hackathon

## 🚀 Project Summary
**Smart Food Packaging & Shelf-Life Analytics System** replaces static expiration dates with real-time supply chain telemetry to prevent retail food waste. Built with Python, Streamlit, Plotly, and NumPy, our platform ingests simulated IoT batch records tracking temperature, humidity, CO₂, seal integrity, and packaging tiers (MAP, Vacuum Sealed, Standard Plastic). A penalty-based decay model calculates each batch's **Spoilage Speed Multiplier** and **True Remaining Shelf Life**, triggering automated 20%–50% dynamic discount alerts and local rerouting recommendations before perishable inventory expires.

---

## 🔗 Live Links & Deliverables
* **Live Prototype Dashboard:** https://food-pack-analysis-dracarys-exe.streamlit.app/
* **Telemetry Dataset & Mock API:** `api_data.json` (structured batch records)
* **Main Application:** `app.py`

---

## ⚙️ How the Dynamic Shelf-Life Engine Works

1. **Environmental Penalty Calculation:**
   * **Temperature Excess:** `+0.25` per °C above `ideal_max_temp_c`
   * **Humidity Stress:** `+0.20` if `> 90%` or `+0.15` if `< 60%`
   * **CO₂ Spike:** `+0.30` if `> 10.0%`
   * **Seal Damage:** `+1.00` if `seal_integrity == "Damaged"`

2. **Packaging Protection Multipliers:**
   * **MAP (Modified Atmosphere Packaging):** `0.70x` penalty absorption
   * **Vacuum Sealed:** `0.80x` penalty absorption
   * **Standard Plastic:** `1.00x` penalty absorption (baseline)

3. **True Remaining Shelf Life & Business Actions:**
   * `Spoilage Speed Multiplier = 1.0 + (Raw Penalty × Packaging Factor)`
   * `Actual Remaining Days = Nominal Days Remaining / Spoilage Speed Multiplier`
   * **Critical (`≤ 2.0 days` or Damaged Seal):** Trigger 40%–50% dynamic clearance discount or local donation.
   * **Moderate (`2.1 – 4.0 days`):** Apply 20% early-bird markdown / prioritize nearby store routing
