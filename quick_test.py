import requests
r = requests.get('http://127.0.0.1:8000/reconciliation/10039708/25864431')
d = r.json()
print('Status:', r.status_code)
print('Medications:', len(d.get('reconciled_medications', [])))
print('DDI Alerts:', len(d.get('ddi_alerts', [])))
print('DDI Data Available:', d.get('ddi_data_available'))
if d.get('ddi_alerts'):
    for alert in d['ddi_alerts'][:3]:
        print(f"  - {alert['drug_a']} + {alert['drug_b']}: {alert.get('evidence', 'N/A')[:80]}")
