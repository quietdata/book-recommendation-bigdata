import pandas as pd

# Lecture tolérante (ajoutez sep=';' si votre fichier utilise des points-virgules)
df = pd.read_csv('1_data/raw/BookCrossingThemes.csv', sep=';', encoding='utf-8', on_bad_lines='skip', low_memory=False)

# Export propre au format JSON Lines pour MongoDB / Navicat
df.to_json('bookcrossing_propre.jsonl', orient='records', lines=True, force_ascii=False)

print(f"Conversion réussie ! {len(df)} lignes prêtes dans bookcrossing_propre.jsonl")
