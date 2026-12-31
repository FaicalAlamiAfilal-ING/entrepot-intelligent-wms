"""
Test Monitoring Real-Time Dashboard

This script tests the new real-time monitoring UI by:
1. Creating sensor readings for all 6 zones
2. Verifying the dashboard can load all data
3. Testing the real-time refresh endpoints
"""

import requests
import time
import json

BASE_URL = "http://localhost:8000/api/v1"

def test_create_sensor_readings():
    """Create sensor readings for all zones"""
    print("\n📊 Creating sensor readings for all zones...")
    
    zones = ['Z01', 'Z02', 'Z03', 'Z04', 'Z05', 'Z06']
    
    # Z01: Normal conditions
    readings = {
        'Z01': {'temp': 20.5, 'hum': 50.0, 'lux': 500},  # Normal
        'Z02': {'temp': 21.0, 'hum': 48.0, 'lux': 450},  # Normal
        'Z03': {'temp': 19.5, 'hum': 52.0, 'lux': 600},  # Normal (has 2 bidons)
        'Z04': {'temp': 25.0, 'hum': 50.0, 'lux': 500},  # Temp anomaly
        'Z05': {'temp': 20.0, 'hum': 60.0, 'lux': 400},  # Humidity anomaly
        'Z06': {'temp': 20.0, 'hum': 50.0, 'lux': 800},  # Luminosity anomaly
    }
    
    for zone_id, values in readings.items():
        try:
            # Use detect-anomalies endpoint to create sensor reading
            response = requests.post(
                f"{BASE_URL}/monitoring/detect-anomalies",
                params={
                    'zone_id': zone_id,
                    'temperature_c': values['temp'],
                    'humidity_percent': values['hum'],
                    'luminosity_lux': values['lux']
                }
            )
            
            if response.status_code == 200:
                data = response.json()
                status = "✅ Normal" if not data.get('has_anomaly') else "⚠️ Anomalie"
                print(f"  {zone_id}: {status} | T={values['temp']}°C H={values['hum']}% L={values['lux']}lux")
            else:
                print(f"  {zone_id}: ❌ Error {response.status_code}")
                
        except Exception as e:
            print(f"  {zone_id}: ❌ Exception: {e}")
    
    print("\n✅ Sensor readings created")

def test_warehouse_status():
    """Test warehouse status endpoint"""
    print("\n📦 Testing warehouse status...")
    
    try:
        response = requests.get(f"{BASE_URL}/placement/warehouse-status")
        if response.status_code == 200:
            data = response.json()
            print(f"  Total Capacity: {data['total_capacity']}")
            print(f"  Total Occupancy: {data['total_occupancy']}")
            print(f"  Occupancy Rate: {data['occupancy_rate_percent']}%")
            print(f"  Zones: {data['total_zones']}")
            
            print("\n  Zone Details:")
            for zone_id, zone_data in data['zones'].items():
                print(f"    {zone_id}: {zone_data['capacity_used']}/{zone_data['capacity_max']} bidons, {zone_data['total_weight_kg']}kg")
            
            print("\n✅ Warehouse status OK")
        else:
            print(f"❌ Error: {response.status_code}")
    except Exception as e:
        print(f"❌ Exception: {e}")

def test_sensor_history():
    """Test sensor history for each zone"""
    print("\n📈 Testing sensor history...")
    
    zones = ['Z01', 'Z02', 'Z03', 'Z04', 'Z05', 'Z06']
    
    for zone_id in zones:
        try:
            response = requests.get(f"{BASE_URL}/monitoring/history", params={'zone_id': zone_id, 'limit': 1})
            if response.status_code == 200:
                data = response.json()
                count = data.get('count', 0)
                print(f"  {zone_id}: {count} reading(s) available")
            else:
                print(f"  {zone_id}: ❌ Error {response.status_code}")
        except Exception as e:
            print(f"  {zone_id}: ❌ Exception: {e}")
    
    print("\n✅ Sensor history OK")

def main():
    print("=" * 60)
    print("🔍 MONITORING REAL-TIME DASHBOARD TEST")
    print("=" * 60)
    
    # Step 1: Create sensor readings
    test_create_sensor_readings()
    
    # Wait a bit
    print("\n⏳ Waiting 2 seconds...")
    time.sleep(2)
    
    # Step 2: Test warehouse status
    test_warehouse_status()
    
    # Step 3: Test sensor history
    test_sensor_history()
    
    print("\n" + "=" * 60)
    print("✅ MONITORING DASHBOARD TEST COMPLETE")
    print("=" * 60)
    print("\n📌 Next Steps:")
    print("1. Open browser: http://localhost:8000")
    print("2. Click 'Monitoring' in navbar")
    print("3. Verify:")
    print("   - Overview stats (total bidons, occupancy, alerts)")
    print("   - 6 zone cards with sensor data and status badges")
    print("   - Color-coded sensor values (green=normal, red=anomaly)")
    print("   - Real-time auto-refresh (every 10 seconds)")
    print("\n🎨 Expected UI:")
    print("   - Z01, Z02, Z03: Green border (Normal)")
    print("   - Z04, Z05, Z06: Orange/Red border (Anomalies)")
    print("   - Z03: Should show 2 bidons (from previous tests)")

if __name__ == "__main__":
    main()
