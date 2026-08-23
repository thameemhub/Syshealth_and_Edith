"""
utils/runtime_paths.py
Production-safe runtime resource resolver — dev mode + PyInstaller EXE mode.
"""
import sys, os, glob, logging

log = logging.getLogger("SysHealth.Paths")

def get_app_base() -> str:
    if getattr(sys, 'frozen', False) and hasattr(sys, '_MEIPASS'):
        base = sys._MEIPASS
    else:
        base = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    log.debug(f"[Paths] app_base={base}")
    return base

def get_resource(*parts: str) -> str:
    return os.path.join(get_app_base(), *parts)

def get_knowledge_base() -> str:
    candidates = [
        get_resource("knowledge_base"),
        os.path.join(os.path.dirname(sys.executable), "knowledge_base"),
        os.path.join(os.path.dirname(sys.executable), "_internal", "knowledge_base"),
        os.path.join(os.getcwd(), "knowledge_base"),
    ]
    for c in candidates:
        if os.path.isdir(c):
            log.info(f"[Paths] knowledge_base found: {c}")
            return c
    log.critical(f"[Paths] knowledge_base NOT FOUND. Searched: {candidates}")
    return candidates[0]

def validate_resources() -> list[str]:
    errors = []
    kb = get_knowledge_base()
    if not os.path.isdir(kb):
        errors.append(f"knowledge_base directory missing:\n  {kb}")
    elif not glob.glob(os.path.join(kb, "**", "*.json"), recursive=True):
        errors.append(f"knowledge_base has no JSON files:\n  {kb}")
    return errors
