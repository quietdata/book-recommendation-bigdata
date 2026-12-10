import pandas as pd
import ftfy
import pycountry
import json

print("1. Chargement des 4 fichiers CSV (détection automatique du séparateur)...")
books = pd.read_csv('1_data/raw/Books.csv', sep=None, engine='python', encoding='latin-1', on_bad_lines='skip')
users = pd.read_csv('1_data/raw/Users.csv', sep=None, engine='python', encoding='latin-1', on_bad_lines='skip')
ratings = pd.read_csv('1_data/raw/Ratings.csv', sep=None, engine='python', encoding='latin-1', on_bad_lines='skip')
themes = pd.read_csv('1_data/raw/BookCrossingThemes.csv', sep=None, engine='python', encoding='utf-8', on_bad_lines='skip')


print("2. Nettoyage des clés (ISBN), textes (Mojibake) et années...")
for df in [books, ratings, themes]:
    df['ISBN'] = df['ISBN'].astype(str).str.strip().str.upper()

# Réparation des caractères corrompus (ex: schÃ¶nen -> schönen)
for col in ['Book-Title', 'Book-Author', 'Publisher']:
    books[col] = books[col].astype(str).apply(ftfy.fix_text).str.strip()

# Filtrage des années aberrantes (< 1900 ou > 2005)
books['Year-Of-Publication'] = pd.to_numeric(books['Year-Of-Publication'], errors='coerce')
books.loc[(books['Year-Of-Publication'] < 1900) | (books['Year-Of-Publication'] > 2005), 'Year-Of-Publication'] = None

print("3. Pré-calcul des statistiques de notes (explicites vs implicites)...")
explicit = ratings[ratings['Book-Rating'] > 0]
stats_total = ratings.groupby('ISBN').size().rename('total_interactions')
stats_explicit = explicit.groupby('ISBN')['Book-Rating'].agg(
    explicit_votes='count',
    avg_rating='mean'
)

print("4. Fusion des livres avec les résumés, thèmes et statistiques...")
# On dédoublonne themes sur l'ISBN pour garder un seul résumé par livre
cols_themes = ['ISBN', 'category', 'description', 'cleaned_description', 'Theme']
themes_unique = themes[cols_themes].dropna(subset=['description']).drop_duplicates(subset=['ISBN'])

books_unique = books.drop_duplicates(subset=['ISBN'])
books_merged = (
    books_unique
    .merge(themes_unique, on='ISBN', how='left')
    .merge(stats_total, on='ISBN', how='left')
    .merge(stats_explicit, on='ISBN', how='left')
)

print("5. Export de la collection 'books.jsonl' (format imbriqué NoSQL)...")
with open('books.jsonl', 'w', encoding='utf-8') as f:
    for row in books_merged.to_dict(orient='records'):
        year_val = row.get('Year-Of-Publication')
        doc = {
            "_id": row['ISBN'],
            "title": row.get('Book-Title'),
            "author": row.get('Book-Author'),
            "year": int(year_val) if pd.notna(year_val) else None,
            "publisher": row.get('Publisher'),
            "image_url": row.get('Image-URL-L') or row.get('Image-URL-M'),
            "stats": {
                "total_interactions": int(row['total_interactions']) if pd.notna(row.get('total_interactions')) else 0,
                "explicit_votes": int(row['explicit_votes']) if pd.notna(row.get('explicit_votes')) else 0,
                "avg_rating": round(float(row['avg_rating']), 2) if pd.notna(row.get('avg_rating')) else None
            }
        }
        # Ajout du bloc enrichment uniquement si un résumé existe
        desc = row.get('description')
        if pd.notna(desc) and str(desc).strip() != "":
            doc["enrichment"] = {
                "summary": ftfy.fix_text(str(desc)).strip(),
                "cleaned_summary": str(row.get('cleaned_description', '')).strip(),
                "category": str(row.get('category')).strip() if pd.notna(row.get('category')) else None,
                "theme": str(row.get('Theme')).strip() if pd.notna(row.get('Theme')) else None
            }
        f.write(json.dumps(doc, ensure_ascii=False) + '\n')


print("6. Nettoyage et export de 'users.jsonl' et 'ratings.jsonl'...")
valid_countries = {c.name.lower() for c in pycountry.countries}
aliases = {'usa': 'united states', 'uk': 'united kingdom', 'england': 'united kingdom'}

def clean_country(loc):
    if not isinstance(loc, str) or ',' not in loc:
        return 'Unknown'
    c = aliases.get(loc.split(',')[-1].strip().lower(), loc.split(',')[-1].strip().lower())
    return c.title() if c in valid_countries else 'Unknown'

users['country'] = users['Location'].apply(clean_country)
users['age'] = pd.to_numeric(users['Age'], errors='coerce')
users.loc[(users['age'] < 5) | (users['age'] > 100), 'age'] = None

users_clean = users[['User-ID', 'country', 'age']].rename(columns={'User-ID': '_id'})
users_clean.to_json('users.jsonl', orient='records', lines=True, force_ascii=False)

ratings_clean = ratings.rename(columns={'User-ID': 'user_id', 'ISBN': 'isbn', 'Book-Rating': 'rating'})
ratings_clean.to_json('ratings.jsonl', orient='records', lines=True, force_ascii=False)

print(f"Terminé ! {len(books_merged)} livres, {len(users_clean)} utilisateurs et {len(ratings_clean)} notes générés.")
