"""Check non-conformes in database"""
import sqlite3

conn = sqlite3.connect('wms_database.db')
cursor = conn.cursor()

print('=== NON-CONFORMES IN Z07 ===')
cursor.execute('SELECT bidon_id, commande_id, zone_id FROM bidons WHERE zone_id = "Z07"')
nc_bidons = cursor.fetchall()
print(f'Count: {len(nc_bidons)}')
for b in nc_bidons:
    print(f'  {b}')

print('\n=== ALL BIDONS BY ZONE ===')
cursor.execute('SELECT zone_id, COUNT(*) FROM bidons GROUP BY zone_id')
by_zone = cursor.fetchall()
for zone, count in by_zone:
    print(f'  {zone}: {count}')

print('\n=== TOTAL BIDONS ===')
cursor.execute('SELECT COUNT(*) FROM bidons')
total = cursor.fetchone()[0]
print(f'Total: {total}')

print('\n=== CHECKING API ENDPOINTS ===')
print('Testing GET /placement/z07-non-conformes-grouped')
print('Testing GET /placement/z07-non-conformes')

conn.close()
