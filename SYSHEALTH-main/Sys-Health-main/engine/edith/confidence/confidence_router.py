from dataclasses import dataclass

@dataclass
class ConfidenceDecision:
    score: float
    mode: str
    factors_breakdown: dict

class ConfidenceRouter:
    """Calculates confidence score and routes actions to appropriate autonomy mode."""

    def __init__(self, schema_manager):
        self.schema_manager = schema_manager
        
        # Scoring weights
        self.W_ANOMALY = 0.25
        self.W_SIMILARITY = 0.20
        self.W_SUCCESS = 0.25
        self.W_CERTAINTY = 0.15
        self.W_TELEMETRY = 0.15

    def evaluate(self, 
                 anomaly_severity: float, 
                 historical_similarity: float, 
                 prior_success_rate: float, 
                 crash_certainty: float, 
                 telemetry_correlation: float) -> ConfidenceDecision:
        
        # Normalize all inputs to 0.0 - 1.0
        s_anomaly = max(0.0, min(1.0, anomaly_severity))
        s_sim = max(0.0, min(1.0, historical_similarity))
        s_success = max(0.0, min(1.0, prior_success_rate))
        s_certainty = max(0.0, min(1.0, crash_certainty))
        s_telem = max(0.0, min(1.0, telemetry_correlation))

        # Calculate composite score
        score = (
            (s_anomaly * self.W_ANOMALY) +
            (s_sim * self.W_SIMILARITY) +
            (s_success * self.W_SUCCESS) +
            (s_certainty * self.W_CERTAINTY) +
            (s_telem * self.W_TELEMETRY)
        )

        # Route mode
        if score >= 0.70:
            mode = "AUTONOMOUS_MODE"
        elif score >= 0.40:
            mode = "HYBRID_MODE"
        else:
            mode = "SUGGEST_ONLY"

        factors = {
            "anomaly_severity": s_anomaly,
            "historical_similarity": s_sim,
            "prior_success_rate": s_success,
            "crash_certainty": s_certainty,
            "telemetry_correlation": s_telem
        }

        return ConfidenceDecision(score=score, mode=mode, factors_breakdown=factors)
