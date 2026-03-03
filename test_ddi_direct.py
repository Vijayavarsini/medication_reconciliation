#!/usr/bin/env python
"""Test DDI checks directly."""
import sys
from pathlib import Path
import time

# Setup path
sys.path.insert(0, str(Path(__file__).parent))

print("Testing DDI checks...")

try:
    from backend.app.services.ddi_severity_service import check_ddi_pair
    from backend.app.utils.drug_normalizer import normalize_drug
    
    test_pairs = [
        ("HEPARIN", "ASPIRIN"),
        ("HEPARIN", "WARFARIN"),
        ("UNKNOWN_DRUG_XYZ", "HEPARIN"),
    ]
    
    for drug_a, drug_b in test_pairs:
        print(f"\n⏳ Checking {drug_a} + {drug_b}...")
        t0 = time.time()
        result = check_ddi_pair(drug_a, drug_b)
        elapsed = time.time() - t0
        print(f"   ({elapsed:.2f}s) Result: {result is not None}")
        if result:
            print(f"   Risk: {result.get('risk')}")
    
    print("\n✅ DDI checks completed")
    
except Exception as e:
    print(f"❌ Error: {e}")
    import traceback
    traceback.print_exc()
