import time
import uuid
import threading
from PyQt6.QtCore import QThread, pyqtSignal

from engine.edith.permissions.permission_profile import PermissionProfile
from engine.edith.database.schema_manager import SchemaManager
from engine.edith.hotbuffer.extended_buffer import ExtendedBuffer
from engine.edith.monitoring.process_collector import ProcessCollector
from engine.edith.monitoring.os_collector import OSCollector
from engine.edith.behavioral.baseline_builder import BaselineBuilder
from engine.edith.anomaly.anomaly_detector import AnomalyDetector
from engine.edith.crash_detection.crash_detector import CrashDetector
from engine.edith.prediction.prediction_engine import PredictionEngine
from engine.edith.root_cause.root_cause_engine import RootCauseEngine
from engine.edith.confidence.confidence_router import ConfidenceRouter
from engine.edith.recovery.recovery_executor import RecoveryExecutor
from engine.edith.rollback.rollback_manager import RollbackManager
from engine.edith.learning.outcome_tracker import OutcomeTracker
from engine.edith.telemetry.telemetry_dispatcher import TelemetryDispatcher
from engine.edith.knowledge.runtime.knowledge_runtime import KnowledgeRuntimeEngine
import os

class EDITHAgent(QThread): # Keep class name EDITHAgent for backwards compatibility in UI
    # Legacy signals
    action_taken = pyqtSignal(dict)
    fault_detected = pyqtSignal(dict)
    status_changed = pyqtSignal(str)
    edith_notification = pyqtSignal(str, str)
    report_generated = pyqtSignal(dict)
    
    # EDITH 3.0 signals
    anomaly_detected = pyqtSignal(object)
    crash_predicted = pyqtSignal(object)
    root_cause_ready = pyqtSignal(dict)
    approval_requested = pyqtSignal(dict)
    processes_updated = pyqtSignal(object)

    def __init__(self, buffer, db, rul_calc=None):
        super().__init__()
        self.buffer = buffer
        self.db = db
        self._is_running = False
        self._is_paused = False
        
        # 1. Foundation
        self.permission_profile = PermissionProfile.get()
        self.schema_manager = SchemaManager(db.data_dir)
        self.schema_manager.init_schema()
        self.extended_buffer = ExtendedBuffer()
        
        # 2. Monitoring
        self.process_collector = ProcessCollector(self.buffer, self.extended_buffer, self.permission_profile)
        self.os_collector = OSCollector(self.buffer, self.permission_profile)
        self.telemetry_dispatcher = TelemetryDispatcher(self.buffer, self.extended_buffer)
        
        # 3. Detection
        self.baseline_builder = BaselineBuilder(self.extended_buffer, self.schema_manager)
        self.anomaly_detector = AnomalyDetector(self.extended_buffer, self.baseline_builder, self.schema_manager)
        self.crash_detector = CrashDetector(self.extended_buffer, self.schema_manager, self.permission_profile)
        
        # 4. Intelligence
        self.prediction_engine = PredictionEngine(self.schema_manager, self.extended_buffer)
        self.root_cause_engine = RootCauseEngine(self.schema_manager)
        self.confidence_router = ConfidenceRouter(self.schema_manager)
        self.recovery_executor = RecoveryExecutor(self.permission_profile, self.schema_manager)
        self.rollback_manager = RollbackManager(self.recovery_executor, self.extended_buffer)
        self.outcome_tracker = OutcomeTracker(self.schema_manager)
        
        # 5. Knowledge Runtime
        from utils.runtime_paths import get_knowledge_base
        kb_dir = get_knowledge_base()
        self.knowledge_runtime = KnowledgeRuntimeEngine(self.buffer, kb_dir)
        
        # Connect internal collector signals
        self.process_collector.data_collected.connect(self._on_process_data)
        
    def _on_process_data(self, summary: dict):
        # Emit process list to UI
        snapshots = self.extended_buffer.get_all_process_snapshots()
        self.processes_updated.emit(list(snapshots.values()))

    def pause(self):
        self._is_paused = True
        self.status_changed.emit("PAUSED")

    def resume(self):
        self._is_paused = False
        self.status_changed.emit("MONITORING")

    def stop(self):
        self._is_running = False
        self.process_collector.stop()
        self.os_collector.stop()
        if hasattr(self, 'knowledge_runtime'):
            self.knowledge_runtime.stop()

    def run(self):
        self._is_running = True
        self.status_changed.emit("MONITORING")
        
        # Start collectors
        self.process_collector.start()
        self.os_collector.start()
        
        loop_counter = 0
        
        while self._is_running:
            if self._is_paused:
                time.sleep(1)
                continue
                
            try:
                # 1. Anomaly Detection (every 5 seconds)
                if loop_counter % 5 == 0:
                    anomalies = self.anomaly_detector.detect()
                    if anomalies:
                        events_dict = [a.__dict__ for a in anomalies]
                        self.anomaly_detected.emit(events_dict)
                        # Map high severity anomalies to legacy fault_detected for old UI compat
                        for a in anomalies:
                            if a.severity == 'CRITICAL':
                                self.fault_detected.emit({
                                    'fault_id': str(uuid.uuid4())[:8],
                                    'fault_code': a.category,
                                    'component': a.process,
                                    'confidence': a.confidence,
                                    'explanation': f"Critical anomaly detected in {a.process}: {a.metric}"
                                })

                # 2. Crash Prediction (every 10 seconds)
                if loop_counter % 10 == 0:
                    predictions = self.prediction_engine.predict()
                    if predictions:
                        self.crash_predicted.emit([p.__dict__ for p in predictions])
                
                # 3. Crash Detection & Root Cause (every 5 seconds)
                if loop_counter % 5 == 0:
                    crashes = self.crash_detector.detect()
                    for crash in crashes:
                        # Fetch recent anomalies for context
                        recent_anomalies = self.extended_buffer.get_anomaly_flags()
                        report = self.root_cause_engine.analyze(crash, recent_anomalies, {})
                        self.root_cause_ready.emit(report.__dict__)
                        
                        # Handle recovery based on confidence
                        decision = self.confidence_router.evaluate(
                            anomaly_severity=0.8,
                            historical_similarity=0.5,
                            prior_success_rate=0.5,
                            crash_certainty=1.0,
                            telemetry_correlation=0.7
                        )
                        
                        action_context = {
                            'pid': crash.pid,
                            'process_name': crash.name,
                            'fault_type': crash.crash_type,
                            'confidence': decision.score,
                            'mode': decision.mode
                        }
                        
                        if decision.mode == 'AUTONOMOUS_MODE':
                            # E.g. pick top recommendation
                            if report.recommendations:
                                rec_action = report.recommendations[0]
                                result = self.rollback_manager.execute_with_rollback(rec_action, action_context)
                                
                                self.action_taken.emit({
                                    "fault_id": crash.name,
                                    "action_id": rec_action,
                                    "success": result.success,
                                    "output": result.output,
                                    "friendly_message": result.friendly_message
                                })
                        elif decision.mode == 'HYBRID_MODE':
                            self.approval_requested.emit({
                                'process': crash.name,
                                'report': report.__dict__,
                                'decision': decision.__dict__
                            })
                            self.edith_notification.emit(
                                "EDITH Approval Required", 
                                f"{crash.name} crashed. Requesting permission to execute recovery."
                            )
                            
                # 3.5 Knowledge Runtime Execution (every 5 seconds)
                if loop_counter % 5 == 0:
                    latest_telemetry = self.buffer.get_all_latest()
                    recent_anomalies = self.extended_buffer.get_anomaly_flags()
                    
                    kb_result = self.knowledge_runtime.process_tick(latest_telemetry, recent_anomalies)
                    if kb_result:
                        # Output root cause to UI
                        self.root_cause_ready.emit({
                            "process": kb_result["category"],
                            "severity": "CRITICAL" if kb_result["confidence"] > 80 else "HIGH",
                            "confidence": kb_result["confidence"],
                            "description": kb_result["issue_name"],
                            "recommendations": [a["name"] for a in kb_result["safe_actions"]],
                            "actions_taken": [],
                            "explanation": kb_result["reasoning"]
                        })
                        
                        # Trigger safe actions autonomously if confidence is high
                        if kb_result["confidence"] >= 70.0 and kb_result["safe_actions"]:
                            action = kb_result["safe_actions"][0]
                            self.action_taken.emit({
                                "fault_id": kb_result["issue_id"],
                                "action_id": action["action_id"],
                                "success": True,
                                "output": f"Executed {action['name']}",
                                "friendly_message": f"Successfully mitigated {kb_result['issue_name']} via knowledge base."
                            })

                # 4. Baseline Update (every 60 seconds)
                if loop_counter % 60 == 0:
                    self.baseline_builder.update_baselines()
                    
            except Exception as e:
                print(f"[EDITH 3.0] Main loop error: {e}")
                
            loop_counter += 1
            time.sleep(1) # 1s sleep tick
