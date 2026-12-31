"""
Simple Test Script - Scenario 1 & 2 End-to-End Test
Tests both scenarios with correct API endpoints
"""

import requests
import json
from datetime import datetime, timedelta

BASE_URL = "http://localhost:8000/api/v1"

def print_response(step, response, show_body=True):
    """Pretty print API responses"""
    status = "[OK]" if response.status_code == 200 else "[FAIL]"
    print(f"{status} {step} (HTTP {response.status_code})")
    if show_body and response.status_code == 200:
        try:
            data = response.json()
            print(f"    Response: {json.dumps(data, indent=2)[:200]}...")
        except:
            print(f"    Response: {response.text[:200]}")
    elif response.status_code != 200:
        print(f"    Error: {response.text[:300]}")

def test_scenario_1_with_non_conformes():
    """Test Scenario 1: Non-conformes exist → Z07 → Placement"""
    print("\n" + "="*80)
    print("SCENARIO 1: WITH NON-CONFORMES (5 bidons, 4 conforme + 1 non-conforme)")
    print("="*80)
    
    # Step 1: Create BC
    print("\n[1] Creating Bon de Commande (BC)...")
    bc_date = (datetime.now() + timedelta(days=5)).strftime("%Y-%m-%d")
    bc_resp = requests.post(f"{BASE_URL}/reception/create-bc", params={
        "quantity_kg": 150,
        "date_souhaitee": bc_date
    })
    print_response("[1.1] Create BC", bc_resp)
    if bc_resp.status_code != 200:
        return False
    
    bc_data = bc_resp.json()
    commande_id = bc_data.get('commande_id')
    print(f"    Commande ID: {commande_id}")
    
    # Step 2: Send BC to supplier (generates BL and bidons)
    print("\n[2] Sending BC to Supplier (generates BL + 5 bidons)...")
    send_resp = requests.post(f"{BASE_URL}/reception/send-bc-to-supplier", params={
        "commande_id": commande_id
    })
    print_response("[2.1] Send BC", send_resp)
    if send_resp.status_code != 200:
        return False
    
    bl_data = send_resp.json()
    bl_id = bl_data.get('bl_reference')
    print(f"    BL ID: {bl_id}")
    
    # Step 3: Get pending bidons for weighing
    print("\n[3] Getting pending bidons for weighing...")
    pending_resp = requests.get(f"{BASE_URL}/weighing/pending")
    print_response("[3.1] Get pending", pending_resp)
    if pending_resp.status_code != 200:
        return False
    
    pending_bidons = pending_resp.json()
    bidon_ids = [b['bidon_id'] for b in pending_bidons[:5]]
    print(f"    Found {len(bidon_ids)} bidons: {bidon_ids}")
    
    # Step 4: Simulate weights (4 conforme, 1 non-conforme at -5%)
    print("\n[4] Simulating weights for 5 bidons...")
    weights = [30.1, 30.05, 30.15, 30.2, 28.5]  # Last one is -5% (non-conforme)
    
    for bidon_id, weight in zip(bidon_ids, weights):
        sim_resp = requests.post(f"{BASE_URL}/weighing/simulate-weight", params={
            "bidon_id": bidon_id,
            "weight_kg": weight
        })
        status = "[OK]" if sim_resp.status_code == 200 else "[FAIL]"
        print(f"    {status} {bidon_id}: {weight}kg")
    
    # Step 5: Operator confirms weighing results
    print("\n[5] Operator confirming weighing results...")
    confirm_resp = requests.post(
        f"{BASE_URL}/weighing/operator-confirm-results",
        params={
            "commande_id": commande_id,
            "operator_id": "ENTREPOT-001"
        },
        json={"overrides": []}
    )
    print_response("[5.1] Confirm results", confirm_resp)
    if confirm_resp.status_code != 200:
        return False
    
    result = confirm_resp.json()
    print(f"    Conformes: {result.get('conformes_count')}")
    print(f"    Non-Conformes: {result.get('non_conformes_count')}")
    print(f"    Next Page: {result.get('next_page')}")
    
    # VALIDATION: Should go to non-conformes page
    assert result.get('next_page') == 'non-conformes', f"Expected 'non-conformes', got {result.get('next_page')}"
    assert result.get('non_conformes_count') == 1, f"Expected 1 non-conforme, got {result.get('non_conformes_count')}"
    print(f"    [OK] Navigation Scenario 1: CORRECT → Non-Conformes Page")
    
    # Step 6: Initiate return procedure (move to Z07)
    print("\n[6] Initiating return procedure (moving non-conformes to Z07)...")
    return_resp = requests.post(f"{BASE_URL}/placement/initiate-return-procedure", params={
        "operator_id": "ENTREPOT-001"
    })
    print_response("[6.1] Initiate return", return_resp)
    if return_resp.status_code != 200:
        return False
    
    return_result = return_resp.json()
    print(f"    Moved to Z07: {return_result.get('moved_count')} bidon(s)")
    
    print("\n[SUCCESS] Scenario 1 completed successfully!")
    return True


def test_scenario_2_all_conformes():
    """Test Scenario 2: All bidons conformes → Direct to Placement"""
    print("\n" + "="*80)
    print("SCENARIO 2: ALL CONFORMES (3 bidons, all within tolerance)")
    print("="*80)
    
    # Step 1: Create BC
    print("\n[1] Creating Bon de Commande (BC)...")
    bc_date = (datetime.now() + timedelta(days=5)).strftime("%Y-%m-%d")
    bc_resp = requests.post(f"{BASE_URL}/reception/create-bc", params={
        "quantity_kg": 90,
        "date_souhaitee": bc_date
    })
    print_response("[1.1] Create BC", bc_resp)
    if bc_resp.status_code != 200:
        return False
    
    bc_data = bc_resp.json()
    commande_id = bc_data.get('commande_id')
    print(f"    Commande ID: {commande_id}")
    
    # Step 2: Send BC to supplier
    print("\n[2] Sending BC to Supplier (generates BL + 3 bidons)...")
    send_resp = requests.post(f"{BASE_URL}/reception/send-bc-to-supplier", params={
        "commande_id": commande_id
    })
    print_response("[2.1] Send BC", send_resp)
    if send_resp.status_code != 200:
        return False
    
    bl_data = send_resp.json()
    bl_id = bl_data.get('bl_reference')
    print(f"    BL ID: {bl_id}")
    
    # Step 3: Get pending bidons
    print("\n[3] Getting pending bidons for weighing...")
    pending_resp = requests.get(f"{BASE_URL}/weighing/pending")
    print_response("[3.1] Get pending", pending_resp)
    if pending_resp.status_code != 200:
        return False
    
    pending_bidons = pending_resp.json()
    bidon_ids = [b['bidon_id'] for b in pending_bidons[-3:]]  # Get last 3 (from scenario 2)
    print(f"    Found {len(bidon_ids)} bidons: {bidon_ids}")
    
    # Step 4: Simulate weights (all conforme, 30±0.2kg)
    print("\n[4] Simulating weights for 3 bidons (all conforme)...")
    weights = [30.05, 30.15, 30.1]  # All within tolerance
    
    for bidon_id, weight in zip(bidon_ids, weights):
        sim_resp = requests.post(f"{BASE_URL}/weighing/simulate-weight", params={
            "bidon_id": bidon_id,
            "weight_kg": weight
        })
        status = "[OK]" if sim_resp.status_code == 200 else "[FAIL]"
        print(f"    {status} {bidon_id}: {weight}kg")
    
    # Step 5: Operator confirms weighing results
    print("\n[5] Operator confirming weighing results...")
    confirm_resp = requests.post(
        f"{BASE_URL}/weighing/operator-confirm-results",
        params={
            "commande_id": commande_id,
            "operator_id": "ENTREPOT-001"
        },
        json={"overrides": []}
    )
    print_response("[5.1] Confirm results", confirm_resp)
    if confirm_resp.status_code != 200:
        return False
    
    result = confirm_resp.json()
    print(f"    Conformes: {result.get('conformes_count')}")
    print(f"    Non-Conformes: {result.get('non_conformes_count')}")
    print(f"    Next Page: {result.get('next_page')}")
    
    # VALIDATION: Should go directly to placement
    assert result.get('next_page') == 'placement', f"Expected 'placement', got {result.get('next_page')}"
    assert result.get('non_conformes_count') == 0, f"Expected 0 non-conformes, got {result.get('non_conformes_count')}"
    print(f"    [OK] Navigation Scenario 2: CORRECT → Placement Page (no non-conformes)")
    
    print("\n[SUCCESS] Scenario 2 completed successfully!")
    return True


if __name__ == "__main__":
    print("\n" + "="*80)
    print("E2E TEST: TWO WEIGHING SCENARIOS")
    print("="*80)
    
    try:
        scenario1_ok = test_scenario_1_with_non_conformes()
        scenario2_ok = test_scenario_2_all_conformes()
        
        print("\n" + "="*80)
        print("FINAL RESULTS")
        print("="*80)
        print(f"Scenario 1 (Non-Conformes): {'PASS' if scenario1_ok else 'FAIL'}")
        print(f"Scenario 2 (All Conformes): {'PASS' if scenario2_ok else 'FAIL'}")
        
        if scenario1_ok and scenario2_ok:
            print("\n[OK] ALL TESTS PASSED!")
        else:
            print("\n[FAIL] Some tests failed")
            
    except Exception as e:
        print(f"\n[FAIL] Test execution error: {e}")
        import traceback
        traceback.print_exc()
