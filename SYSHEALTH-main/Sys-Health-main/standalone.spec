# -*- mode: python ; coding: utf-8 -*-
from PyInstaller.utils.hooks import collect_data_files, collect_submodules, collect_all

datas = [('.env', '.'), ('assets', 'assets'), ('data', 'data')]
datas += collect_data_files('reportlab')
datas += collect_data_files('langchain')
datas += collect_data_files('langchain_core')
datas += collect_data_files('langchain_groq')

hiddenimports = [
    'duckdb', 'psutil', 'numpy', 'wmi', 'win32api', 'win32com', 'pythoncom',
    'pynvml', 'PyQt6.sip', 'dotenv', 'requests', 'icalendar', 'engine.system_info'
]
hiddenimports += collect_submodules('engine')
hiddenimports += collect_submodules('ui')
hiddenimports += collect_submodules('config')
hiddenimports += collect_submodules('agents')

tmp_ret = collect_all('duckdb')
datas += tmp_ret[0]; binaries = tmp_ret[1]; hiddenimports += tmp_ret[2]

a = Analysis(
    ['main.py'],
    pathex=[],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=['torch', 'tensorflow', 'scipy', 'sklearn', 'xgboost', 'matplotlib', 'pandas', 'IPython', 'jupyter', 'notebook', 'nbformat', 'jedi', 'pytest', 'tkinter', 'transformers', 'flask', 'zmq', 'google', 'cryptography', 'bcrypt', 'pyqtgraph', 'cv2', 'skimage', 'nltk', 'plotly', 'playwright', 'nbconvert', 'jinja2', 'onnxruntime', 'spacy'],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.zipfiles,
    a.datas,
    [],
    name='SysHealth_Standalone',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
