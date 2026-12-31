"""
Crée les zones de l'entrepôt (celles qui existent déjà ne changent pas).
L'application le fait aussi toute seule au démarrage.

Rangée 1 : Z01 (loin) | Z02 (milieu) | Z03 (près de la sortie)
Rangée 2 : Z04 (loin) | Z05 (milieu) | Z06 (près de la sortie)
100 places chacune, plus Z00 (abri temporaire) et Z07 (zone rouge).
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.infrastructure.startup import prepare_database

if __name__ == "__main__":
    prepare_database()
    print("Zones prêtes : Z00 à Z07")