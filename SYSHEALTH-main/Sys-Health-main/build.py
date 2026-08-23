"""
SysHealth+ v4.0 — PyInstaller Build Script (Lean Build)
Strips unnecessary transitive dependencies to avoid Windows Defender freezes.
"""

import subprocess
import sys
import os


def build():
    app_name = "SysHealth_App"
    main_script = "main.py"

    cmd = [
        sys.executable, "-m", "PyInstaller",
        "--name", app_name,
        "--noconfirm",
        "--onefile",
        "--console",
        "--log-level=DEBUG",

        # ── Required hidden imports (only what we actually use) ──
        "--hidden-import", "duckdb",
        "--hidden-import", "psutil",
        "--hidden-import", "numpy",
        "--hidden-import", "wmi",
        "--hidden-import", "win32api",
        "--hidden-import", "win32com",
        "--hidden-import", "win32com.client",
        "--hidden-import", "pythoncom",
        "--hidden-import", "pynvml",
        "--hidden-import", "PyQt6.sip",
        "--hidden-import", "PyQt6.QtCore",
        "--hidden-import", "PyQt6.QtGui",
        "--hidden-import", "PyQt6.QtWidgets",
        "--hidden-import", "pyqtgraph",
        "--hidden-import", "langchain",
        "--hidden-import", "langchain_groq",
        "--hidden-import", "langchain_core",
        "--hidden-import", "langchain.chat_models",
        "--hidden-import", "reportlab",
        "--hidden-import", "reportlab.lib",
        "--hidden-import", "reportlab.lib.pagesizes",
        "--hidden-import", "reportlab.lib.styles",
        "--hidden-import", "reportlab.lib.units",
        "--hidden-import", "reportlab.lib.colors",
        "--hidden-import", "reportlab.platypus",
        "--hidden-import", "reportlab.platypus.doctemplate",
        "--hidden-import", "reportlab.platypus.paragraph",
        "--hidden-import", "reportlab.platypus.tables",
        "--hidden-import", "dotenv",
        "--hidden-import", "groq",
        "--hidden-import", "httpx",

        # ── Collect only our own source packages ──
        "--collect-submodules", "engine",
        "--collect-submodules", "ui",
        "--collect-submodules", "config",
        "--collect-submodules", "agents",
        "--collect-submodules", "utils",

        # ── Collect data for reportlab (needs font metrics) ──
        "--collect-data", "reportlab",

        # ── Bundle knowledge base + env ──
        "--add-data", "knowledge_base;knowledge_base",
        "--add-data", ".env;.",

        # ── Exclude everything we do NOT use ──
        "--exclude-module", "torch",
        "--exclude-module", "tensorflow",
        "--exclude-module", "scipy",
        "--exclude-module", "sklearn",
        "--exclude-module", "xgboost",
        "--exclude-module", "matplotlib",
        "--exclude-module", "pandas",
        "--exclude-module", "PIL",
        "--exclude-module", "IPython",
        "--exclude-module", "jupyter",
        "--exclude-module", "notebook",
        "--exclude-module", "nbformat",
        "--exclude-module", "nbconvert",
        "--exclude-module", "jedi",
        "--exclude-module", "pytest",
        "--exclude-module", "tkinter",
        "--exclude-module", "transformers",
        "--exclude-module", "flask",
        "--exclude-module", "numpy.array_api",
        "--exclude-module", "zmq",
        "--exclude-module", "google",
        "--exclude-module", "google.auth",
        "--exclude-module", "google_auth_oauthlib",
        "--exclude-module", "googleapiclient",
        "--exclude-module", "cryptography",
        "--exclude-module", "bcrypt",
        "--exclude-module", "cv2",
        "--exclude-module", "skimage",
        "--exclude-module", "nltk",
        "--exclude-module", "plotly",
        "--exclude-module", "altair",
        "--exclude-module", "pyarrow",
        "--exclude-module", "sqlalchemy",
        "--exclude-module", "rdflib",
        "--exclude-module", "lxml",
        "--exclude-module", "playwright",
        "--exclude-module", "jinja2",
        "--exclude-module", "onnxruntime",
        "--exclude-module", "spacy",
        "--exclude-module", "sympy",
        "--exclude-module", "docutils",

        main_script,
    ]

    print(f"Building {app_name}...")
    print(f"Command: {' '.join(cmd)}")
    result = subprocess.run(cmd, cwd=os.path.dirname(os.path.abspath(__file__)))
    if result.returncode == 0:
        print(f"\nBuild successful! Output in: dist/{app_name}/")
    else:
        print(f"\nBuild failed with exit code: {result.returncode}")
    return result.returncode


if __name__ == "__main__":
    sys.exit(build())
