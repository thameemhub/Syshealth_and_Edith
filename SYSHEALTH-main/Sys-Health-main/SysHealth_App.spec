# -*- mode: python ; coding: utf-8 -*-
from PyInstaller.utils.hooks import collect_data_files
from PyInstaller.utils.hooks import collect_submodules

datas = [('knowledge_base', 'knowledge_base'), ('.env', '.')]
hiddenimports = ['duckdb', 'psutil', 'numpy', 'wmi', 'win32api', 'win32com', 'win32com.client', 'pythoncom', 'pynvml', 'PyQt6.sip', 'PyQt6.QtCore', 'PyQt6.QtGui', 'PyQt6.QtWidgets', 'pyqtgraph', 'langchain', 'langchain_groq', 'langchain_core', 'langchain.chat_models', 'reportlab', 'reportlab.lib', 'reportlab.lib.pagesizes', 'reportlab.lib.styles', 'reportlab.lib.units', 'reportlab.lib.colors', 'reportlab.platypus', 'reportlab.platypus.doctemplate', 'reportlab.platypus.paragraph', 'reportlab.platypus.tables', 'dotenv', 'groq', 'httpx']
datas += collect_data_files('reportlab')
hiddenimports += collect_submodules('engine')
hiddenimports += collect_submodules('ui')
hiddenimports += collect_submodules('config')
hiddenimports += collect_submodules('agents')
hiddenimports += collect_submodules('utils')


a = Analysis(
    ['main.py'],
    pathex=[],
    binaries=[],
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=['torch', 'tensorflow', 'scipy', 'sklearn', 'xgboost', 'matplotlib', 'pandas', 'PIL', 'IPython', 'jupyter', 'notebook', 'nbformat', 'nbconvert', 'jedi', 'pytest', 'tkinter', 'transformers', 'flask', 'numpy.array_api', 'zmq', 'google', 'google.auth', 'google_auth_oauthlib', 'googleapiclient', 'cryptography', 'bcrypt', 'cv2', 'skimage', 'nltk', 'plotly', 'altair', 'pyarrow', 'sqlalchemy', 'rdflib', 'lxml', 'playwright', 'jinja2', 'onnxruntime', 'spacy', 'sympy', 'docutils'],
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
    name='SysHealth_App',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=True,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
