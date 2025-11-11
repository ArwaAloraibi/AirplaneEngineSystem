import * as THREE from 'https://cdn.jsdelivr.net/npm/three@0.160.0/build/three.module.js';

// --- Scene & Camera ---
const scene = new THREE.Scene();
scene.background = new THREE.Color(0xb0e0e6); // light sky blue

const camera = new THREE.PerspectiveCamera(
  75,
  window.innerWidth / window.innerHeight,
  0.1,
  1000
);
camera.position.set(0, 2, 8);
camera.lookAt(0, 0, 0);

const renderer = new THREE.WebGLRenderer({ antialias: true });
renderer.setSize(window.innerWidth, window.innerHeight);
document.body.appendChild(renderer.domElement);

// --- Lighting ---
const pointLight = new THREE.PointLight(0xffffff, 2);
pointLight.position.set(5, 5, 5);
scene.add(pointLight);

const ambientLight = new THREE.AmbientLight(0xffffff, 0.5);
scene.add(ambientLight);

// --- Airplane fuselage shell ---
const fuselageGeometry = new THREE.CylinderGeometry(3, 3, 8, 32, 1, true);
const fuselageMaterial = new THREE.MeshStandardMaterial({
  color: 0xd3d3d3,
  side: THREE.BackSide,
  transparent: true,
  opacity: 0.8
});
const fuselage = new THREE.Mesh(fuselageGeometry, fuselageMaterial);
fuselage.rotation.z = Math.PI / 2;
scene.add(fuselage);

// --- Engine Cylinder ---
const engineGeometry = new THREE.CylinderGeometry(1, 1, 2, 32);
const engineMaterial = new THREE.MeshStandardMaterial({ color: 0x0000ff });
const engine = new THREE.Mesh(engineGeometry, engineMaterial);
engine.rotation.z = Math.PI / 2;
scene.add(engine);

// --- Overlay UI ---
const energyEl = document.getElementById('energy');
const tempEl = document.getElementById('temp');

// --- Engine Simulation (replaced with real data streaming) ---
let engineEnergy = 0, engineTemp = 0;

async function fetchRealData() {
  try {
    const response = await fetch("http://localhost:8000/engine/data/next");
    const data = await response.json();
    
    if (data.error) {
      console.warn("⚠️ Dataset ended, looping...");
      return;
    }
    
    engineEnergy = data.energy;
    engineTemp = data.temp;

    energyEl.textContent = engineEnergy.toFixed(0);
    tempEl.textContent = engineTemp.toFixed(0);

    // Map temperature to color: blue → green → red
    let color;
    if (engineTemp < 350) color = new THREE.Color(0x0000ff);       // blue
    else if (engineTemp < 500) color = new THREE.Color(0x00ff00);  // green
    else color = new THREE.Color(0xff0000);                         // red

    engine.material.color.copy(color);
    
    // Also send to backend via WebSocket (if connected)
    if (ws && ws.readyState === WebSocket.OPEN) {
      ws.send(JSON.stringify({
        energy: engineEnergy,
        temp: engineTemp,
        id: data.id,
        cycle: data.cycle
      }));
    }
  } catch (error) {
    console.warn("Could not fetch real data:", error);
  }
}

// Stream data every 1 second (matches dataset cycle rate)
setInterval(fetchRealData, 1000);

// --- Animate Engine Rotation ---
function animate() {
  requestAnimationFrame(animate);
  engine.rotation.x += 0.01;
  engine.rotation.y += 0.02;
  renderer.render(scene, camera);
}
animate();

// --- Handle Window Resize ---
window.addEventListener('resize', () => {
  camera.aspect = window.innerWidth / window.innerHeight;
  camera.updateProjectionMatrix();
  renderer.setSize(window.innerWidth, window.innerHeight);
});

// --- WebSocket to Digital Twin ---
const ws = new WebSocket("ws://localhost:8000/ws/engine");

ws.onopen = () => {
    console.log("✓ Connected to Digital Twin Backend at ws://localhost:8000/ws/engine");
    console.log("📊 Streaming real data from Kaggle Aircraft Sensor Dataset");
};

ws.onmessage = (event) => {
    const data = JSON.parse(event.data);

    // Update overlay with real-time analytics from backend
    if (data.energy !== undefined) energyEl.textContent = data.energy.toFixed(0);
    if (data.temp !== undefined) tempEl.textContent = data.temp.toFixed(0);

    // Log analytics and health status
    console.log(`📊 Analytics - Energy: ${data.energy.toFixed(0)}kW | Temp: ${data.temp.toFixed(0)}°C | Health: ${data.health_score.toFixed(0)}% | Status: ${data.status}`);
};

ws.onerror = () => {
    console.error("✗ Failed to connect to Digital Twin Backend. Make sure backend is running on port 8000.");
};

ws.onclose = () => {
    console.warn("✗ Disconnected from Digital Twin Backend");
};
