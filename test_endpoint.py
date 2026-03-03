import requests
import json

r = requests.get('http://127.0.0.1:8000/reconciliation/10039708/25864431', timeout=15)
print(f'Status: {r.status_code}')
data = r.json()
print(f'DDI Alerts found: {len(data.get("ddi_alerts", []))}')
print(f'Medications: {len(data.get("reconciled_medications", []))}')

# Show first few meds
meds = data.get("reconciled_medications", [])
print(f'\nFirst 5 medications: {meds[:5]}')
