"""Check NC in database"""
import sqlite3

conn = sqlite3.connect('wms_database.db')
cursor = conn.cursor()

# Chercher les NC
print('=== NON-CONFORMES (est_conforme=0) ===')
cursor.execute('SELECT bidon_id, est_conforme, zone_id, statut FROM bidons WHERE est_conforme = 0')
nc_bidons = cursor.fetchall()
print(f'Count: {len(nc_bidons)}')
for b in nc_bidons:
    print(f'{b[0]}: conforme={b[1]}, zone={b[2]}, statut={b[3]}')

print('\n=== ALL UNIQUE STATUTS ===')
cursor.execute('SELECT DISTINCT statut FROM bidons')
statuts = cursor.fetchall()
for s in statuts:
    cursor.execute(f'SELECT COUNT(*) FROM bidons WHERE statut = "{s[0]}"')
    count = cursor.fetchone()[0]
    print(f'  {s[0]}: {count}')

print('\n=== ALL BIDONS WITH ZONE_ID ===')
cursor.execute('SELECT bidon_id, zone_id, est_conforme, statut FROM bidons')
all_bidons = cursor.fetchall()
for b in all_bidons:
    print(f'{b[0]}: zone={b[1]}, conforme={b[2]}, statut={b[3]}')

conn.close()
