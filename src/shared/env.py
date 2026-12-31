"""
Environnement local : charge le fichier .env (s'il existe) et donne les dossiers
utilisés par l'application.

- PROJECT_ROOT : racine du projet
- output_root() : dossier où sont écrits les fichiers générés (BL Excel, QR codes).
  Par défaut la racine du projet, modifiable avec WMS_OUTPUT_DIR.
"""

import os
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]

try:
    from dotenv import load_dotenv

    load_dotenv(PROJECT_ROOT / ".env", override=False)
except ImportError:  # python-dotenv absent : on garde les variables du système
    pass


def output_root() -> Path:
    """Dossier racine des fichiers générés"""
    return Path(os.getenv("WMS_OUTPUT_DIR") or PROJECT_ROOT)