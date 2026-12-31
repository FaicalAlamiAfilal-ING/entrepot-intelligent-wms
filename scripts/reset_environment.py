"""
Remet le projet à zéro : base vidée, compteurs à 1, fichiers générés supprimés,
puis zones et comptes de démonstration recréés.

    python scripts/reset_environment.py            demande une confirmation
    python scripts/reset_environment.py --yes      sans question
    python scripts/reset_environment.py --demo     ajoute les données de démonstration

ATTENTION : toutes les données de la base sont effacées.
Arrêter le serveur avant de lancer ce script.
"""

import argparse
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import text

from scripts.seed_operators_with_passwords import seed_operators
from src.infrastructure.persistence.sqlalchemy.database import DATABASE_URL, drop_db, engine
from src.infrastructure.reference_generator import ReferenceGenerator
from src.infrastructure.startup import prepare_database
from src.shared.env import output_root


def reset(clear_files: bool = True) -> None:
    """Empty the database and recreate zones + demo accounts"""
    drop_db()
    with engine.begin() as connection:
        connection.execute(text("DROP TABLE IF EXISTS reference_counter"))
    ReferenceGenerator.reset_counters()
    if clear_files:
        for name in ("Generated_BLs", "Generated_QRs"):
            shutil.rmtree(output_root() / name, ignore_errors=True)
    prepare_database()
    seed_operators()


def main():
    parser = argparse.ArgumentParser(description="Remise à zéro du projet")
    parser.add_argument("--yes", action="store_true", help="ne pas demander de confirmation")
    parser.add_argument("--demo", action="store_true", help="ajouter les données de démonstration")
    parser.add_argument("--no-clear-files", action="store_true", help="garder les fichiers générés")
    args = parser.parse_args()
    
    print(f"Base : {DATABASE_URL}")
    if not args.yes and input("Effacer toutes les données ? (oui/non) ").strip().lower() != "oui":
        print("Rien n'a été changé.")
        return
    reset(clear_files=not args.no_clear_files)
    print("Base remise à zéro : zones et comptes de démonstration prêts.")
    if args.demo:
        from scripts.demo_data import fill, print_summary
        print_summary(fill())


if __name__ == "__main__":
    main()