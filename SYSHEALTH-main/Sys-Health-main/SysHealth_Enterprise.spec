# -*- mode: python ; coding: utf-8 -*-
from PyInstaller.utils.hooks import collect_data_files
from PyInstaller.utils.hooks import collect_submodules
from PyInstaller.utils.hooks import collect_all

datas = []
binaries = []
hiddenimports = ['duckdb', 'psutil', 'numpy', 'wmi', 'win32api', 'win32com', 'pythoncom', 'pynvml', 'PyQt6.sip', 'langchain', 'langchain_groq', 'reportlab', 'reportlab.lib', 'reportlab.platypus', 'dotenv']
datas += collect_data_files('reportlab')
hiddenimports += collect_submodules('engine')
hiddenimports += collect_submodules('ui')
hiddenimports += collect_submodules('config')
hiddenimports += collect_submodules('agents')
tmp_ret = collect_all('duckdb')
datas += tmp_ret[0]; binaries += tmp_ret[1]; hiddenimports += tmp_ret[2]


a = Analysis(
    ['main.py'],
    pathex=[],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=['torch', 'tensorflow', 'scipy', 'sklearn', 'xgboost', 'matplotlib', 'pandas', 'PIL', 'IPython', 'jupyter', 'notebook', 'nbformat', 'jedi', 'pytest', 'tkinter', 'transformers', 'flask', 'zmq', 'google', 'cryptography', 'bcrypt', 'pyqtgraph', 'cv2', 'skimage', 'nltk', 'plotly', 'playwright', 'nbconvert', 'jinja2', 'onnxruntime', 'spacy'],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='SysHealth_Enterprise',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name='SysHealth_Enterprise',
)
