# config.py
from __future__ import annotations
from pathlib import Path
import os

# Répertoire racine du projet (là où se trouve ce fichier)
BASE_DIR = Path(__file__).resolve().parent

# --------------------------------------------------------------------
# Base SQLite dans TP-Livre/instance/books.db (créée si elle n’existe pas)
# --------------------------------------------------------------------
INSTANCE_DIR = BASE_DIR / "instance"
INSTANCE_DIR.mkdir(exist_ok=True)
SQLITE_PATH = str(INSTANCE_DIR / "books.db")   # <- chemin fichier (pas URI)

# --------------------------------------------------------------------
# Dossiers des sources XML (Project Aon)
# Place tes XML ici : inputs/xml_sources/<lang>/xml/*.xml
# --------------------------------------------------------------------
INPUTS_ROOT = BASE_DIR / "inputs" / "xml_sources"
AON_XML_DIRS = {
    "en": INPUTS_ROOT / "en" / "xml",
    "es": INPUTS_ROOT / "es" / "xml",
    "fr": INPUTS_ROOT / "fr" / "xml",
}

# --------------------------------------------------------------------
# Dossiers des images (covers + illustrations)
# On couvre les cas :
#   assets/<lang>/
#   assets/<lang>/images-<lang>/
#   assets/common/
# --------------------------------------------------------------------
ASSETS_ROOT = BASE_DIR / "assets"
AON_IMAGE_DIRS = [
    ASSETS_ROOT / "en",
    ASSETS_ROOT / "es",
    ASSETS_ROOT / "fr",
    ASSETS_ROOT / "en" / "images-en",
    ASSETS_ROOT / "es" / "images-es",
    ASSETS_ROOT / "fr" / "images-fr",
    ASSETS_ROOT / "common",
    ASSETS_ROOT,  # fallback global (au cas où)
]

# Séries (sous-dossiers possibles : fw = Freeway Warrior, gs = Grey Star, lw = Lone Wolf)
AON_SERIES = ("fw", "gs", "lw")

# Langue par défaut de l’UI / des imports
DEFAULT_LANG = "en"

# Clé de session Flask (peut être surchargée par la variable d'env FLASK_SECRET)
SECRET_KEY = os.getenv("FLASK_SECRET", "dev-insecure-change-me")
