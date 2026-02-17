"""Quick validation script to test SENTINEL-IoT core functionality"""

import sys
import os

print("=" * 60)
print("SENTINEL-IoT System Validation")
print("=" * 60)

# Test 1: Check Python version
print("\n[1/5] Checking Python version...")
if sys.version_info < (3, 8):
    print("ERROR: Python 3.8+ required")
    sys.exit(1)
print(f"OK: Python {sys.version_info.major}.{sys.version_info.minor}")

# Test 2: Check file structure
print("\n[2/5] Checking file structure...")
required_files = [
    "src/main.py",
    "src/core/config.py",
    "src/core/models.py",
    "src/detectors/statistical.py",
    "requirements.txt",
    "docker-compose.yml"
]

missing = []
for file in required_files:
    if not os.path.exists(file):
        missing.append(file)

if missing:
    print(f"ERROR: Missing files: {missing}")
    sys.exit(1)
print("OK: All required files present")

# Test 3: Check syntax
print("\n[3/5] Checking Python syntax...")
import py_compile

modules = [
    "src/main.py",
    "src/core/config.py",
    "src/core/models.py",
    "src/core/features.py",
    "src/detectors/statistical.py"
]

for module in modules:
    try:
        py_compile.compile(module, doraise=True)
    except py_compile.PyCompileError as e:
        print(f"ERROR: Syntax error in {module}: {e}")
        sys.exit(1)

print("OK: No syntax errors")

# Test 4: Check dependencies
print("\n[4/5] Checking dependencies...")
try:
    import numpy
    import torch
    import networkx
    print("OK: Core dependencies installed")
except ImportError as e:
    print(f"WARNING: Some dependencies not installed: {e}")
    print("Run: pip install -r requirements.txt")

# Test 5: Test basic imports
print("\n[5/5] Testing basic imports...")
try:
    from src.core.config import config
    from src.core.models import DeviceTelemetry, DeviceType
    from datetime import datetime
    
    # Create test object
    telemetry = DeviceTelemetry(
        device_id="test",
        timestamp=datetime.now(),
        device_type=DeviceType.SENSOR,
        cpu_percent=50.0,
        memory_percent=60.0
    )
    
    assert telemetry.device_id == "test"
    print("OK: Basic imports working")
except Exception as e:
    print(f"ERROR: Import test failed: {e}")
    sys.exit(1)

# Summary
print("\n" + "=" * 60)
print("SUCCESS: SENTINEL-IoT core structure is valid!")
print("=" * 60)
print("\nNext steps:")
print("1. Install dependencies: pip install -r requirements.txt")
print("2. Start infrastructure: docker-compose up -d")
print("3. Run system: python src/main.py")
print("4. Run simulator: python src/utils/simulator.py")
print("=" * 60)
