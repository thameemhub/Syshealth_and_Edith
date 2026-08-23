# -*- mode: python ; coding: utf-8 -*-
from PyInstaller.utils.hooks import collect_data_files
from PyInstaller.utils.hooks import collect_submodules
from PyInstaller.utils.hooks import collect_all

datas = []
binaries = []
hiddenimports = [
    'duckdb', 'psutil', 'numpy', 'wmi', 'win32api', 'win32com', 'pythoncom',
    'pynvml', 'PyQt6.sip',
    'langchain', 'langchain_groq', 'langchain_core',
    'reportlab', 'reportlab.lib', 'reportlab.platypus',
    'reportlab.lib.colors', 'reportlab.lib.units', 'reportlab.lib.styles',
    'reportlab.lib.pagesizes', 'reportlab.pdfgen', 'reportlab.pdfgen.canvas',
    'reportlab.pdfbase', 'reportlab.pdfbase.pdfmetrics', 'reportlab.pdfbase.ttfonts',
    'reportlab.platypus.paragraph', 'reportlab.platypus.tables',
    'reportlab.platypus.flowables', 'reportlab.platypus.doctemplate',
    'dotenv', 'requests', 'icalendar', 'engine.system_info',
    'sklearn', 'sklearn.ensemble', 'sklearn.neighbors', 'pyqtgraph',
    'win32evtlog', 'win32con', 'win32api'
]

# Critical Fix: Manually collect pywin32 DLLs to avoid "Entry Point Not Found" error
pywin32_dll_dir = r'C:\Users\Dell\AppData\Local\Programs\Python\Python310\Lib\site-packages\pywin32_system32'
binaries += [
    (os.path.join(pywin32_dll_dir, 'pythoncom310.dll'), '.'),
    (os.path.join(pywin32_dll_dir, 'pywintypes310.dll'), '.'),
]

# Collect data files for key packages
datas += collect_data_files('reportlab')
datas += collect_data_files('langchain')
datas += collect_data_files('langchain_core')
datas += collect_data_files('langchain_groq')

# Collect submodules for our own packages
hiddenimports += collect_submodules('engine')
hiddenimports += collect_submodules('ui')
hiddenimports += collect_submodules('config')
hiddenimports += collect_submodules('agents')

# Collect all duckdb components
tmp_ret = collect_all('duckdb')
datas += tmp_ret[0]; binaries += tmp_ret[1]; hiddenimports += tmp_ret[2]

# Bundle runtime resources
datas += [('.env', '.')]
datas += [('assets', 'assets')]
datas += [('data', 'data')]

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
        'torch', 'tensorflow', 'scipy', 'xgboost',
        'matplotlib', 'pandas', 'IPython', 'jupyter',
        'notebook', 'nbformat', 'jedi', 'pytest', 'tkinter',
        'transformers', 'flask', 'zmq', 'google', 'cryptography',
        'bcrypt', 'cv2', 'skimage', 'nltk', 'plotly',
        'playwright', 'nbconvert', 'jinja2', 'onnxruntime', 'spacy',
        'llama_cpp', 'faiss_cpu', 'torchaudio', 'torchvision', 'accelerate'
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
    exclude_binaries=False,
    name='SysHealth+',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=True,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=None,
    uac_admin=True,
)
