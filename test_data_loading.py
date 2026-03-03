#!/usr/bin/env python
"""Test if data loading is causing the hang."""
import sys
from pathlib import Path
import time

# Setup path
sys.path.insert(0, str(Path(__file__).parent))

print("Testing data loading...")

try:
    from backend.app.utils.data_loader import load_patients, load_admissions
    
    print("⏳ Loading patients...")
    t0 = time.time()
    patients = load_patients()
    print(f"✅ Patients loaded in {time.time()-t0:.1f}s: {len(patients)} rows")
    
    print("⏳ Loading admissions...")
    t0 = time.time()
    admissions = load_admissions()
    print(f"✅ Admissions loaded in {time.time()-t0:.1f}s: {len(admissions)} rows")
    
    # Check for specific patient
    print("\n⏳ Searching for subject 10039708...")
    patient_adms = admissions[admissions["subject_id"] == 10039708]
    print(f"✅ Found {len(patient_adms)} admissions")
    print(f"   Admission IDs: {patient_adms['hadm_id'].tolist()}")
    
except Exception as e:
    print(f"❌ Error: {e}")
    import traceback
    traceback.print_exc()
