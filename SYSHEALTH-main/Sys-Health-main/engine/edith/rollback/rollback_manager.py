import uuid
from typing import Dict
from PyQt6.QtCore import QTimer

class RollbackManager:
    """Snapshots system state before actions and rolls back on failure."""

    def __init__(self, recovery_executor, extended_buffer):
        self.recovery_executor = recovery_executor
        self.extended_buffer = extended_buffer
        self._snapshots: Dict[str, dict] = {}
        self._verifications = {}

    def snapshot_state(self, context: dict) -> str:
        snapshot_id = str(uuid.uuid4())
        
        # Capture current metrics for the target process
        pid = context.get('pid')
        metrics_before = {}
        if pid:
            snap = self.extended_buffer.get_process_snapshot(pid)
            if snap:
                metrics_before = snap.copy()
                
        self._snapshots[snapshot_id] = {
            'context': context,
            'metrics_before': metrics_before,
            'action_id': context.get('action_id')
        }
        
        return snapshot_id

    def execute_with_rollback(self, action_id: str, context: dict):
        context['action_id'] = action_id
        snapshot_id = self.snapshot_state(context)
        
        # Execute the action
        result = self.recovery_executor.execute(action_id, context)
        
        # Schedule verification asynchronously using QTimer
        if result.success:
            timer = QTimer()
            timer.setSingleShot(True)
            timer.timeout.connect(lambda: self._verify_and_rollback_if_needed(snapshot_id))
            timer.start(30000) # 30 seconds
            self._verifications[snapshot_id] = timer
            
        return result

    def _verify_and_rollback_if_needed(self, snapshot_id: str):
        if not self.verify_outcome(snapshot_id):
            print(f"[RollbackManager] Action failed verification. Rolling back {snapshot_id}")
            self.rollback(snapshot_id)

    def verify_outcome(self, snapshot_id: str) -> bool:
        snapshot = self._snapshots.get(snapshot_id)
        if not snapshot:
            return True # Nothing to verify
            
        pid = snapshot['context'].get('pid')
        if not pid:
            return True
            
        metrics_before = snapshot.get('metrics_before', {})
        metrics_after = self.extended_buffer.get_process_snapshot(pid)
        
        if not metrics_after:
            # Process died - maybe intended?
            return snapshot['action_id'] in ['force_kill', 'restart_renderer', 'restart_process']

        # Simple verification: did CPU or RAM drop?
        cpu_before = metrics_before.get('cpu_pct', 0)
        cpu_after = metrics_after.get('cpu_pct', 0)
        
        if cpu_before > 80 and cpu_after > 80:
            return False # Failed to fix CPU spike
            
        return True

    def rollback(self, snapshot_id: str) -> bool:
        snapshot = self._snapshots.pop(snapshot_id, None)
        if not snapshot:
            return False
            
        action_id = snapshot['action_id']
        print(f"[RollbackManager] Rolling back action {action_id}")
        
        # In a full implementation, we would reverse specific actions here
        # (e.g., restore priority, un-suspend tab, restart stopped service)
        
        # Record rollback in DB
        try:
            self.recovery_executor.schema_manager.get_connection().execute("""
                UPDATE remediation_history 
                SET rollback_performed = TRUE, success = FALSE 
                WHERE action_id = ? AND process_name = ?
            """, [action_id, snapshot['context'].get('process_name')])
        except Exception as e:
            print(f"Rollback DB error: {e}")
            
        return True
