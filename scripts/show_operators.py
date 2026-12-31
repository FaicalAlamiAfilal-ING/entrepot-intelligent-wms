"""
Show operator setup and audit trail mapping
"""

SECTION_OPERATORS = {
    'reception': 'ACHAT-001',           # Procurement creates BC
    'bl-management': 'ACHAT-001',       # Procurement uploads/validates BL
    'weighing': 'ENTREPOT-001',         # Warehouse does weighing
    'placement': 'ENTREPOT-001',        # Warehouse does placement
    'monitoring': 'ENTREPOT-001',       # Warehouse monitors
    'sortie': 'ENTREPOT-001',           # Warehouse handles sortie
    'admin': 'ADMIN-001'                # Manager has admin access
}

OPERATORS = {
    'ACHAT-001': {'name': 'Procurement', 'role': 'achat'},
    'ENTREPOT-001': {'name': 'Warehouse', 'role': 'entrepot'},
    'ADMIN-001': {'name': 'Manager', 'role': 'admin'},
}

print("[OK] Operator Setup - Audit Trail Mapping\n")
print("=" * 60)

# Show operators
print("\nOPERATORS:")
print("-" * 60)
for op_id, info in OPERATORS.items():
    print(f"{op_id:15} | {info['name']:15} | Role: {info['role']}")

# Show section assignments
print("\n\nSECTION -> OPERATOR MAPPING (for audit trail):")
print("-" * 60)

achat_sections = []
warehouse_sections = []
admin_sections = []

for section, op_id in SECTION_OPERATORS.items():
    if op_id == 'ACHAT-001':
        achat_sections.append(section)
    elif op_id == 'ENTREPOT-001':
        warehouse_sections.append(section)
    elif op_id == 'ADMIN-001':
        admin_sections.append(section)

print(f"\nACHAT-001 (Procurement):")
print(f"  Sections: {', '.join(achat_sections)}")
print(f"  Actions: Create BC, Upload BL, Validate BL")

print(f"\nENTREPOT-001 (Warehouse):")
print(f"  Sections: {', '.join(warehouse_sections)}")
print(f"  Actions: Weighing, Placement, Monitoring, Sortie")

print(f"\nADMIN-001 (Manager):")
print(f"  Sections: {', '.join(admin_sections)}")
print(f"  Actions: Database init/drop, Data export, Full system control")

print("\n" + "=" * 60)
print("[OK] When a user navigates to a section, their operator_id is")
print("     automatically set for that operation (for audit trail).\n")
print("Example:")
print("  - User goes to 'Pesée' (Weighing) -> ENTREPOT-001 used in API calls")
print("  - User goes to 'Réception' (Reception) -> ACHAT-001 used in API calls")
print("  - User goes to 'Admin' -> ADMIN-001 used in API calls")
print("\nNo login UI needed - section visited = operator ID used")
print("=" * 60)
