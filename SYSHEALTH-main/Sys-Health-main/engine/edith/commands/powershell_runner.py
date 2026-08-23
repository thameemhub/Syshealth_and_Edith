"""
EDITH 3.0 — PowerShell / Command Runner
Safe subprocess wrapper with CREATE_NO_WINDOW, timeouts, and structured results.
"""

import logging
import subprocess
import time
from dataclasses import dataclass, field
from typing import Optional

logger = logging.getLogger("edith.commands")

# Windows CREATE_NO_WINDOW flag — prevents console pop-ups.
_CREATE_NO_WINDOW: int = 0x08000000


@dataclass(frozen=True)
class CommandResult:
    """Immutable result of a subprocess execution.

    Attributes
    ----------
    success : bool
        ``True`` when return_code == 0 and no timeout occurred.
    stdout : str
        Captured standard output (decoded UTF-8).
    stderr : str
        Captured standard error (decoded UTF-8).
    return_code : int
        Process exit code (``-1`` on timeout or other failure).
    duration : float
        Wall-clock seconds the command took to complete.
    """

    success: bool
    stdout: str = ""
    stderr: str = ""
    return_code: int = -1
    duration: float = 0.0


class PowerShellRunner:
    """Execute shell commands and PowerShell scripts safely.

    All subprocess calls use:
      - ``creationflags=0x08000000`` (CREATE_NO_WINDOW)
      - ``capture_output=True``
      - ``text=True``

    Every invocation is logged with its timestamp and wall-clock duration.
    """

    # ── public API ──────────────────────────────────────────────────────────

    def run(self, command: str, timeout: int = 10) -> CommandResult:
        """Run a plain shell command via ``cmd /c``.

        Parameters
        ----------
        command : str
            The command string to execute (e.g. ``"tasklist /fo csv"``).
        timeout : int
            Maximum seconds to wait before killing the process.

        Returns
        -------
        CommandResult
        """
        full_cmd = ["cmd", "/c", command]
        return self._execute(full_cmd, timeout, label=f"cmd: {command}")

    def run_powershell(self, script: str, timeout: int = 10) -> CommandResult:
        """Run a PowerShell script snippet.

        Parameters
        ----------
        script : str
            PowerShell code to execute (e.g. ``"Get-Service | Where Status -eq Stopped"``).
        timeout : int
            Maximum seconds to wait before killing the process.

        Returns
        -------
        CommandResult
        """
        full_cmd = [
            "powershell.exe",
            "-NoProfile",
            "-NonInteractive",
            "-ExecutionPolicy", "Bypass",
            "-Command", script,
        ]
        return self._execute(full_cmd, timeout, label=f"ps: {script[:80]}")

    # ── internal ────────────────────────────────────────────────────────────

    def _execute(
        self,
        cmd_list: list,
        timeout: int,
        label: str,
    ) -> CommandResult:
        """Core subprocess execution with logging and timeout handling."""
        start = time.monotonic()
        logger.debug("[%s] executing: %s", time.strftime("%Y-%m-%dT%H:%M:%S"), label)

        try:
            proc = subprocess.run(
                cmd_list,
                capture_output=True,
                text=True,
                timeout=timeout,
                creationflags=_CREATE_NO_WINDOW,
            )
            elapsed = time.monotonic() - start
            result = CommandResult(
                success=(proc.returncode == 0),
                stdout=proc.stdout.strip(),
                stderr=proc.stderr.strip(),
                return_code=proc.returncode,
                duration=round(elapsed, 3),
            )
        except subprocess.TimeoutExpired:
            elapsed = time.monotonic() - start
            logger.warning("[%s] timed out after %.1fs: %s", time.strftime("%Y-%m-%dT%H:%M:%S"), elapsed, label)
            result = CommandResult(
                success=False,
                stdout="",
                stderr=f"Command timed out after {timeout}s",
                return_code=-1,
                duration=round(elapsed, 3),
            )
        except FileNotFoundError as exc:
            elapsed = time.monotonic() - start
            logger.error("[%s] executable not found: %s — %s", time.strftime("%Y-%m-%dT%H:%M:%S"), label, exc)
            result = CommandResult(
                success=False,
                stdout="",
                stderr=f"Executable not found: {exc}",
                return_code=-1,
                duration=round(elapsed, 3),
            )
        except OSError as exc:
            elapsed = time.monotonic() - start
            logger.error("[%s] OS error: %s — %s", time.strftime("%Y-%m-%dT%H:%M:%S"), label, exc)
            result = CommandResult(
                success=False,
                stdout="",
                stderr=f"OS error: {exc}",
                return_code=-1,
                duration=round(elapsed, 3),
            )

        logger.debug(
            "[%s] completed (rc=%d, %.3fs): %s",
            time.strftime("%Y-%m-%dT%H:%M:%S"),
            result.return_code,
            result.duration,
            label,
        )
        return result

    # ── repr ────────────────────────────────────────────────────────────────

    def __repr__(self) -> str:
        return "PowerShellRunner()"
