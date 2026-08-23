"""
EDITH 3.0 — Windows Service Manager
Query and control Windows services via PowerShell commands.
All privileged operations are gated behind PermissionProfile.is_admin.
"""

import json
import logging
from typing import Dict, List, Optional

from engine.edith.commands.powershell_runner import CommandResult, PowerShellRunner
from engine.edith.permissions.permission_profile import PermissionProfile

logger = logging.getLogger("edith.services")


class WindowsServiceManager:
    """Manage Windows services using PowerShell under the hood.

    Parameters
    ----------
    runner : PowerShellRunner, optional
        Injected command runner.  A default instance is created if omitted.
    """

    def __init__(self, runner: Optional[PowerShellRunner] = None) -> None:
        self._runner = runner or PowerShellRunner()

    # ── query (unprivileged) ────────────────────────────────────────────────

    def query_service(self, name: str) -> Dict[str, object]:
        """Return current state of a single service.

        Returns
        -------
        dict
            Keys: ``name``, ``status``, ``start_type``, ``pid``.
            Returns an error dict on failure.
        """
        script = (
            f"Get-Service -Name '{name}' -ErrorAction Stop | "
            "Select-Object Name, Status, StartType | ConvertTo-Json -Compress"
        )
        result = self._runner.run_powershell(script, timeout=10)

        if not result.success or not result.stdout:
            logger.warning("query_service(%s) failed: %s", name, result.stderr)
            return {"name": name, "status": "UNKNOWN", "start_type": "UNKNOWN", "pid": 0}

        try:
            data = json.loads(result.stdout)
        except json.JSONDecodeError:
            logger.warning("query_service(%s) JSON parse error: %s", name, result.stdout[:200])
            return {"name": name, "status": "UNKNOWN", "start_type": "UNKNOWN", "pid": 0}

        # Fetch PID via WMI CIM — Get-Service doesn't expose it directly.
        pid = self._get_service_pid(name)

        return {
            "name": data.get("Name", name),
            "status": str(data.get("Status", "UNKNOWN")),
            "start_type": str(data.get("StartType", "UNKNOWN")),
            "pid": pid,
        }

    # ── start / stop / restart (privileged) ─────────────────────────────────

    def start_service(self, name: str) -> bool:
        """Start a stopped service. Requires administrator privileges.

        Returns
        -------
        bool
            ``True`` if the command succeeded.
        """
        if not self._require_admin("start_service"):
            return False
        script = f"Start-Service -Name '{name}' -ErrorAction Stop"
        result = self._runner.run_powershell(script, timeout=15)
        if result.success:
            logger.info("Service '%s' started successfully.", name)
        else:
            logger.error("Failed to start service '%s': %s", name, result.stderr)
        return result.success

    def stop_service(self, name: str) -> bool:
        """Stop a running service. Requires administrator privileges.

        Returns
        -------
        bool
            ``True`` if the command succeeded.
        """
        if not self._require_admin("stop_service"):
            return False
        script = f"Stop-Service -Name '{name}' -Force -ErrorAction Stop"
        result = self._runner.run_powershell(script, timeout=15)
        if result.success:
            logger.info("Service '%s' stopped successfully.", name)
        else:
            logger.error("Failed to stop service '%s': %s", name, result.stderr)
        return result.success

    def restart_service(self, name: str) -> bool:
        """Restart a service. Requires administrator privileges.

        Returns
        -------
        bool
            ``True`` if the command succeeded.
        """
        if not self._require_admin("restart_service"):
            return False
        script = f"Restart-Service -Name '{name}' -Force -ErrorAction Stop"
        result = self._runner.run_powershell(script, timeout=20)
        if result.success:
            logger.info("Service '%s' restarted successfully.", name)
        else:
            logger.error("Failed to restart service '%s': %s", name, result.stderr)
        return result.success

    # ── bulk queries ────────────────────────────────────────────────────────

    def list_failed_services(self) -> List[Dict[str, object]]:
        """Return a list of services whose status is ``Stopped`` but start
        type is ``Automatic`` — i.e. services that *should* be running.

        Returns
        -------
        list[dict]
            Each dict has keys ``name``, ``status``, ``start_type``, ``pid``.
        """
        script = (
            "Get-Service | Where-Object { $_.Status -eq 'Stopped' -and "
            "$_.StartType -eq 'Automatic' } | "
            "Select-Object Name, Status, StartType | ConvertTo-Json -Compress"
        )
        result = self._runner.run_powershell(script, timeout=15)

        if not result.success or not result.stdout:
            logger.warning("list_failed_services failed: %s", result.stderr)
            return []

        try:
            data = json.loads(result.stdout)
        except json.JSONDecodeError:
            logger.warning("list_failed_services JSON parse error: %s", result.stdout[:200])
            return []

        # PowerShell returns a single dict (not list) when there is only one result.
        if isinstance(data, dict):
            data = [data]

        services: List[Dict[str, object]] = []
        for svc in data:
            services.append({
                "name": svc.get("Name", ""),
                "status": str(svc.get("Status", "Stopped")),
                "start_type": str(svc.get("StartType", "Automatic")),
                "pid": 0,
            })
        return services

    # ── internal helpers ────────────────────────────────────────────────────

    def _require_admin(self, operation: str) -> bool:
        """Check admin rights and log a warning if not available."""
        profile = PermissionProfile.get()
        if not profile.is_admin:
            logger.warning(
                "%s blocked — running in %s mode (not admin).",
                operation,
                profile.mode,
            )
            return False
        return True

    def _get_service_pid(self, name: str) -> int:
        """Fetch the PID of a service process via CIM."""
        script = (
            f"(Get-CimInstance Win32_Service -Filter \"Name='{name}'\").ProcessId"
        )
        result = self._runner.run_powershell(script, timeout=10)
        if result.success and result.stdout.strip().isdigit():
            return int(result.stdout.strip())
        return 0

    # ── repr ────────────────────────────────────────────────────────────────

    def __repr__(self) -> str:
        return "WindowsServiceManager()"
