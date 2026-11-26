import pandas as pd

# Charger le fichier JSON
df = pd.read_json("bookcrossing_propre.jsonl", lines=True)

# Afficher toutes les colonnes
pd.set_option('display.max_columns', None)
pd.set_option('display.width', None)

print(df.head().to_string())

# Afficher les 5 premières lignes
# print(df.head())