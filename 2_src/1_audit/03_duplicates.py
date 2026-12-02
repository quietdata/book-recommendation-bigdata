
import sys
from pathlib import Path
from datetime import datetime
import pandas as pd

# Permettre l'importation depuis le dossier common
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

# Importer la configuration commune
from common.config import (
    DATA_DIR,
    AUDIT_DIR,
    FILES,
    ENCODING,
    SEPARATORS
)


# Clés métier pour identifier les doublons
DUPLICATE_KEYS = {
    "Books.csv": ["ISBN"],
    "Users.csv": ["User-ID"],
    "Ratings.csv": ["User-ID", "ISBN"],
    "BookCrossingThemes.csv": ["ISBN", "User-ID", "Theme"]
}


def analyze_duplicates():

    results = []

    for filename in FILES:

        filepath = DATA_DIR / filename

        # Vérifier la présence du fichier
        if not filepath.exists():
            print(f"[ERREUR] Fichier introuvable : {filename}")
            continue

        # Lecture du fichier
        df = pd.read_csv(
            filepath,
            encoding=ENCODING,
            sep=SEPARATORS[filename],
            low_memory=False
        )

        # Recherche des doublons exacts
        exact_duplicates = df.duplicated().sum()

        # Récupération des clés métier
        keys = DUPLICATE_KEYS[filename]

        # Recherche des doublons sur les clés métier
        key_duplicates = df.duplicated(subset=keys).sum()

        # Enregistrement des résultats
        results.append({
            "Fichier": filename,
            "Doublons_exacts": exact_duplicates,
            "Doublons_metier": key_duplicates,
            "Colonnes_cle": " + ".join(keys)
        })

    return pd.DataFrame(results)


def export_duplicates(results, output_dir=None):

    # Créer un dossier horodaté si aucun dossier
    # de destination n'est fourni
    if output_dir is None:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
        output_dir = AUDIT_DIR / "exports" / timestamp

    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    # Export des résultats au format CSV
    output_file = output_dir / "duplicates.csv"

    results.to_csv(
        output_file,
        index=False,
        sep=";",
        encoding="utf-8-sig",
        decimal=","
    )

    print(f"\n[OK] Export CSV : {output_file}")

    return output_file


# Exécution directe du script
if __name__ == "__main__":

    duplicates = analyze_duplicates()

    print("\n========== ANALYSE DES DOUBLONS ==========\n")

    print(duplicates.to_string(index=False))

    # Export des résultats
    export_duplicates(duplicates)
