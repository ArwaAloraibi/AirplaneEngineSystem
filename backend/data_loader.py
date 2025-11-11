"""
Data Loader for Kaggle Aircraft Sensor Dataset
Loads PM_train.txt format: id, cycle, setting1, setting2, setting3, s1-s21 (21 sensors)
Total columns: 1 (id) + 1 (cycle) + 3 (settings) + 21 (sensors) = 26 columns

The dataset simulates aircraft engine degradation over operational cycles.
Sensor readings include temperature, pressure, vibration, and other physical parameters.
"""

import pandas as pd
import os
from pathlib import Path
from typing import Generator, Dict, Tuple

class DataLoader:
    """Load and replay Kaggle aircraft sensor data"""
    
    def __init__(self, data_path: str = "backend/data/PM_train.csv"):
        self.data_path = data_path
        self.df = None
        self.current_index = 0
        self.columns = None
        
    def load_data(self):
        """Load CSV data - Kaggle format is space-separated with no header"""
        if not os.path.exists(self.data_path):
            raise FileNotFoundError(f"Dataset not found at {self.data_path}")
        
        # Kaggle dataset is space-separated, not comma-separated
        # Columns: id, cycle, setting1, setting2, setting3, s1-s21 (21 sensors)
        column_names = ['id', 'cycle', 'setting1', 'setting2', 'setting3']
        for i in range(1, 22):
            column_names.append(f's{i}')
        
        self.df = pd.read_csv(self.data_path, sep=r'\s+', header=None, names=column_names)
        self.columns = self.df.columns.tolist()
        print(f"✓ Loaded dataset: {len(self.df)} rows, {len(self.columns)} columns")
        print(f"  Columns: {self.columns}")
        # Precompute max cycle per engine id so we can estimate RUL (remaining useful life)
        try:
            self.max_cycle_by_id = self.df.groupby('id')['cycle'].max().to_dict()
        except Exception:
            self.max_cycle_by_id = {}
        return self
    
    def get_sensor_data(self, index: int) -> Dict:
        """
        Extract relevant sensor data from a row.
        Maps sensor readings to energy and temperature for the 3D visualization.
        """
        if self.df is None:
            raise RuntimeError("Data not loaded. Call load_data() first.")
        
        if index >= len(self.df):
            return None
        
        row = self.df.iloc[index]
        
        # Extract sensor data (s1-s21)
        sensors = {}
        for i in range(1, 22):
            sensor_name = f's{i}'
            if sensor_name in self.columns:
                sensors[sensor_name] = row[sensor_name]
        
        # Map sensors to physical parameters
        # - s1 -> engine temperature (mapped to 200-600°C range)
        # - s3 -> static pressure (raw units from dataset, e.g. PSI)
        # For historical compatibility we keep an 'energy' normalized value (based on s3)
        pressure_raw = float(row.get('s3', 1400))
        energy = self._normalize_value(pressure_raw, min_val=1200, max_val=1700, target_min=200, target_max=1000)
        temp = self._normalize_value(row.get('s1', 600), min_val=500, max_val=700, target_min=200, target_max=600)

        return {
            "id": int(row['id']),
            "cycle": int(row['cycle']),
            "energy": energy,
            "pressure": pressure_raw,
            "temp": temp,
            "sensors": sensors,
            "setting1": row.get('setting1', 0),
            "setting2": row.get('setting2', 0),
            "setting3": row.get('setting3', 0),
        }
    
    @staticmethod
    def _normalize_value(value: float, min_val: float, max_val: float, target_min: float, target_max: float) -> float:
        """Normalize value from one range to another"""
        if max_val == min_val:
            return target_min
        normalized = (value - min_val) / (max_val - min_val)
        return target_min + normalized * (target_max - target_min)
    
    def stream_data(self) -> Generator[Dict, None, None]:
        """Stream data row by row"""
        if self.df is None:
            raise RuntimeError("Data not loaded. Call load_data() first.")
        
        self.current_index = 0
        while self.current_index < len(self.df):
            data = self.get_sensor_data(self.current_index)
            if data:
                yield data
            self.current_index += 1
    
    def reset(self):
        """Reset to beginning"""
        self.current_index = 0
    
    def get_next(self) -> Dict:
        """Get next data point (stateful)"""
        if self.df is None:
            raise RuntimeError("Data not loaded. Call load_data() first.")
        
        if self.current_index >= len(self.df):
            self.reset()  # Loop back to beginning
            return None
        
        data = self.get_sensor_data(self.current_index)
        self.current_index += 1
        return data
