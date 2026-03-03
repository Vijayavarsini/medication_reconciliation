#!/usr/bin/env python
import requests
import json
import time

# Wait for server
time.sleep(2)

try:
    r = requests.get('http://127.0.0.1:8000/reconciliation/10039708/25864431', timeout=5)
    print(f"✅ Server is running!")
    print(f"Status: {r.status_code}")
    data = r.json()
    
    # Check response structure
    print(f"\nResponse keys: {list(data.keys())}")
    print(f"DDI Alerts: {len(data.get('ddi_alerts', []))} found")
    
    if data.get('ddi_alerts'):
        print("\nDDI Alerts:")
        for alert in data['ddi_alerts'][:3]:
            print(f"  {alert['drug_a']} + {alert['drug_b']}: {alert.get('risk')}")
    else:
        print("\nNo DDI alerts found in response")
        
except Exception as e:
    print(f"❌ Server error: {e}")
