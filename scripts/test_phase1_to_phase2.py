"""
Test script for Phase 1→2 workflow
1. Create BC with 5 bidons
2. Start weighing (simulate weights)
3. Confirm weighing
4. Verify navigation to Placement (not non-conformes)
"""

import requests
import json
import time
from datetime import datetime, timedelta

BASE_URL = "http://localhost:8000"
OPERATOR_ID = "ENTREPOT-001"

def log(msg, status="OK"):
    print(f"[{status}] {msg}")

def create_bc():
    """Create a purchase order"""
    log("Creating BC...")
    tomorrow = (datetime.now() + timedelta(days=1)).strftime("%Y-%m-%d")
    
    response = requests.post(
        f"{BASE_URL}/api/v1/reception/create-bc",
        params={
            "quantity_kg": 150,
            "date_souhaitee": tomorrow
        }
    )
    
    if response.status_code != 200:
        log(f"BC creation failed: {response.text}", "FAIL")
        return None
    
    result = response.json()
    log(f"BC created: {result['bc_reference']} (ID: {result['commande_id']})")
    return result

def send_bc_to_supplier(commande_id):
    """Send BC and get BL template"""
    log(f"Sending BC {commande_id} to supplier...")
    
    response = requests.post(
        f"{BASE_URL}/api/v1/reception/send-bc-to-supplier",
        params={"commande_id": commande_id}
    )
    
    if response.status_code != 200:
        log(f"Send BC failed: {response.text}", "FAIL")
        return None
    
    result = response.json()
    log(f"BC sent, BL generated: {result['bl_reference']}")
    return result

def get_pending_weighing():
    """Get bidons waiting for weighing"""
    log("Loading pending bidons...")
    
    response = requests.get(f"{BASE_URL}/api/v1/weighing/pending")
    
    if response.status_code != 200:
        log(f"Failed to load pending: {response.text}", "FAIL")
        return None
    
    bidons = response.json()
    log(f"Found {len(bidons)} bidons waiting for weighing")
    return bidons

def weigh_all_bidons(bidons):
    """Weigh all bidons (simulate mostly conforme)"""
    log("Weighing bidons...")
    results = []
    
    for i, bidon in enumerate(bidons):
        # First 4 are conforme (within tolerance), last one is not
        if i < 4:
            # Within tolerance: ±2.5% of 30kg = 29.25-30.75kg
            weight = 30.1 + (i * 0.1)  # 30.1, 30.2, 30.3, 30.4
        else:
            # Out of tolerance
            weight = 28.5  # -4.8% (NON-CONFORME)
        
        response = requests.post(
            f"{BASE_URL}/api/v1/weighing/simulate-weight",
            params={
                "bidon_id": bidon['bidon_id'],
                "weight_kg": weight
            }
        )
        
        if response.status_code != 200:
            log(f"Weighing {bidon['bidon_id']} failed", "FAIL")
            continue
        
        result = response.json()
        results.append({
            'bidon_id': bidon['bidon_id'],
            'weight_kg': weight,
            'conformity_status': result.get('conformity_status', 'unknown'),
            'bl_id': bidon.get('bl_id')
        })
        log(f"  {bidon['bidon_id']}: {weight}kg → {result.get('conformity_status', 'unknown')}")
    
    return results

def confirm_weighing(commande_id, results):
    """Confirm weighing with results"""
    log("Confirming weighing...")
    
    # No overrides - accept all automatic results
    overrides = []
    
    query_params = {
        "commande_id": commande_id,
        "operator_id": OPERATOR_ID
    }
    
    response = requests.post(
        f"{BASE_URL}/api/v1/weighing/operator-confirm-results",
        params=query_params,
        json={"overrides": overrides}
    )
    
    if response.status_code != 200:
        log(f"Confirmation failed: {response.text}", "FAIL")
        return None
    
    result = response.json()
    log(f"Weighing confirmed!")
    log(f"  Conformes: {result.get('conformes_count', 0)}")
    log(f"  Non-Conformes: {result.get('non_conformes_count', 0)}")
    
    return result

def main():
    print("\n" + "="*60)
    print("PHASE 1 → PHASE 2 WORKFLOW TEST")
    print("="*60 + "\n")
    
    try:
        # Step 1: Create BC
        bc = create_bc()
        if not bc:
            return
        
        commande_id = bc['commande_id']
        
        # Step 2: Send BC to supplier
        time.sleep(0.5)
        bl = send_bc_to_supplier(commande_id)
        if not bl:
            return
        
        # Step 3: Get pending bidons
        time.sleep(0.5)
        pending = get_pending_weighing()
        if not pending:
            return
        
        # Step 4: Weigh all bidons
        time.sleep(0.5)
        results = weigh_all_bidons(pending)
        
        # Step 5: Confirm weighing
        time.sleep(0.5)
        confirmation = confirm_weighing(commande_id, results)
        
        if not confirmation:
            return
        
        print("\n" + "="*60)
        print("VERIFICATION:")
        print("="*60)
        print(f"✓ BC created and sent")
        print(f"✓ {len(pending)} bidons weighed")
        print(f"✓ Weighing confirmed")
        print(f"\n[INFO] Expected behavior:")
        print(f"  → Should navigate to PLACEMENT (not non-conformes)")
        print(f"  → window.placementData should have:")
        print(f"     - commande_id: {commande_id}")
        print(f"     - conforme_bidons: {confirmation.get('conformes_count', 0)} items")
        print(f"     - non_conforme_bidons: {confirmation.get('non_conformes_count', 0)} items")
        print(f"\n[INFO] Open browser and verify Placement page shows:")
        print(f"  1. Summary with correct counts")
        print(f"  2. Unplaced bidons table with {confirmation.get('conformes_count', 0)} rows")
        print(f"  3. Zone suggestion buttons")
        print(f"\n[WARN] Then click 'Calculer la Meilleure Zone' to test placement")
        print("="*60 + "\n")
        
    except Exception as e:
        log(f"Test failed: {e}", "FAIL")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    main()
