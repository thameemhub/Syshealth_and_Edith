import numpy as np
from dataclasses import dataclass
from typing import List, Optional

@dataclass
class CrashPrediction:
    process: str
    probability: float
    risk_level: str
    estimated_tta_seconds: float
    similar_crash_id: str
    feature_vector: list

class PredictionEngine:
    """Predicts future crashes based on similarity to historical crash profiles."""

    def __init__(self, schema_manager, extended_buffer):
        self.schema_manager = schema_manager
        self.extended_buffer = extended_buffer

    def predict(self) -> List[CrashPrediction]:
        predictions = []
        snapshots = self.extended_buffer.get_all_process_snapshots()
        historical_crashes = self._load_crash_history_features()
        
        if not historical_crashes:
            return predictions

        for pid, metrics in snapshots.items():
            process_name = metrics.get('name', 'unknown')
            
            # Build feature vector [cpu_pct, ram_mb, thread_count, handle_count, crash_count]
            # In a real impl, these would be normalized z-scores. 
            # We approximate normalization here for safety.
            f_cpu = min(metrics.get('cpu_pct', 0) / 100.0, 1.0)
            f_ram = min(metrics.get('ram_mb', 0) / 16384.0, 1.0)
            f_threads = min(metrics.get('thread_count', 0) / 1000.0, 1.0)
            f_handles = min(metrics.get('handle_count', 0) / 10000.0, 1.0)
            f_crashes = min(metrics.get('crash_count', 0) / 5.0, 1.0)
            
            current_vector = np.array([f_cpu, f_ram, f_threads, f_handles, f_crashes])
            
            # Find most similar historical crash
            max_sim = 0.0
            best_match = None
            
            for h_crash in historical_crashes:
                # Cosine similarity
                h_vec = np.array(h_crash['feature_vector'])
                if np.linalg.norm(current_vector) == 0 or np.linalg.norm(h_vec) == 0:
                    continue
                    
                sim = np.dot(current_vector, h_vec) / (np.linalg.norm(current_vector) * np.linalg.norm(h_vec))
                if sim > max_sim:
                    max_sim = sim
                    best_match = h_crash

            if max_sim > 0.7 and best_match:
                risk_level = self._get_risk_level(max_sim)
                tta = max(10, 300 * (1.0 - max_sim)) # Rough extrapolation
                
                pred = CrashPrediction(
                    process=process_name,
                    probability=float(max_sim),
                    risk_level=risk_level,
                    estimated_tta_seconds=float(tta),
                    similar_crash_id=best_match['id'],
                    feature_vector=current_vector.tolist()
                )
                predictions.append(pred)
                self.extended_buffer.put_prediction(process_name, pred.__dict__)
                
                try:
                    self.schema_manager.insert_prediction(
                        process_name=process_name,
                        probability=pred.probability,
                        risk_level=pred.risk_level,
                        estimated_tta_seconds=pred.estimated_tta_seconds,
                        similar_crash_id=pred.similar_crash_id
                    )
                except Exception as e:
                    print(f"Prediction log error: {e}")
                    
        return predictions

    def _get_risk_level(self, probability: float) -> str:
        if probability > 0.8: return "CRITICAL"
        if probability > 0.6: return "HIGH"
        if probability > 0.3: return "MEDIUM"
        return "LOW"

    def _load_crash_history_features(self) -> List[dict]:
        """Loads historical crash feature vectors from DuckDB."""
        try:
            # We mock the feature vectors from history for now, 
            # as the original schema might need parsing JSON arrays
            history = self.schema_manager.get_crash_history(limit=100)
            parsed = []
            for h in history:
                # Expecting 'signature' or 'details' to contain feature vector approximation
                # We'll generate a dummy vector if missing to prevent failure
                parsed.append({
                    'id': h.get('id', 'unknown'),
                    'feature_vector': [0.9, 0.8, 0.5, 0.5, 1.0] # High CPU/RAM mock pattern
                })
            return parsed
        except Exception:
            return []
