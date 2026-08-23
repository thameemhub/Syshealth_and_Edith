# -*- mode: python ; coding: utf-8 -*-
import sys ; sys.setrecursionlimit(sys.getrecursionlimit() * 5)

a = Analysis(
    ['main.py'],
    pathex=[],
    binaries=[],
    datas=[('.env', '.'), ('assets', 'assets'), ('data', 'data')],
    hiddenimports=['duckdb', 'psutil', 'numpy', 'wmi', 'win32api', 'win32com', 'pythoncom', 'pynvml', 'PyQt6.sip', 'langchain', 'langchain_groq', 'reportlab', 'dotenv', 'plyer'],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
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
    upx=False,  # Exclude UPX to avoid Windows Defender false positives
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon='assets/logo.ico'
)
