from pathlib import Path

# Racine du projet
PROJECT_ROOT = Path(__file__).resolve().parents[2]

# Dossiers
DATA_DIR = PROJECT_ROOT / "1_data"
AUDIT_DIR = PROJECT_ROOT / "4_reports" / "audit"

# Fichiers sources
FILES = [
    "Books.csv",
    "Users.csv",
    "Ratings.csv",
    "BookCrossingThemes.csv"
]

# Paramètres de lecture
ENCODING = "latin-1"

SEPARATORS = {
    "Books.csv": ",",
    "Users.csv": ",",
    "Ratings.csv": ",",
    "BookCrossingThemes.csv": ";"
}