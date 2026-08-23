class ConfidenceScorer:
    """
    Calculates deterministic 0-100 score.
    Formula: (telemetry_similarity + anomaly_similarity + event_log_match + historical_match) / total_weight
    """
    @staticmethod
    def calculate_confidence(
        telemetry_score: float, 
        has_event_match: bool, 
        anomaly_score: float = 0.0,
        historical_success_rate: float = 0.5
    ) -> float:
        
        weight_telemetry = 30
        weight_event = 30
        weight_anomaly = 20
        weight_history = 20
        
        total_score = 0.0
        
        total_score += (telemetry_score * weight_telemetry)
        
        if has_event_match:
            total_score += weight_event
            
        total_score += (anomaly_score * weight_anomaly)
        total_score += (historical_success_rate * weight_history)
        
        # Max is 100
        return min(100.0, max(0.0, total_score))
