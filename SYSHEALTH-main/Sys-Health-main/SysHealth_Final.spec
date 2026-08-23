# -*- mode: python ; coding: utf-8 -*-
import os
import sys ; sys.setrecursionlimit(sys.getrecursionlimit() * 5)
from PyInstaller.utils.hooks import collect_data_files
from PyInstaller.utils.hooks import collect_submodules
from PyInstaller.utils.hooks import collect_all

datas = [('.env', '.'), ('assets', 'assets'), ('data', 'data')]
pywin32_dll_dir = r'C:\Users\Dell\AppData\Local\Programs\Python\Python310\Lib\site-packages\pywin32_system32'
binaries = [
    (os.path.join(pywin32_dll_dir, 'pythoncom310.dll'), '.'),
    (os.path.join(pywin32_dll_dir, 'pywintypes310.dll'), '.'),
]
hiddenimports = ['duckdb', 'psutil', 'numpy', 'wmi', 'win32api', 'win32com', 'pythoncom', 'pynvml', 'PyQt6.sip', 'langchain', 'langchain_groq', 'reportlab', 'dotenv', 'plyer']

# Collect additional submodules to ensure nothing is missed
hiddenimports += collect_submodules('engine')
hiddenimports += collect_submodules('ui')
hiddenimports += collect_submodules('config')
hiddenimports += collect_submodules('agents')
hiddenimports += collect_submodules('reportlab')  # Force PyInstaller to collect ALL reportlab packages/modules
datas += collect_data_files('reportlab')

a = Analysis(
    ['main.py'],
    pathex=[],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        'torch', 'tensorflow', 'scipy', 'sklearn', 'xgboost', 'matplotlib',
        'pandas', 'PIL', 'IPython', 'jupyter', 'notebook', 'nbformat',
        'jedi', 'pytest', 'tkinter', 'transformers', 'flask', 'zmq',
        'cryptography', 'bcrypt', 'cv2', 'skimage', 'nltk', 'plotly',
        'playwright', 'nbconvert', 'jinja2', 'onnxruntime', 'spacy',
        'openvino', 'expecttest', 'sentence_transformers', 'sentence-transformers',
        'tf_keras', 'keras', 'numba', 'llvmlite', 'pyqtgraph'
    ],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name='SysHealth+',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=True,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
