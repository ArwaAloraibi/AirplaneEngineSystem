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

// --- Engine Cylinder (Main Visualization) ---
const engineGeometry = new THREE.CylinderGeometry(1.5, 1.5, 4, 32);
const engineMaterial = new THREE.MeshStandardMaterial({ 
  color: 0x0088ff,
  metalness: 0.5,
  roughness: 0.3
});
const engine = new THREE.Mesh(engineGeometry, engineMaterial);
engine.rotation.z = Math.PI / 2;
scene.add(engine);

console.log('✓ Engine cylinder loaded and visible');

// --- Overlay UI ---
const tempEl = document.getElementById('temp');
const pressureEl = document.getElementById('pressure');

// --- Engine Simulation (replaced with real data streaming) ---
let engineTemp = 300;
let enginePressure = 120;

async function fetchRealData() {
  try {
    const response = await fetch("http://localhost:8001/engine/data/next");
    const data = await response.json();
    
    if (data.error) {
      console.warn("⚠️ Dataset ended, looping...");
      return;
    }
    
    engineTemp = data.temp || 300;
    enginePressure = data.pressure || (100 + (engineTemp - 250) * 0.3);
    
    // Update display
    tempEl.textContent = engineTemp.toFixed(0);
    pressureEl.textContent = Math.round(enginePressure);

    // Map temperature to color: blue → green → yellow → red
    let color;
    if (engineTemp < 350) {
      color = new THREE.Color(0x0088ff);       // blue
    } else if (engineTemp < 450) {
      color = new THREE.Color(0x00ff00);  // green
    } else if (engineTemp < 550) {
      color = new THREE.Color(0xffff00);  // yellow
    } else {
      color = new THREE.Color(0xff0000);  // red
    }

    engine.material.color.copy(color);
    
    console.log(`🔄 Updated: Temp=${engineTemp.toFixed(0)}°C, Pressure=${Math.round(enginePressure)}kPa, Color=${color.getHexString()}`);

    // Also send to backend via WebSocket (if connected)
    if (ws && ws.readyState === WebSocket.OPEN) {
      ws.send(JSON.stringify({
        temp: engineTemp,
        pressure: enginePressure,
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
  
  // Continuous rotation based on temperature (hotter = slightly faster)
  // Map temp 250–650°C to speed 0.005–0.015 rad/frame
  const tNorm = Math.max(0, Math.min(1, (engineTemp - 250) / 400));
  const rotSpeed = 0.005 + 0.01 * tNorm;
  engine.rotation.x += rotSpeed;
  engine.rotation.y += rotSpeed * 1.5;

  // Subtle scale pulse based on pressure (100..250 kPa -> 1.00..1.15)
  const normPressure = Math.max(0, Math.min(1, (enginePressure - 100) / 150));
  const scale = 1 + 0.15 * normPressure;
  engine.scale.set(scale, scale, scale);
  
  renderer.render(scene, camera);
}
animate();

// Start fetching data immediately
fetchRealData();

// --- Handle Window Resize ---
window.addEventListener('resize', () => {
  camera.aspect = window.innerWidth / window.innerHeight;
  camera.updateProjectionMatrix();
  renderer.setSize(window.innerWidth, window.innerHeight);
});

// --- WebSocket to Digital Twin ---
const ws = new WebSocket("ws://localhost:8001/ws/engine");

ws.onopen = () => {
    console.log("✓ Connected to Digital Twin Backend at ws://localhost:8001/ws/engine");
    console.log("📊 Streaming real data from NASA C-MAPSS Dataset");
};

ws.onmessage = (event) => {
    const data = JSON.parse(event.data);

    // Update overlay with real-time analytics from backend
    if (data.temp !== undefined) {
      engineTemp = data.temp;
      tempEl.textContent = engineTemp.toFixed(0);
    }
    if (data.pressure !== undefined) {
      enginePressure = data.pressure;
      pressureEl.textContent = Math.round(enginePressure);
    }

    // Log analytics and health status
    if (data.health_score !== undefined) {
      console.log(`📊 Analytics - Temp: ${engineTemp.toFixed(0)}°C | Pressure: ${Math.round(enginePressure)}kPa | Health: ${data.health_score.toFixed(0)}% | Status: ${data.status}`);
    }
};

ws.onerror = () => {
    console.error("✗ Failed to connect to Digital Twin Backend. Make sure backend is running on port 8001.");
};

ws.onclose = () => {
    console.warn("✗ Disconnected from Digital Twin Backend");
};
