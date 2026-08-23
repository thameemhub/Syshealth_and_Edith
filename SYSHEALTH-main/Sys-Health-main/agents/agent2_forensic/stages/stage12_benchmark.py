import time
import tempfile
import os

def run_stage(buffer=None, db=None, **kwargs):
    """
    STAGE 12 — Performance Benchmark
    Lightweight CPU and Disk benchmarks.
    """
    info = {
        "cpu_score_ms": 0,
        "disk_write_mbs": 0,
        "disk_read_mbs": 0,
        "evidence_sources": []
    }

    try:
        # CPU: Matrix multiplication equivalent (pure Python to avoid numpy dependency if missing)
        start = time.time()
        # Simple loop math to stress CPU briefly
        v = 0.0
        for i in range(1000000):
            v += (i * 0.001) ** 0.5
        elapsed = (time.time() - start) * 1000
        info["cpu_score_ms"] = round(elapsed, 2)
        info["evidence_sources"].append("PythonMathBench")
    except Exception:
        pass

    try:
        # Disk Read/Write (64MB)
        test_size = 64 * 1024 * 1024
        data = b'0' * (1024 * 1024) # 1MB chunk
        
        fd, path = tempfile.mkstemp(prefix="syshealth_bench_")
        
        # Write
        start = time.time()
        with os.fdopen(fd, 'wb') as f:
            for _ in range(64):
                f.write(data)
            f.flush()
            os.fsync(f.fileno())
        write_time = time.time() - start
        
        # Read
        start = time.time()
        with open(path, 'rb') as f:
            while f.read(1024 * 1024):
                pass
        read_time = time.time() - start
        
        os.remove(path)
        
        if write_time > 0:
            info["disk_write_mbs"] = round((64 / write_time), 2)
        if read_time > 0:
            info["disk_read_mbs"] = round((64 / read_time), 2)
            
        info["evidence_sources"].append("DiskI/OBench")
    except Exception:
        pass

    return info
