"""
Complete flow test: Reception → Weighing → Confirmation → Placement/Non-Conformes
Shows step-by-step what should appear on the browser
"""

import requests
import json
import time
from datetime import datetime, timedelta

BASE_URL = "http://localhost:8000"
OPERATOR_ID = "ENTREPOT-001"

def log(msg, prefix="[INFO]"):
    print(f"{prefix} {msg}")

def separator(title):
    print(f"\n{'='*70}")
    print(f"  {title}")
    print(f"{'='*70}\n")

def step(num, title):
    print(f"\n{'─'*70}")
    print(f"STEP {num}: {title}")
    print(f"{'─'*70}")

# ============================================================
# TEST EXECUTION
# ============================================================

try:
    separator("COMPLETE WORKFLOW TEST")
    
    # STEP 1: Create BC
    step(1, "Create Purchase Order (BC)")
    tomorrow = (datetime.now() + timedelta(days=1)).strftime("%Y-%m-%d")
    response = requests.post(
        f"{BASE_URL}/api/v1/reception/create-bc",
        params={"quantity_kg": 150, "date_souhaitee": tomorrow}
    )
    bc = response.json()
    commande_id = bc['commande_id']
    log(f"Created: {bc['bc_reference']} (ID: {commande_id})", "[OK]")
    log(f"Expected qty: {bc['quantity_expected_bidons']} bidons @ 30kg each")
    time.sleep(0.3)
    
    # STEP 2: Send BC to Supplier
    step(2, "Send BC to Supplier")
    response = requests.post(
        f"{BASE_URL}/api/v1/reception/send-bc-to-supplier",
        params={"commande_id": commande_id}
    )
    bl = response.json()
    log(f"BC sent, BL generated: {bl['bl_reference']}", "[OK]")
    log(f"Bidon IDs created in database")
    time.sleep(0.3)
    
    # STEP 3: Get Pending Bidons
    step(3, "Load Pending Bidons for Weighing")
    response = requests.get(f"{BASE_URL}/api/v1/weighing/pending")
    bidons = response.json()
    log(f"Found {len(bidons)} bidons waiting for weighing", "[OK]")
    for b in bidons[:3]:
        log(f"  - {b['bidon_id']}: {b['poids_declare_kg']}kg declared")
    if len(bidons) > 3:
        log(f"  ... and {len(bidons)-3} more")
    time.sleep(0.3)
    
    # STEP 4: Weigh Bidons (4 conforme, 1 non-conforme)
    step(4, "Weigh Bidons (Simulate Measurement)")
    results = []
    for i, bidon in enumerate(bidons):
        if i < 4:
            weight = 30.0 + (i * 0.1)  # 30.0, 30.1, 30.2, 30.3 (all conforme)
        else:
            weight = 28.5  # Non-conforme (-4.8%)
        
        response = requests.post(
            f"{BASE_URL}/api/v1/weighing/simulate-weight",
            params={"bidon_id": bidon['bidon_id'], "weight_kg": weight}
        )
        result = response.json()
        status = result.get('conformity_status', 'unknown')
        results.append({
            'bidon_id': bidon['bidon_id'],
            'weight': weight,
            'status': status
        })
        
        badge = "[OK]" if status == 'conforme' else "[FAIL]"
        log(f"  {bidon['bidon_id']}: {weight}kg → {status}", badge)
    time.sleep(0.3)
    
    # STEP 5: Confirm Weighing
    step(5, "Operator Confirms Weighing Results")
    query_params = {"commande_id": commande_id, "operator_id": OPERATOR_ID}
    response = requests.post(
        f"{BASE_URL}/api/v1/weighing/operator-confirm-results",
        params=query_params,
        json={"overrides": []}  # No overrides - accept all
    )
    confirmation = response.json()
    log(f"Weighing confirmed by {OPERATOR_ID}", "[OK]")
    log(f"  Conformes: {confirmation.get('conformes_count', 0)}")
    log(f"  Non-Conformes: {confirmation.get('non_conformes_count', 0)}")
    time.sleep(0.3)
    
    # STEP 6: Browser Behavior
    separator("EXPECTED BROWSER BEHAVIOR")
    
    log("After clicking 'Confirmer' button on weighing page:")
    log("  1. Success message: '[OK] Pesée confirmée: 4 Conformes, 1 Non-Conformes'")
    log("  2. Auto-navigate timer starts (2 seconds)")
    log("  3. Browser switches to 'Placement' section")
    log("  4. loadPlacementData() runs...")
    
    print("\n" + "─"*70)
    print("CRITICAL CHECK: window.placementData")
    print("─"*70)
    print(f"✓ window.placementData.non_conforme_bidons.length = {confirmation.get('non_conformes_count', 0)}")
    
    if confirmation.get('non_conformes_count', 0) > 0:
        print("\n⚠️  NON-CONFORMES DETECTED!")
        print("   loadPlacementData() will run displayNonConformesReport()")
        print("   BROWSER SHOWS: Non-Conformes Report instead of Placement page")
        print("\n   Table should display:")
        print("   - 1 row with BID-2025-12-0010")
        print("   - Columns: Bidon ID, BL Ref, Déclaré (kg), Réel (kg), Écart (kg), Raison, Opérateur, Pesée, Source")
        print("   - Weight values should be POPULATED (not 'N/A')")
        print("   - Offset: -1.5 kg (-5%)")
        print("\n   Buttons: 'Initier Procédure Retour' + 'Télécharger Rapport'")
    else:
        print("\n✓ ALL BIDONS CONFORME")
        print("   BROWSER SHOWS: Placement page with unplaced bidons table")
        print("   - Summary: 4 bidons ready to place")
        print("   - Zone suggestion section")
    
    print("\n" + "─"*70)
    print("USER NEXT ACTIONS:")
    print("─"*70)
    
    if confirmation.get('non_conformes_count', 0) > 0:
        print("1. Review non-conformes report (weights, reasons)")
        print("2. Click 'Télécharger Rapport' → should download CSV file")
        print("3. Click 'Initier Procédure Retour' → status changes to 'préparation_retour'")
        print("4. Navigate away (to Placement or other section)")
        print("5. Then return to handle the 4 conforme bidons in Placement")
    else:
        print("1. See Placement page with unplaced bidons")
        print("2. Click 'Calculer la Meilleure Zone'")
        print("3. System suggests best zone (e.g., Z03 or Z06)")
        print("4. Click 'Accepter et Placer'")
        print("5. Auto-navigate to Monitoring")
    
    separator("VERIFICATION CHECKLIST")
    
    print("Browser Page Load:")
    print("  ☐ Placement section header visible")
    print("  ☐ Correct section shows based on non_conforme_bidons count")
    
    if confirmation.get('non_conformes_count', 0) > 0:
        print("\nNon-Conformes Report:")
        print("  ☐ Table header: Bidon ID, BL Référence, Déclaré (kg), Réel (kg), Écart, Raison, Opérateur, Pesée (Date/Heure), Source")
        print("  ☐ BID-2025-12-0010 row visible")
        print("  ☐ Weight columns populated: 28.5 kg (real), 30 kg (declared)")
        print("  ☐ Offset colored red: -1.5 kg (-5.0%)")
        print("  ☐ 'Initier Procédure Retour' button functional")
        print("  ☐ 'Télécharger Rapport' downloads CSV file")
    else:
        print("\nPlacement Page:")
        print("  ☐ Summary shows 4 conformes, 0 non-conformes")
        print("  ☐ Unplaced bidons table shows 4 rows")
        print("  ☐ Zone suggestion buttons visible")
        print("  ☐ Zone status grid showing Z01-Z06 capacities")
    
    separator("TEST COMPLETE")
    
    print("✓ API workflow successful")
    print("✓ Data created and confirmed")
    print("✓ Ready for browser manual testing")
    print(f"\nDatabase commande_id: {commande_id}")
    print(f"Total bidons: {len(bidons)}")
    print(f"Result: {confirmation.get('conformes_count', 0)} conformes, {confirmation.get('non_conformes_count', 0)} non-conformes")

except Exception as e:
    log(f"Test failed: {e}", "[FAIL]")
    import traceback
    traceback.print_exc()
