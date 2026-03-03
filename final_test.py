import requests
import time

time.sleep(3)

r = requests.get('http://127.0.0.1:8000/reconciliation/10039708/25864431', timeout=10)
print(f"Status: {r.status_code}")
data = r.json()
print(f"Medications: {len(data['reconciled_medications'])}")
print(f"DDI Alerts: {len(data.get('ddi_alerts', []))}")
print(f"Risk Score: {data.get('risk_score')}")
