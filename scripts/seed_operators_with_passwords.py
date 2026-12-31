"""
Crée les 3 comptes de démonstration (mots de passe chiffrés dans la base).

    python scripts/seed_operators_with_passwords.py

Ces comptes sont fictifs et servent uniquement à la démonstration locale :
les identifiants et mots de passe sont dans la liste DEMO_OPERATORS ci-dessous.
Un compte qui existe déjà n'est pas modifié (option --reset pour remettre
les mots de passe de démonstration).
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.infrastructure.auth.password_handler import hash_password
from src.infrastructure.persistence.sqlalchemy.database import SessionLocal, init_db
from src.infrastructure.persistence.sqlalchemy.models import OperatorModel
DEMO_OPERATORS = [
    {
        "operator_id": "OP-001",
        "username": "admin",
        "role": "admin",
        "password": "admin123"
    },
    {
        "operator_id": "OP-002",
        "username": "warehouse",
        "role": "warehouse",
        "password": "warehouse123"
    },
    {
        "operator_id": "OP-003",
        "username": "purchasing",
        "role": "purchasing",
        "password": "purchasing123"
    },
]


def seed_operators(reset_passwords: bool = False) -> dict:
    """Create the demo accounts. Returns {username: 'créé' | 'déjà présent' | 'réinitialisé'}"""
    init_db()
    db = SessionLocal()
    result = {}
    try:
        for data in DEMO_OPERATORS:
            operator = db.query(OperatorModel).filter_by(operator_id=data["operator_id"]).first()
            if operator and operator.password_hash and not reset_passwords:
                result[operator.username] = "déjà présent"
                continue
            result[data["username"]] = "réinitialisé" if operator else "créé"
            if not operator:
                operator = OperatorModel(operator_id=data["operator_id"])
                db.add(operator)
            operator.username = data["username"]
            operator.role = data["role"]
            operator.password_hash = hash_password(data["password"])
        db.commit()
    finally:
        db.close()
    return result


if __name__ == "__main__":
    for username, state in seed_operators("--reset" in sys.argv).items():
        print(f"  {username} : {state}")
    print("Mots de passe de démonstration : voir scripts/seed_operators_with_passwords.py.")