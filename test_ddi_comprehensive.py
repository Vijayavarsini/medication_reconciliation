import requests
import json

# Test with subject that has HEPARIN (we know it's in the knowledge base)
print("Testing with different admission pairs to find one with DDI alerts...\n")

test_pairs = [
    (10004235, 24181354),  # Original test case
    (10039708, 25864431),  # Current case
    (10012552, 27089790),  # Try another
]

for subject_id, hadm_id in test_pairs:
    try:
        r = requests.get(f'http://127.0.0.1:8000/reconciliation/{subject_id}/{hadm_id}')
        if r.status_code == 200:
            d = r.json()
            alerts = d.get('ddi_alerts', [])
            meds = d.get('reconciled_medications', [])
            
            print(f"Subject {subject_id}, Admission {hadm_id}")
            print(f"  Medications: {len(meds)} - {', '.join(meds[:3] if meds else ['None'])}")
            print(f"  DDI Alerts: {len(alerts)}")
            
            if alerts:
                for alert in alerts[:2]:
                    print(f"    ✅ {alert['drug_a']} + {alert['drug_b']}")
            else:
                # Show medications that we have in knowledge base
                kb_meds = ['HEPARIN', 'WARFARIN', 'ASPIRIN', 'IBUPROFEN', 'NAPROXEN', 'METOPROLOL', 'INSULIN', 'DIAZEPAM', 'HYDROMORPHONE', 'OXYCODONE']
                found_in_meds = [m for m in meds if any(kb in m.upper() for kb in kb_meds)]
                print(f"    Medications in KB: {found_in_meds[:3] if found_in_meds else 'None'}")
            print()
    except Exception as e:
        print(f"  Error: {e}\n")

# Special test with knowledge base drugs
print("\n" + "="*70)
print("Testing DDI check function directly...")
print("="*70 + "\n")

from backend.app.services.ddi_severity_service import check_ddi_pair

test_drug_pairs = [
    ("HEPARIN", "ASPIRIN"),
    ("HEPARIN", "IBUPROFEN"),
    ("DIAZEPAM", "HYDROMORPHONE"),
    ("DIAZEPAM", "OXYCODONE"),
    ("ASPIRIN", "WARFARIN"),
    ("UNKNOWN_DRUG", "HEPARIN"),
]

for drug_a, drug_b in test_drug_pairs:
    result = check_ddi_pair(drug_a, drug_b)
    if result:
        print(f"✅ {drug_a} + {drug_b}")
        print(f"   Risk: {result.get('risk')}, Evidence: {result.get('evidence')[:60]}...")
    else:
        print(f"❌ {drug_a} + {drug_b} - No interaction data")
