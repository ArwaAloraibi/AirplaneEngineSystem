// Simple Digital Twin backend in Node.js to power the frontend
// - HTTP GET /engine/data/next returns simulated sensor data
// - WebSocket /ws/engine echoes analytics and status

const express = require('express');
const cors = require('cors');
const http = require('http');
const WebSocket = require('ws');
const fs = require('fs');
const path = require('path');

const PORT = process.env.PORT || 8000;

const app = express();
app.use(cors());

// Simple in-memory simulated engine state
let cycle = 0;
let engineId = 2;

// ===== Dataset loading (PM_train.csv) =====
// Tries a few common locations. If not found, falls back to simulation.
const candidatePaths = [
  path.join(process.cwd(), 'PM_train.csv'),
  path.join(process.cwd(), 'backend', 'data', 'PM_train.csv'),
  path.join(process.cwd(), 'data', 'PM_train.csv'),
];

let dataset = null; // array of rows
let datasetIdx = 0;
let sensorRanges = { s2: { min: 0, max: 1 }, s3: { min: 0, max: 1 } };
let truth = { available: false, failure_rate: null, failed: null, total: null };
let truthPath = null;

function tryLoadDataset() {
  for (const p of candidatePaths) {
    if (fs.existsSync(p)) {
      try {
        const text = fs.readFileSync(p, 'utf8');
        const lines = text.split(/\r?\n/).filter((l) => l.trim().length > 0);
        if (lines.length === 0) continue;

        // Determine if header exists (first token not a number)
        const firstTokens = lines[0].trim().split(/\s+|,\s*/);
        const hasHeader = isNaN(Number(firstTokens[0]));
        const start = hasHeader ? 1 : 0;

        const rows = [];
        for (let i = start; i < lines.length; i++) {
          const tokens = lines[i].trim().split(/\s+|,\s*/);
          if (tokens.length < 3) continue;
          const id = Number(tokens[0]);
          const cyc = Number(tokens[1]);
          // The next 3 are settings, then s1..s21 (total 3+21=24 columns after id,cycle)
          const settings = tokens.slice(2, 5).map(Number);
          const sensors = tokens.slice(5).map(Number);
          rows.push({ id, cycle: cyc, settings, sensors });
        }

        if (rows.length > 0) {
          dataset = rows;
          // Establish ranges for s2 (index 1) and s3 (index 2)
          const s2vals = rows.map(r => (Array.isArray(r.sensors) ? r.sensors[1] : undefined)).filter(v => typeof v === 'number' && !Number.isNaN(v));
          const s3vals = rows.map(r => (Array.isArray(r.sensors) ? r.sensors[2] : undefined)).filter(v => typeof v === 'number' && !Number.isNaN(v));
          if (s2vals.length) {
            sensorRanges.s2.min = Math.min(...s2vals);
            sensorRanges.s2.max = Math.max(...s2vals);
          }
          if (s3vals.length) {
            sensorRanges.s3.min = Math.min(...s3vals);
            sensorRanges.s3.max = Math.max(...s3vals);
          }
          console.log(`Loaded dataset from ${p} with ${rows.length} rows`);
          console.log(`s2 range: [${sensorRanges.s2.min}, ${sensorRanges.s2.max}] | s3 range: [${sensorRanges.s3.min}, ${sensorRanges.s3.max}]`);
          return;
        }
      } catch (e) {
        console.warn(`Failed to parse dataset at ${p}:`, e.message);
      }
    }
  }
  console.warn('PM_train.csv not found. Falling back to simulated readings.');
}

tryLoadDataset();

function tryLoadTruth() {
  const truthCandidates = [
    path.join(process.cwd(), 'PM_truth.csv'),
    path.join(process.cwd(), 'backend', 'data', 'PM_truth.csv'),
    path.join(process.cwd(), 'data', 'PM_truth.csv'),
  ];
  for (const p of truthCandidates) {
    if (fs.existsSync(p)) {
      try {
        const text = fs.readFileSync(p, 'utf8');
        const lines = text.split(/\r?\n/).filter((l) => l.trim().length > 0);
        if (lines.length === 0) continue;
        // Tokenize first line to detect format
        const firstTokens = lines[0].trim().split(/\s+|,\s*/);
        const hasHeader = isNaN(Number(firstTokens[0]));
        const start = hasHeader ? 1 : 0;

        // Parse all lines to numeric arrays
        const rows = [];
        for (let i = start; i < lines.length; i++) {
          const toks = lines[i].trim().split(/\s+|,\s*/).filter(Boolean);
          const nums = toks.map((t) => Number(t));
          if (nums.some((n) => Number.isNaN(n))) continue;
          rows.push(nums);
        }
        if (!rows.length) continue;

        // Detect RUL truth format (CMAPSS): two columns [RUL, engine_index] where engine_index increments
        let looksLikeRulTruth = false;
        if (rows[0].length >= 2) {
          let increasing = true;
          for (let i = 1; i < rows.length; i++) {
            if (!(rows[i][1] > rows[i-1][1])) { increasing = false; break; }
          }
          looksLikeRulTruth = increasing;
        }

        if (looksLikeRulTruth) {
          const ruls = rows.map(r => r[0]);
          const total = ruls.length;
          const minR = Math.min(...ruls);
          const maxR = Math.max(...ruls);
          const meanR = ruls.reduce((a,b)=>a+b,0)/total;
          const THRESH = Number(process.env.TRUTH_AT_RISK_THRESHOLD || 20);
          const atRisk = ruls.filter(v => v <= THRESH).length;
          truth = {
            available: true,
            type: 'rul',
            total,
            min_rul: minR,
            max_rul: maxR,
            mean_rul: meanR,
            at_risk_threshold: THRESH,
            at_risk_count: atRisk,
            at_risk_rate: total > 0 ? (atRisk / total) * 100 : 0,
            failure_rate: null,
            failed: null
          };
          truthPath = p;
          console.log(`Loaded RUL truth from ${p}: total=${total}, at-risk (<=${THRESH})=${atRisk} -> ${(truth.at_risk_rate).toFixed(1)}%`);
        } else {
          // Otherwise, assume failure flag format: one column per line implies failure entries, or two columns with flag in second
          let total = 0, failed = 0;
          for (const arr of rows) {
            if (arr.length === 1) { total += 1; failed += 1; }
            else { total += 1; if (arr[1] > 0) failed += 1; }
          }
          truth = {
            available: true,
            failed,
            total,
            failure_rate: total > 0 ? (failed / total) * 100 : 0,
          };
          truthPath = p;
          console.log(`Loaded failure flags from ${p}: ${failed}/${total} -> ${truth.failure_rate.toFixed(1)}%`);
        }
        return;
      } catch (e) {
        console.warn(`Failed to parse truth at ${p}:`, e.message);
      }
    }
  }
  truth = { available: false, failure_rate: 0, failed: 0, total: 0 };
}

tryLoadTruth();

// Optional: auto-reload truth if the file changes
if (truthPath) {
  try {
    let reloadTimer = null;
    fs.watch(truthPath, { persistent: false }, () => {
      clearTimeout(reloadTimer);
      reloadTimer = setTimeout(() => {
        console.log('Detected change in PM_truth.csv, reloading...');
        tryLoadTruth();
      }, 200);
    });
  } catch (e) {
    console.warn('Could not watch PM_truth.csv for changes:', e.message);
  }
}

// Small admin route to inspect truth on demand
app.get('/truth', (req, res) => {
  res.json(truth);
});

function clamp01(x){ return x < 0 ? 0 : x > 1 ? 1 : x; }

function mapSensors(row){
  // Normalize s2 and s3 to 0..1 based on observed ranges
  const s2 = row.sensors?.[1];
  const s3 = row.sensors?.[2];
  const normS2 = (typeof s2 === 'number') ? clamp01((s2 - sensorRanges.s2.min) / ((sensorRanges.s2.max - sensorRanges.s2.min) || 1)) : 0.5;
  const normS3 = (typeof s3 === 'number') ? clamp01((s3 - sensorRanges.s3.min) / ((sensorRanges.s3.max - sensorRanges.s3.min) || 1)) : 0.5;
  // Map to reasonable visualization ranges
  const temp = 250 + normS2 * 400;    // 250..650 °C
  const energy = 200 + normS3 * 250;  // 200..450 kW
  const pressure = 100 + (temp - 250) * 0.3; // simple proxy
  return { temp, energy, pressure };
}

function readingFromDataset() {
  if (!dataset || dataset.length === 0) return null;
  const row = dataset[datasetIdx];
  datasetIdx = (datasetIdx + 1) % dataset.length;
  const mapped = mapSensors(row);
  engineId = row.id;
  cycle = row.cycle;
  return { id: row.id, cycle: row.cycle, energy: mapped.energy, temp: mapped.temp, pressure: mapped.pressure };
}

function simulateReading() {
  cycle += 1;
  // Simulate energy and temperature with smooth-ish variations
  const energy = 300 + 80 * Math.sin(cycle / 10) + 40 * Math.random();
  const temp = 320 + 150 * Math.abs(Math.sin(cycle / 18)) + 20 * Math.random();
  const pressure = 100 + (temp - 250) * 0.3;
  return { id: engineId, cycle, energy, temp, pressure };
}

// REST endpoint used by the frontend
app.get('/engine/data/next', (req, res) => {
  const data = readingFromDataset() || simulateReading();
  res.json(data);
});

// Optional minimal dashboard endpoint to avoid 404 when clicking the link
app.get('/engine/list', (req, res) => {
  if (!dataset) return res.json({ engines: [engineId] });
  const ids = Array.from(new Set(dataset.map(r => r.id)));
  res.json({ engines: ids });
});

function computeRulForId(id) {
  if (!dataset) return null;
  const rows = dataset.filter(r => r.id === id);
  if (rows.length === 0) return null;
  const maxCycle = Math.max(...rows.map(r => r.cycle));
  // current cycle tracked globally if same id, else assume latest row
  const currentCycle = (engineId === id) ? cycle : Math.max(...rows.map(r => r.cycle));
  return Math.max(0, maxCycle - currentCycle);
}

function buildAnalyticsPayload(id) {
  if (!dataset) return { error: 'dataset_not_loaded' };
  // Use a moving window up to the current streaming index so charts move over time
  const upto = datasetIdx > 0 ? datasetIdx : dataset.length;
  const windowRows = dataset.slice(0, upto);
  const rows = (typeof id === 'number' && !Number.isNaN(id))
    ? windowRows.filter(r => r.id === id)
    : windowRows;
  if (!rows || rows.length === 0) return { error: 'engine_not_found' };

  // compute temp, energy, pressure series using same mapping
  const mapped = rows.map(r => ({ row: r, mapped: mapSensors(r) }));
  const temps = mapped.map(x => x.mapped.temp);
  const energies = mapped.map(x => x.mapped.energy);
  const pressures = mapped.map(x => x.mapped.pressure);

  const statistics = {
    pressure: {
      min: Math.min(...pressures),
      max: Math.max(...pressures),
      current: pressures[pressures.length - 1]
    },
    temp: {
      min: Math.min(...temps),
      max: Math.max(...temps),
      current: temps[temps.length - 1]
    }
  };

  const N = 60;
  const recent = mapped.slice(-N);
  const history = recent.map(x => ({ id: x.row.id, cycle: x.row.cycle, temp: x.mapped.temp, pressure: x.mapped.pressure }));

  const health_score = computeHealth(energies[energies.length - 1], temps[temps.length - 1]);
  const status = health_score > 70 ? 'normal' : health_score > 40 ? 'warning' : 'critical';
  const rul = (typeof id === 'number' && !Number.isNaN(id)) ? computeRulForId(id) : null;

  // Anomaly detection on recent window
  function detectAnomalies(recentList) {
    const result = [];
    const T_OVERHEAT = 550;
    const P_HIGH = 200;
    const E_HIGH = 430;
    const DT_SPIKE = 40; // deg C between samples

    for (let i = 0; i < recentList.length; i++) {
      const t = recentList[i].mapped.temp;
      const p = recentList[i].mapped.pressure;
      const e = recentList[i].mapped.energy;
      if (t > T_OVERHEAT) result.push({ type: 'overheat', severity: 'critical', value: t, threshold: T_OVERHEAT });
      if (p > P_HIGH) result.push({ type: 'high_pressure', severity: 'warning', value: p, threshold: P_HIGH });
      if (e > E_HIGH) result.push({ type: 'high_energy', severity: 'warning', value: e, threshold: E_HIGH });
      if (i > 0) {
        const tPrev = recentList[i - 1].mapped.temp;
        if (Math.abs(t - tPrev) > DT_SPIKE) {
          result.push({ type: 'temp_spike', severity: 'warning', value: t - tPrev, threshold: DT_SPIKE });
        }
      }
    }
    // Keep most recent 5 anomalies
    return result.slice(-5);
  }

  const anomalies = detectAnomalies(mapped.slice(-N));

  return { statistics, history, anomalies, status, health_score, rul_current: rul, truth };
}

app.get('/engine/analytics', (req, res) => {
  const payload = buildAnalyticsPayload(engineId);
  res.json(payload);
});

app.get('/engine/analytics/:id', (req, res) => {
  const id = Number(req.params.id);
  const payload = buildAnalyticsPayload(id);
  res.json(payload);
});

app.get('/dashboard', (req, res) => {
  res.sendFile(path.join(__dirname, 'dashboard.html'));
});

// Redirect root to dashboard so both http://localhost:8000/ and http://127.0.0.1:8000/ work
app.get('/', (req, res) => {
  res.redirect('/dashboard');
});

const server = http.createServer(app);

// WebSocket server mounted on the same HTTP server
const wss = new WebSocket.Server({ noServer: true });
const clients = new Set();

function computeHealth(energy, temp) {
  // Unified health score based on mapped ranges
  // Penalty starts above moderate thresholds, reaches 0 near upper bounds
  let score = 100;
  score -= Math.max(0, (temp - 450) / 2);   // 450->650 maps to 0..100
  score -= Math.max(0, (energy - 350) / 4); // 350->750 would be 100, but energy is ~200..450 so limited impact
  score = Math.max(0, Math.min(100, Math.round(score)));
  return score;
}

wss.on('connection', (ws) => {
  clients.add(ws);
  ws.send(JSON.stringify({ message: 'Connected to Digital Twin WS' }));

  ws.on('message', (msg) => {
    try {
      const payload = JSON.parse(msg.toString());
      const { energy, temp } = payload;
      const e = typeof energy === 'number' ? energy : 0;
      const t = typeof temp === 'number' ? temp : 0;
      const health_score = computeHealth(e, t);
      const status = health_score > 70 ? 'normal' : health_score > 40 ? 'warning' : 'critical';
      const pressure = 100 + (t - 250) * 0.3;
      const out = JSON.stringify({ energy: Number(energy ?? 0), temp: Number(temp ?? 0), pressure: Number(pressure), health_score, status });
      for (const c of clients) {
        if (c.readyState === WebSocket.OPEN) c.send(out);
      }
    } catch (e) {
      // ignore malformed messages
    }
  });

  ws.on('close', () => { clients.delete(ws); });
});

server.on('upgrade', (req, socket, head) => {
  if (req.url === '/ws/engine') {
    wss.handleUpgrade(req, socket, head, (ws) => {
      wss.emit('connection', ws, req);
    });
  } else {
    socket.destroy();
  }
});

server.listen(PORT, () => {
  console.log(`Digital Twin backend listening on http://localhost:${PORT}`);
});
