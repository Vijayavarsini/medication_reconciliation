#!/usr/bin/env python
"""Test full reconciliation locally."""
import sys
from pathlib import Path
import asyncio
import time

# Setup path
sys.path.insert(0, str(Path(__file__).parent))

print("Testing full reconciliation...")

async def test():
    try:
        from backend.app.services.admission_service import get_reconciliation_for_admission
        
        subject_id = 10039708
        hadm_id = 25864431
        
        print(f"⏳ Testing reconciliation for subject {subject_id}, admission {hadm_id}...")
        t0 = time.time()
        result = await get_reconciliation_for_admission(subject_id, hadm_id)
        elapsed = time.time() - t0
        
        print(f"✅ Reconciliation completed in {elapsed:.1f}s")
        print(f"   Status: {result.get('status')}")
        print(f"   Medications: {len(result.get('reconciled_medications', []))}")
        print(f"   DDI Alerts: {len(result.get('ddi_alerts', []))}")
        if result.get('ddi_alerts'):
            for alert in result['ddi_alerts'][:3]:
                print(f"     - {alert['drug_a']} + {alert['drug_b']}")
        
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()

asyncio.run(test())
