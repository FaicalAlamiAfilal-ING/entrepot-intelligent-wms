"""
Ancien nom du script de création des comptes.
Il lance simplement seed_operators_with_passwords.py (sans mot de passe,
un compte ne pourrait pas se connecter).
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts.seed_operators_with_passwords import seed_operators

if __name__ == "__main__":
    for username, state in seed_operators().items():
        print(f"  {username} : {state}")