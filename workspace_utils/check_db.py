"""Quick script to check database content"""
import sqlite3

conn = sqlite3.connect('wms_database.db')
cursor = conn.cursor()

# List all tables
cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
tables = cursor.fetchall()
print('=== TABLES IN DATABASE ===')
for t in tables:
    print(f"  - {t[0]}")

# Count commandes
print('\n=== COMMANDES ===')
cursor.execute('SELECT * FROM commandes')
commandes = cursor.fetchall()
print(f'Count: {len(commandes)}')
if commandes:
    # Get column names
    cursor.execute('PRAGMA table_info(commandes)')
    columns = [col[1] for col in cursor.fetchall()]
    print(f'Columns: {columns}')
    for c in commandes[:5]:  # Show first 5
        print(f"  {c}")

# Count bidons
print('\n=== BIDONS ===')
cursor.execute('SELECT COUNT(*) FROM bidons')
bidon_count = cursor.fetchone()[0]
print(f'Total bidons: {bidon_count}')

if bidon_count > 0:
    cursor.execute('PRAGMA table_info(bidons)')
    columns = [col[1] for col in cursor.fetchall()]
    print(f'Columns: {columns}')

# Check zones
print('\n=== ZONES ===')
cursor.execute('SELECT zone_id, places_occupied, places_total FROM zones')
zones = cursor.fetchall()
for z in zones:
    print(f"  {z[0]}: {z[1]}/{z[2]} occupied")

# Check proposals
print('\n=== PROPOSALS ===')
cursor.execute('SELECT COUNT(*) FROM proposals')
proposal_count = cursor.fetchone()[0]
print(f'Count: {proposal_count}')

# Check reference counters
print('\n=== REFERENCE_COUNTER ===')
try:
    cursor.execute('PRAGMA table_info(reference_counter)')
    columns = [col[1] for col in cursor.fetchall()]
    print(f'Columns: {columns}')
    cursor.execute('SELECT * FROM reference_counter')
    refs = cursor.fetchall()
    print(f'Count: {len(refs)}')
    for ref in refs:
        print(f"  {ref}")
except Exception as e:
    print(f'Error: {e}')

# Check operators
print('\n=== OPERATORS ===')
cursor.execute('SELECT operator_id, username, role FROM operators')
operators = cursor.fetchall()
print(f'Count: {len(operators)}')
for op in operators:
    print(f"  {op[0]} ({op[1]}): {op[2]}")

conn.close()
print('\n[DONE] Database check complete')
