# ✈️ Airplane Engine System - Digital Twin

A complete **Digital Twin** system for airplane engines that simulates a physical 3D model and analyzes real-time sensor data with a comprehensive analytics dashboard.

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│         PHYSICAL SYSTEM (Frontend)                          │
│  ┌──────────────────────────────────────────────────────┐   │
│  │  3D Engine Visualization (Three.js)                 │   │
│  │  - Rotating engine cylinder                         │   │
│  │  - Real-time sensor simulation                      │   │
│  │  - Energy & Temperature data                        │   │
│  └──────────────────────────────────────────────────────┘   │
│                         ↓ (WebSocket)                       │
├─────────────────────────────────────────────────────────────┤
│         DIGITAL TWIN (Backend - FastAPI)                    │
│  ┌──────────────────────────────────────────────────────┐   │
│  │  Data Collection & Storage                          │   │
│  │  - WebSocket receiver for sensor data               │   │
│  │  - Time-series data storage (circular buffer)       │   │
│  └──────────────────────────────────────────────────────┘   │
│  ┌──────────────────────────────────────────────────────┐   │
│  │  Analytics Engine                                   │   │
│  │  - Statistical analysis (min/max/avg)              │   │
│  │  - Anomaly detection                               │   │
│  │  - Health score calculation                        │   │
│  └──────────────────────────────────────────────────────┘   │
│  ┌──────────────────────────────────────────────────────┐   │
│  │  API Endpoints                                      │   │
│  │  - /engine          → Current state                │   │
│  │  - /engine/analytics → Comprehensive analytics    │   │
│  │  - /dashboard       → Analytics UI                 │   │
│  │  - /ws/engine       → WebSocket connection         │   │
│  └──────────────────────────────────────────────────────┘   │
│                         ↓ (REST API & WebSocket)            │
└─────────────────────────────────────────────────────────────┘
                         ↓
┌─────────────────────────────────────────────────────────────┐
│         ANALYTICS DASHBOARD (Frontend)                      │
│  - Real-time charts (energy & temperature trends)          │
│  - Engine health score with color coding                   │
│  - Anomaly alerts and warnings                             │
│  - Statistical summary (min/max/avg)                       │
└─────────────────────────────────────────────────────────────┘
```

## Components

### 1. **Frontend - 3D Physical Model** (`index.html` + `main.js`)
- **Purpose**: Simulates the physical airplane engine
- **Technology**: Three.js for 3D visualization
- **Features**:
  - 3D engine cylinder with rotation
  - Real-time sensor data simulation (energy 200-1000 kW, temperature 200-600°C)
  - Color-coded engine based on temperature (blue → green → red)
  - Connects to backend via WebSocket
  - Displays current energy and temperature

**Location**: `http://localhost:46171` (served by `npm run server`)

### 2. **Backend - Digital Twin Server** (`backend/server.py`)
- **Purpose**: Acts as the digital representation of the physical system
- **Technology**: FastAPI + Uvicorn + WebSocket
- **Key Classes**:
  - `EngineAnalytics`: Performs statistical and anomaly analysis
  
- **Features**:
  - Receives real-time sensor data from physical model via WebSocket
  - Stores historical data (300 data points ~5 minutes @ 1Hz)
  - Detects anomalies:
    - Temperature spikes (>2σ deviation)
    - Overheat warnings (>550°C)
    - Energy spikes
  - Calculates engine health score (0-100%)
  - Broadcasts analytics back to all connected clients

**Location**: `http://localhost:8000`

### 3. **Dashboard - Analytics UI** (`backend/dashboard.html`)
- **Purpose**: Visualizes real-time engine analytics
- **Technology**: Chart.js for visualizations
- **Features**:
  - **Status Cards**: Current energy, temperature, health score, system status
  - **Charts**: Energy and temperature trends (last 50 readings)
  - **Statistics**: Min/max/avg values
  - **Anomalies Panel**: Real-time alert display
  - **Health Score**: Visual bar with color coding (green/orange/red)
  - **Connection Status**: Shows WebSocket connection state

**Location**: `http://localhost:8000/dashboard`

## How It Works

### Data Flow

1. **Physical Model** (Frontend)
   - Simulates engine operation
   - Sends `{energy: ..., temp: ...}` every 1 second via WebSocket

2. **Digital Twin** (Backend)
   - Receives data → Stores in circular buffer (300 points max)
   - Analyzes: calculates statistics, detects anomalies, scores health
   - Sends analytics back via WebSocket to all connected clients

3. **Dashboard** (Browser)
   - Connects to backend WebSocket
   - Receives real-time analytics
   - Displays trends, alerts, and health metrics

### Real-time Data Flow

```
Frontend sends:    {energy: 450, temp: 380} 
                           ↓ (WebSocket)
Backend receives & analyzes
                           ↓
Backend broadcasts: {type: "sensor_update", energy: 450, temp: 380, 
                     health_score: 85, status: "normal", anomalies: [...]}
                           ↓
Dashboard updates all connected clients
```

## Setup & Running

### Prerequisites
- Node.js 16+ (for frontend)
- Python 3.8+ (for backend)

### Installation

```bash
# 1. Install frontend dependencies
npm install

# 2. Install backend dependencies
cd backend
pip install -r requirements.txt
cd ..
```

### Running the System

**Terminal 1: Start the Frontend**
```bash
npm run server
# Opens frontend at http://localhost:46171
```

**Terminal 2: Start the Backend**
```bash
npm run backend
# Backend runs at http://localhost:8000
```

**Terminal 3: Open the Dashboard**
```bash
# Open browser and navigate to:
http://localhost:8000/dashboard
```

### Access Points

| Component | URL | Purpose |
|-----------|-----|---------|
| Physical Model | http://localhost:46171 | 3D engine visualization |
| Backend API | http://localhost:8000 | REST API & WebSocket |
| Analytics Dashboard | http://localhost:8000/dashboard | Real-time analytics |
| Current Engine Data | http://localhost:8000/engine | JSON endpoint |
| Full Analytics | http://localhost:8000/engine/analytics | JSON analytics data |

## API Reference

### REST Endpoints

#### `GET /engine`
Returns current engine state and basic statistics.

```json
{
  "energy": 450,
  "temp": 380,
  "statistics": {
    "energy": {"min": 200, "max": 950, "avg": 500, "current": 450},
    "temp": {"min": 200, "max": 600, "avg": 400, "current": 380}
  },
  "health_score": 85,
  "timestamp": "2025-11-11T15:30:00"
}
```

#### `GET /engine/analytics`
Returns comprehensive analytics including anomalies and historical data.

```json
{
  "statistics": {...},
  "anomalies": {
    "anomalies": [...],
    "status": "normal" | "warning" | "critical"
  },
  "health_score": 85,
  "history": [
    {"energy": 450, "temp": 380, "timestamp": "..."},
    ...
  ]
}
```

### WebSocket: `/ws/engine`

**Receive (Frontend → Backend)**
```json
{"energy": 450, "temp": 380}
```

**Send (Backend → All Clients)**
```json
{
  "type": "sensor_update",
  "energy": 450,
  "temp": 380,
  "health_score": 85,
  "status": "normal",
  "anomalies": []
}
```

## Analytics Features

### Health Score Calculation
- Starts at 100%
- Decreases based on:
  - Temperature > 550°C: -30%
  - Temperature 500-550°C: -15%
  - High temperature variance: -10%
  - Critical anomalies: -20%
  - Warning anomalies: -10%

### Anomaly Detection
1. **Temperature Spike**: Deviation > 2σ from mean
2. **Overheat Alert**: Temperature > 550°C
3. **Energy Spike**: Deviation > 2σ from mean

### Status Levels
- **NORMAL**: No anomalies, health > 70%
- **WARNING**: Minor anomalies detected, health 40-70%
- **CRITICAL**: Serious anomalies or health < 40%

## Project Structure

```
AirplaneEngineSystem/
├── index.html              # Physical model UI
├── main.js                 # 3D engine visualization
├── package.json            # Frontend dependencies
├── backend/
│   ├── server.py          # FastAPI backend
│   ├── dashboard.html     # Analytics dashboard
│   └── requirements.txt    # Python dependencies
└── README.md
```

## Future Enhancements

- [ ] Predictive maintenance using ML
- [ ] Historical data export (CSV/JSON)
- [ ] Multi-engine support
- [ ] Alert notifications (email, SMS)
- [ ] Custom threshold configuration
- [ ] Data persistence (database)
- [ ] Advanced visualizations (3D charts)

## Digital Twin Concept

This project demonstrates the **Digital Twin** paradigm:
- **Physical Twin**: The 3D engine visualization simulating real engine behavior
- **Digital Twin**: The backend server processing, analyzing, and predicting
- **Mirror**: Real-time data synchronization between physical and digital representations
- **Purpose**: Monitor, analyze, and predict engine performance in real-time

The digital twin continuously mirrors the physical system's state and provides analytics that would be expensive or dangerous to compute on the actual aircraft engine.
