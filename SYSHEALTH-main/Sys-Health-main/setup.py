from cx_Freeze import setup, Executable
import sys
import os

sys.setrecursionlimit(5000)

# Dependencies are automatically detected, but it might need fine tuning.
build_exe_options = {
    "packages": [
        "os", "sys", "duckdb", "psutil", "numpy", "wmi", "win32api",
        "win32com", "pynvml", "PyQt6", "pyqtgraph", "langchain", "langchain_groq",
        "reportlab", "dotenv", "groq", "httpx", "engine", "ui", "config", "agents", "utils"
    ],
    "excludes": [
        "tkinter", "scipy", "matplotlib", "pandas", "PySide6", "torch", "tensorflow",
        "IPython", "jupyter", "notebook", "lxml", "sqlalchemy", "pyarrow", "altair"
    ],
    "include_files": [
        ("knowledge_base", "knowledge_base"),
        (".env", ".")
    ],
    "build_exe": "dist/SysHealth_App",
    "optimize": 1,
}

base = "Win32GUI" if sys.platform == "win32" else None

setup(
    name="SysHealth_App",
    version="4.0",
    description="SysHealth+ Diagnostic Tool",
    options={"build_exe": build_exe_options},
    executables=[Executable("main.py", base=base, target_name="SysHealth_App.exe")]
)
