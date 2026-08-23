import threading
import time
from typing import List, Dict, Any

class EventCorrelationEngine(threading.Thread):
    def __init__(self, buffer):
        super().__init__(daemon=True)
        self.buffer = buffer
        self.running = True
        self._tracked_events = {
            "MEMORY": [2004, 2013, 2019, 2020],
            "GPU": [4101, 4116],
            "NETWORK": [1014, 4202, 4231, 5157],
            "CPU": [19, 37, 103]
        }
        self.recent_events = []
        self._lock = threading.Lock()
        
        # Determine if win32evtlog is available
        try:
            import win32evtlog
            self._HAS_EVTLOG = True
        except ImportError:
            self._HAS_EVTLOG = False

    def run(self):
        while self.running:
            try:
                if self._HAS_EVTLOG:
                    self._scan_event_logs()
            except Exception as e:
                pass
            time.sleep(10)

    def _scan_event_logs(self):
        import win32evtlog
        import win32con
        
        server = 'localhost'
        logtype = 'System'
        flags = win32evtlog.EVENTLOG_BACKWARDS_READ | win32evtlog.EVENTLOG_SEQUENTIAL_READ
        
        try:
            hand = win32evtlog.OpenEventLog(server, logtype)
            events = win32evtlog.ReadEventLog(hand, flags, 0)
            
            with self._lock:
                for ev in events:
                    event_id = ev.EventID & 0xFFFF
                    
                    # Track if it matches known critical IDs
                    for cat, ids in self._tracked_events.items():
                        if event_id in ids:
                            self.recent_events.append({
                                "id": event_id,
                                "category": cat,
                                "ts": int(time.time() * 1000),
                                "source": ev.SourceName
                            })
                            # Keep only last 100
                            if len(self.recent_events) > 100:
                                self.recent_events.pop(0)
                                
            win32evtlog.CloseEventLog(hand)
        except Exception:
            pass

    def get_recent_events(self, window_seconds: int = 300) -> List[Dict]:
        with self._lock:
            cutoff = int(time.time() * 1000) - (window_seconds * 1000)
            return [e for e in self.recent_events if e["ts"] >= cutoff]
            
    def stop(self):
        self.running = False
