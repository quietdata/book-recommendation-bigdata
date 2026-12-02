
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


def analyze_missing_values():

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

        # Analyse des valeurs manquantes
        for column in df.columns:

            missing_count = df[column].isna().sum()

            missing_percentage = (
                (missing_count / len(df)) * 100
                if len(df) > 0
                else 0
            )

            # Stockage des résultats
            results.append({
                "Fichier": filename,
                "Colonne": column,
                "Valeurs_manquantes": missing_count,
                "Pourcentage_manquant": round(missing_percentage, 2)
            })

    return pd.DataFrame(results)


def export_missing_values(results, output_dir=None):

    # Créer un dossier horodaté si aucun dossier
    # de destination n'est fourni
    if output_dir is None:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
        output_dir = AUDIT_DIR / "exports" / timestamp

    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    # Export des résultats au format CSV
    output_file = output_dir / "missing_values.csv"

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

    missing_values = analyze_missing_values()

    print("\n========== ANALYSE DES VALEURS MANQUANTES ==========\n")

    print(missing_values.to_string(index=False))

    # Export des résultats
    export_missing_values(missing_values)
