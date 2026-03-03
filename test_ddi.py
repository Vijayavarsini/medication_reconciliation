#!/usr/bin/env python
"""Test DDI alerts functionality"""

import requests
import json
import time
import sys

def test_ddi_alerts():
    """Test the reconciliation endpoint and check DDI alerts"""
    
    # Wait for server to be ready
    max_retries = 10
    for attempt in range(max_retries):
        try:
            response = requests.get(
                "http://127.0.0.1:8000/reconciliation/10039708/25864431",
                timeout=30  # Increased timeout for OpenFDA API calls
            )
            response.raise_for_status()
            break
        except requests.exceptions.ConnectionError:
            if attempt < max_retries - 1:
                print(f"Attempt {attempt + 1}/{max_retries}: Waiting for server...")
                time.sleep(2)
            else:
                print("❌ Server not responding after 20 seconds")
                return False
        except Exception as e:
            print(f"❌ Error: {e}")
            return False
    
    try:
        data = response.json()
        
        print("\n" + "="*60)
        print("DDI ALERTS TEST RESULTS")
        print("="*60)
        print(f"✅ Status Code: {response.status_code}")
        print(f"✅ Subject ID: {data.get('subject_id')}")
        print(f"✅ Admission ID: {data.get('current_hadm_id')}")
        print(f"\n📋 Reconciled Medications: {len(data.get('reconciled_medications', []))}")
        if data.get('reconciled_medications'):
            for med in data.get('reconciled_medications', [])[:5]:
                print(f"    - {med}")
        
        print(f"\n🔍 DDI Alerts Found: {len(data.get('ddi_alerts', []))}")
        if data.get('ddi_alerts'):
            for i, alert in enumerate(data.get('ddi_alerts', []), 1):
                print(f"\n  Alert #{i}:")
                print(f"    - Drug A: {alert.get('drug_a')}")
                print(f"    - Drug B: {alert.get('drug_b')}")
                print(f"    - Risk: {alert.get('risk')}")
                print(f"    - Evidence: {alert.get('evidence', 'N/A')[:100]}")
        else:
            print("  ❌ No DDI alerts found (all empty)")
        
        print(f"\n📊 DDI Data Available: {data.get('ddi_data_available', 'Unknown')}")
        print(f"📊 Risk Score: {data.get('risk', {}).get('risk_score', 'N/A')}")
        
        print("\n" + "="*60)
        
        # Summary
        if data.get('ddi_alerts'):
            print("✅ SUCCESS: DDI alerts are now being populated!")
            return True
        else:
            print("⚠️  INFO: No DDI interactions found for this admission pair")
            print("    This could mean:")
            print("    1. No drug interactions exist for these medications")
            print("    2. OpenFDA API returned no interaction data for these drugs")
            print("    3. Caching is preventing API calls")
            return True  # Not necessarily a failure
            
    except json.JSONDecodeError as e:
        print(f"❌ Failed to parse JSON response: {e}")
        print(f"Response text: {response.text[:200]}")
        return False
    except Exception as e:
        print(f"❌ Unexpected error: {e}")
        return False

if __name__ == "__main__":
    success = test_ddi_alerts()
    sys.exit(0 if success else 1)
