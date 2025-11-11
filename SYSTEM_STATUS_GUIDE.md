# Airplane Engine Digital Twin - System Status Guide

## Overview
The Digital Twin system continuously monitors engine health using real-time sensor data from the Kaggle aircraft dataset. The system provides real-time analytics showing engine degradation and remaining useful life (RUL).

---

## Temperature Status Classification

### Temperature Thresholds (°C)
| Status | Range | Color | Meaning |
|--------|-------|-------|---------|
| **OPTIMAL** | 200-350°C | 🟢 Green | Brand new engine, ideal operating conditions |
| **NORMAL** | 350-450°C | 🟢 Green | Normal operational range, acceptable |
| **WARM** | 450-550°C | 🟡 Yellow | Elevated but still acceptable, monitor closely |
| **CRITICAL** | 550-700°C | 🔴 Red | Dangerously hot, immediate action required |

**What it means:**
- **Lower temperatures (200-350°C)**: Engine is fresh and running optimally
- **Medium temperatures (350-450°C)**: Engine is experiencing normal thermal stress
- **Elevated temperatures (450-550°C)**: Heat is building up, degradation is occurring
- **High temperatures (550°C+)**: Engine is in danger, thermal stress is critical

---

## Health Score (0-100)

The health score combines multiple factors into a single metric representing overall engine condition.

### Health Score Ranges & System Status

| Health Score | Status | Color | Description | Action Required |
|--------------|--------|-------|-------------|-----------------|
| **90-100** | 🟢 **EXCELLENT** | Green | Brand new engine, optimal conditions | None - operating normally |
| **70-89** | 🟢 **GOOD** | Light Green | Normal operational degradation | Monitor regularly |
| **50-69** | 🟡 **WARNING** | Yellow | Noticeable degradation detected | Schedule maintenance soon |
| **30-49** | 🟠 **POOR** | Orange | Significant degradation, urgent maintenance | Urgent maintenance needed |
| **0-29** | 🔴 **CRITICAL** | Red | Engine failure imminent | STOP immediately, replace engine |

### How Health Score is Calculated

The health score (0-100) is based on:

1. **Current Temperature** (Primary factor: -60 to 0 points)
   - Each temperature level reduces score significantly
   - Temp > 600°C: -60 points
   - Temp > 550°C: -40 points
   - Temp > 500°C: -20 points
   - Temp > 450°C: -10 points

2. **Degradation Over Time** (Secondary factor: -40 to 0 points)
   - Compares current temp to the minimum temp seen
   - Every 50°C increase in temp = ~15 points lost
   - Tracks how much the engine has degraded

3. **Energy Variance** (Stability factor: -10 to 0 points)
   - High energy fluctuations indicate mechanical issues
   - Energy variance > 100 kW = -10 points

4. **Anomalies Detected** (Critical alerts: -25 to -10 points)
   - Critical anomalies (overheat): -25 points
   - Warning anomalies (spikes): -10 points

---

## System Status Definitions

### EXCELLENT (90-100)
- Engine is brand new or just serviced
- All systems operating at peak efficiency
- No degradation detected
- **Presentation context**: Start of demo - show fresh engine with cool temperature

### GOOD (70-89)
- Engine in normal operational state
- Expected wear and tear from normal operation
- No immediate concerns
- **Presentation context**: Engine operating normally, slight temperature rise visible

### WARNING (50-69)
- Engine showing signs of wear and fatigue
- Accumulated heat damage and thermal stress visible
- Maintenance should be scheduled soon
- **Presentation context**: Visible degradation, health dropping, temperature climbing

### POOR (30-49)
- Significant degradation in progress
- Engine efficiency declining rapidly
- Urgent maintenance needed to prevent failure
- **Presentation context**: Critical degradation visible, temperature very high, warnings appearing

### CRITICAL (0-29)
- Engine failure is imminent
- System should be shut down immediately
- Replacement or major overhaul required
- **Presentation context**: Final stage of demo - show complete failure scenario

---

## Anomaly Detection

The system automatically detects three types of anomalies:

### 1. Temperature Spike (⚠️ Warning)
- Sudden unexpected increase in temperature
- Detected when: `current_temp > average_temp + 2 × std_deviation`
- Indicates: Thermal runaway, cooling system failure, or combustion issue

### 2. Overheat Alert (🔴 Critical)
- Temperature exceeds 550°C threshold
- Most dangerous anomaly type
- Indicates: Engine in distress, potential immediate failure

### 3. Energy Spike (⚠️ Warning)
- Sudden unexpected increase in power consumption
- Detected when: `current_energy > average_energy + 2 × std_deviation`
- Indicates: Mechanical friction, bearing degradation, fuel inefficiency

---

## Demo Dataset (6-Minute Presentation)

The system includes **PM_train_DEMO.csv** (24 data points) for 6-minute presentations:

### Data Points & Progression

| Cycle | Temperature | Status | Health Score | What's Happening |
|-------|-------------|--------|--------------|-----------------|
| 1-6 | ~237°C | EXCELLENT | ~100 | Fresh engine, optimal |
| 10-20 | ~237-244°C | EXCELLENT | ~95 | Very slight warming |
| 30-50 | ~244-260°C | GOOD | ~90-92 | Normal heat increase |
| 75-100 | ~285-310°C | GOOD | ~88-85 | Moderate degradation beginning |
| 150-200 | ~360-420°C | GOOD/WARNING | ~80-70 | Clear degradation visible |
| 300-400 | ~475-530°C | WARNING/POOR | ~60-45 | Significant heat damage |
| 500-800 | ~590-670°C | POOR/CRITICAL | ~35-10 | Engine failure imminent |
| 1000-1400 | >670°C | CRITICAL | <20 | Complete failure |

**Demo Timing (~15-30 seconds per 100 cycles):**
- Show progression from healthy → degraded → failing engine
- Demonstrate how temperature rises correlate with health drop
- Show visual color changes in 3D model and dashboard
- Anomaly alerts appear as temperature critical threshold is crossed

### How to Use Demo Data

1. **For presentations**: Uses `PM_train_DEMO.csv` (24 points, ~6-8 minutes at 1Hz)
   ```python
   data_loader = DataLoader("data/PM_train_DEMO.csv")  # Demo mode
   ```

2. **For full analysis**: Uses `PM_train.csv` (20,631 points, ~5.7 hours of data)
   ```python
   data_loader = DataLoader("data/PM_train.csv")  # Full dataset
   ```

Switch between them by editing `backend/server.py` line 36.

---

## Real-Time Visualization

### 3D Engine Model (Frontend)
- **Color mapping**: Blue (cool) → Green (warm) → Red (hot)
- **Size/rotation**: Changes based on energy level
- **Real-time updates**: Every 1 second with new sensor data

### Analytics Dashboard (Web Interface)
- **Status Cards**: Current energy, temperature, health score, system status
- **Trend Charts**: 
  - Energy consumption over time (line chart)
  - Temperature progression over time (line chart)
- **Statistics Panel**: Min/max/avg values
- **Anomaly Alerts**: Real-time warning/critical alerts with timestamp
- **Health Score Bar**: Visual indicator with color coding

---

## Example Progression (6-Minute Demo)

```
Time    Cycle  Temp(°C)  Health%  Status    Events
──────────────────────────────────────────────────────────
0:00    1-6    237°C     100%     EXCELLENT Fresh engine startup
1:00    50     260°C     92%      GOOD      Normal operation
2:00    200    420°C     75%      GOOD      Degradation begins
3:00    400    530°C     50%      WARNING   Health warning appears
4:00    800    610°C     35%      POOR      High temperature alert ⚠️
5:00    1200   650°C     15%      CRITICAL  Overheat critical alert 🔴
6:00    1400   670°C     8%       CRITICAL  Engine failure imminent
```

### Key Talking Points During Demo

1. **0:00-1:00**: "Notice how the engine starts cool and green. Health score is perfect at 100%."

2. **1:00-2:00**: "After some operation, temperature rises slightly to 260°C - still in normal range (green status)."

3. **2:00-3:00**: "By cycle 200, we see the first visible signs of degradation. Temperature is rising to 420°C and health drops to 75%."

4. **3:00-4:00**: "The engine is warming significantly. At cycle 400, we've crossed into the WARNING zone - health is now 50%."

5. **4:00-5:00**: "Watch how quickly it degrades! Temperature hits 610°C. The digital twin detects critical overheat conditions."

6. **5:00-6:00**: "Within minutes of crossing the critical threshold, the engine would fail. This is why early detection via digital twin analytics is crucial for maintenance scheduling."

---

## Key Insights for Presentation

### Why Temperature Matters
- Aircraft engines degrade exponentially as they heat up
- Each 50°C increase in baseline temperature reduces engine life significantly
- Digital Twin catches this degradation early, before catastrophic failure

### Why Health Score Matters
- Single metric combines multiple sensor inputs
- Maintenance teams can track health score over time
- Predictive: Health score can forecast remaining useful life (RUL)

### Why Real-Time Matters
- Traditional maintenance: Fixed schedules (e.g., every 1000 hours)
- Digital Twin: Condition-based maintenance (only when health declines)
- Result: 20-30% reduction in maintenance costs, improved safety

### Digital Twin Value Proposition
- **Physical System** (3D Model): What the engine is doing NOW
- **Digital Twin** (Backend Analytics): Why it's happening + what will happen next
- **Analytics Dashboard**: Maintenance team sees both and can act proactively

---

## Technical Notes for Developers

### Temperature Mapping (Kaggle → Visualization)
- **Source**: Sensor s1 (Total Temperature) from CSV
- **Raw range**: 500-700°F (Fahrenheit) from aircraft data
- **Normalized to**: 200-600°C for display
- **Formula**: `temp_celsius = (s1_raw - 500) / 200 * 400 + 200`

### Energy Mapping (Kaggle → Visualization)
- **Source**: Sensor s3 (Static Pressure/Power) from CSV
- **Raw range**: 1200-1700 PSI from aircraft data
- **Normalized to**: 200-1000 kW for display
- **Formula**: `energy_kw = (s3_raw - 1200) / 500 * 800 + 200`

### Switching Datasets
Edit `/backend/server.py` line 36:
```python
# Demo (24 points, ~6-8 min): 
data_loader = DataLoader("data/PM_train_DEMO.csv")

# Full (20,631 points, ~5.7 hours):
data_loader = DataLoader("data/PM_train.csv")
```

Restart backend with: `npm run backend`

---

## Troubleshooting

**Q: Why is health score stuck at 100?**
- A: Need more data points. Wait 10-20 seconds for history to build, or use full dataset.

**Q: Dashboard shows no data?**
- A: Check WebSocket connection. Open browser console (F12) and look for errors.

**Q: Temperature not rising?**
- A: Ensure demo dataset is loaded. Check `server.py` line 36.

**Q: Want to reset the demo?**
- A: Kill backend (`lsof -ti:8000 | xargs kill -9`) and restart with `npm run backend`.

