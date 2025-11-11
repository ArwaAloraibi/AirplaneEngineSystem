"""
Digital Twin Backend for Airplane Engine System
- Receives real-time sensor data from physical 3D model (frontend)
- Analyzes and stores historical data
- Provides analytics dashboard and API endpoints
- Loads real aircraft engine data from Kaggle dataset
"""

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.staticfiles import StaticFiles
from fastapi.responses import HTMLResponse, FileResponse
from fastapi.middleware.cors import CORSMiddleware
import json
import asyncio
from datetime import datetime, timedelta
from collections import deque
import statistics
import math
from data_loader import DataLoader
from pathlib import Path
import csv

app = FastAPI()

# CORS middleware to allow frontend to communicate
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ============ DATA STORAGE ============
# Store time-series data (keep last 300 readings ~ 5 minutes at 1Hz)
MAX_HISTORY = 300
sensor_history = deque(maxlen=MAX_HISTORY)

# Active WebSocket connections
active_connections = []

# Data loader for Kaggle dataset
# Use PM_train_DEMO.csv for 6-minute demo, or PM_train.csv for full dataset
# Use path relative to this file for reliability
_BACKEND_DIR = Path(__file__).resolve().parent
data_loader = DataLoader(str(_BACKEND_DIR / "data" / "PM_train_DEMO.csv"))  # Change to PM_train.csv for full data

# Enable a demo streamer when using the demo dataset (auto-feeds rows into sensor_history)
DEMO_STREAM = True if "DEMO" in data_loader.data_path.upper() else False

# Truth / labels stats (loaded from backend/data/PM_truth.csv if present)
# Use an absolute path relative to this file so it works regardless of CWD
TRUTH_PATH = Path(__file__).resolve().parent / "data" / "PM_truth.csv"
truth_stats = {
    "available": False,
    "total": 0,
    "failed": 0,
    "failure_rate": None,
}


def load_truth():
    """Load truth/labels CSV and compute failure statistics.

    Expected CSV format: id,failed  (failed = 0 or 1 or true/false)
    If file is missing or cannot be parsed, truth_stats['available'] will be False.
    """
    global truth_stats
    if not TRUTH_PATH.exists():
        truth_stats = {"available": False, "total": 0, "failed": 0, "failure_rate": None}
        return truth_stats

    try:
        total = 0
        failed = 0
        with TRUTH_PATH.open(newline='') as csvfile:
            reader = csv.reader(csvfile)
            # Attempt to skip header if it looks like one
            first = next(reader, None)
            if first is None:
                truth_stats = {"available": False, "total": 0, "failed": 0, "failure_rate": None}
                return truth_stats

            # If first row looks like header, try to detect header (contains non-numeric in second column)
            def is_header(row):
                if len(row) < 2:
                    return False
                try:
                    float(row[1])
                    return False
                except Exception:
                    return True

            if is_header(first):
                # first was header, continue with remaining rows
                pass
            else:
                # first looks like data — process it
                row = first
                total += 1
                val = row[1] if len(row) > 1 else row[0]
                try:
                    if str(val).strip().lower() in ("1", "true", "yes", "y"):
                        failed += 1
                except Exception:
                    pass

            for row in reader:
                if not row:
                    continue
                total += 1
                val = row[1] if len(row) > 1 else row[0]
                sval = str(val).strip().lower()
                if sval in ("1", "true", "yes", "y"):
                    failed += 1

        failure_rate = (failed / total * 100) if total > 0 else None
        truth_stats = {"available": True, "total": total, "failed": failed, "failure_rate": failure_rate}
        return truth_stats
    except Exception as e:
        truth_stats = {"available": False, "error": str(e), "total": 0, "failed": 0, "failure_rate": None}
        return truth_stats

# ============ ANALYSIS ENGINE ============

class EngineAnalytics:
    """Analyze engine sensor data with clear thresholds"""
    
    # ========== TEMPERATURE THRESHOLDS ==========
    TEMP_THRESHOLDS = {
        "optimal": (200, 350),      # Optimal operating range (green)
        "normal": (350, 450),       # Normal operating range (green)
        "warm": (450, 550),         # Elevated but acceptable (yellow)
        "critical": (550, 700),     # Dangerously hot (red)
    }
    
    # ========== HEALTH SCORE THRESHOLDS ==========
    # Health Score -> Status mapping
    # 90-100: EXCELLENT (green)   - New engine, optimal conditions
    # 70-89:  GOOD (light green)  - Normal degradation
    # 50-69:  WARNING (yellow)    - Noticeable degradation, schedule maintenance
    # 30-49:  POOR (orange)       - Significant degradation, urgent maintenance needed
    # 0-29:   CRITICAL (red)      - Engine failure imminent, stop immediately
    
    @staticmethod
    def get_temperature_status(temp):
        """Classify temperature as optimal/normal/warm/critical"""
        if temp < EngineAnalytics.TEMP_THRESHOLDS["optimal"][1]:
            return "optimal"
        elif temp < EngineAnalytics.TEMP_THRESHOLDS["normal"][1]:
            return "normal"
        elif temp < EngineAnalytics.TEMP_THRESHOLDS["warm"][1]:
            return "warm"
        else:
            return "critical"
    
    @staticmethod
    def get_status_from_health(health_score):
        """Map health score to system status"""
        if health_score >= 90:
            return "excellent"
        elif health_score >= 70:
            return "normal"
        elif health_score >= 50:
            return "warning"
        elif health_score >= 30:
            return "poor"
        else:
            return "critical"
    
    @staticmethod
    def get_statistics():
        """Calculate statistics from historical data"""
        # If we don't have a live history yet, fall back to sampling recent rows from the loaded dataset
        if not sensor_history:
            if data_loader.df is None:
                return {
                    "energy": {"min": 0, "max": 0, "avg": 0, "current": 0},
                    "temp": {"min": 0, "max": 0, "avg": 0, "current": 0, "status": EngineAnalytics.get_temperature_status(0)},
                    "pressure": {"min": 0, "max": 0, "avg": 0, "current": 0},
                    "data_points": 0
                }

            # use last N rows from the loaded dataframe as a reasonable fallback
            try:
                n = min(50, len(data_loader.df))
                tail_start = max(0, len(data_loader.df) - n)
                recent = [data_loader.get_sensor_data(i) for i in range(tail_start, tail_start + n)]
                recent = [r for r in recent if r is not None]

                energy_values = [r["energy"] for r in recent]
                temp_values = [r["temp"] for r in recent]
                pressure_values = [r["pressure"] for r in recent if r.get("pressure") is not None]

                return {
                    "energy": {
                        "min": min(energy_values) if energy_values else 0,
                        "max": max(energy_values) if energy_values else 0,
                        "avg": statistics.mean(energy_values) if energy_values else 0,
                        "current": energy_values[-1] if energy_values else 0
                    },
                    "temp": {
                        "min": min(temp_values) if temp_values else 0,
                        "max": max(temp_values) if temp_values else 0,
                        "avg": statistics.mean(temp_values) if temp_values else 0,
                        "current": temp_values[-1] if temp_values else 0,
                        "status": EngineAnalytics.get_temperature_status(temp_values[-1] if temp_values else 0)
                    },
                    "pressure": {
                        "min": min(pressure_values) if pressure_values else 0,
                        "max": max(pressure_values) if pressure_values else 0,
                        "avg": statistics.mean(pressure_values) if pressure_values else 0,
                        "current": pressure_values[-1] if pressure_values else 0
                    },
                    "data_points": len(recent)
                }
            except Exception:
                return {
                    "energy": {"min": 0, "max": 0, "avg": 0, "current": 0},
                    "temp": {"min": 0, "max": 0, "avg": 0, "current": 0, "status": EngineAnalytics.get_temperature_status(0)},
                    "pressure": {"min": 0, "max": 0, "avg": 0, "current": 0},
                    "data_points": 0
                }

        data = list(sensor_history)
        energy_values = [d["energy"] for d in data]
        temp_values = [d["temp"] for d in data]
        pressure_values = [d["pressure"] for d in data if d.get("pressure") is not None]

        return {
            "energy": {
                "min": min(energy_values),
                "max": max(energy_values),
                "avg": statistics.mean(energy_values),
                "current": energy_values[-1] if energy_values else 0
            },
            "temp": {
                "min": min(temp_values),
                "max": max(temp_values),
                "avg": statistics.mean(temp_values),
                "current": temp_values[-1] if temp_values else 0,
                "status": EngineAnalytics.get_temperature_status(temp_values[-1] if temp_values else 0)
            },
            "pressure": {
                "min": min(pressure_values) if pressure_values else 0,
                "max": max(pressure_values) if pressure_values else 0,
                "avg": statistics.mean(pressure_values) if pressure_values else 0,
                "current": pressure_values[-1] if pressure_values else 0
            },
            "data_points": len(data)
        }
    
    @staticmethod
    def detect_anomalies():
        """Detect anomalies in sensor data"""
        if len(sensor_history) < 10:
            return {"anomalies": [], "status": "normal"}
        
        data = list(sensor_history)
        recent_temps = [d["temp"] for d in data[-10:]]
        recent_energy = [d["energy"] for d in data[-10:]]
        
        anomalies = []
        
        # Temperature anomaly: sudden spike
        temp_avg = statistics.mean(recent_temps)
        temp_std = statistics.stdev(recent_temps) if len(recent_temps) > 1 else 0
        if temp_std > 0 and recent_temps[-1] > temp_avg + 2 * temp_std:
            anomalies.append({
                "type": "temperature_spike",
                "value": round(recent_temps[-1], 1),
                "threshold": round(temp_avg + 2 * temp_std, 1),
                "severity": "warning"
            })
        
        # Overheat warning (temp > 550°C)
        if recent_temps[-1] > 550:
            anomalies.append({
                "type": "overheat",
                "value": round(recent_temps[-1], 1),
                "threshold": 550,
                "severity": "critical"
            })
        
        # Energy spike
        energy_avg = statistics.mean(recent_energy)
        energy_std = statistics.stdev(recent_energy) if len(recent_energy) > 1 else 0
        if energy_std > 0 and recent_energy[-1] > energy_avg + 2 * energy_std:
            anomalies.append({
                "type": "energy_spike",
                "value": round(recent_energy[-1], 1),
                "threshold": round(energy_avg + 2 * energy_std, 1),
                "severity": "warning"
            })
        
        status = "critical" if any(a["severity"] == "critical" for a in anomalies) else \
                 "warning" if anomalies else "normal"
        
        return {
            "anomalies": anomalies,
            "status": status
        }
    
    @staticmethod
    def get_health_score():
        """
        Calculate engine health score (0-100)
        100: Brand new, optimal conditions
        70-99: Normal operation, acceptable degradation
        50-69: Warning zone, schedule maintenance
        30-49: Poor condition, urgent maintenance needed
        0-29: Critical, immediate action required
        """
        if not sensor_history:
            return 100
        
        stats = EngineAnalytics.get_statistics()
        anomalies_data = EngineAnalytics.detect_anomalies()
        
        # Start with 100 (perfect condition)
        score = 100
        
        # Temperature-based degradation
        current_temp = stats["temp"]["current"]
        if current_temp > 600:  # Extremely hot
            score -= 60
        elif current_temp > 550:  # Very hot (critical threshold)
            score -= 40
        elif current_temp > 500:  # Hot (warm threshold)
            score -= 20
        elif current_temp > 450:  # Warm (normal+ threshold)
            score -= 10
        
        # Degradation over time: compare current temp to min temp seen
        temp_min = stats["temp"]["min"]
        temp_increase = current_temp - temp_min
        # For every 50°C increase, lose 15 points
        if temp_increase > 50:
            score -= min(40, (temp_increase - 50) / 50 * 15)
        
        # Energy variance indicates instability
        energy_values = [d["energy"] for d in list(sensor_history)[-20:]]
        if len(energy_values) > 1:
            energy_std = statistics.stdev(energy_values)
            if energy_std > 100:
                score -= 10
        
        # Anomalies detected
        if anomalies_data["status"] == "critical":
            score -= 25
        elif anomalies_data["status"] == "warning":
            score -= 10
        
        return max(0, min(100, score))


def _get_engine_history(engine_id):
    """Return a list of history entries for the given engine id (most recent last)."""
    try:
        eid = int(engine_id)
    except Exception:
        return []
    return [d for d in list(sensor_history) if 'id' in d and int(d['id']) == eid]


def _compute_stats_from_list(data_list):
    """Compute statistics (energy/temp/pressure) from a list of sensor dicts."""
    if not data_list:
        # fallback to 0s
        return {
            "energy": {"min": 0, "max": 0, "avg": 0, "current": 0},
            "temp": {"min": 0, "max": 0, "avg": 0, "current": 0, "status": EngineAnalytics.get_temperature_status(0)},
            "pressure": {"min": 0, "max": 0, "avg": 0, "current": 0},
            "data_points": 0
        }

    energy_values = [d.get('energy', 0) for d in data_list if d.get('energy') is not None]
    temp_values = [d.get('temp', 0) for d in data_list if d.get('temp') is not None]
    pressure_values = [d.get('pressure') for d in data_list if d.get('pressure') is not None]

    return {
        "energy": {
            "min": min(energy_values) if energy_values else 0,
            "max": max(energy_values) if energy_values else 0,
            "avg": statistics.mean(energy_values) if energy_values else 0,
            "current": energy_values[-1] if energy_values else 0
        },
        "temp": {
            "min": min(temp_values) if temp_values else 0,
            "max": max(temp_values) if temp_values else 0,
            "avg": statistics.mean(temp_values) if temp_values else 0,
            "current": temp_values[-1] if temp_values else 0,
            "status": EngineAnalytics.get_temperature_status(temp_values[-1] if temp_values else 0)
        },
        "pressure": {
            "min": min(pressure_values) if pressure_values else 0,
            "max": max(pressure_values) if pressure_values else 0,
            "avg": statistics.mean(pressure_values) if pressure_values else 0,
            "current": pressure_values[-1] if pressure_values else 0
        },
        "data_points": len(data_list)
    }


def _detect_anomalies_from_list(data_list):
    """Detect anomalies using the same logic but on a provided list."""
    if len(data_list) < 10:
        return {"anomalies": [], "status": "normal"}

    recent = data_list[-10:]
    recent_temps = [d.get('temp', 0) for d in recent]
    recent_energy = [d.get('energy', 0) for d in recent]

    anomalies = []
    try:
        temp_avg = statistics.mean(recent_temps)
        temp_std = statistics.stdev(recent_temps) if len(recent_temps) > 1 else 0
        if temp_std > 0 and recent_temps[-1] > temp_avg + 2 * temp_std:
            anomalies.append({"type": "temperature_spike", "value": round(recent_temps[-1], 1), "threshold": round(temp_avg + 2 * temp_std, 1), "severity": "warning"})
        if recent_temps[-1] > 550:
            anomalies.append({"type": "overheat", "value": round(recent_temps[-1], 1), "threshold": 550, "severity": "critical"})

        energy_avg = statistics.mean(recent_energy)
        energy_std = statistics.stdev(recent_energy) if len(recent_energy) > 1 else 0
        if energy_std > 0 and recent_energy[-1] > energy_avg + 2 * energy_std:
            anomalies.append({"type": "energy_spike", "value": round(recent_energy[-1], 1), "threshold": round(energy_avg + 2 * energy_std, 1), "severity": "warning"})
    except Exception:
        pass

    status = "critical" if any(a["severity"] == "critical" for a in anomalies) else ("warning" if anomalies else "normal")
    return {"anomalies": anomalies, "status": status}


def _health_score_from_list(data_list):
    """Calculate health score for a given list of sensor readings using same rules as EngineAnalytics.get_health_score"""
    if not data_list:
        return 100

    stats = _compute_stats_from_list(data_list)
    anomalies = _detect_anomalies_from_list(data_list)
    score = 100
    current_temp = stats['temp']['current']
    if current_temp > 600:
        score -= 60
    elif current_temp > 550:
        score -= 40
    elif current_temp > 500:
        score -= 20
    elif current_temp > 450:
        score -= 10

    temp_min = stats['temp']['min']
    temp_increase = current_temp - temp_min
    if temp_increase > 50:
        score -= min(40, (temp_increase - 50) / 50 * 15)

    energy_values = [d.get('energy', 0) for d in data_list[-20:]]
    if len(energy_values) > 1:
        try:
            energy_std = statistics.stdev(energy_values)
            if energy_std > 100:
                score -= 10
        except Exception:
            pass

    if anomalies['status'] == 'critical':
        score -= 25
    elif anomalies['status'] == 'warning':
        score -= 10

    return max(0, min(100, score))

# ============ API ENDPOINTS ============


async def demo_streamer_task(interval: float = 1.0):
    """Background task to stream dataset rows into sensor_history at a regular interval.
    This simulates live data for demo purposes when using PM_train_DEMO.csv.
    """
    print(f"ℹ️ Demo streamer enabled — pushing dataset rows into history every {interval}s")
    while True:
        try:
            data = data_loader.get_next()
            if not data:
                # if dataset loops back, small pause
                await asyncio.sleep(interval)
                continue

            # enrich with timestamp
            data["timestamp"] = datetime.now().isoformat()

            # compute rul if possible
            try:
                if hasattr(data_loader, 'max_cycle_by_id') and data.get('id') is not None:
                    mid = int(data['id'])
                    maxc = data_loader.max_cycle_by_id.get(mid)
                    data['rul'] = int(maxc) - int(data['cycle']) if maxc is not None else None
                else:
                    data['rul'] = None
            except Exception:
                data['rul'] = None

            # append to history
            sensor_history.append(data)

            # broadcast minimal update to connected websockets
            response = {
                "type": "sensor_update",
                "pressure": data.get("pressure", None),
                "temp": data.get("temp", None),
                "energy": data.get("energy", None),
                "rul": data.get("rul", None),
                "id": data.get("id"),
                "cycle": data.get("cycle"),
            }
            for connection in list(active_connections):
                try:
                    await connection.send_json(response)
                except Exception:
                    pass

        except Exception as e:
            print(f"Demo streamer error: {e}")

        await asyncio.sleep(interval)


@app.on_event("startup")
async def _startup():
    # Ensure dataset and truth are loaded when app starts under uvicorn
    try:
        data_loader.load_data()
    except Exception as e:
        print(f"⚠️ Could not load dataset on startup: {e}")

    try:
        t = load_truth()
        if t.get('available'):
            print(f"✓ Truth file loaded on startup: total={t.get('total')} failed={t.get('failed')} failure_rate={t.get('failure_rate')}")
    except Exception as e:
        print(f"⚠️ Could not load truth file on startup: {e}")

    # start demo streamer if enabled
    if DEMO_STREAM:
        # schedule background task
        try:
            asyncio.create_task(demo_streamer_task(interval=1.0))
        except Exception as e:
            print(f"⚠️ Could not start demo streamer: {e}")

@app.get("/")
async def root():
    """Redirect to dashboard"""
    return {"message": "Digital Twin Backend Running", "endpoints": ["/engine", "/dashboard", "/ws/engine"]}

@app.get("/engine")
async def get_engine_data():
    """Get current engine data and basic analytics"""
    stats = EngineAnalytics.get_statistics()
    health = EngineAnalytics.get_health_score()
    # try to compute current RUL from last history item if possible
    rul_current = None
    if sensor_history:
        last = sensor_history[-1]
        if 'id' in last and 'cycle' in last and hasattr(data_loader, 'max_cycle_by_id'):
            maxc = data_loader.max_cycle_by_id.get(int(last['id'])) if data_loader.df is not None else None
            if maxc is not None:
                rul_current = maxc - int(last['cycle'])

    return {
        "pressure": stats.get("pressure", {}).get("current", 0),
        "temp": stats["temp"]["current"],
        "rul": rul_current,
        "statistics": stats,
        "health_score": health,
        "timestamp": datetime.now().isoformat()
    }

@app.get("/engine/analytics")
async def get_analytics():
    """Get comprehensive analytics"""
    stats = EngineAnalytics.get_statistics()
    anomalies = EngineAnalytics.detect_anomalies()
    health = EngineAnalytics.get_health_score()
    system_status = EngineAnalytics.get_status_from_health(health)
    
    # Get historical data for charts
    history = list(sensor_history)

    # Refresh truth/stats (if a truth file exists)
    truth = load_truth()

    # compute current RUL from history if possible
    rul_current = None
    if history:
        last = history[-1]
        if 'id' in last and 'cycle' in last and hasattr(data_loader, 'max_cycle_by_id'):
            try:
                mid = int(last['id'])
                maxc = data_loader.max_cycle_by_id.get(mid)
                if maxc is not None:
                    rul_current = int(maxc) - int(last['cycle'])
            except Exception:
                rul_current = None

    return {
        "statistics": stats,
        "anomalies": anomalies,
        "health_score": health,
        "system_status": system_status,
        "temp_status": stats["temp"]["status"],
        "history": history,
        "truth": truth,
        "rul_current": rul_current,
        "timestamp": datetime.now().isoformat()
    }


@app.get('/engine/list')
async def get_engine_list():
    """Return a list of engine IDs available in the demo dataset and in current history."""
    ids = set()
    # from dataset
    try:
        if data_loader.df is not None:
            # first column assumed to be engine id
            ids.update(int(x) for x in data_loader.df.iloc[:, 0].unique())
    except Exception:
        pass

    # from live history
    try:
        ids.update(int(d['id']) for d in list(sensor_history) if 'id' in d)
    except Exception:
        pass

    return {"engines": sorted(list(ids))}


@app.get('/engine/analytics/{engine_id}')
async def get_engine_analytics(engine_id: int):
    """Return per-engine analytics: statistics, anomalies, health_score, and recent history for that engine."""
    # prefer live history for that engine
    hist = _get_engine_history(engine_id)

    # if no live history, try to pull from dataset rows for that engine
    if not hist and data_loader.df is not None:
        try:
            # find indices where first column == engine_id
            matches = list(data_loader.df.index[data_loader.df.iloc[:, 0] == engine_id])
            # take up to last 150 rows for that engine
            if matches:
                indices = matches[-150:]
                hist = [data_loader.get_sensor_data(i) for i in indices]
                hist = [h for h in hist if h is not None]
        except Exception:
            hist = []

    stats = _compute_stats_from_list(hist)
    anomalies = _detect_anomalies_from_list(hist)
    health = _health_score_from_list(hist)

    # compute rul for most recent if possible
    rul_current = None
    if hist:
        last = hist[-1]
        if 'id' in last and 'cycle' in last and hasattr(data_loader, 'max_cycle_by_id'):
            try:
                mid = int(last['id'])
                maxc = data_loader.max_cycle_by_id.get(mid)
                if maxc is not None:
                    rul_current = int(maxc) - int(last['cycle'])
            except Exception:
                rul_current = None

    return {
        "engine_id": engine_id,
        "statistics": stats,
        "anomalies": anomalies,
        "health_score": health,
        "history": hist,
        "rul_current": rul_current,
        "timestamp": datetime.now().isoformat()
    }

@app.get("/engine/data/next")
async def get_next_data():
    """Get next data point from loaded dataset"""
    try:
        data = data_loader.get_next()
        if data:
            return {
                "pressure": data.get("pressure", None),
                "energy": data.get("energy", None),
                "temp": data.get("temp", None),
                "id": data.get("id"),
                "cycle": data.get("cycle"),
                "rul": (data_loader.max_cycle_by_id.get(data.get('id')) - data.get('cycle')) if hasattr(data_loader, 'max_cycle_by_id') and data.get('id') in data_loader.max_cycle_by_id else None,
                "timestamp": datetime.now().isoformat()
            }
        else:
            return {"error": "No more data"}
    except Exception as e:
        return {"error": str(e)}

@app.get("/engine/data/status")
async def get_data_status():
    """Get status of loaded dataset"""
    if data_loader.df is not None:
        return {
            "loaded": True,
            "total_records": len(data_loader.df),
            "current_index": data_loader.current_index,
            "columns": data_loader.columns
        }
    else:
        return {"loaded": False}

@app.get("/dashboard")
async def dashboard():
    """Serve analytics dashboard HTML"""
    dashboard_path = Path(__file__).resolve().parent / "dashboard.html"
    return FileResponse(dashboard_path)

# ============ WEBSOCKET ============

@app.websocket("/ws/engine")
async def websocket_engine(websocket: WebSocket):
    """WebSocket endpoint for real-time sensor data"""
    await websocket.accept()
    active_connections.append(websocket)
    
    print(f"✓ Client connected. Total connections: {len(active_connections)}")
    
    try:
        while True:
            # Receive data from physical model (frontend)
            data = await websocket.receive_text()
            sensor_data = json.loads(data)
            
            # Add timestamp
            sensor_data["timestamp"] = datetime.now().isoformat()
            
            # Compute pressure and RUL if possible, then store in history
            # pressure may be provided by the sender or already available in sensor_data
            if "pressure" not in sensor_data:
                # leave as None if not provided
                sensor_data["pressure"] = sensor_data.get("pressure", None)

            # compute RUL if dataset max cycles available
            if 'id' in sensor_data and 'cycle' in sensor_data and hasattr(data_loader, 'max_cycle_by_id'):
                try:
                    mid = int(sensor_data['id'])
                    maxc = data_loader.max_cycle_by_id.get(mid)
                    if maxc is not None:
                        sensor_data['rul'] = int(maxc) - int(sensor_data['cycle'])
                    else:
                        sensor_data['rul'] = None
                except Exception:
                    sensor_data['rul'] = None
            else:
                sensor_data['rul'] = None

            # Store in history
            sensor_history.append(sensor_data)
            
            # Perform analysis
            stats = EngineAnalytics.get_statistics()
            anomalies = EngineAnalytics.detect_anomalies()
            health = EngineAnalytics.get_health_score()
            
            # Send analytics back to all connected clients
            response = {
                "type": "sensor_update",
                "pressure": sensor_data.get("pressure", None),
                "energy": sensor_data.get("energy", 0),
                "temp": sensor_data.get("temp", 0),
                "rul": sensor_data.get("rul", None),
                "id": sensor_data.get("id", None),
                "cycle": sensor_data.get("cycle", None),
                "health_score": health,
                "status": anomalies["status"],
                "anomalies": anomalies["anomalies"]
            }
            
            # Broadcast to all connected clients
            for connection in active_connections:
                try:
                    await connection.send_json(response)
                except:
                    pass
            
            print(f"Energy: {sensor_data.get('energy', 0):.0f}kW | "
                  f"Temp: {sensor_data.get('temp', 0):.0f}°C | "
                  f"Health: {health:.0f}% | Status: {anomalies['status']}")
    
    except WebSocketDisconnect:
        active_connections.remove(websocket)
        print(f"✗ Client disconnected. Total connections: {len(active_connections)}")
    except Exception as e:
        print(f"Error: {e}")
        if websocket in active_connections:
            active_connections.remove(websocket)

# ============ STARTUP ============

if __name__ == "__main__":
    import uvicorn
    
    # Load dataset
    try:
        data_loader.load_data()
        print(f"\n✓ Dataset loaded: {len(data_loader.df)} records available for streaming")
    except Exception as e:
        print(f"\n✗ Warning: Could not load dataset: {e}")
        print("  The system will still work, but will use data from WebSocket connections")

    # Load truth/labels (if present) and print stats
    try:
        t = load_truth()
        if t.get('available'):
            print(f"\n✓ Truth file loaded: total={t.get('total')} failed={t.get('failed')} failure_rate={t.get('failure_rate'):.2f}%")
        else:
            print("\nℹ️ Truth file not provided (backend/data/PM_truth.csv) — failure-rate display disabled")
    except Exception as e:
        print(f"\n✗ Could not read truth file: {e}")
    
    print("\n" + "="*60)
    print("🚀 AIRPLANE ENGINE DIGITAL TWIN - BACKEND SERVER")
    print("="*60)
    print("Backend running on: http://localhost:8000")
    print("Dashboard:         http://localhost:8000/dashboard")
    print("WebSocket:         ws://localhost:8000/ws/engine")
    print("Data Source:       Kaggle Aircraft Sensor Dataset (PM_train.csv)")
    print("="*60 + "\n")
    
    uvicorn.run(app, host="0.0.0.0", port=8000)
