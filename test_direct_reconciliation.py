#!/usr/bin/env python
"""Direct test of admission_service to identify hanging issue."""
import sys
import asyncio
from pathlib import Path

# Setup path
sys.path.insert(0, str(Path(__file__).parent))

# Test imports
print("Testing imports...")
try:
    from backend.app.services.admission_service import process_medication_reconciliation
    from backend.app.utils.data_loader import (
        load_patients,
        load_admissions,
        load_pharmacy,
        load_prescriptions,
        load_diagnoses,
    )
    print("✅ All imports successful")
except Exception as e:
    print(f"❌ Import error: {e}")
    sys.exit (1)

# Load data
print("\nLoading data...")
try:
    patients_df = load_patients()
    admissions_df = load_admissions()
    pharmacy_df = load_pharmacy()
    prescriptions_df = load_prescriptions()
    diagnoses_df = load_diagnoses()
    print(f"✅ Data loaded")
    print(f"  Patients: {len(patients_df)}")
    print(f"  Admissions: {len(admissions_df)}")
    print(f"  Pharmacy: {len(pharmacy_df)}")
    print(f"  Prescriptions: {len(prescriptions_df)}")
    print(f"  Diagnoses: {len(diagnoses_df)}")
except Exception as e:
    print(f"❌ Data loading error: {e}")
    import traceback
    traceback.print_exc()
    sys.exit(1)

# Test reconciliation
print("\nTesting reconciliation for subject 10039708, admission 25864431...")
subject_id = 10039708
hadm_id = 25864431

try:
    print("  Starting process_medication_reconciliation...")
    result = asyncio.run(
        process_medication_reconciliation(
            subject_id, hadm_id, None,
            patients_df, admissions_df, pharmacy_df, prescriptions_df, diagnoses_df
        )
    )
    print(f"✅ Reconciliation completed!")
    print(f"  Status: {result.get('status')}")
    print(f"  Medications: {len(result.get('reconciled_medications', []))}")
    print(f"  DDI Alerts: {len(result.get('ddi_alerts', []))}")
    print(f"  Risk Score: {result.get('risk_score')}")
except Exception as e:
    print(f"❌ Reconciliation error: {e}")
    import traceback
    traceback.print_exc()
    sys.exit(1)

print("\n✅ Test complete!")
