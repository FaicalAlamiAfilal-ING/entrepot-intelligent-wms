"""
Test the operator-confirm-results endpoint
"""

import sys
import requests
import json

# Test data
API_URL = "http://localhost:8000/api/v1/weighing/operator-confirm-results"

# Sample request with real commande
query_params = {
    "commande_id": "CMD-91B20310",
    "operator_id": "ENTREPOT-001"
}

body = {
    "overrides": []  # Empty overrides - just confirm what's there
}

print("[OK] Testing operator-confirm-results endpoint\n")
print(f"URL: {API_URL}")
print(f"Query Params: {query_params}")
print(f"Body: {json.dumps(body, indent=2)}\n")

try:
    response = requests.post(API_URL, params=query_params, json=body)
    print(f"[OK] Status Code: {response.status_code}")
    print(f"[OK] Response:\n{json.dumps(response.json(), indent=2)}\n")
    
    if response.status_code == 200:
        print("[OK] Endpoint is working correctly")
    else:
        print(f"[WARN] Got status {response.status_code}: {response.text}")
        
except Exception as e:
    print(f"[FAIL] Error: {e}")
    sys.exit(1)
