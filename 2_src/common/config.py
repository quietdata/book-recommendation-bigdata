
from pathlib import Path

# Racine du projet
PROJECT_ROOT = Path(__file__).resolve().parents[2]

# Dossiers de données
DATA_ROOT = PROJECT_ROOT / "1_data"

DATA_DIR = DATA_ROOT / "raw"
INTERMEDIATE_DIR = DATA_ROOT / "intermediate"
PROCESSED_DIR = DATA_ROOT / "processed"
REJECTED_DIR = DATA_ROOT / "rejected"

# Dossiers de rapports
AUDIT_DIR = PROJECT_ROOT / "4_reports" / "audit"
DATAPREP_DIR = PROJECT_ROOT / "4_reports" / "dataprep"

# Fichiers sources
FILES = [
    "Books.csv",
    "Users.csv",
    "Ratings.csv",
    "BookCrossingThemes.csv"
]

# Paramètres de lecture
ENCODING = "utf-8"                  # on a aussi essayé ENCODING = "latin-1"

SEPARATORS = {
    "Books.csv": ",",
    "Users.csv": ",",
    "Ratings.csv": ",",
    "BookCrossingThemes.csv": ";"
}


