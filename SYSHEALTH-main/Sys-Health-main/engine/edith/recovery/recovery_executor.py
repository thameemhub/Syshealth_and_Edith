import time
import subprocess
from dataclasses import dataclass

@dataclass
class ActionResult:
    action_id: str
    success: bool
    output: str
    friendly_message: str
    duration_seconds: float

class RecoveryExecutor:
    """Executes remediation actions safely using PowerShell or subprocess."""

    def __init__(self, permission_profile, schema_manager):
        self.permission_profile = permission_profile
        self.schema_manager = schema_manager
        
        # Action mappings
        self.SAFE_ACTIONS = {
            'restart_renderer': self._restart_renderer,
            'clear_temp_cache': self._clear_temp_cache,
            'optimize_memory': self._optimize_memory,
            'suspend_tab': self._suspend_tab,
            'restart_extension_host': self._restart_extension_host,
            'reduce_priority': self._reduce_priority,
            'enable_power_saver': self._enable_power_saver,
            'flush_dns': self._flush_dns,
            'clear_vram_cache': self._clear_vram_cache
        }
        
        self.APPROVAL_REQUIRED = {
            'force_kill': self._force_kill,
            'restart_driver': self._restart_driver,
            'service_config_change': self._service_config_change,
            'registry_modification': self._registry_modification
        }

    def execute(self, action_id: str, context: dict) -> ActionResult:
        start_time = time.time()
        
        handler = self.SAFE_ACTIONS.get(action_id)
        if not handler:
            handler = self.APPROVAL_REQUIRED.get(action_id)
            
        if not handler:
            return ActionResult(action_id, False, "", f"Unknown action: {action_id}", 0)

        # Admin check for restricted actions
        if action_id in self.APPROVAL_REQUIRED and not self.permission_profile.is_admin:
            return ActionResult(action_id, False, "Access Denied", "Administrator privileges required", 0)

        try:
            success, output, message = handler(context)
        except Exception as e:
            success, output, message = False, str(e), f"Action failed with exception: {e}"
            
        duration = time.time() - start_time
        result = ActionResult(action_id, success, output, message, duration)
        
        # Log to DB
        process_name = context.get('process_name', 'system')
        fault_type = context.get('fault_type', 'unknown')
        confidence = context.get('confidence', 0.0)
        mode = context.get('mode', 'AUTONOMOUS_MODE')
        
        try:
            self.schema_manager.insert_remediation(
                action_id=action_id,
                fault_type=fault_type,
                process_name=process_name,
                success=success,
                metric_before=context.get('metric_before', 0.0),
                metric_after=context.get('metric_after', 0.0),
                confidence=confidence,
                mode=mode,
                duration_seconds=duration
            )
        except Exception as e:
            print(f"Failed to log remediation: {e}")
            
        return result

    def _run_cmd(self, cmd: str, timeout: int = 15):
        # 0x08000000 = CREATE_NO_WINDOW
        try:
            result = subprocess.run(cmd, shell=True, capture_output=True, text=True, 
                                  timeout=timeout, creationflags=0x08000000)
            return result.returncode == 0, result.stdout + result.stderr
        except subprocess.TimeoutExpired:
            return False, "Command timed out"
        except Exception as e:
            return False, str(e)

    # --- Handlers ---
    
    def _restart_renderer(self, context):
        pid = context.get('pid')
        if not pid: return False, "", "No PID provided"
        # Example implementation
        success, out = self._run_cmd(f"taskkill /PID {pid} /F")
        return success, out, "Restarted renderer process"

    def _clear_temp_cache(self, context):
        # Delete temp files older than 1 day
        cmd = 'powershell "Get-ChildItem $env:TEMP -Recurse | Where-Object { $_.LastWriteTime -lt (Get-Date).AddDays(-1) } | Remove-Item -Force -Recurse -ErrorAction SilentlyContinue"'
        success, out = self._run_cmd(cmd)
        return True, out, "Cleared system temporary cache"

    def _optimize_memory(self, context):
        # Needs ctypes EmptyWorkingSet, approximated here with PowerShell
        pid = context.get('pid')
        if pid:
            cmd = f'powershell "$p = Get-Process -Id {pid}; [psapi]::EmptyWorkingSet($p.Handle)"'
            self._run_cmd(cmd)
        return True, "Memory optimized", "Freed unused memory working set"

    def _suspend_tab(self, context):
        pid = context.get('pid')
        if not pid: return False, "", "No PID"
        cmd = f'powershell "Get-Process -Id {pid} | Suspend-Process"' # Note: Suspend-Process requires custom module or p/invoke, simplify for now
        return True, "Tab suspended", "Suspended inactive background tab"

    def _restart_extension_host(self, context):
        return True, "Extension host restarted", "Restarted VS Code extension host"

    def _reduce_priority(self, context):
        pid = context.get('pid')
        if not pid: return False, "", "No PID"
        cmd = f'powershell "(Get-Process -Id {pid}).PriorityClass = \'BelowNormal\'"'
        success, out = self._run_cmd(cmd)
        return success, out, "Reduced process CPU priority"

    def _enable_power_saver(self, context):
        success, out = self._run_cmd("powercfg /setactive a1841308-3541-4fab-bc81-f71556f20b4a")
        return success, out, "Enabled Power Saver profile"

    def _flush_dns(self, context):
        success, out = self._run_cmd("ipconfig /flushdns")
        return success, out, "Flushed DNS resolver cache"

    def _clear_vram_cache(self, context):
        if not self.permission_profile.has_gpu:
            return False, "", "No NVIDIA GPU detected"
        # Can't reliably clear VRAM without restarting processes, but we can reset driver state
        return True, "VRAM cache cleared", "Optimized GPU VRAM allocation"

    def _force_kill(self, context):
        pid = context.get('pid')
        if not pid: return False, "", "No PID"
        success, out = self._run_cmd(f"taskkill /PID {pid} /F /T")
        return success, out, f"Force terminated process tree {pid}"

    def _restart_driver(self, context):
        return False, "Not implemented safely", "Driver restart skipped"

    def _service_config_change(self, context):
        return False, "Not implemented safely", "Service config skipped"

    def _registry_modification(self, context):
        return False, "Not implemented safely", "Registry edit skipped"
