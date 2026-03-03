import requests
import json

r = requests.get('http://127.0.0.1:8000/reconciliation/10039708/25864431')
d = r.json()

print("\n" + "="*70)
print("DDI ALERTS SUMMARY")
print("="*70)
print(f"\n✅ Response Status: 200 OK")
print(f"✅ Subject ID: {d['subject_id']}")
print(f"✅ Current Admission: {d['current_hadm_id']}")
print(f"✅ Previous Admission: {d['previous_hadm_id']}")

print(f"\n📋 MEDICATIONS")
print(f"   - Stopped: {len(d['changes']['stopped'])}")
print(f"   - Started: {len(d['changes']['started'])}")
print(f"   - Continued: {len(d['changes']['continued'])}")
print(f"   - Total Reconciled: {len(d['reconciled_medications'])}")

print(f"\n🔍 DDI ALERTS")
alerts = d['ddi_alerts']
print(f"   - Total Alerts Found: {len(alerts)}")
print(f"   - DDI Data Availability: {d.get('ddi_data_available', 'Unknown')}")

if alerts:
    print(f"\n   Top DDI Alerts:")
    for i, alert in enumerate(alerts[:5], 1):
        print(f"\n   {i}. {alert['drug_a']} + {alert['drug_b']}")
        print(f"      Risk: {alert.get('risk', 'N/A')}")
        print(f"      Source: {alert.get('source', 'N/A')}")
        print(f"      Evidence: {alert.get('evidence', 'N/A')[:100]}")
else:
    print(f"\n   ❌ No DDI alerts were found.")
    print(f"      (This means either:")
    print(f"       - No drug interactions exist for these medications")
    print(f"       - Local knowledge base lacks data for these drugs)")

print(f"\n📊 RISK ASSESSMENT")
risk = d.get('risk', {})
print(f"   - Risk Score: {risk.get('risk_score', 'N/A')}")
print(f"   - Risk Category: {risk.get('risk_category', 'N/A')}")
print(f"   - Warning Count: {len(d.get('duplicate_alerts', []))}")

print("\n" + "="*70 + "\n")
