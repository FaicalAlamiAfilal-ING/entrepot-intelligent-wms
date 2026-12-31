"""
Test complet du dashboard - Vérifie tous les endpoints et fonctionnalités
"""
import requests
import json
from datetime import datetime, timedelta

API_BASE = "http://localhost:8000/api/v1"
FRONTEND_URL = "http://localhost:8000"

def print_section(title):
    print(f"\n{'='*60}")
    print(f"  {title}")
    print('='*60)

def test_endpoint(name, url, method='GET', params=None):
    """Test un endpoint et retourne le résultat"""
    try:
        if method == 'GET':
            response = requests.get(url, params=params, timeout=5)
        else:
            response = requests.post(url, params=params, timeout=5)
        
        status = "✅ OK" if response.ok else f"❌ ERROR {response.status_code}"
        print(f"{name:40} {status}")
        
        if response.ok:
            try:
                data = response.json()
                return True, data
            except:
                return True, response.text
        else:
            print(f"  → Détail: {response.text[:100]}")
            return False, None
            
    except requests.exceptions.ConnectionError:
        print(f"{name:40} ❌ ERROR - Server not running")
        return False, None
    except Exception as e:
        print(f"{name:40} ❌ ERROR - {str(e)[:50]}")
        return False, None

def main():
    print(f"\n🧪 TEST COMPLET DU DASHBOARD - {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    
    results = {
        'total': 0,
        'passed': 0,
        'failed': 0
    }
    
    # ========================================
    # 1. TEST SERVEUR
    # ========================================
    print_section("1. TEST SERVEUR")
    results['total'] += 1
    success, data = test_endpoint(
        "Health Check",
        f"{FRONTEND_URL}/"
    )
    if success:
        results['passed'] += 1
        print("  → Server is running")
    else:
        results['failed'] += 1
        print("  → ⚠️  Server may not be running. Start with:")
    print("     (depuis le dossier du projet)")
        print("     python -m uvicorn src.presentation.api.main:app --host 0.0.0.0 --port 8000 --reload")
        return
    
    # ========================================
    # 2. ENDPOINTS DASHBOARD PRINCIPAUX
    # ========================================
    print_section("2. ENDPOINTS DASHBOARD PRINCIPAUX")
    
    # Warehouse Status
    results['total'] += 1
    success, warehouse_data = test_endpoint(
        "Warehouse Status",
        f"{API_BASE}/placement/warehouse-status"
    )
    if success:
        results['passed'] += 1
        print(f"  → Zones: {len(warehouse_data.get('zones', []))}")
        print(f"  → Total Capacity: {warehouse_data.get('total_capacity', 0)}")
        print(f"  → Total Occupancy: {warehouse_data.get('total_occupancy', 0)}")
    else:
        results['failed'] += 1
    
    # Damage List
    results['total'] += 1
    success, damage_data = test_endpoint(
        "Damage List",
        f"{API_BASE}/sortie/damage/list",
        params={'limit': 100}
    )
    if success:
        results['passed'] += 1
        bidons = damage_data.get('bidons', [])
        print(f"  → Damaged Bidons: {len(bidons)}")
        if bidons:
            print(f"  → Sample: {bidons[0].get('bidon_id', 'N/A')}")
    else:
        results['failed'] += 1
    
    # Kanban Report
    results['total'] += 1
    success, kanban_data = test_endpoint(
        "Kanban Report",
        f"{API_BASE}/sortie/kanban/report",
        params={'limit': 50}
    )
    if success:
        results['passed'] += 1
        sorties = kanban_data.get('recent_sorties', [])
        print(f"  → Recent Sorties: {len(sorties)}")
        if sorties:
            print(f"  → Sample: {sorties[0].get('bidon_id', 'N/A')}")
    else:
        results['failed'] += 1
    
    # Temp Zone Status
    results['total'] += 1
    success, temp_zone_data = test_endpoint(
        "Temp Zone Status (Z00)",
        f"{API_BASE}/monitoring/temp-zone/status"
    )
    if success:
        results['passed'] += 1
        exists = temp_zone_data.get('exists', False)
        print(f"  → Z00 Active: {'Yes' if exists else 'No'}")
        if exists:
            print(f"  → Bidons Count: {temp_zone_data.get('bidons_count', 0)}")
    else:
        results['failed'] += 1
    
    # ========================================
    # 3. MONITORING - SENSOR READINGS
    # ========================================
    print_section("3. MONITORING - SENSOR READINGS")
    
    zones = ['Z01', 'Z02', 'Z03', 'Z04', 'Z05', 'Z06']
    for zone_id in zones:
        results['total'] += 1
        success, sensor_data = test_endpoint(
            f"Sensor {zone_id}",
            f"{API_BASE}/monitoring/history",
            params={'zone_id': zone_id, 'limit': 1}
        )
        if success:
            results['passed'] += 1
            readings = sensor_data.get('readings', [])
            if readings:
                reading = readings[0]
                temp = reading.get('temperature', 'N/A')
                humidity = reading.get('humidity', 'N/A')
                lux = reading.get('luminosity', 'N/A')
                is_anomaly = reading.get('is_anomaly', False)
                status = "⚠️ ANOMALY" if is_anomaly else "✓ OK"
                print(f"  → T:{temp}°C H:{humidity}% L:{lux} lux {status}")
        else:
            results['failed'] += 1
    
    # ========================================
    # 4. ENDPOINTS OPTIONNELS (Peuvent ne pas exister)
    # ========================================
    print_section("4. ENDPOINTS OPTIONNELS (Placeholders attendus)")
    
    # Active Alerts
    results['total'] += 1
    success, alerts_data = test_endpoint(
        "Active Alerts",
        f"{API_BASE}/monitoring/alerts/active"
    )
    if success:
        results['passed'] += 1
    else:
        results['failed'] += 1
        print("  → ℹ️  Expected - Endpoint not implemented yet")
    
    # Activity Timeline
    results['total'] += 1
    success, activity_data = test_endpoint(
        "Activity Timeline",
        f"{API_BASE}/activity/timeline",
        params={'limit': 20}
    )
    if success:
        results['passed'] += 1
    else:
        results['failed'] += 1
        print("  → ℹ️  Expected - Endpoint not implemented yet")
    
    # FIFO Next
    results['total'] += 1
    success, fifo_data = test_endpoint(
        "FIFO Next Bidons",
        f"{API_BASE}/sortie/fifo/next",
        params={'limit': 10}
    )
    if success:
        results['passed'] += 1
    else:
        results['failed'] += 1
        print("  → ℹ️  Expected - Endpoint not implemented yet")
    
    # ========================================
    # 5. DONNÉES CALCULÉES
    # ========================================
    print_section("5. DONNÉES CALCULÉES DASHBOARD")
    
    if warehouse_data and isinstance(warehouse_data, dict):
        zones_list = warehouse_data.get('zones', [])
        if not zones_list:
            print("⚠️  Aucune zone trouvée dans warehouse_data")
        else:
            main_zones = [z for z in zones_list if isinstance(z, dict) and z.get('zone_id', '').startswith('Z0') and z['zone_id'] != 'Z07' and z['zone_id'] != 'Z00']
            z07 = next((z for z in zones_list if isinstance(z, dict) and z.get('zone_id') == 'Z07'), None)
        
        # Total Bidons
        total_bidons = sum(z.get('occupancy', 0) for z in main_zones)
        if z07:
            total_bidons += z07.get('occupancy', 0)
        print(f"Total Bidons (Z01-Z07): {total_bidons}")
        
        # Conformes vs Non-Conformes
        z07_count = z07.get('occupancy', 0) if z07 else 0
        conformes = total_bidons - z07_count
        print(f"Conformes (Z01-Z06): {conformes}")
        print(f"Non-Conformes (Z07): {z07_count}")
        
        # Occupation
        total_capacity = sum(z.get('capacity_max', 0) for z in main_zones)
        total_occupancy = sum(z.get('occupancy', 0) for z in main_zones)
        occupation_rate = (total_occupancy / total_capacity * 100) if total_capacity > 0 else 0
        print(f"Occupation Rate: {occupation_rate:.1f}%")
        
        # Zone Status
        print("\nZone Status:")
        for zone in main_zones:
            zone_id = zone.get('zone_id', 'N/A')
            occ = zone.get('occupancy', 0)
            cap = zone.get('capacity_max', 100)
            occ_pct = (occ / cap * 100) if cap > 0 else 0
            if occ_pct > 80:
                status = "🔴 CRITIQUE"
            elif occ_pct > 60:
                status = "🟠 ALERTE"
            else:
                status = "🟢 NORMAL"
            print(f"  {zone_id}: {occ}/{cap} ({occ_pct:.0f}%) {status}")
    else:
        print("⚠️  Pas de données warehouse disponibles")
    
    if damage_data and isinstance(damage_data, dict):
        bidons = damage_data.get('bidons', [])
        endommage_count = len([b for b in bidons if b.get('statut') == 'endommage'])
        sorti_endommage_count = len([b for b in bidons if b.get('statut') == 'sorti_endommage'])
        print(f"\nDamaged Bidons Breakdown:")
        print(f"  En stock endommagé: {endommage_count}")
        print(f"  Sorti endommagé: {sorti_endommage_count}")
        print(f"  Total damaged: {len(bidons)}")
    else:
        print("⚠️  Pas de données damage disponibles")
    
    if kanban_data and isinstance(kanban_data, dict):
        sorties = kanban_data.get('recent_sorties', [])
        today = datetime.now().date()
        week_ago = today - timedelta(days=7)
        
        sorties_today = len([s for s in sorties if s.get('date_sortie', '').startswith(str(today))])
        sorties_week = len([s for s in sorties if s.get('date_sortie', '') >= str(week_ago)])
        
        print(f"\nSorties Breakdown:")
        print(f"  Today: {sorties_today}")
    else:
        print("⚠️  Pas de données kanban disponibles")
        print(f"  Last 7 days: {sorties_week}")
        print(f"  Total recent: {len(sorties)}")
    
    # ========================================
    # 6. RÉSUMÉ
    # ========================================
    print_section("6. RÉSUMÉ DES TESTS")
    
    success_rate = (results['passed'] / results['total'] * 100) if results['total'] > 0 else 0
    
    print(f"\nTests exécutés: {results['total']}")
    print(f"✅ Réussis: {results['passed']}")
    print(f"❌ Échoués: {results['failed']}")
    print(f"\n📊 Taux de réussite: {success_rate:.1f}%")
    
    # Status global
    if results['failed'] == 0:
        print("\n🎉 TOUS LES TESTS PASSENT!")
        print("   Le dashboard devrait fonctionner correctement.")
    elif results['failed'] <= 3:
        print("\n⚠️  QUELQUES TESTS ÉCHOUENT")
        print("   Le dashboard devrait fonctionner avec des données limitées.")
        print("   Les endpoints manquants afficheront des placeholders.")
    else:
        print("\n❌ PLUSIEURS TESTS ÉCHOUENT")
        print("   Vérifiez que le serveur fonctionne correctement.")
    
    print("\n" + "="*60)
    print("\n💡 PROCHAINES ÉTAPES:")
    print("   1. Ouvrir http://localhost:8000 dans votre navigateur")
    print("   2. Cliquer sur 'Dashboard' dans le menu")
    print("   3. Vérifier que les 7 sections se chargent correctement:")
    print("      - Overview (top strip avec 5 cartes)")
    print("      - Stock Management (table des zones)")
    print("      - Z07 Focus + FIFO Readiness")
    print("      - Exit Pipeline (Kanban + KPIs)")
    print("      - Damage Tracking (sparkline + liste)")
    print("      - Activity Timeline")
    print("      - Monitoring Strip (6 sensor chips)")
    print("   4. Tester le bouton Refresh")
    print("   5. Vérifier la console du navigateur (F12) pour les erreurs")
    print("\n" + "="*60 + "\n")

if __name__ == "__main__":
    main()
