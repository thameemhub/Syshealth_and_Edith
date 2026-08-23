import pytest
from agents.agent3_edith.fault_detector import FaultDetector, Fault

def test_t02_sustained_fault():
    detector = FaultDetector()
    snap = {"cpu_temp": 90, "cpu_load": 50, "fan_rpm": 2000}
    
    # 1st reading (streak 1)
    faults = detector._scan_thermal_v2(snap, 90, 50)
    assert not any(f.fault_code == "T02_SUSTAINED" for f in faults)
    
    # 2nd reading (streak 2)
    faults = detector._scan_thermal_v2(snap, 90, 50)
    assert not any(f.fault_code == "T02_SUSTAINED" for f in faults)
    
    # 3rd reading (streak 3 - should trigger)
    faults = detector._scan_thermal_v2(snap, 90, 50)
    assert any(f.fault_code == "T02_SUSTAINED" for f in faults)
    
    # 4th reading (streak reset)
    faults = detector._scan_thermal_v2(snap, 90, 50)
    assert not any(f.fault_code == "T02_SUSTAINED" for f in faults)

def test_n01_dns_fault():
    detector = FaultDetector()
    snap = {"adapter_status": "UP", "dns_fail_streak": 3}
    faults = detector._scan_network_v2(snap)
    assert any(f.fault_code == "N01_DNS" for f in faults)
    
def test_capacity_forecast():
    detector = FaultDetector()
    import time
    
    # Add fake history: decreasing by 10GB every day
    now = time.time()
    for i in range(10):
        # -1 day each step back, starting at 100GB, decreasing 10GB/day
        t = now - (9 - i) * 86400
        free_gb = 100 - (i * 10) # 100, 90, 80... 10
        detector._disk_history.append((t, free_gb))
        
    days = detector._forecast_disk_full()
    assert days is not None
    assert 0.5 < days < 1.5 # Should be exactly 1 day since we decrease 10GB/day and we're at 10GB

def test_action_sequence_mapping():
    fault = Fault("N01_DNS", "Network", "FAULT-N01", "CRITICAL", 0.9, {}, "Test")
    seq = fault.get_action_sequence()
    assert seq == ["ACT_N01_FLUSH", "ACT_N01_RESOLVER", "ACT_N01_PROBE"]
