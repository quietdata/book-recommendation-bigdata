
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


def analyze_inventory():

    results = []

    for filename in FILES:

        filepath = DATA_DIR / filename

        # Vérifier la présence du fichier
        if not filepath.exists():
            print(f"[ERREUR] Fichier introuvable : {filename}")
            continue

        print(f"[OK] Fichier trouvé : {filename}")

        # Taille du fichier en Mo
        file_size = filepath.stat().st_size / (1024 ** 2)

        # Récupération du séparateur
        separator = SEPARATORS[filename]

        # Lecture de l'en-tête uniquement
        df_header = pd.read_csv(
            filepath,
            nrows=0,
            encoding=ENCODING,
            sep=separator
        )

        # Comptage des lignes par blocs de 100 000
        row_count = sum(
            len(chunk)
            for chunk in pd.read_csv(
                filepath,
                encoding=ENCODING,
                sep=separator,
                usecols=[df_header.columns[0]],
                chunksize=100_000
            )
        )

        # Stockage des résultats
        results.append({
            "Fichier": filename,
            "Taille_Mo": round(file_size, 2),
            "Nombre_lignes": row_count,
            "Nombre_colonnes": len(df_header.columns),
            "Noms_colonnes": " | ".join(df_header.columns)
        })

    return pd.DataFrame(results)


def export_inventory(results, output_dir=None):

    # Créer un dossier horodaté si aucun dossier
    # de destination n'est fourni
    if output_dir is None:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
        output_dir = AUDIT_DIR / "exports" / timestamp

    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    # Export des résultats au format CSV
    output_file = output_dir / "inventory.csv"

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

    inventory = analyze_inventory()

    print("\n========== INVENTAIRE DES FICHIERS ==========\n")

    print(inventory.to_string(index=False))

    # Export des résultats
    export_inventory(inventory)
