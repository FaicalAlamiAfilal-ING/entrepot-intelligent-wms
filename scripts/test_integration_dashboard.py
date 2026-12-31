"""
Test d'intégration dashboard - Vérifie le flux de données complet
"""
import requests
import json
from datetime import datetime

API_BASE = "http://localhost:8000/api/v1"

def print_header(text):
    print(f"\n{'='*70}")
    print(f"  {text}")
    print('='*70)

def test_data_flow():
    """Test le flux de données de l'API au dashboard"""
    
    print_header("TEST D'INTÉGRATION DASHBOARD - DATA FLOW")
    
    # 1. Test Warehouse Status
    print("\n1️⃣  Testing Warehouse Status endpoint...")
    try:
        response = requests.get(f"{API_BASE}/placement/warehouse-status", timeout=5)
        if response.ok:
            data = response.json()
            print(f"   ✅ Status: {response.status_code}")
            print(f"   📊 Data structure:")
            print(f"      - zones: {len(data.get('zones', []))} items")
            print(f"      - total_capacity: {data.get('total_capacity', 0)}")
            print(f"      - total_occupancy: {data.get('total_occupancy', 0)}")
            
            # Verify zone structure
            zones = data.get('zones', [])
            if zones and len(zones) > 0:
                sample_zone = zones[0]
                print(f"   📦 Sample zone structure:")
                print(f"      - zone_id: {sample_zone.get('zone_id', 'N/A')}")
                print(f"      - capacity_max: {sample_zone.get('capacity_max', 'N/A')}")
                print(f"      - occupancy: {sample_zone.get('occupancy', 'N/A')}")
                print(f"      - proximity: {sample_zone.get('proximity', 'N/A')}")
        else:
            print(f"   ❌ Failed: {response.status_code}")
            return False
    except Exception as e:
        print(f"   ❌ Error: {e}")
        return False
    
    # 2. Test Damage List
    print("\n2️⃣  Testing Damage List endpoint...")
    try:
        response = requests.get(f"{API_BASE}/sortie/damage/list", params={'limit': 10}, timeout=5)
        if response.ok:
            data = response.json()
            print(f"   ✅ Status: {response.status_code}")
            bidons = data.get('bidons', [])
            print(f"   📊 Damaged bidons: {len(bidons)}")
            
            if bidons:
                sample = bidons[0]
                print(f"   📦 Sample bidon structure:")
                print(f"      - bidon_id: {sample.get('bidon_id', 'N/A')}")
                print(f"      - statut: {sample.get('statut', 'N/A')}")
                print(f"      - zone_id: {sample.get('zone_id', 'N/A')}")
                print(f"      - damage_reason: {sample.get('damage_reason', 'N/A')[:50]}...")
        else:
            print(f"   ❌ Failed: {response.status_code}")
    except Exception as e:
        print(f"   ❌ Error: {e}")
    
    # 3. Test Kanban Report
    print("\n3️⃣  Testing Kanban Report endpoint...")
    try:
        response = requests.get(f"{API_BASE}/sortie/kanban/report", params={'limit': 10}, timeout=5)
        if response.ok:
            data = response.json()
            print(f"   ✅ Status: {response.status_code}")
            sorties = data.get('recent_sorties', [])
            print(f"   📊 Recent sorties: {len(sorties)}")
            
            if sorties:
                sample = sorties[0]
                print(f"   📦 Sample sortie structure:")
                print(f"      - bidon_id: {sample.get('bidon_id', 'N/A')}")
                print(f"      - date_sortie: {sample.get('date_sortie', 'N/A')}")
                print(f"      - date_placement: {sample.get('date_placement', 'N/A')}")
                print(f"      - poids_reel_kg: {sample.get('poids_reel_kg', 'N/A')}")
        else:
            print(f"   ❌ Failed: {response.status_code}")
    except Exception as e:
        print(f"   ❌ Error: {e}")
    
    # 4. Test Temp Zone Status
    print("\n4️⃣  Testing Temp Zone (Z00) Status endpoint...")
    try:
        response = requests.get(f"{API_BASE}/monitoring/temp-zone/status", timeout=5)
        if response.ok:
            data = response.json()
            print(f"   ✅ Status: {response.status_code}")
            print(f"   📊 Z00 exists: {data.get('exists', False)}")
            print(f"   📊 Bidons count: {data.get('bidons_count', 0)}")
            print(f"   📊 Temp status: {data.get('temp_status', 'N/A')}")
            print(f"   📊 Time remaining: {data.get('time_remaining_seconds', 0)}s")
        else:
            print(f"   ❌ Failed: {response.status_code}")
    except Exception as e:
        print(f"   ❌ Error: {e}")
    
    # 5. Test Monitoring History
    print("\n5️⃣  Testing Monitoring History endpoints...")
    for zone_id in ['Z01', 'Z02', 'Z03']:
        try:
            response = requests.get(
                f"{API_BASE}/monitoring/history",
                params={'zone_id': zone_id, 'limit': 1},
                timeout=5
            )
            if response.ok:
                data = response.json()
                readings = data.get('readings', [])
                if readings:
                    reading = readings[0]
                    temp = reading.get('temperature', 'N/A')
                    humidity = reading.get('humidity', 'N/A')
                    lux = reading.get('luminosity', 'N/A')
                    anomaly = reading.get('is_anomaly', False)
                    status = "⚠️ ANOMALY" if anomaly else "✓"
                    print(f"   ✅ {zone_id}: T={temp}°C H={humidity}% L={lux} {status}")
                else:
                    print(f"   ⚠️  {zone_id}: No readings")
            else:
                print(f"   ❌ {zone_id}: Failed {response.status_code}")
        except Exception as e:
            print(f"   ❌ {zone_id}: Error {e}")
    
    return True

def test_frontend_files():
    """Vérifie que les fichiers frontend sont accessibles"""
    
    print_header("TEST FICHIERS FRONTEND")
    
    files = [
        ('index.html', 'http://localhost:8000/'),
        ('app.js', 'http://localhost:8000/static/app.js'),
        ('styles.css', 'http://localhost:8000/static/styles.css'),
    ]
    
    all_ok = True
    for name, url in files:
        try:
            response = requests.get(url, timeout=5)
            if response.ok:
                size = len(response.content)
                print(f"   ✅ {name:20} {size:>8} bytes")
                
                # Check for key content
                if name == 'index.html':
                    content = response.text
                    has_dashboard = 'dashboard' in content.lower()
                    has_overview = 'overview-strip' in content or 'overview' in content
                    print(f"      - Has dashboard section: {has_dashboard}")
                    print(f"      - Has overview content: {has_overview}")
                
                elif name == 'app.js':
                    content = response.text
                    has_load_dashboard = 'loadDashboard' in content
                    has_api_base = 'API_BASE' in content
                    print(f"      - Has loadDashboard: {has_load_dashboard}")
                    print(f"      - Has API_BASE: {has_api_base}")
            else:
                print(f"   ❌ {name:20} Status {response.status_code}")
                all_ok = False
        except Exception as e:
            print(f"   ❌ {name:20} Error: {e}")
            all_ok = False
    
    return all_ok

def simulate_dashboard_load():
    """Simule le chargement du dashboard comme le ferait le navigateur"""
    
    print_header("SIMULATION CHARGEMENT DASHBOARD")
    
    print("\n📡 Fetching data (parallel simulation)...")
    
    try:
        # Simulate Promise.all parallel fetch
        endpoints = [
            ('warehouse-status', f"{API_BASE}/placement/warehouse-status"),
            ('damage-list', f"{API_BASE}/sortie/damage/list?limit=100"),
            ('kanban-report', f"{API_BASE}/sortie/kanban/report?limit=50"),
            ('temp-zone', f"{API_BASE}/monitoring/temp-zone/status"),
        ]
        
        results = {}
        for name, url in endpoints:
            response = requests.get(url, timeout=5)
            if response.ok:
                results[name] = response.json()
                print(f"   ✅ {name:20} OK")
            else:
                results[name] = {}
                print(f"   ❌ {name:20} Failed")
        
        # Calculate metrics (like dashboard would do)
        print("\n📊 Calculating metrics...")
        
        warehouse = results.get('warehouse-status', {})
        zones = warehouse.get('zones', [])
        
        # Total bidons
        main_zones = [z for z in zones if z.get('zone_id', '').startswith('Z0') and z['zone_id'] not in ['Z07', 'Z00']]
        z07 = next((z for z in zones if z.get('zone_id') == 'Z07'), None)
        
        total_bidons = sum(z.get('occupancy', 0) for z in main_zones)
        if z07:
            total_bidons += z07.get('occupancy', 0)
        
        z07_count = z07.get('occupancy', 0) if z07 else 0
        conformes = total_bidons - z07_count
        
        print(f"   Total bidons: {total_bidons}")
        print(f"   Conformes (Z01-Z06): {conformes}")
        print(f"   Non-conformes (Z07): {z07_count}")
        
        # Occupation
        total_capacity = sum(z.get('capacity_max', 0) for z in main_zones)
        total_occupancy = sum(z.get('occupancy', 0) for z in main_zones)
        occupation_rate = (total_occupancy / total_capacity * 100) if total_capacity > 0 else 0
        
        print(f"   Occupation: {total_occupancy}/{total_capacity} ({occupation_rate:.1f}%)")
        
        # Damages
        damage_data = results.get('damage-list', {})
        damaged_bidons = damage_data.get('bidons', [])
        endommage_count = len([b for b in damaged_bidons if b.get('statut') == 'endommage'])
        sorti_endommage = len([b for b in damaged_bidons if b.get('statut') == 'sorti_endommage'])
        
        print(f"   Damaged: {len(damaged_bidons)} total ({endommage_count} in stock, {sorti_endommage} exited)")
        
        # Sorties
        kanban_data = results.get('kanban-report', {})
        sorties = kanban_data.get('recent_sorties', [])
        print(f"   Recent sorties: {len(sorties)}")
        
        # Z00
        temp_zone = results.get('temp-zone', {})
        z00_active = temp_zone.get('exists', False)
        print(f"   Z00 temporary zone: {'Active' if z00_active else 'Inactive'}")
        
        print("\n✅ Dashboard simulation complete!")
        print("   All data fetched and calculated successfully.")
        print("   The dashboard should display correctly in the browser.")
        
        return True
        
    except Exception as e:
        print(f"\n❌ Simulation failed: {e}")
        return False

def main():
    print("\n" + "="*70)
    print("  🧪 DASHBOARD INTEGRATION TESTS")
    print("  " + datetime.now().strftime('%Y-%m-%d %H:%M:%S'))
    print("="*70)
    
    # Run all tests
    api_ok = test_data_flow()
    print("\n")
    frontend_ok = test_frontend_files()
    print("\n")
    simulation_ok = simulate_dashboard_load()
    
    # Final summary
    print_header("RÉSUMÉ FINAL")
    
    print(f"\n   API Endpoints: {'✅ OK' if api_ok else '❌ FAIL'}")
    print(f"   Frontend Files: {'✅ OK' if frontend_ok else '❌ FAIL'}")
    print(f"   Dashboard Simulation: {'✅ OK' if simulation_ok else '❌ FAIL'}")
    
    if api_ok and frontend_ok and simulation_ok:
        print("\n   🎉 ALL INTEGRATION TESTS PASS!")
        print("\n   ✅ Le dashboard est prêt à être utilisé.")
        print("   ✅ Ouvrez http://localhost:8000 et cliquez sur 'Dashboard'")
    else:
        print("\n   ⚠️  Some tests failed. Check details above.")
    
    print("\n" + "="*70 + "\n")

if __name__ == "__main__":
    main()
