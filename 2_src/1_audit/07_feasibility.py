import sys
from pathlib import Path
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from common.config import DATA_DIR, ENCODING, SEPARATORS


def load_data(filename, columns):
    """Lire uniquement les colonnes utiles, sans perdre les zéros des ISBN."""
    df = pd.read_csv(DATA_DIR / filename, encoding=ENCODING,
                     sep=SEPARATORS[filename], usecols=columns,
                     dtype='string', low_memory=False)
    for column in ['ISBN', 'User-ID']:
        if column in df:
            df[column] = df[column].str.strip().replace('', pd.NA)
    if 'ISBN' in df:
        df['ISBN'] = df['ISBN'].str.upper()
    return df


def align_themes_isbn(books, themes):
    """Reprendre la règle de rapprochement du script 05, sans modifier les CSV."""
    themes = themes.copy()
    themes['ISBN_original'] = themes['ISBN']
    short = themes['ISBN'].str.fullmatch(r'[0-9]{7,9}', na=False)
    candidate = themes['ISBN'].where(~short, themes['ISBN'].str.zfill(10))
    catalog = set(books['ISBN'].dropna())
    # Ne retenir une correction que si le candidat existe dans Books.
    themes['ISBN'] = candidate.where(candidate.isin(catalog), themes['ISBN'])
    matched = themes['ISBN'].isin(catalog)
    metrics = {
        'ISBN distincts avant rapprochement': themes['ISBN_original'].nunique(),
        'ISBN distincts reconnus avant correction': themes.loc[themes['ISBN_original'].isin(catalog), 'ISBN_original'].nunique(),
        'ISBN distincts reconnus après correction': themes.loc[matched, 'ISBN'].nunique(),
        'ISBN sources non reconnus après correction': themes.loc[~matched, 'ISBN_original'].nunique(),
        'Lignes rapprochées': int(matched.sum()),
        'Lignes non rapprochées': int((~matched).sum()),
    }
    return themes, metrics


def assess_content_based(books, themes):
    # Compter les ISBN distincts, pas les lignes répétées par utilisateur.
    catalog = set(books['ISBN'].dropna())
    descriptions = set(themes.loc[themes['description'].fillna('').str.strip().ne(''), 'ISBN'].dropna())
    thematic = set(themes.loc[themes['Theme'].fillna('').str.strip().ne(''), 'ISBN'].dropna())
    matched = catalog & descriptions
    return {
        'ISBN avec description (Themes)': len(descriptions),
        'ISBN avec thème (Themes)': len(thematic),
        'ISBN avec description dans Books': len(matched),
        'Couverture descriptions du catalogue (%)': round(100 * len(matched) / len(catalog), 4) if catalog else 0,
        'ISBN du catalogue avec description et thème': len(matched & thematic),
    }


def assess_collaborative(ratings, books, users):
    # Les notes 0 sont des interactions implicites, pas des notes négatives.
    result = {}
    for label, frame in [('Toutes interactions', ratings),
                         ('Notes explicites', ratings[ratings['Book-Rating'].between(1, 10)])]:
        pairs = frame[['User-ID', 'ISBN']].drop_duplicates()
        n_users = pairs['User-ID'].nunique()
        n_books = pairs['ISBN'].nunique()
        result[f'{label} - couples distincts'] = len(pairs)
        result[f'{label} - utilisateurs actifs'] = n_users
        result[f'{label} - ISBN actifs'] = n_books
        result[f'{label} - densité active (%)'] = round(100 * len(pairs) / (n_users * n_books), 6) if n_users and n_books else 0
        for key, name in [('User-ID', 'utilisateurs'), ('ISBN', 'ISBN')]:
            counts = pairs.groupby(key).size()
            result[f'{label} - {name} avec au moins 5 interactions'] = int((counts >= 5).sum())
    total = books['ISBN'].nunique() * users['User-ID'].nunique()
    result['Densité catalogue complet (%)'] = round(100 * len(ratings[['User-ID', 'ISBN']].drop_duplicates()) / total, 6) if total else 0
    return result


def assess_clustering(themes):
    # La longueur maximale est un indicateur exploratoire par ISBN.
    text = themes['cleaned_description'].fillna('').str.strip()
    lengths = text.str.split().str.len().groupby(themes['ISBN']).max()
    return {
        'ISBN avec texte nettoyé non vide': int((lengths > 0).sum()),
        'ISBN avec au moins 20 mots (seuil exploratoire)': int((lengths >= 20).sum()),
        'Médiane mots des textes non vides': float(lengths[lengths > 0].median()),
        'Thèmes distincts non vides': themes['Theme'].replace(r'^\s*$', pd.NA, regex=True).nunique(),
    }


def assess_regression(ratings):
    explicit = ratings.loc[ratings['Book-Rating'].between(1, 10), 'Book-Rating']
    result = {'Nombre de notes explicites': len(explicit),
              'Moyenne': round(explicit.mean(), 3),
              'Écart-type': round(explicit.std(), 3)}
    for note in range(1, 11):
        result[f'Nombre de notes {note}'] = int((explicit == note).sum())
    return result


def run_feasibility():
    books = load_data('Books.csv', ['ISBN'])
    users = load_data('Users.csv', ['User-ID'])
    ratings = load_data('Ratings.csv', ['User-ID', 'ISBN', 'Book-Rating'])
    themes = load_data('BookCrossingThemes.csv', ['ISBN', 'description', 'cleaned_description', 'Theme'])
    themes, alignment = align_themes_isbn(books, themes)
    matched_themes = themes.loc[themes['ISBN'].isin(books['ISBN'].dropna())].copy()
    ratings['Book-Rating'] = pd.to_numeric(ratings['Book-Rating'], errors='coerce')
    # Périmètre commun : utilisateurs et ISBN connus, notes entières de 0 à 10.
    valid = ratings['User-ID'].isin(users['User-ID'].dropna()) & ratings['ISBN'].isin(books['ISBN'].dropna()) & ratings['Book-Rating'].isin(range(11))
    eligible = ratings.loc[valid].copy()
    sections = {
        'Périmètre': {'Interactions sources': len(ratings), 'Interactions admissibles': len(eligible), 'Interactions exclues': len(ratings) - len(eligible), 'Interactions implicites admissibles': int((eligible['Book-Rating'] == 0).sum())},
        'Rapprochement ISBN Themes': alignment,
        'Contenu': assess_content_based(books, matched_themes),
        'Collaboratif': assess_collaborative(eligible, books, users),
        'K-Means': assess_clustering(matched_themes),
        'Régression': assess_regression(eligible),
    }
    return pd.DataFrame([{'Approche': section, 'Indicateur': key, 'Valeur': value}
                         for section, metrics in sections.items() for key, value in metrics.items()])


if __name__ == '__main__':
    print('\n========== FAISABILITÉ DES ALGORITHMES ==========\n')
    results = run_feasibility()
    print(results.to_string(index=False))

    # Export facultatif vers le dossier de l’audit en cours.
    import os
    report_dir = os.environ.get('AUDIT_REPORT_DIR')
    if report_dir:
        destination = Path(report_dir)
    else:
        from datetime import datetime
        from common.config import AUDIT_DIR
        destination = AUDIT_DIR / 'exports' / datetime.now().strftime('%Y%m%d_%H%M%S_%f')
    destination.mkdir(parents=True, exist_ok=True)
    results.to_csv(destination / 'feasibility.csv',
                   index=False, encoding='utf-8-sig', sep=';')
    print(f'Export CSV : {destination / "feasibility.csv"}')

