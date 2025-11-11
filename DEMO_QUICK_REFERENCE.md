# 6-MINUTE DEMO - QUICK REFERENCE CARD

## System Status Classification

### Temperature Status 🌡️
```
🟢 OPTIMAL:   200-350°C   (Fresh engine, ideal)
🟢 NORMAL:    350-450°C   (Normal operation)
🟡 WARM:      450-550°C   (Elevated, monitor)
🔴 CRITICAL:  550-700°C   (Emergency, stop!)
```

### Health Score & System Status 💚
```
🟢 EXCELLENT (90-100%)   →  "Green light, go!"
🟢 GOOD      (70-89%)    →  "Normal operations"
🟡 WARNING   (50-69%)    →  "Schedule maintenance"
🟠 POOR      (30-49%)    →  "Urgent maintenance!"
🔴 CRITICAL  (0-29%)     →  "STOP! Engine failure!"
```

### Anomaly Types ⚠️
```
⚠️  Temperature Spike     = Sudden heat spike (watch for overheat)
🔴 Overheat Alert        = Temp > 550°C (CRITICAL, shutdown required)
⚠️  Energy Spike         = Unusual power consumption (mechanical issue)
```

---

## Demo Dataset - What You'll See

### Progression Timeline (24 data points, ~6 minutes @ 1Hz)

| Time | Cycles | Temp | Health | What's Happening | 💡 Talk Points |
|------|--------|------|--------|------------------|----------------|
| 0:00 | 1-6 | 237°C | 100% | Fresh engine startup | "Engine is cold, perfect condition" |
| 1:00 | 50 | 260°C | 92% | Early wear beginning | "Slight temperature rise, normal" |
| 2:00 | 200 | 420°C | 75% | Degradation visible | "Heat building up, status changes to WARNING" |
| 3:00 | 400 | 530°C | 50% | Critical threshold | "Temperature hitting critical zone (450-550°C)" |
| 4:00 | 800 | 610°C | 35% | Engine in distress | "NOW it's POOR status - immediate maintenance needed" |
| 5:00 | 1200 | 650°C | 15% | Near failure | "Temperature CRITICAL - health score plummeting" |
| 6:00 | 1400 | 670°C | 8% | Imminent failure | "Engine failure imminent - would shut down" |

### What Changes at Each Stage:

**0:00-1:00 (EXCELLENT stage)**
- Temperature: 237°C → 260°C (barely warming)
- Health: 100% → 92% (minimal loss)
- 3D Engine: Stays blue, calm rotation
- Dashboard: All green

**1:00-3:00 (GOOD → WARNING stage)**
- Temperature: 260°C → 530°C (steady climb)
- Health: 92% → 50% (noticeable drop)
- 3D Engine: Blue → Green → Yellow (color shift visible)
- Dashboard: First yellow indicators appear
- Status: Changes from "EXCELLENT" to "GOOD" to "WARNING"

**3:00-6:00 (WARNING → CRITICAL stage)**
- Temperature: 530°C → 670°C (rapid acceleration)
- Health: 50% → 8% (free fall)
- 3D Engine: Yellow → Red (dramatic color change)
- Dashboard: Red alerts and warnings multiply
- Status: "WARNING" → "POOR" → "CRITICAL"
- Anomaly Alert: "OVERHEAT" appears when temp > 550°C

---

## Key Demonstrations

### #1: Real-Time Temperature Monitoring
"Watch the temperature on the dashboard - it's reading directly from our Kaggle aircraft sensor data. As the engine operates, temperature naturally rises due to friction and thermal stress."

### #2: Health Score as Early Warning
"The health score isn't just a random number. It combines multiple sensor inputs to give us ONE metric that shows the engine's overall condition. Notice how it drops well before catastrophic failure."

### #3: Predictive Maintenance Value
"In traditional maintenance, we service engines on a fixed schedule. With a digital twin, we know EXACTLY when maintenance is needed - saving time, money, and improving safety."

### #4: Real Dataset, Real Degradation Pattern
"This isn't simulated data - these are real aircraft engines from the NASA/Kaggle dataset. The degradation pattern you're seeing is based on actual engine performance."

### #5: Digital Twin Concept
- **Left side**: 3D Model (physical behavior) - shows what's happening NOW
- **Right side**: Analytics Dashboard (digital twin) - shows why it's happening and what's next
- **Together**: You see the complete picture of engine health

---

## Talking Points by Time

### At 0:00 (Start of Demo)
"This is a real 3D aircraft engine model connected to a digital twin backend. We're loading real sensor data from the Kaggle aircraft dataset. The engine starts in perfect condition - cool (237°C) with 100% health."

### At 1:30 (Early degradation)
"See how the temperature is rising? And the health score is dropping - now at 90%. The digital twin is already detecting early signs of wear. In a traditional system, this would go unnoticed until failure."

### At 3:00 (Warning stage)
"Now we're seeing serious degradation. Temperature has jumped to 420°C - the status changed from EXCELLENT to GOOD to WARNING. The dashboard is showing yellow alerts. Maintenance should be scheduled NOW."

### At 4:30 (Critical stage)
"This is where it gets critical. Temperature is 610°C - way above normal. Health is down to 35%. The engine status is now POOR. Without intervention, failure will occur very soon."

### At 6:00 (Failure imminent)
"And here we see complete failure - health at 8%, temperature at 670°C, status CRITICAL. This engine would have to be shut down immediately. But look - the digital twin gave us 5+ minutes of warning! That's time to schedule maintenance, prepare replacement parts, and prevent catastrophic failure."

---

## Dashboard Sections to Highlight

### Status Cards (Top Row)
- **Current Energy**: Shows kW consumption (rises with degradation)
- **Current Temperature**: Real sensor reading (climbs as demo progresses)
- **Health Score**: Big number in center (color-coded green→yellow→red)
- **System Status**: Text indicator (Excellent→Good→Warning→Poor→Critical)

### Charts (Middle)
- **Energy Trend**: Line chart showing power consumption over time
- **Temperature Trend**: Line chart showing heat increase (most important!)

### Statistics Panel (Bottom Left)
- Min/Max/Avg values for energy and temperature
- Shows the full range of data seen so far

### Anomalies Panel (Bottom Right)
- Appears empty initially
- At cycle 800+: "OVERHEAT" alert appears when temp > 550°C
- Shows severity level (warning vs critical)

---

## Commands for Demo Setup

### Before Demo: Start Systems
```bash
# Terminal 1: Frontend 3D Model
npm run server

# Terminal 2: Backend with Demo Data
npm run backend

# Terminal 3: Open Dashboard in Browser
Open http://localhost:8000/dashboard
```

### Monitoring Logs During Demo
Backend terminal will show:
```
Energy: 237kW | Temp: 237°C | Health: 100% | Status: excellent
Energy: 260kW | Temp: 243°C | Health: 95%  | Status: normal
Energy: 420kW | Temp: 422°C | Health: 60%  | Status: warning
Energy: 610kW | Temp: 610°C | Health: 35%  | Status: poor
Energy: 670kW | Temp: 670°C | Health: 8%   | Status: critical
```

### Post-Demo: Reset for Next Run
```bash
# Kill backend
lsof -ti:8000 | xargs kill -9

# Restart backend (data loops automatically)
npm run backend
```

---

## Common Questions During Demo

**Q: "Isn't the temperature rise too fast?"**
A: "This is 24 operational cycles compressed into 6 minutes - like fast-forwarding through a day of operation. Real engines would take weeks to show this degradation."

**Q: "How do you know when to do maintenance?"**
A: "When the health score drops to 50%, we schedule maintenance. This gives us time to plan without risking failure. Traditional maintenance on a fixed schedule might miss degradation like this."

**Q: "What if the engine fails anyway?"**
A: "The digital twin alerts us BEFORE failure, giving maintenance teams time to act. Without it, you only know about problems after breakdown, which costs more and endangers operations."

**Q: "Can you use this on real aircraft?"**
A: "Absolutely! Airlines use digital twins for predictive maintenance. It's already saving the industry millions in costs and improving safety."

**Q: "Where does the data come from?"**
A: "This is real data from the NASA Kaggle dataset - 20,631 records of actual aircraft engine performance. We're using 24 key data points for this demo."

---

## What You Need to Say

### Opening (30 seconds)
"Today I'm showing you a digital twin - a virtual copy of a physical system. On the left, you see the 3D engine model. On the right, the analytics dashboard. Together, they show how digital twins predict maintenance needs before failure occurs."

### Middle (4 minutes)
"Watch what happens. [Play demo] The temperature starts at 237°C and gradually rises. The health score drops from 100% to 8%. The digital twin detected every stage of degradation and alerted us. Traditional maintenance wouldn't catch this until too late."

### Closing (90 seconds)
"This is the value of a digital twin: early warning, data-driven decisions, and prevented failures. In aviation, this translates to: safer flights, lower maintenance costs, and less downtime. The data is real, the analysis is real, and the results speak for themselves."

---

## Color Coding Quick Reference

```
🟢 Green  = Healthy (Temp: 200-450°C, Health: 70-100%)
🟡 Yellow = Warning (Temp: 450-550°C, Health: 50-69%)
🔴 Red    = Critical (Temp: 550°C+, Health: 0-49%)
```

Watch the 3D engine change colors as it degrades. This visual feedback is powerful for understanding the concept!

