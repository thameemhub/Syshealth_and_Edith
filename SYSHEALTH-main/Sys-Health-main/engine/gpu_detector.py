"""
SysHealth+ v2.0 — GPU Detector
Detects GPU configuration at startup and routes to the correct API.
"""

import platform
import subprocess
import os


class GPUInfo:
    def __init__(self):
        self.has_nvidia = False
        self.has_amd = False
        self.has_intel = False
        self.has_apple = False
        self.nvidia_name = ""
        self.gpu_name = "Unknown GPU"
        self.pynvml_available = False
        self._detect()

    def _detect(self):
        system = platform.system()
        # Try NVIDIA via pynvml
        try:
            import pynvml
            pynvml.nvmlInit()
            handle = pynvml.nvmlDeviceGetHandleByIndex(0)
            self.nvidia_name = pynvml.nvmlDeviceGetName(handle)
            if isinstance(self.nvidia_name, bytes):
                self.nvidia_name = self.nvidia_name.decode()
            self.gpu_name = self.nvidia_name
            self.has_nvidia = True
            self.pynvml_available = True
            pynvml.nvmlShutdown()
            return
        except Exception:
            pass

        # Fallback: WMIC on Windows
        if system == "Windows":
            try:
                out = subprocess.check_output('wmic path win32_VideoController get name', shell=True, stderr=subprocess.DEVNULL).decode()
                lines = [l.strip() for l in out.split('\n') if l.strip()]
                if len(lines) > 1:
                    name = lines[1]
                    self.gpu_name = name
                    nl = name.lower()
                    if "nvidia" in nl or "geforce" in nl or "rtx" in nl or "gtx" in nl:
                        self.has_nvidia = True
                        self.nvidia_name = name
                    elif "amd" in nl or "radeon" in nl:
                        self.has_amd = True
                    elif "intel" in nl or "iris" in nl or "uhd" in nl:
                        self.has_intel = True
            except Exception:
                self.gpu_name = "Unknown GPU"

        elif system == "Darwin":
            self.has_apple = True
            self.gpu_name = "Apple Silicon GPU"

        elif system == "Linux":
            try:
                out = subprocess.check_output(["lspci"], text=True, timeout=5)
                for line in out.split("\n"):
                    if "VGA" in line or "3D" in line:
                        ll = line.lower()
                        if "nvidia" in ll:
                            self.has_nvidia = True
                            self.gpu_name = line.split(":")[-1].strip()
                        elif "amd" in ll or "radeon" in ll:
                            self.has_amd = True
                            self.gpu_name = line.split(":")[-1].strip()
                        elif "intel" in ll:
                            self.has_intel = True
                            self.gpu_name = line.split(":")[-1].strip()
                        break
            except Exception:
                pass

    def get_gpu_metrics(self) -> dict:
        """Read current GPU metrics using the detected API."""
        metrics = {"gpu_temp": 0.0, "gpu_load": 0.0, "gpu_vram_used_mb": 0.0,
                   "gpu_vram_total_mb": 0.0, "gpu_name": self.gpu_name}

        if self.has_nvidia and self.pynvml_available:
            try:
                import pynvml
                pynvml.nvmlInit()
                handle = pynvml.nvmlDeviceGetHandleByIndex(0)
                temp = pynvml.nvmlDeviceGetTemperature(handle, pynvml.NVML_TEMPERATURE_GPU)
                util = pynvml.nvmlDeviceGetUtilizationRates(handle)
                mem = pynvml.nvmlDeviceGetMemoryInfo(handle)
                metrics["gpu_temp"] = float(temp)
                metrics["gpu_load"] = float(util.gpu)
                metrics["gpu_vram_used_mb"] = mem.used / (1024 * 1024)
                metrics["gpu_vram_total_mb"] = mem.total / (1024 * 1024)
                pynvml.nvmlShutdown()
            except Exception:
                pass
        return metrics
