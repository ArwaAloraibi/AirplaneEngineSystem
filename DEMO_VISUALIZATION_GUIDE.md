# Digital Twin System Architecture & Visualization Guide

## System Overview Diagram

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                    AIRPLANE ENGINE DIGITAL TWIN SYSTEM                       │
│                                                                               │
│  ┌────────────────────────┐                    ┌──────────────────────────┐ │
│  │   PHYSICAL SYSTEM      │                    │   DIGITAL TWIN SYSTEM    │ │
│  │    (3D Frontend)       │  ←WebSocket→       │  (Analytics Backend)     │ │
│  │                        │                    │                          │ │
│  │  ┌────────────────────┐│                    │  ┌──────────────────────┤ │
│  │  │  3D Engine Model   ││                    │  │  Real-time Analytics │ │
│  │  │ (Three.js Canvas)  ││                    │  │  Engine Analytics    │ │
│  │  │                    ││                    │  │  · Statistics        │ │
│  │  │ Visual Indicators: ││                    │  │  · Anomaly Detection │ │
│  │  │ • Color: Blue→Red  ││                    │  │  · Health Scoring    │ │
│  │  │ • Rotation Speed   ││                    │  │                      │ │
│  │  │ • Size             ││                    │  │  Data Storage:       │ │
│  │  │                    ││                    │  │  • 300 point buffer  │ │
│  │  │ Real-time Updates: ││                    │  │  • Time-series data  │ │
│  │  │ Every 1 second     ││                    │  │                      │ │
│  │  └────────────────────┘│                    │  └──────────────────────┤ │
│  │                        │                    │                          │ │
│  │  Current Values:       │                    │  API Endpoints:          │ │
│  │  • Energy: 812 kW      │                    │  • /engine               │ │
│  │  • Temperature: 237°C  │                    │  • /engine/analytics     │ │
│  │  • Health: 100%        │                    │  • /engine/data/next     │ │
│  │                        │                    │  • /ws/engine (WebSocket)│ │
│  └────────────────────────┘                    │                          │ │
│           │                                    │  Kaggle Dataset:         │ │
│           │ Data Flow                          │  • PM_train_DEMO.csv     │ │
│           ↓                                    │  • 24 demo points        │ │
│  ┌────────────────────────┐                    │  • 6-minute full cycle   │ │
│  │  Dashboard            │←─────────HTTP───→  │                          │ │
│  │                       │                    │  OR                      │ │
│  │  • Status Cards       │                    │  • PM_train.csv          │ │
│  │  • Energy Chart       │                    │  • 20,631 full points    │ │
│  │  • Temp Chart         │                    │  • 5.7 hours of data     │ │
│  │  • Health Score       │                    │                          │ │
│  │  • Anomaly Alerts     │                    │  Data Updates:           │ │
│  │  • Statistics         │                    │  • Every 1 second        │ │
│  │                       │                    │  • Temperature tracking  │ │
│  └───────────────────────┘                    │  • Health recalculation  │ │
│                                                 └──────────────────────────┘ │
│                                                           │                  │
│                                                           ↓                  │
│                                                    ┌──────────────────────┐  │
│                                                    │  Temperature Status  │  │
│                                                    │                      │  │
│                                                    │  237°C →  OPTIMAL    │  │
│                                                    │           (Green)    │  │
│                                                    │                      │  │
│                                                    │  400°C →  NORMAL     │  │
│                                                    │           (Green)    │  │
│                                                    │                      │  │
│                                                    │  500°C →  WARM       │  │
│                                                    │           (Yellow)   │  │
│                                                    │                      │  │
│                                                    │  600°C →  CRITICAL   │  │
│                                                    │           (Red)      │  │
│                                                    └──────────────────────┘  │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## Health Score Calculation Flow

```
┌────────────────────────────────────────────────────────────────────────────┐
│                        HEALTH SCORE CALCULATION                             │
│                                                                              │
│  START: Base Score = 100                                                   │
│    │                                                                        │
│    ├─→ [TEMPERATURE IMPACT]                                               │
│    │   • Temp > 600°C   → -60 points                                      │
│    │   • Temp > 550°C   → -40 points                                      │
│    │   • Temp > 500°C   → -20 points                                      │
│    │   • Temp > 450°C   → -10 points                                      │
│    │                                                                        │
│    ├─→ [DEGRADATION OVER TIME]                                            │
│    │   • Compare: Current Temp vs Min Temp                                │
│    │   • For each 50°C increase → -15 points                              │
│    │   • Max penalty: -40 points                                          │
│    │                                                                        │
│    ├─→ [ENERGY VARIANCE]                                                  │
│    │   • If energy_std > 100 kW → -10 points                              │
│    │   • (Indicates mechanical issues)                                    │
│    │                                                                        │
│    └─→ [ANOMALIES DETECTED]                                               │
│        • Critical anomaly (overheat) → -25 points                          │
│        • Warning anomaly (spikes)    → -10 points                          │
│                                                                              │
│    END: Clamp score between 0-100                                          │
│                                                                              │
│  ┌──────────────────────────────────────────────────────────────────────┐ │
│  │ RESULT: Health Score with Status                                     │ │
│  │                                                                       │ │
│  │ 90-100: 🟢 EXCELLENT  "Green light - operating perfectly"           │ │
│  │ 70-89:  🟢 GOOD       "Normal operations - acceptable wear"         │ │
│  │ 50-69:  🟡 WARNING    "Schedule maintenance soon"                   │ │
│  │ 30-49:  🟠 POOR       "Urgent maintenance needed!"                  │ │
│  │ 0-29:   🔴 CRITICAL   "STOP IMMEDIATELY - failure imminent"         │ │
│  └──────────────────────────────────────────────────────────────────────┘ │
└────────────────────────────────────────────────────────────────────────────┘
```

---

## Data Flow During Demo

```
TIMELINE: 0:00 - 6:00 (6 Minute Demo Cycle)

┌─────────────────────────────────────────────────────────────────────────────┐
│  0:00 │ FRESH ENGINE - Status: EXCELLENT 🟢                                 │
│       │ ┌─ Cycles: 1-6                                                      │
│       │ ├─ Temperature: 237°C (OPTIMAL - Blue)                             │
│       │ ├─ Energy: 812 kW (Normal consumption)                             │
│       │ ├─ Health: 100% (Perfect condition)                               │
│       │ └─ 3D Model: Blue, smooth rotation                                │
├─────────────────────────────────────────────────────────────────────────────┤
│  1:30 │ EARLY WEAR - Status: GOOD 🟢                                       │
│       │ ┌─ Cycles: 50                                                      │
│       │ ├─ Temperature: 260°C (Still OPTIMAL but rising)                  │
│       │ ├─ Energy: 846 kW (Slight increase)                               │
│       │ ├─ Health: 92% (Minimal wear)                                     │
│       │ └─ 3D Model: Mostly blue, slight green tint                       │
├─────────────────────────────────────────────────────────────────────────────┤
│  2:30 │ MODERATE DEGRADATION - Status: GOOD→WARNING 🟢→🟡                 │
│       │ ┌─ Cycles: 200                                                     │
│       │ ├─ Temperature: 420°C (NORMAL zone, approaching WARM)              │
│       │ ├─ Energy: 933 kW (Noticeable increase)                            │
│       │ ├─ Health: 75% (Clear degradation visible)                         │
│       │ └─ 3D Model: Green dominant, yellow appearing                      │
├─────────────────────────────────────────────────────────────────────────────┤
│  3:30 │ SIGNIFICANT DEGRADATION - Status: WARNING 🟡                       │
│       │ ┌─ Cycles: 400                                                     │
│       │ ├─ Temperature: 530°C (WARM - entered danger zone)                │
│       │ ├─ Energy: 991 kW (Climbing faster)                               │
│       │ ├─ Health: 50% (CRITICAL THRESHOLD - maintenance urgent!)         │
│       │ └─ 3D Model: Yellow dominant, red patches appearing                │
├─────────────────────────────────────────────────────────────────────────────┤
│  4:30 │ SEVERE DEGRADATION - Status: POOR 🟠                              │
│       │ ┌─ Cycles: 800                                                     │
│       │ ├─ Temperature: 610°C (CRITICAL zone - overheat alert!)            │
│       │ ├─ Energy: 1020 kW (Energy spike anomaly)                          │
│       │ ├─ Health: 35% (Rapid decline)                                    │
│       │ ├─ Anomalies: OVERHEAT alert triggers 🔴                          │
│       │ └─ 3D Model: Red dominant, aggressive rotation                     │
├─────────────────────────────────────────────────────────────────────────────┤
│  5:30 │ CRITICAL STATE - Status: CRITICAL 🔴                              │
│       │ ┌─ Cycles: 1200                                                    │
│       │ ├─ Temperature: 650°C (EXTREME - well into critical)              │
│       │ ├─ Energy: Highly variable, unstable                              │
│       │ ├─ Health: 15% (Near zero)                                        │
│       │ ├─ Anomalies: Multiple critical alerts 🔴🔴🔴                     │
│       │ └─ 3D Model: Full red, maximum rotation (instability)             │
├─────────────────────────────────────────────────────────────────────────────┤
│  6:00 │ ENGINE FAILURE IMMINENT - Status: CRITICAL 🔴                     │
│       │ ┌─ Cycles: 1400                                                    │
│       │ ├─ Temperature: 670°C (Catastrophic heat)                         │
│       │ ├─ Energy: Extreme fluctuations                                   │
│       │ ├─ Health: 8% (Essentially failed)                                │
│       │ ├─ Action: STOP ENGINE IMMEDIATELY                                │
│       │ └─ 3D Model: Pulsing red - complete system failure                │
└─────────────────────────────────────────────────────────────────────────────┘

Then cycles back to 0:00 (Fresh Engine) and repeats...
```

---

## Temperature Progression Visualization

```
TEMPERATURE vs TIME vs HEALTH

    680°C │                                      ╱────── CRITICAL (RED)
    650°C │                                    ╱
    620°C │                                  ╱
    590°C │                                ╱─────── Overheat Alert appears
    560°C │                              ╱
    530°C │                            ╱──────── WARM (YELLOW)
    500°C │                          ╱
    470°C │                        ╱──────── Normal+ (Yellow begins)
    440°C │                      ╱
    410°C │                    ╱─────────── NORMAL (GREEN)
    380°C │                  ╱
    350°C │                ╱──────────── OPTIMAL (GREEN) threshold
    320°C │              ╱
    290°C │            ╱
    260°C │          ╱
    237°C │────────╱ Start (Fresh engine)
        │
    0:00  1:00  2:00  3:00  4:00  5:00  6:00 TIME


HEALTH vs TIME (Inverse relationship)

    100% │─────────
        │      ╲
     90% │       ╲────
        │            ╲
     70% │             ╲─────
        │                  ╲
     50% │ ⚠️ WARNING ──────╲
     30% │                   ╲──────
        │                        ╲ 🔴 CRITICAL
      0% │                         ╲────
    0:00  1:00  2:00  3:00  4:00  5:00  6:00 TIME
```

---

## Dashboard Color Coding

```
┌─────────────────────────────────────────────────────────────┐
│                    COLOR MEANINGS                            │
├─────────────────────────────────────────────────────────────┤
│                                                               │
│  🟢 GREEN   Healthy & Normal                                 │
│  ├─ Temperature: 200-450°C                                  │
│  ├─ Health: 70-100%                                         │
│  ├─ Status: EXCELLENT or GOOD                              │
│  └─ Action: Routine monitoring only                         │
│                                                               │
│  🟡 YELLOW  Warming / Degradation Detected                  │
│  ├─ Temperature: 450-550°C                                  │
│  ├─ Health: 50-69%                                          │
│  ├─ Status: WARNING                                         │
│  └─ Action: Schedule maintenance in next cycle              │
│                                                               │
│  🟠 ORANGE  Poor Condition / Urgent Action Needed           │
│  ├─ Temperature: 550-600°C                                  │
│  ├─ Health: 30-49%                                          │
│  ├─ Status: POOR                                            │
│  └─ Action: Emergency maintenance required                  │
│                                                               │
│  🔴 RED    Critical / Imminent Failure                      │
│  ├─ Temperature: 600°C+                                     │
│  ├─ Health: 0-29%                                           │
│  ├─ Status: CRITICAL                                        │
│  ├─ Anomalies: OVERHEAT, ENERGY_SPIKE                       │
│  └─ Action: STOP IMMEDIATELY - System shutdown              │
│                                                               │
└─────────────────────────────────────────────────────────────┘
```

---

## What Viewers Should See During Demo

### Phase 1: 0:00-1:00 (Fresh Engine)
**Visual:**
- 3D engine is **blue**, rotating smoothly
- Dashboard shows all **green** indicators
- Health score solid **100%** with "EXCELLENT" status

**Message:** "This is a brand new engine. Notice everything is green - optimal condition."

### Phase 2: 1:00-3:00 (Early Degradation)
**Visual:**
- 3D engine transitions blue → **green**
- Dashboard: First **yellow** indicators appear
- Health drops **100% → 75%**
- Temperature rises **260°C → 420°C**

**Message:** "As the engine operates, it starts to warm up. The digital twin is detecting this degradation in real-time."

### Phase 3: 3:00-4:30 (Warning Stage)
**Visual:**
- 3D engine transitions **green → yellow**
- Health reaches **50%** with "WARNING" status
- Temperature enters **WARM zone (450-550°C)**
- Dashboard shows yellow cards and alerts

**Message:** "Now it's in the warning zone. Maintenance should be scheduled. Without the digital twin, we wouldn't know it's degrading."

### Phase 4: 4:30-6:00 (Critical Stage)
**Visual:**
- 3D engine transitions **yellow → red**
- Health drops below **30%** to "CRITICAL"
- **OVERHEAT alert** appears in anomalies
- Temperature exceeds **550°C → 670°C**
- Engine rotates **aggressively** (visual instability)

**Message:** "This is critical. The engine would fail within minutes. The digital twin gave us 5+ minutes of warning - time to act."

---

## Key Moments to Point Out

1. **At 1:30** - "Health just dropped to 90% and status changed from EXCELLENT to GOOD. The digital twin is sensitive enough to detect early wear."

2. **At 3:00** - "Notice the status changed to WARNING - this triggers automatic alerts to the maintenance team. In traditional systems, this goes unnoticed."

3. **At 4:00** - "Temperature is now 610°C - critically high. The OVERHEAT alert appeared. This is when you'd ground the aircraft before failure."

4. **At 6:00** - "If we hadn't intervened, the engine would have catastrophically failed in minutes. Digital twins prevent that."

---

## Technical Notes

### Data Timestamps
- Each data point represents ~1 second of elapsed time
- Demo cycles every ~24 seconds (compressed view of ~6 minutes of engine operation)
- Real aircraft operations would be: 1000+ cycles = multiple weeks of flight time

### Sensor Mapping
- **Temperature (°C)** = Sensor S1 normalized to 200-600°C range
- **Energy (kW)** = Sensor S3 normalized to 200-1000 kW range
- **Health Score** = Composite of temp, degradation, variance, anomalies

### Calculation Speed
- Backend processes 1 data point per second
- Analytics recalculate every point
- WebSocket updates every 1 second
- Dashboard refreshes every 1 second

