import sys
from pathlib import Path
import pandas as pd
from datetime import datetime
from numbers import Real

# Permettre l'importation depuis le dossier common
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from common.config import DATA_DIR, AUDIT_DIR, FILES, ENCODING, SEPARATORS


RESULTS = []

def record_relationship(category, indicator, value, unit=""):
    # Ne conserver que les indicateurs numériques, pas les exemples textuels.
    if isinstance(value, Real) or pd.api.types.is_scalar(value) and pd.isna(value):
        RESULTS.append({"Categorie": category, "Indicateur": indicator.strip().rstrip(":").strip(),
                        "Valeur": value, "Unite": unit})

def export_relationships(output_dir=None):
    if output_dir is None:
        output_dir = AUDIT_DIR / "exports" / datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    output_file = output_dir / "relationships.csv"
    pd.DataFrame(RESULTS, columns=["Categorie", "Indicateur", "Valeur", "Unite"]).to_csv(
        output_file, index=False, sep=";", encoding="utf-8-sig", decimal=",")
    print(f"\n[OK] Export CSV : {output_file}")
    return output_file


def load_data():

    data = {}

    for filename in FILES:

        filepath = DATA_DIR / filename

        separator = SEPARATORS[filename]

        print(f"Chargement de {filename}...")

        # Forcer le type texte pour les ISBN
        read_options = {}

        if filename in ["Books.csv", "Ratings.csv", "BookCrossingThemes.csv"]:
            read_options["dtype"] = {"ISBN": "string"}

        data[filename] = pd.read_csv(
            filepath,
            encoding=ENCODING,
            sep=separator,
            low_memory=False,
            **read_options
        )

    return data


def analyze_books_ratings(data):

    books = data["Books.csv"]
    ratings = data["Ratings.csv"]

    # Ensembles des ISBN distincts
    books_isbn = set(books["ISBN"].dropna().str.strip())
    ratings_isbn = set(ratings["ISBN"].dropna().str.strip())

    # Comparaison
    common_isbn = books_isbn.intersection(ratings_isbn)
    ratings_without_book = ratings_isbn - books_isbn
    books_without_rating = books_isbn - ratings_isbn

    print("\n========== RELATION BOOKS / RATINGS ==========\n")

    print("ISBN distincts dans Books :", len(books_isbn))
    record_relationship('analyze_books_ratings', 'ISBN distincts dans Books :', len(books_isbn), '')
    print("ISBN distincts dans Ratings :", len(ratings_isbn))
    record_relationship('analyze_books_ratings', 'ISBN distincts dans Ratings :', len(ratings_isbn), '')
    print("ISBN présents dans les deux fichiers :", len(common_isbn))
    record_relationship('analyze_books_ratings', 'ISBN présents dans les deux fichiers :', len(common_isbn), '')

    print("\nISBN présents dans Ratings mais absents de Books :",
          len(ratings_without_book))
    record_relationship('analyze_books_ratings', '\nISBN présents dans Ratings mais absents de Books :', len(ratings_without_book), '')

    print("ISBN présents dans Books mais absents de Ratings :",
          len(books_without_rating))
    record_relationship('analyze_books_ratings', 'ISBN présents dans Books mais absents de Ratings :', len(books_without_rating), '')



def audit_isbn_format(data):

    print("\n========== AUDIT DU FORMAT DES ISBN ==========\n")

    for filename in ["Books.csv", "Ratings.csv", "BookCrossingThemes.csv"]:

        df = data[filename]

        isbn = df["ISBN"].astype("string")

        # ISBN contenant des lettres minuscules
        lowercase = isbn.str.contains(r"[a-z]", na=False).sum()

        # ISBN avec des espaces au début ou à la fin
        spaces = (isbn != isbn.str.strip()).sum()

        # ISBN avec un X minuscule
        lowercase_x = isbn.str.contains(r"x", na=False).sum()

        print(f"\n{filename}")
        print("ISBN contenant des minuscules :", lowercase)
        record_relationship('audit_isbn_format', 'ISBN contenant des minuscules :', lowercase, '')
        print("ISBN avec espaces extérieurs :", spaces)
        record_relationship('audit_isbn_format', 'ISBN avec espaces extérieurs :', spaces, '')
        print("ISBN contenant un x minuscule :", lowercase_x)
        record_relationship('audit_isbn_format', 'ISBN contenant un x minuscule :', lowercase_x, '')

        if lowercase > 0:
            print("\nExemples d'ISBN avec minuscules :")
            print(isbn[isbn.str.contains(r"[a-z]", na=False)].head(5).to_list())





def compare_isbn_matches(data):

    print("\n========== CORRESPONDANCE DES ISBN ==========")

    books = data["Books.csv"].copy()
    ratings = data["Ratings.csv"].copy()

    # Normalisation des ISBN
    for df in [books, ratings]:
        df["ISBN_string"] = df["ISBN"].astype("string")
        df["ISBN_normalized"] = (
            df["ISBN_string"].str.strip().str.upper()
        )

    # Ensembles des ISBN bruts
    books_raw = set(books["ISBN_string"].dropna())
    ratings_raw = set(ratings["ISBN_string"].dropna())

    common_raw = books_raw & ratings_raw

    # Ensembles des ISBN normalisés
    books_norm = set(books["ISBN_normalized"].dropna())
    ratings_norm = set(ratings["ISBN_normalized"].dropna())

    common_norm = books_norm & ratings_norm

    # Normalisation des correspondances brutes
    common_raw_normalized = {
        isbn.strip().upper()
        for isbn in common_raw
    }

    # Vérification des correspondances réellement perdues
    lost_matches = common_raw_normalized - common_norm

    # Correspondances supplémentaires après normalisation
    additional_matches = common_norm - common_raw_normalized

    print("ISBN distincts dans Books :", len(books_raw))
    record_relationship('compare_isbn_matches', 'ISBN distincts dans Books :', len(books_raw), '')
    print("ISBN distincts dans Ratings :", len(ratings_raw))
    record_relationship('compare_isbn_matches', 'ISBN distincts dans Ratings :', len(ratings_raw), '')

    print("\nAvant normalisation :")
    print("ISBN communs :", len(common_raw))
    record_relationship('compare_isbn_matches', 'ISBN communs :', len(common_raw), '')

    print("\nAprès normalisation :")
    print("ISBN communs :", len(common_norm))
    record_relationship('compare_isbn_matches', 'ISBN communs :', len(common_norm), '')

    print("\nCorrespondances réellement perdues :", len(lost_matches))
    record_relationship('compare_isbn_matches', '\nCorrespondances réellement perdues :', len(lost_matches), '')
    print("Correspondances supplémentaires :", len(additional_matches))
    record_relationship('compare_isbn_matches', 'Correspondances supplémentaires :', len(additional_matches), '')

    # Détection des collisions
    books_collisions = (
        books.groupby("ISBN_normalized")["ISBN_string"].nunique()
    )

    ratings_collisions = (
        ratings.groupby("ISBN_normalized")["ISBN_string"].nunique()
    )

    print("\n========== COLLISIONS ==========")

    print(
        "Dans Books :",
        (books_collisions > 1).sum()
    )
    record_relationship('compare_isbn_matches', 'Dans Books :', (books_collisions > 1).sum(), '')

    print(
        "Dans Ratings :",
        (ratings_collisions > 1).sum()
    )
    record_relationship('compare_isbn_matches', 'Dans Ratings :', (ratings_collisions > 1).sum(), '')

    # Quelques exemples de collisions
    print("\nExemples de collisions dans Books :")

    collision_isbns = books_collisions[
        books_collisions > 1
        ].index

    for isbn in list(collision_isbns)[:10]:
        variantes = (
            books.loc[
                books["ISBN_normalized"] == isbn,
                "ISBN_string"
            ]
            .unique()
            .tolist()
        )

        print(f"{isbn} : {variantes}")



def analyze_users_ratings(data):

    users = data["Users.csv"]
    ratings = data["Ratings.csv"]

    # Ensembles des identifiants utilisateurs
    users_ids = set(users["User-ID"].dropna())
    ratings_ids = set(ratings["User-ID"].dropna())

    # Comparaison des identifiants
    common_users = users_ids & ratings_ids
    users_without_ratings = users_ids - ratings_ids
    ratings_without_users = ratings_ids - users_ids

    print("\n========== RELATION USERS / RATINGS ==========\n")

    print("Utilisateurs distincts dans Users :", len(users_ids))
    record_relationship('analyze_users_ratings', 'Utilisateurs distincts dans Users :', len(users_ids), '')
    print("Utilisateurs distincts dans Ratings :", len(ratings_ids))
    record_relationship('analyze_users_ratings', 'Utilisateurs distincts dans Ratings :', len(ratings_ids), '')
    print("Utilisateurs présents dans les deux fichiers :", len(common_users))
    record_relationship('analyze_users_ratings', 'Utilisateurs présents dans les deux fichiers :', len(common_users), '')

    print("\nUtilisateurs dans Users sans rating :",
          len(users_without_ratings))
    record_relationship('analyze_users_ratings', '\nUtilisateurs dans Users sans rating :', len(users_without_ratings), '')

    print("Utilisateurs dans Ratings absents de Users :",
          len(ratings_without_users))
    record_relationship('analyze_users_ratings', 'Utilisateurs dans Ratings absents de Users :', len(ratings_without_users), '')

    # Nombre de ratings par utilisateur
    ratings_per_user = ratings.groupby("User-ID").size()

    print("\n========== ACTIVITÉ DES UTILISATEURS ==========\n")

    print("Nombre moyen de ratings par utilisateur :",
          round(ratings_per_user.mean(), 2))
    record_relationship('analyze_users_ratings', 'Nombre moyen de ratings par utilisateur :', round(ratings_per_user.mean(), 2), '')

    print("Médiane :", ratings_per_user.median())
    record_relationship('analyze_users_ratings', 'Médiane :', ratings_per_user.median(), '')
    print("Minimum :", ratings_per_user.min())
    record_relationship('analyze_users_ratings', 'Minimum :', ratings_per_user.min(), '')
    print("Maximum :", ratings_per_user.max())
    record_relationship('analyze_users_ratings', 'Maximum :', ratings_per_user.max(), '')


def analyze_ratings_without_books(data):

    books = data["Books.csv"]
    ratings = data["Ratings.csv"]
    themes = data["BookCrossingThemes.csv"]

    # Normalisation des ISBN pour éviter les différences de casse
    books_isbn = set(
        books["ISBN"].dropna().str.strip().str.upper()
    )

    ratings_isbn = set(
        ratings["ISBN"].dropna().str.strip().str.upper()
    )

    themes_isbn = set(
        themes["ISBN"].dropna().str.strip().str.upper()
    )

    # ISBN présents dans les évaluations mais absents de Books
    ratings_without_books = ratings_isbn - books_isbn
    themes_without_books = themes_isbn - books_isbn

    print("\n========== ÉVALUATIONS SANS LIVRE CORRESPONDANT ==========\n")

    print("Ratings.csv :")
    print("ISBN distincts évalués :", len(ratings_isbn))
    record_relationship('analyze_ratings_without_books', 'ISBN distincts évalués :', len(ratings_isbn), '')
    print("ISBN absents de Books :", len(ratings_without_books))
    record_relationship('analyze_ratings_without_books', 'ISBN absents de Books :', len(ratings_without_books), '')

    print("\nBookCrossingThemes.csv :")
    print("ISBN distincts :", len(themes_isbn))
    record_relationship('analyze_ratings_without_books', 'ISBN distincts :', len(themes_isbn), '')
    print("ISBN absents de Books :", len(themes_without_books))
    record_relationship('analyze_ratings_without_books', 'ISBN absents de Books :', len(themes_without_books), '')


def inspect_unmatched_themes_isbn(data):

    books = data["Books.csv"]
    themes = data["BookCrossingThemes.csv"]

    books_isbn = set(
        books["ISBN"].dropna().str.strip().str.upper()
    )

    themes_isbn = (
        themes["ISBN"]
        .dropna()
        .str.strip()
        .str.upper()
    )

    unmatched = themes_isbn[~themes_isbn.isin(books_isbn)]

    print("\n========== EXEMPLES D'ISBN NON CORRESPONDANTS ==========\n")

    print("Nombre d'ISBN distincts absents :", unmatched.nunique())
    record_relationship('inspect_unmatched_themes_isbn', "Nombre d'ISBN distincts absents :", unmatched.nunique(), '')

    print("\n20 premiers exemples :")
    print(unmatched.drop_duplicates().head(20).to_string(index=False))


def test_themes_isbn_with_leading_zero(data):

    books = data["Books.csv"]
    themes = data["BookCrossingThemes.csv"]

    books_isbn = set(
        books["ISBN"].dropna().str.strip().str.upper()
    )

    themes_isbn = set(
        themes["ISBN"].dropna().str.strip().str.upper()
    )

    # Sélection des ISBN de 9 chiffres distincts
    nine_digits = {
        isbn for isbn in themes_isbn
        if isbn.isdigit() and len(isbn) == 9
    }

    # Ajout expérimental du zéro initial
    corrected_isbn = {
        "0" + isbn for isbn in nine_digits
    }

    # Recherche des correspondances dans Books
    matches = corrected_isbn & books_isbn

    print("\n========== TEST ISBN AVEC ZÉRO INITIAL ==========\n")

    print("ISBN de 9 chiffres distincts :", len(nine_digits))
    record_relationship('test_themes_isbn_with_leading_zero', 'ISBN de 9 chiffres distincts :', len(nine_digits), '')
    print("ISBN testés après ajout du zéro :", len(corrected_isbn))
    record_relationship('test_themes_isbn_with_leading_zero', 'ISBN testés après ajout du zéro :', len(corrected_isbn), '')
    print("Correspondances trouvées dans Books :", len(matches))
    record_relationship('test_themes_isbn_with_leading_zero', 'Correspondances trouvées dans Books :', len(matches), '')
    print("Absents de Books après correction :", len(corrected_isbn - books_isbn))
    record_relationship('test_themes_isbn_with_leading_zero', 'Absents de Books après correction :', len(corrected_isbn - books_isbn), '')



def validate_themes_matches(data):

    books = data["Books.csv"]
    themes = data["BookCrossingThemes.csv"]

    # Préparation des ISBN du catalogue principal
    books_copy = books.copy()
    themes_copy = themes.copy()

    books_copy["ISBN_normalized"] = (
        books_copy["ISBN"].str.strip().str.upper()
    )

    themes_copy["ISBN_normalized"] = (
        themes_copy["ISBN"].str.strip().str.upper()
    )

    # Sélection des ISBN de 9 chiffres dans Themes
    themes_copy = themes_copy[
        themes_copy["ISBN_normalized"].str.fullmatch(
            r"[0-9]{9}", na=False
        )
    ].copy()

    # Ajout expérimental du zéro initial
    themes_copy["ISBN_corrected"] = (
        "0" + themes_copy["ISBN_normalized"]
    )

    # Conservation d'une seule ligne par ISBN corrigé
    themes_copy = themes_copy.drop_duplicates(
        subset="ISBN_corrected"
    )

    # Préparation du catalogue Books
    books_copy = books_copy.drop_duplicates(
        subset="ISBN_normalized"
    )

    # Rapprochement des deux sources
    merged = themes_copy.merge(
        books_copy,
        left_on="ISBN_corrected",
        right_on="ISBN_normalized",
        suffixes=("_themes", "_books"),
        how="inner"
    )

    # Normalisation des titres et auteurs pour comparaison
    for column in ["Book-Title", "Book-Author"]:
        merged[f"{column}_themes_norm"] = (
            merged[f"{column}_themes"]
            .fillna("")
            .str.strip()
            .str.lower()
        )

        merged[f"{column}_books_norm"] = (
            merged[f"{column}_books"]
            .fillna("")
            .str.strip()
            .str.lower()
        )

    # Comparaison
    title_match = (
        merged["Book-Title_themes_norm"]
        == merged["Book-Title_books_norm"]
    )

    author_match = (
        merged["Book-Author_themes_norm"]
        == merged["Book-Author_books_norm"]
    )

    print("\n========== VALIDATION DES CORRESPONDANCES ==========\n")

    print("ISBN rapprochés :", len(merged))
    record_relationship('validate_themes_matches', 'ISBN rapprochés :', len(merged), '')
    print("Titres identiques :", title_match.sum())
    record_relationship('validate_themes_matches', 'Titres identiques :', title_match.sum(), '')
    print("Auteurs identiques :", author_match.sum())
    record_relationship('validate_themes_matches', 'Auteurs identiques :', author_match.sum(), '')
    print("Titres et auteurs identiques :",
          (title_match & author_match).sum())
    record_relationship('validate_themes_matches', 'Titres et auteurs identiques :', (title_match & author_match).sum(), '')

    print("\nExemples de différences :")

    differences = merged[~(title_match & author_match)]

    print(
        differences[
            [
                "ISBN_corrected",
                "Book-Title_themes",
                "Book-Title_books",
                "Book-Author_themes",
                "Book-Author_books"
            ]
        ].head(10).to_string(index=False)
    )


def analyze_unmatched_themes_isbn(data):

    books = data["Books.csv"]
    themes = data["BookCrossingThemes.csv"]

    books_isbn = set(
        books["ISBN"].dropna().str.strip().str.upper()
    )

    themes_isbn = set(
        themes["ISBN"].dropna().str.strip().str.upper()
    )

    # ISBN de 9 chiffres déjà corrigés et validés
    nine_digits = {
        isbn for isbn in themes_isbn
        if isbn.isdigit() and len(isbn) == 9
    }

    corrected_isbn = {"0" + isbn for isbn in nine_digits}

    # Correspondances initiales
    initial_matches = themes_isbn & books_isbn

    # ISBN de 9 chiffres dont la correction correspond à Books
    matched_nine_digits = {
        isbn for isbn in nine_digits
        if "0" + isbn in books_isbn
    }

    # Ensemble des ISBN originaux effectivement rapprochés
    validated_matches = initial_matches | matched_nine_digits

    # ISBN restant sans correspondance
    unmatched = themes_isbn - validated_matches

    print("\n========== ISBN THEMES NON RAPPROCHÉS ==========\n")

    print("ISBN distincts non rapprochés :", len(unmatched))
    record_relationship('analyze_unmatched_themes_isbn', 'ISBN distincts non rapprochés :', len(unmatched), '')

    lengths = pd.Series(
        [len(isbn) for isbn in unmatched]
    )

    print("\nRépartition par longueur :")
    print(lengths.value_counts().sort_index())
    for indicator, value in lengths.value_counts().sort_index().items():
        record_relationship('analyze_unmatched_themes_isbn', str(indicator), value)

    print("\nExemples d'ISBN non rapprochés :")
    # for isbn in sorted(unmatched)[:30]:
    for isbn in sorted(unmatched, key=lambda x: (len(x), x))[:24]:
        print(isbn)


def test_short_themes_isbn(data):

    books = data["Books.csv"]
    themes = data["BookCrossingThemes.csv"]

    books_isbn = set(
        books["ISBN"].dropna().str.strip().str.upper()
    )

    themes_isbn = set(
        themes["ISBN"].dropna().str.strip().str.upper()
    )

    # Identifiants de 7 et 8 chiffres non rapprochés
    unmatched = {
        isbn for isbn in themes_isbn
        if isbn.isdigit()
        and len(isbn) in [7, 8]
        and isbn not in books_isbn
    }

    print("\n========== TEST DES ISBN COURTS ==========\n")

    for length in [7, 8]:

        candidates = {
            isbn for isbn in unmatched
            if len(isbn) == length
        }

        print(f"\nISBN de {length} chiffres :", len(candidates))
        record_relationship('test_short_themes_isbn', f'\nISBN de {length} chiffres :', len(candidates), '')

        for zeros in range(1, 4):

            corrected = {
                "0" * zeros + isbn
                for isbn in candidates
            }

            matches = corrected & books_isbn

            print(
                f"Correspondances après ajout de {zeros} zéro(s) :",
                len(matches)
            )
            record_relationship('test_short_themes_isbn', f'Correspondances après ajout de {zeros} zéro(s) :', len(matches), '')


def validate_short_themes_matches(data):

    books = data["Books.csv"].copy()
    themes = data["BookCrossingThemes.csv"].copy()

    # Normalisation des ISBN
    books["ISBN_normalized"] = (
        books["ISBN"].str.strip().str.upper()
    )

    themes["ISBN_normalized"] = (
        themes["ISBN"].str.strip().str.upper()
    )

    # Conservation des ISBN de 7 et 8 chiffres
    themes = themes[
        themes["ISBN_normalized"].str.fullmatch(
            r"[0-9]{7,8}", na=False
        )
    ].copy()

    # Ajout des zéros initiaux jusqu'à 10 caractères
    themes["ISBN_corrected"] = (
        themes["ISBN_normalized"].str.zfill(10)
    )

    # Une ligne par ISBN
    themes = themes.drop_duplicates(
        subset="ISBN_corrected"
    )

    books = books.drop_duplicates(
        subset="ISBN_normalized"
    )

    # Rapprochement
    merged = themes.merge(
        books,
        left_on="ISBN_corrected",
        right_on="ISBN_normalized",
        suffixes=("_themes", "_books"),
        how="inner"
    )

    # Comparaison des titres et auteurs
    for column in ["Book-Title", "Book-Author"]:

        merged[f"{column}_themes_norm"] = (
            merged[f"{column}_themes"]
            .fillna("")
            .str.strip()
            .str.lower()
        )

        merged[f"{column}_books_norm"] = (
            merged[f"{column}_books"]
            .fillna("")
            .str.strip()
            .str.lower()
        )

    title_match = (
        merged["Book-Title_themes_norm"]
        == merged["Book-Title_books_norm"]
    )

    author_match = (
        merged["Book-Author_themes_norm"]
        == merged["Book-Author_books_norm"]
    )

    print("\n========== VALIDATION DES ISBN COURTS ==========\n")

    print("ISBN rapprochés :", len(merged))
    record_relationship('validate_short_themes_matches', 'ISBN rapprochés :', len(merged), '')
    print("Titres identiques :", title_match.sum())
    record_relationship('validate_short_themes_matches', 'Titres identiques :', title_match.sum(), '')
    print("Auteurs identiques :", author_match.sum())
    record_relationship('validate_short_themes_matches', 'Auteurs identiques :', author_match.sum(), '')
    print(
        "Titres et auteurs identiques :",
        (title_match & author_match).sum()
    )
    record_relationship('validate_short_themes_matches', 'Titres et auteurs identiques :', (title_match & author_match).sum(), '')

    differences = merged[~(title_match & author_match)]

    print("\nExemples de différences :")

    print(
        differences[
            [
                "ISBN_corrected",
                "Book-Title_themes",
                "Book-Title_books",
                "Book-Author_themes",
                "Book-Author_books"
            ]
        ].head(10).to_string(index=False)
    )


def validate_initial_themes_matches(data):

    books = data["Books.csv"].copy()
    themes = data["BookCrossingThemes.csv"].copy()

    # Normalisation des ISBN
    books["ISBN_normalized"] = (
        books["ISBN"].str.strip().str.upper()
    )

    themes["ISBN_normalized"] = (
        themes["ISBN"].str.strip().str.upper()
    )

    # Sélection des ISBN présents dans les deux fichiers
    common_isbn = (
        set(books["ISBN_normalized"].dropna())
        & set(themes["ISBN_normalized"].dropna())
    )

    # Conservation des correspondances initiales
    themes = themes[
        themes["ISBN_normalized"].isin(common_isbn)
    ].copy()

    books = books[
        books["ISBN_normalized"].isin(common_isbn)
    ].copy()

    # Une ligne par ISBN
    themes = themes.drop_duplicates(
        subset="ISBN_normalized"
    )

    books = books.drop_duplicates(
        subset="ISBN_normalized"
    )

    # Rapprochement
    merged = themes.merge(
        books,
        on="ISBN_normalized",
        suffixes=("_themes", "_books"),
        how="inner"
    )

    # Normalisation des titres et auteurs
    for column in ["Book-Title", "Book-Author"]:

        merged[f"{column}_themes_norm"] = (
            merged[f"{column}_themes"]
            .fillna("")
            .str.strip()
            .str.lower()
        )

        merged[f"{column}_books_norm"] = (
            merged[f"{column}_books"]
            .fillna("")
            .str.strip()
            .str.lower()
        )

    title_match = (
        merged["Book-Title_themes_norm"]
        == merged["Book-Title_books_norm"]
    )

    author_match = (
        merged["Book-Author_themes_norm"]
        == merged["Book-Author_books_norm"]
    )

    print("\n========== VALIDATION DES ISBN INITIAUX ==========\n")

    print("ISBN rapprochés :", len(merged))
    record_relationship('validate_initial_themes_matches', 'ISBN rapprochés :', len(merged), '')
    print("Titres identiques :", title_match.sum())
    record_relationship('validate_initial_themes_matches', 'Titres identiques :', title_match.sum(), '')
    print("Auteurs identiques :", author_match.sum())
    record_relationship('validate_initial_themes_matches', 'Auteurs identiques :', author_match.sum(), '')
    print(
        "Titres et auteurs identiques :",
        (title_match & author_match).sum()
    )
    record_relationship('validate_initial_themes_matches', 'Titres et auteurs identiques :', (title_match & author_match).sum(), '')

    differences = merged[~(title_match & author_match)]

    print("\nExemples de différences :")

    print(
        differences[
            [
                "ISBN_normalized",
                "Book-Title_themes",
                "Book-Title_books",
                "Book-Author_themes",
                "Book-Author_books"
            ]
        ].head(10).to_string(index=False)
    )


def analyze_themes_row_matches(data):

    books = data["Books.csv"]
    themes = data["BookCrossingThemes.csv"]

    # ISBN du catalogue principal
    books_isbn = set(
        books["ISBN"].dropna().str.strip().str.upper()
    )

    # Copie de travail des observations Themes
    themes_copy = themes.copy()

    themes_copy["ISBN_normalized"] = (
        themes_copy["ISBN"].str.strip().str.upper()
    )

    # Correction des ISBN courts déjà validés
    def correct_isbn(isbn):

        if pd.isna(isbn):
            return isbn

        isbn = isbn.strip().upper()

        if isbn.isdigit() and len(isbn) in [7, 8, 9]:
            return isbn.zfill(10)

        return isbn

    themes_copy["ISBN_corrected"] = (
        themes_copy["ISBN_normalized"].apply(correct_isbn)
    )

    # Vérification des correspondances ligne par ligne
    themes_copy["matched"] = (
        themes_copy["ISBN_corrected"].isin(books_isbn)
    )

    matched_count = themes_copy["matched"].sum()
    unmatched_count = len(themes_copy) - matched_count

    print("\n========== CORRESPONDANCES PAR LIGNE : THEMES ==========\n")

    print("Nombre total de lignes :", len(themes_copy))
    record_relationship('analyze_themes_row_matches', 'Nombre total de lignes :', len(themes_copy), '')
    print("Lignes rapprochées :", matched_count)
    record_relationship('analyze_themes_row_matches', 'Lignes rapprochées :', matched_count, '')
    print("Lignes non rapprochées :", unmatched_count)
    record_relationship('analyze_themes_row_matches', 'Lignes non rapprochées :', unmatched_count, '')

    print(
        "Taux de correspondance :",
        round(matched_count / len(themes_copy) * 100, 2),
        "%"
    )
    record_relationship('analyze_themes_row_matches', 'Taux de correspondance :', round(matched_count / len(themes_copy) * 100, 2), '%')


def analyze_ratings_coverage_by_themes(data):
    books = data["Books.csv"]
    ratings = data["Ratings.csv"]
    themes = data["BookCrossingThemes.csv"]

    # Préparer les ISBN des 5 229 livres enrichis
    themes_isbn = (
        themes["ISBN"]
        .dropna()
        .str.strip()
        .str.upper()
        .drop_duplicates()
    )

    def correct_isbn(isbn):
        if pd.isna(isbn):
            return isbn

        isbn = isbn.strip().upper()

        if isbn.isdigit() and len(isbn) in [7, 8, 9]:
            return isbn.zfill(10)

        return isbn

    themes_isbn_corrected = set(
        themes_isbn.apply(correct_isbn)
    )

    # Vérifier que ces ISBN correspondent bien à Books
    books_isbn = set(
        books["ISBN"]
        .dropna()
        .str.strip()
        .str.upper()
    )

    themes_isbn_validated = themes_isbn_corrected & books_isbn

    # Compter les lignes de Ratings concernant ces livres
    ratings_copy = ratings.copy()
    ratings_copy["ISBN_normalized"] = (
        ratings_copy["ISBN"].str.strip().str.upper()
    )

    matched_rows = ratings_copy["ISBN_normalized"].isin(
        themes_isbn_validated
    )

    matched_count = matched_rows.sum()
    unmatched_count = len(ratings_copy) - matched_count

    print("\n========== COUVERTURE DES RATINGS PAR LES THEMES ==========\n")
    print("Livres enrichis retrouvés dans Books :", len(themes_isbn_validated))
    record_relationship('analyze_ratings_coverage_by_themes', 'Livres enrichis retrouvés dans Books :', len(themes_isbn_validated), '')
    print("Nombre total de lignes Ratings :", len(ratings_copy))
    record_relationship('analyze_ratings_coverage_by_themes', 'Nombre total de lignes Ratings :', len(ratings_copy), '')
    print("Lignes Ratings concernant les livres enrichis :", matched_count)
    record_relationship('analyze_ratings_coverage_by_themes', 'Lignes Ratings concernant les livres enrichis :', matched_count, '')
    print("Lignes Ratings concernant les autres livres :", unmatched_count)
    record_relationship('analyze_ratings_coverage_by_themes', 'Lignes Ratings concernant les autres livres :', unmatched_count, '')
    print(
        "Taux de couverture des Ratings :",
        round(matched_count / len(ratings_copy) * 100, 2),
        "%"
    )
    record_relationship('analyze_ratings_coverage_by_themes', 'Taux de couverture des Ratings :', round(matched_count / len(ratings_copy) * 100, 2), '%')


def analyze_ratings_for_themes_books(data):
    ratings = data["Ratings.csv"]
    themes = data["BookCrossingThemes.csv"]

    # Reconstituer les 5 229 ISBN enrichis,
    # en appliquant les corrections déjà validées.
    themes_isbn = (
        themes["ISBN"]
        .dropna()
        .str.strip()
        .str.upper()
        .drop_duplicates()
    )

    def correct_isbn(isbn):
        if isbn.isdigit() and len(isbn) in [7, 8, 9]:
            return isbn.zfill(10)
        return isbn

    themes_isbn_corrected = set(
        themes_isbn.apply(correct_isbn)
    )

    # Normaliser les ISBN de Ratings sans leur ajouter
    # de zéros à ce stade.
    ratings_copy = ratings.copy()
    ratings_copy["ISBN_normalized"] = (
        ratings_copy["ISBN"]
        .str.strip()
        .str.upper()
    )

    # Sélectionner les interactions concernant
    # les livres enrichis.
    matched = ratings_copy[
        ratings_copy["ISBN_normalized"].isin(
            themes_isbn_corrected
        )
    ].copy()

    # Nombre de livres enrichis ayant au moins une interaction
    books_with_ratings = matched["ISBN_normalized"].nunique()

    books_without_ratings = (
        len(themes_isbn_corrected) - books_with_ratings
    )

    coverage_books = (
        books_with_ratings / len(themes_isbn_corrected) * 100
    )

    print("\n========== COUVERTURE DES LIVRES ENRICHIS ==========\n")

    print("Nombre de livres enrichis :", len(themes_isbn_corrected))
    record_relationship('analyze_ratings_for_themes_books', 'Nombre de livres enrichis :', len(themes_isbn_corrected), '')
    print("Livres avec au moins une interaction :", books_with_ratings)
    record_relationship('analyze_ratings_for_themes_books', 'Livres avec au moins une interaction :', books_with_ratings, '')
    print("Livres sans interaction :", books_without_ratings)
    record_relationship('analyze_ratings_for_themes_books', 'Livres sans interaction :', books_without_ratings, '')
    print("Taux de couverture des livres :",
          round(coverage_books, 2), "%")
    record_relationship('analyze_ratings_for_themes_books', 'Taux de couverture des livres :', round(coverage_books, 2), '%')

    matched["Book-Rating"] = pd.to_numeric(
        matched["Book-Rating"],
        errors="coerce"
    )

    notes = matched["Book-Rating"].dropna()
    notes_explicites = notes[notes > 0]

    print("\n========== RATINGS DES LIVRES ENRICHIS ==========\n")

    print("Livres enrichis dans Themes :", len(themes_isbn_corrected))
    record_relationship('analyze_ratings_for_themes_books', 'Livres enrichis dans Themes :', len(themes_isbn_corrected), '')
    print("Lignes de Ratings correspondantes :", len(matched))
    record_relationship('analyze_ratings_for_themes_books', 'Lignes de Ratings correspondantes :', len(matched), '')
    print("Livres distincts retrouvés dans Ratings :",
          matched["ISBN_normalized"].nunique())
    record_relationship('analyze_ratings_for_themes_books', 'Livres distincts retrouvés dans Ratings :', matched['ISBN_normalized'].nunique(), '')

    print("\n========== STATISTIQUES DES NOTES ==========\n")

    print("Note minimale (avec les 0) :", notes.min())
    record_relationship('analyze_ratings_for_themes_books', 'Note minimale (avec les 0) :', notes.min(), '')
    print("Note minimale explicite (hors 0) :",
          notes_explicites.min())
    record_relationship('analyze_ratings_for_themes_books', 'Note minimale explicite (hors 0) :', notes_explicites.min(), '')
    print("Note maximale :", notes.max())
    record_relationship('analyze_ratings_for_themes_books', 'Note maximale :', notes.max(), '')
    print("Moyenne :", round(notes.mean(), 2))
    record_relationship('analyze_ratings_for_themes_books', 'Moyenne :', round(notes.mean(), 2), '')
    print("Médiane :", notes.median())
    record_relationship('analyze_ratings_for_themes_books', 'Médiane :', notes.median(), '')

    print("\n========== RÉPARTITION DES NOTES ==========\n")
    print(notes.value_counts().sort_index())
    for indicator, value in notes.value_counts().sort_index().items():
        record_relationship('analyze_ratings_for_themes_books', str(indicator), value)


def analyze_books_without_ratings(data):
    books = data["Books.csv"]
    ratings = data["Ratings.csv"]

    # Normalisation des ISBN de Books
    books_isbn = set(
        books["ISBN"]
        .dropna()
        .str.strip()
        .str.upper()
    )

    # Normalisation des ISBN de Ratings
    ratings_isbn = (
        ratings["ISBN"]
        .dropna()
        .str.strip()
        .str.upper()
    )

    # ISBN distincts présents dans Ratings
    ratings_isbn_set = set(ratings_isbn)

    # Livres présents dans Books et dans Ratings
    books_with_ratings = books_isbn & ratings_isbn_set

    # Livres de Books absents de Ratings
    books_without_ratings = books_isbn - ratings_isbn_set

    total_books = len(books_isbn)
    total_with_ratings = len(books_with_ratings)
    total_without_ratings = len(books_without_ratings)

    print("\n========== LIVRES SANS INTERACTION ==========\n")

    print("Nombre total de livres dans Books :", total_books)
    record_relationship('analyze_books_without_ratings', 'Nombre total de livres dans Books :', total_books, '')
    print("Livres avec au moins une interaction :", total_with_ratings)
    record_relationship('analyze_books_without_ratings', 'Livres avec au moins une interaction :', total_with_ratings, '')
    print("Livres sans aucune interaction :", total_without_ratings)
    record_relationship('analyze_books_without_ratings', 'Livres sans aucune interaction :', total_without_ratings, '')

    print(
        "Taux de couverture des livres :",
        round(total_with_ratings / total_books * 100, 2),
        "%"
    )
    record_relationship('analyze_books_without_ratings', 'Taux de couverture des livres :', round(total_with_ratings / total_books * 100, 2), '%')

    print(
        "Taux de livres sans interaction :",
        round(total_without_ratings / total_books * 100, 2),
        "%"
    )
    record_relationship('analyze_books_without_ratings', 'Taux de livres sans interaction :', round(total_without_ratings / total_books * 100, 2), '%')


def analyze_many_to_many_relationships(data):
    ratings = data["Ratings.csv"]

    # Nombre de livres distincts par utilisateur
    books_per_user = ratings.groupby("User-ID")["ISBN"].nunique()

    # Nombre d'utilisateurs distincts par livre
    users_per_book = ratings.groupby("ISBN")["User-ID"].nunique()

    print("\n========== RELATIONS UTILISATEURS / LIVRES ==========\n")

    print("Utilisateurs actifs :", len(books_per_user))
    record_relationship('analyze_many_to_many_relationships', 'Utilisateurs actifs :', len(books_per_user), '')
    print("Livres évalués :", len(users_per_book))
    record_relationship('analyze_many_to_many_relationships', 'Livres évalués :', len(users_per_book), '')

    print("\n--- Plusieurs livres par utilisateur ---")
    print("Utilisateurs ayant évalué plusieurs livres :",
          (books_per_user > 1).sum())
    record_relationship('analyze_many_to_many_relationships', 'Utilisateurs ayant évalué plusieurs livres :', (books_per_user > 1).sum(), '')
    print("Nombre moyen de livres par utilisateur :",
          round(books_per_user.mean(), 2))
    record_relationship('analyze_many_to_many_relationships', 'Nombre moyen de livres par utilisateur :', round(books_per_user.mean(), 2), '')
    print("Maximum de livres évalués par un utilisateur :",
          books_per_user.max())
    record_relationship('analyze_many_to_many_relationships', 'Maximum de livres évalués par un utilisateur :', books_per_user.max(), '')

    print("\n--- Plusieurs utilisateurs par livre ---")
    print("Livres évalués par plusieurs utilisateurs :",
          (users_per_book > 1).sum())
    record_relationship('analyze_many_to_many_relationships', 'Livres évalués par plusieurs utilisateurs :', (users_per_book > 1).sum(), '')
    print("Nombre moyen d'utilisateurs par livre :",
          round(users_per_book.mean(), 2))
    record_relationship('analyze_many_to_many_relationships', "Nombre moyen d'utilisateurs par livre :", round(users_per_book.mean(), 2), '')
    print("Maximum d'utilisateurs pour un livre :",
          users_per_book.max())
    record_relationship('analyze_many_to_many_relationships', "Maximum d'utilisateurs pour un livre :", users_per_book.max(), '')


def analyze_themes_observations_per_book(data):
    themes = data["BookCrossingThemes.csv"]

    observations_per_book = (
        themes.groupby("ISBN")["User-ID"].count()
    )

    print("\n========== OBSERVATIONS PAR LIVRE : THEMES ==========\n")

    print("Nombre de livres distincts :",
          observations_per_book.count())
    record_relationship('analyze_themes_observations_per_book', 'Nombre de livres distincts :', observations_per_book.count(), '')

    print("Nombre total d'observations :",
          observations_per_book.sum())
    record_relationship('analyze_themes_observations_per_book', "Nombre total d'observations :", observations_per_book.sum(), '')

    print("Nombre moyen d'observations par livre :",
          round(observations_per_book.mean(), 2))
    record_relationship('analyze_themes_observations_per_book', "Nombre moyen d'observations par livre :", round(observations_per_book.mean(), 2), '')

    print("Nombre médian d'observations par livre :",
          observations_per_book.median())
    record_relationship('analyze_themes_observations_per_book', "Nombre médian d'observations par livre :", observations_per_book.median(), '')

    print("Minimum d'observations par livre :",
          observations_per_book.min())
    record_relationship('analyze_themes_observations_per_book', "Minimum d'observations par livre :", observations_per_book.min(), '')

    print("Maximum d'observations par livre :",
          observations_per_book.max())
    record_relationship('analyze_themes_observations_per_book', "Maximum d'observations par livre :", observations_per_book.max(), '')

    print("\nRépartition du nombre d'observations par livre :")
    print(observations_per_book.describe())
    for indicator, value in observations_per_book.describe().items():
        record_relationship('analyze_themes_observations_per_book', str(indicator), value)


def run_relationships(data):
    RESULTS.clear()
    # Contrôles de référence : aucune modification des fichiers sources.
    audit_isbn_format(data)
    analyze_books_ratings(data)
    compare_isbn_matches(data)
    analyze_users_ratings(data)
    analyze_ratings_without_books(data)
    analyze_books_without_ratings(data)
    analyze_many_to_many_relationships(data)
    analyze_themes_row_matches(data)
    analyze_ratings_coverage_by_themes(data)
    analyze_ratings_for_themes_books(data)
    analyze_themes_observations_per_book(data)

    # Investigations ISBN conservées pour vérification ponctuelle :
    # inspect_unmatched_themes_isbn(data)
    # test_themes_isbn_with_leading_zero(data)
    # validate_themes_matches(data)
    # analyze_unmatched_themes_isbn(data)
    # test_short_themes_isbn(data)
    # validate_short_themes_matches(data)
    # validate_initial_themes_matches(data)


if __name__ == "__main__":
    data = load_data()
    run_relationships(data)
    export_relationships()
