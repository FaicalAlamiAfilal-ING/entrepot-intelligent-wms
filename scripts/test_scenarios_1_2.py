"""
Test Script - Scenario 1 & 2 End-to-End Test

Tests both scenarios:
1. With non-conformes: Weighing → Non-Conformes Page → Initiate Return → Placement
2. Without non-conformes: Weighing → Direct to Placement
"""

import requests
import json
import time
from datetime import datetime, timedelta

BASE_URL = "http://localhost:8000/api/v1"

def test_scenario_1_with_non_conformes():
    """Test Scenario 1: Non-conformes exist → Z07 → Placement"""
    print("\n" + "="*80)
    print("SCENARIO 1: WITH NON-CONFORMES (5 bidons, 4 conforme + 1 non-conforme at -5%)")
    print("="*80)
    
    # Step 1: Create BC
    print("\n[1] Creating Bon de Commande (BC)...")
    bc_date = (datetime.now() + timedelta(days=5)).isoformat().split('T')[0]
    bc_resp = requests.post(f"{BASE_URL}/reception/create-bc", params={
        "quantity_kg": 150,
        "date_souhaitee": bc_date
    })
    assert bc_resp.status_code == 200, f"Failed to create BC: {bc_resp.text}"
    bc_id = bc_resp.json()['bc_id']
    print(f"[OK] BC Created: {bc_id}")
    
    # Step 2: Upload BL
    print("\n[2] Uploading BL...")
    bl_resp = requests.post(f"{BASE_URL}/bl-management/upload-bl", params={
        "bc_id": bc_id,
        "bl_date": bc_date
    })
    assert bl_resp.status_code == 200, f"Failed to upload BL: {bl_resp.text}"
    bl_id = bl_resp.json()['bl_id']
    print(f"[OK] BL Created: {bl_id}")
    
    # Step 3: Generate bidons
    print("\n[3] Generating 5 bidons from BL...")
    gen_resp = requests.post(f"{BASE_URL}/reception/generate-bidons", params={
        "bl_id": bl_id,
        "quantity": 5
    })
    assert gen_resp.status_code == 200, f"Failed to generate bidons: {gen_resp.text}"
    bidons_resp = gen_resp.json()
    print(f"[OK] Generated 5 bidons")
    
    # Step 4: Simulate weighing (4 conforme at 30.1 kg, 1 non-conforme at 28.5 kg = -5%)
    print("\n[4] Simulating weights for 5 bidons...")
    weights = [30.1, 30.05, 30.15, 30.2, 28.5]  # Last one is non-conforme (-5%)
    
    pending = requests.get(f"{BASE_URL}/weighing/pending").json()
    bidon_ids = [b['bidon_id'] for b in pending]
    
    for bidon_id, weight in zip(bidon_ids, weights):
        sim_resp = requests.post(f"{BASE_URL}/weighing/simulate-weight", params={
            "bidon_id": bidon_id,
            "weight_kg": weight
        })
        assert sim_resp.status_code == 200, f"Failed to simulate weight: {sim_resp.text}"
    print(f"[OK] Simulated 5 weights: 4 conforme (30±0.2kg), 1 non-conforme (28.5kg = -5%)")
    
    # Step 5: Confirm weighing with operator
    print("\n[5] Operator confirming weighing results...")
    confirm_resp = requests.post(
        f"{BASE_URL}/weighing/operator-confirm-results",
        params={
            "commande_id": bc_id,
            "operator_id": "ENTREPOT-001"
        },
        json={"overrides": []}
    )
    assert confirm_resp.status_code == 200, f"Failed to confirm: {confirm_resp.text}"
    result = confirm_resp.json()
    
    print(f"[OK] Weighing confirmed:")
    print(f"    - Conformes: {result['conformes_count']}")
    print(f"    - Non-Conformes: {result['non_conformes_count']}")
    print(f"    - Next Page: {result['next_page']}")
    
    # CHECK SCENARIO 1: Should go to non-conformes page
    assert result['next_page'] == 'non-conformes', f"Expected 'non-conformes', got '{result['next_page']}'"
    assert result['non_conformes_count'] == 1, f"Expected 1 non-conforme, got {result['non_conformes_count']}"
    print(f"[OK] Scenario 1 Navigation: CORRECT (→ Non-Conformes Page)")
    
    # Step 6: Initiate return procedure
    print("\n[6] Initiating return procedure (moving to Z07)...")
    return_resp = requests.post(f"{BASE_URL}/placement/initiate-return-procedure", params={
        "operator_id": "ENTREPOT-001"
    })
    assert return_resp.status_code == 200, f"Failed to initiate return: {return_resp.text}"
    return_result = return_resp.json()
    
    print(f"[OK] Return procedure initiated:")
    print(f"    - Moved to Z07: {return_result['moved_count']} bidon(s)")
    print(f"    - Total in Z07: {return_result['z07_total_count']}")
    
    # Step 7: Load placement data
    print("\n[7] Loading placement page data...")
    unplaced_resp = requests.get(f"{BASE_URL}/placement/unplaced-by-bl")
    assert unplaced_resp.status_code == 200, f"Failed to load unplaced: {unplaced_resp.text}"
    unplaced = unplaced_resp.json()
    
    print(f"[OK] Unplaced conformes:")
    print(f"    - BLs: {len(unplaced['grouped_by_bl'])}")
    print(f"    - Total bidons: {unplaced['total_unplaced']}")
    print(f"    - Total weight (real): {unplaced['total_weight_real']} kg")
    
    # Step 8: Load Z07 non-conformes
    print("\n[8] Loading Z07 Red Zone...")
    z07_resp = requests.get(f"{BASE_URL}/placement/z07-non-conformes")
    assert z07_resp.status_code == 200, f"Failed to load Z07: {z07_resp.text}"
    z07_data = z07_resp.json()
    
    print(f"[OK] Z07 Red Zone Status:")
    print(f"    - Total in Z07: {z07_data['z07_total_bidons']}")
    print(f"    - Total weight: {z07_data['z07_total_weight_real']} kg")
    print(f"    - BL Groups: {z07_data['bl_count']}")
    
    assert z07_data['z07_total_bidons'] == 1, f"Expected 1 bidon in Z07, got {z07_data['z07_total_bidons']}"
    print(f"[OK] Scenario 1: COMPLETE ✓")


def test_scenario_2_all_conformes():
    """Test Scenario 2: All conformes → Direct to Placement"""
    print("\n" + "="*80)
    print("SCENARIO 2: ALL CONFORMES (3 bidons, all within tolerance)")
    print("="*80)
    
    # Step 1: Create BC
    print("\n[1] Creating Bon de Commande (BC)...")
    bc_date = (datetime.now() + timedelta(days=5)).isoformat().split('T')[0]
    bc_resp = requests.post(f"{BASE_URL}/reception/create-bc", params={
        "delivery_date": bc_date,
        "qty_kg": 90
    })
    assert bc_resp.status_code == 200, f"Failed to create BC: {bc_resp.text}"
    bc_id = bc_resp.json()['bc_id']
    print(f"[OK] BC Created: {bc_id}")
    
    # Step 2: Upload BL
    print("\n[2] Uploading BL...")
    bl_resp = requests.post(f"{BASE_URL}/bl-management/upload-bl", params={
        "bc_id": bc_id,
        "bl_date": bc_date
    })
    assert bl_resp.status_code == 200, f"Failed to upload BL: {bl_resp.text}"
    bl_id = bl_resp.json()['bl_id']
    print(f"[OK] BL Created: {bl_id}")
    
    # Step 3: Generate bidons
    print("\n[3] Generating 3 bidons from BL...")
    gen_resp = requests.post(f"{BASE_URL}/reception/generate-bidons", params={
        "bl_id": bl_id,
        "quantity": 3
    })
    assert gen_resp.status_code == 200, f"Failed to generate bidons: {gen_resp.text}"
    print(f"[OK] Generated 3 bidons")
    
    # Step 4: Simulate weighing (all conforme: 30.05, 30.1, 30.2 kg)
    print("\n[4] Simulating weights for 3 bidons (ALL CONFORME)...")
    weights = [30.05, 30.1, 30.2]  # All within tolerance
    
    pending = requests.get(f"{BASE_URL}/weighing/pending").json()
    bidon_ids = [b['bidon_id'] for b in pending][-3:]  # Get last 3
    
    for bidon_id, weight in zip(bidon_ids, weights):
        sim_resp = requests.post(f"{BASE_URL}/weighing/simulate-weight", params={
            "bidon_id": bidon_id,
            "weight_kg": weight
        })
        assert sim_resp.status_code == 200, f"Failed to simulate weight: {sim_resp.text}"
    print(f"[OK] Simulated 3 weights: all conforme (30.05, 30.1, 30.2 kg)")
    
    # Step 5: Confirm weighing
    print("\n[5] Operator confirming weighing results...")
    confirm_resp = requests.post(
        f"{BASE_URL}/weighing/operator-confirm-results",
        params={
            "commande_id": bc_id,
            "operator_id": "ENTREPOT-001"
        },
        json={"overrides": []}
    )
    assert confirm_resp.status_code == 200, f"Failed to confirm: {confirm_resp.text}"
    result = confirm_resp.json()
    
    print(f"[OK] Weighing confirmed:")
    print(f"    - Conformes: {result['conformes_count']}")
    print(f"    - Non-Conformes: {result['non_conformes_count']}")
    print(f"    - Next Page: {result['next_page']}")
    
    # CHECK SCENARIO 2: Should go DIRECTLY to placement
    assert result['next_page'] == 'placement', f"Expected 'placement', got '{result['next_page']}'"
    assert result['non_conformes_count'] == 0, f"Expected 0 non-conformes, got {result['non_conformes_count']}"
    print(f"[OK] Scenario 2 Navigation: CORRECT (→ Placement Page Direct)")
    
    # Step 6: Load placement page
    print("\n[6] Loading placement page data...")
    unplaced_resp = requests.get(f"{BASE_URL}/placement/unplaced-by-bl")
    assert unplaced_resp.status_code == 200, f"Failed to load unplaced: {unplaced_resp.text}"
    unplaced = unplaced_resp.json()
    
    print(f"[OK] Ready for placement:")
    print(f"    - BLs: {len(unplaced['grouped_by_bl'])}")
    print(f"    - Total bidons: {unplaced['total_unplaced']}")
    print(f"    - Total weight: {unplaced['total_weight_real']} kg")
    
    print(f"[OK] Scenario 2: COMPLETE ✓")


if __name__ == "__main__":
    print("\n🚀 END-TO-END TEST: WEIGHING CONFIRMATION → NON-CONFORMES / PLACEMENT\n")
    
    try:
        test_scenario_1_with_non_conformes()
        test_scenario_2_all_conformes()
        
        print("\n" + "="*80)
        print("✅ ALL TESTS PASSED!")
        print("="*80)
        print("\nBoth scenarios working correctly:")
        print("  ✓ Scenario 1: Non-conformes detected → Z07 Red Zone → Placement")
        print("  ✓ Scenario 2: All conformes → Direct to Placement")
        print("\nFrontend ready for implementation:")
        print("  • Non-Conformes page handles return initiation")
        print("  • Placement page shows unplaced bidons grouped by BL")
        print("  • Z07 Red Zone displays all non-conformes")
        
    except AssertionError as e:
        print(f"\n[FAIL] Test assertion failed: {e}")
        exit(1)
    except Exception as e:
        print(f"\n[FAIL] Unexpected error: {e}")
        import traceback
        traceback.print_exc()
        exit(1)
