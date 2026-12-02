import sys
from pathlib import Path
import pandas as pd
from datetime import datetime

# Permettre l'importation depuis le dossier common
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from common.config import DATA_DIR, AUDIT_DIR, ENCODING, SEPARATORS


RESULTS = []

def record(filename, category, **metrics):
    for indicator, value in metrics.items():
        RESULTS.append({"Fichier": filename, "Categorie": category,
                        "Indicateur": indicator, "Valeur": value})

def distribution(filename, category, values):
    for value, count in values.items():
        record(filename, category, **{str(value): count})

def export_validity(output_dir=None):
    if output_dir is None:
        output_dir = AUDIT_DIR / "exports" / datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    output_file = output_dir / "validity.csv"
    pd.DataFrame(RESULTS, columns=["Fichier", "Categorie", "Indicateur", "Valeur"]).to_csv(
        output_file, index=False, sep=";", encoding="utf-8-sig", decimal=",")
    print(f"\n[OK] Export CSV : {output_file}")
    return output_file


def inspect_publication_years():

    filepath = DATA_DIR / "Books.csv"

    df = pd.read_csv(
        filepath,
        encoding=ENCODING,
        sep=SEPARATORS["Books.csv"],
        low_memory=False
    )

    print("\n========== ANNÉES DE PUBLICATION ==========\n")

    print("Type de données :")
    print(df["Year-Of-Publication"].dtype)

    print("\nValeurs les plus fréquentes :")
    print(df["Year-Of-Publication"].value_counts().head(20))

    print("\nValeurs non numériques :")
    years = pd.to_numeric(
        df["Year-Of-Publication"],
        errors="coerce"
    )

    invalid_years = df.loc[
        years.isna(),
        "Year-Of-Publication"
    ]

    print(invalid_years.value_counts())

    print("\nAnnées égales à 0 :")
    print((years == 0).sum())

    print("\nAnnées antérieures à 1900 :")
    print(((years > 0) & (years < 1900)).sum())

    # La collecte Book-Crossing date de 2004. Une date ultérieure
    # est suspecte, mais ne doit pas être corrigée automatiquement.
    print("\nAnnées postérieures à la collecte (2004) :")
    print((years > 2004).sum())

    print("\nAnnées comprises entre 2005 et 2026 :")
    print(((years > 2004) & (years <= 2026)).sum())

    print("\nRépartition des années postérieures à 2004 :")
    print(years[years > 2004].value_counts().sort_index())

    print("\nAnnées postérieures à 2026 :")
    print((years > 2026).sum())

    print("\nAnnée minimale :", years.min())
    print("Année maximale :", years.max())

    print("\nAnnées comprises entre 1 et 1899 :")
    print(
        df.loc[
            (years > 0) & (years < 1900),
            ["ISBN", "Book-Title", "Book-Author", "Year-Of-Publication"]
        ].head(20).to_string(index=False)
    )



    # Examiner les Lignes contenant une année non numérique
    print("\nLignes complètes contenant une année non numérique :")

    print(
        df.loc[years.isna()].to_string(index=False)
    )

    # Examiner les Lignes avec une année supérieure à 2026
    print("\nLignes avec une année supérieure à 2026 :")

    print(
        df.loc[years > 2026].to_string(index=False)
    )

    print("\nRépartition des années supérieures à 2026 :")
    print(
        df.loc[
            years > 2026,
            ["ISBN", "Book-Title", "Book-Author", "Year-Of-Publication"]
        ][["Year-Of-Publication"]].value_counts()
    )



    record("Books.csv", "Publication", non_numeriques=years.isna().sum(), zeros=(years == 0).sum(), avant_1900=((years > 0) & (years < 1900)).sum(), apres_2004=(years > 2004).sum(), de_2005_a_2026=((years > 2004) & (years <= 2026)).sum(), apres_2026=(years > 2026).sum(), minimum=years.min(), maximum=years.max())
    distribution("Books.csv", "Annees apres 2004", years[years > 2004].value_counts().sort_index())
    distribution("Books.csv", "Annees frequentes", df["Year-Of-Publication"].value_counts().head(20))


def inspect_ages():

    filepath = DATA_DIR / "Users.csv"

    df = pd.read_csv(
        filepath,
        encoding=ENCODING,
        sep=SEPARATORS["Users.csv"],
        low_memory=False
    )

    ages = pd.to_numeric(df["Age"], errors="coerce")

    print("\n========== CONTRÔLE DES ÂGES ==========\n")

    print("Âge minimum :", ages.min())
    print("Âge maximum :", ages.max())

    print("\nNombre d'âges égaux à 0 :", (ages == 0).sum())
    print("Nombre d'âges négatifs :", (ages < 0).sum())
    print("Nombre d'âges supérieurs à 100 :", (ages > 100).sum())

    print("\nRépartition des âges les plus fréquents :")
    print(ages.value_counts().head(20))

    print("\nRépartition des âges supérieurs à 100 :")
    print(
        ages[ages > 100]
        .value_counts()
        .sort_index()
        # .to_string()
    )

    print("\nExemples d'utilisateurs avec un âge supérieur à 100 :")
    print(
        df.loc[
            ages > 100,
            ["User-ID", "Location", "Age"]
        ].head(20).to_string(index=False)
    )


    record("Users.csv", "Age", minimum=ages.min(), maximum=ages.max(), zeros=(ages == 0).sum(), negatifs=(ages < 0).sum(), superieurs_100=(ages > 100).sum(), manquants_ou_non_numeriques=ages.isna().sum())
    distribution("Users.csv", "Ages frequents", ages.value_counts().head(20))
    distribution("Users.csv", "Ages superieurs a 100", ages[ages > 100].value_counts().sort_index())


def inspect_ratings():

    filepath = DATA_DIR / "Ratings.csv"

    df = pd.read_csv(
        filepath,
        encoding=ENCODING,
        sep=SEPARATORS["Ratings.csv"],
        low_memory=False
    )

    ratings = pd.to_numeric(
        df["Book-Rating"],
        errors="coerce"
    )

    print("\n========== CONTRÔLE DES NOTES ==========\n")

    print("Note minimum :", ratings.min())
    print("Note maximum :", ratings.max())

    print("\nNotes égales à 0 :", (ratings == 0).sum())
    print("Notes négatives :", (ratings < 0).sum())
    print("Notes supérieures à 10 :", (ratings > 10).sum())

    print("\nRépartition des notes :")
    print(ratings.value_counts().sort_index().to_string())


    record("Ratings.csv", "Notes", minimum=ratings.min(), maximum=ratings.max(), zeros=(ratings == 0).sum(), negatives=(ratings < 0).sum(), superieures_10=(ratings > 10).sum(), manquantes_ou_non_numeriques=ratings.isna().sum())
    distribution("Ratings.csv", "Repartition notes", ratings.value_counts().sort_index())


def inspect_isbn():

    filepath = DATA_DIR / "Books.csv"

    df = pd.read_csv(
        filepath,
        encoding=ENCODING,
        sep=SEPARATORS["Books.csv"],
        low_memory=False,
        dtype={"ISBN": str}
    )

    isbn = df["ISBN"].str.strip()

    print("\n========== CONTRÔLE DES ISBN ==========\n")

    print("ISBN manquants :", isbn.isna().sum())

    print("\nLongueur des ISBN :")
    print(isbn.str.len().value_counts().sort_index())

    print("\nExemples d'ISBN par longueur :")

    for length in sorted(isbn.str.len().dropna().unique()):
        print(f"\nLongueur {length} :")
        print(isbn[isbn.str.len() == length].head(5).to_list())

    print("\nLignes contenant un ISBN de longueur différente de 10 :")

    print(
        df.loc[
            isbn.str.len() != 10,
            ["ISBN", "Book-Title", "Book-Author", "Year-Of-Publication", "Publisher"]
        ].to_string(index=False)
    )

    print("\nClassification des identifiants :")

    isbn_clean = isbn.str.strip()

    # ISBN-10 : 9 chiffres suivis d'un chiffre ou de X/x
    isbn10 = isbn_clean.str.fullmatch(r"[0-9]{9}[0-9Xx]", na=False)

    # Identifiants alphanumériques de 10 caractères
    alphanumeric = isbn_clean.str.fullmatch(r"[A-Za-z0-9]{10}", na=False)

    # Identifiants contenant des caractères inattendus
    atypical = ~(isbn10 | alphanumeric)

    print("ISBN-10 correctement formatés :", isbn10.sum())
    print("Identifiants alphanumériques :", (alphanumeric & ~isbn10).sum())
    print("Identifiants atypiques :", atypical.sum())

    print("\nExemples d'identifiants alphanumériques :")
    print(isbn_clean[alphanumeric & ~isbn10].head(20).to_string(index=False))

    print("\nIdentifiants atypiques :")
    print(isbn_clean[atypical].to_string(index=False))

    valid_isbn10 = isbn_clean[isbn10].apply(check_isbn10)

    print("\nVérification du checksum ISBN-10 :")
    print("ISBN-10 valides :", valid_isbn10.sum())
    print("ISBN-10 invalides :", (~valid_isbn10).sum())


    # print("\nContrôle des caractères ISBN :")

    # isbn_valid_chars = isbn.str.fullmatch(
    #     r"[0-9]{9}[0-9Xx]"
    # )
    #
    # invalid_chars = df.loc[
    #     ~isbn_valid_chars,
    #     ["ISBN", "Book-Title", "Book-Author"]
    # ]
    #
    # print("Nombre d'ISBN avec caractères suspects :", len(invalid_chars))
    #
    # print("\nExemples :")
    # print(invalid_chars.head(20).to_string(index=False))


    # print("\nISBN contenant des caractères inhabituels :")
    # invalid_characters = isbn[~isbn.str.match(r"^\d{9}[\dX]$", na=False)]
    # print("Nombre :", len(invalid_characters))
    # print(invalid_characters.to_string(index=False))


    record("Books.csv", "ISBN", manquants=isbn.isna().sum(), isbn10_format=isbn10.sum(), alphanumeriques=(alphanumeric & ~isbn10).sum(), atypiques=atypical.sum(), isbn10_valides=valid_isbn10.sum(), isbn10_invalides=(~valid_isbn10).sum())
    distribution("Books.csv", "Longueurs ISBN", isbn.str.len().value_counts().sort_index())


def check_isbn10(isbn):

    isbn = isbn.upper()

    total = 0

    for position, character in enumerate(isbn):
        if character == "X" and position == 9:
            value = 10
        else:
            value = int(character)

        total += (10 - position) * value

    return total % 11 == 0



def check_isbn13(isbn):

    total = 0

    for position, character in enumerate(isbn):
        value = int(character)

        if position % 2 == 0:
            total += value
        else:
            total += value * 3

    return total % 10 == 0


def inspect_other_isbn_files(filename):

    filepath = DATA_DIR / filename

    df = pd.read_csv(
        filepath,
        encoding=ENCODING,
        sep=SEPARATORS[filename],
        low_memory=False,
        dtype={"ISBN": "string"}
    )

    isbn = df["ISBN"].str.strip()

    isbn_distincts = isbn.dropna().str.upper().drop_duplicates()
    print("Nombre d'ISBN distincts :", len(isbn_distincts))

    # Classification des identifiants
    isbn10 = isbn.str.fullmatch(r"[0-9]{9}[0-9Xx]", na=False)

    isbn13 = isbn.str.fullmatch(r"[0-9]{13}", na=False)

    alphanumeric = (
        isbn.str.fullmatch(r"[A-Za-z0-9]{10}", na=False)
        & ~isbn10
    )

    # Identifiants de 9 chiffres
    nine_digits = isbn.str.fullmatch(r"[0-9]{9}", na=False)

    nine_digits_distincts = isbn[nine_digits].drop_duplicates()

    # Vérification de l'hypothèse d'un zéro initial manquant
    padded_isbn10 = isbn[nine_digits].apply(
        lambda value: check_isbn10("0" + str(value))
    ).astype(bool)

    atypical = ~(
        isbn10 | isbn13 | alphanumeric | nine_digits
    )

    # Vérification des clés de contrôle
    valid_isbn10 = isbn[isbn10].apply(
        lambda value: check_isbn10(value.upper())
    ).astype(bool)

    valid_isbn13 = isbn[isbn13].apply(check_isbn13).astype(bool)

    print(f"\n========== CONTRÔLE ISBN : {filename} ==========\n")

    print("Nombre de lignes :", len(df))
    print("ISBN manquants :", isbn.isna().sum())

    print("\nRépartition des longueurs :")
    print(isbn.str.len().value_counts().sort_index())

    print("\nClassification :")
    print("ISBN-10 correctement formatés :", isbn10.sum())
    print("ISBN-13 correctement formatés :", isbn13.sum())
    print("Identifiants alphanumériques :", alphanumeric.sum())
    print("Identifiants de 9 chiffres :", nine_digits.sum())
    print("Identifiants atypiques :", atypical.sum())

    print("ISBN de 9 chiffres distincts :", len(nine_digits_distincts))

    print("\nVérification des clés de contrôle :")
    print("ISBN-10 valides :", valid_isbn10.sum())
    print("ISBN-10 invalides :", (~valid_isbn10).sum())
    print("ISBN-13 valides :", valid_isbn13.sum())
    print("ISBN-13 invalides :", (~valid_isbn13).sum())

    print("\nISBN de 9 chiffres pouvant être complétés par un zéro :")
    print("Nombre de candidats :", nine_digits.sum())
    print("Clés de contrôle valides après ajout du zéro :",
          padded_isbn10.sum())

    print("\nExemples d'ISBN de 9 chiffres :")
    print(isbn[nine_digits].drop_duplicates().head(20).to_string(index=False))

    print("\nExemples d'identifiants atypiques :")
    print(isbn[atypical].drop_duplicates().head(20).to_string(index=False))


    record(filename, "ISBN", lignes=len(df), distincts=len(isbn_distincts), manquants=isbn.isna().sum(), isbn10_format=isbn10.sum(), isbn13_format=isbn13.sum(), alphanumeriques=alphanumeric.sum(), neuf_chiffres=nine_digits.sum(), atypiques=atypical.sum(), neuf_chiffres_distincts=len(nine_digits_distincts), isbn10_valides=valid_isbn10.sum(), isbn10_invalides=(~valid_isbn10).sum(), isbn13_valides=valid_isbn13.sum(), isbn13_invalides=(~valid_isbn13).sum(), checksum_valide_apres_zero=padded_isbn10.sum())
    distribution(filename, "Longueurs ISBN", isbn.str.len().value_counts().sort_index())


def inspect_ratings_isbn():

    inspect_other_isbn_files("Ratings.csv")


def inspect_themes_isbn():

    inspect_other_isbn_files("BookCrossingThemes.csv")



if __name__ == "__main__":

    inspect_publication_years()
    inspect_ages()
    inspect_ratings()
    inspect_isbn()
    inspect_ratings_isbn()
    inspect_themes_isbn()
    export_validity()
