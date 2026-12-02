import sys
from datetime import datetime
from pathlib import Path
import pandas as pd

from langdetect import detect, DetectorFactory
from langdetect.lang_detect_exception import LangDetectException

DetectorFactory.seed = 0

# Permettre l'importation depuis le dossier common
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from common.config import DATA_DIR, AUDIT_DIR, ENCODING, SEPARATORS

THEMES_FILE = "BookCrossingThemes.csv"


REPORT_ROWS = []


def record(category, indicator, value, detail=""):
    REPORT_ROWS.append({"Categorie": category, "Indicateur": indicator,
                        "Detail": detail, "Valeur": value})


def distribution(category, indicator, values):
    for key, value in values.items():
        record(category, indicator, value, str(key))


def export_descriptive_analysis(output_dir=None):
    if output_dir is None:
        output_dir = AUDIT_DIR / "exports" / datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    path = output_dir / "descriptive_analysis.csv"
    pd.DataFrame(REPORT_ROWS, columns=["Categorie", "Indicateur", "Detail", "Valeur"]).to_csv(
        path, index=False, sep=";", encoding="utf-8-sig", decimal=",")
    print(f"\n[OK] Export CSV : {path}")
    return path


def load_themes():
    """Charger les données sans modifier les fichiers sources."""
    return pd.read_csv(
        DATA_DIR / THEMES_FILE,
        encoding=ENCODING,
        sep=SEPARATORS[THEMES_FILE],
        low_memory=False
    )


def analyze_themes_per_book():

    df = load_themes()

    print("\n========== ANALYSE LIVRES ET THÈMES ==========\n")

    print("Nombre total de lignes :", len(df))

    print("Nombre d'ISBN distincts :", df["ISBN"].nunique())

    print("Nombre de thèmes distincts :", df["Theme"].nunique())

    themes_per_book = (
        df.groupby("ISBN")["Theme"]
        .nunique()
    )

    record("Themes", "Lignes", len(df))
    record("Themes", "ISBN distincts", df["ISBN"].nunique())
    record("Themes", "Themes distincts", df["Theme"].nunique())
    distribution("Themes", "Nombre de themes par livre", themes_per_book.value_counts().sort_index())
    record("Themes", "Livres multithemes", (themes_per_book > 1).sum())
    record("Themes", "Maximum de themes", themes_per_book.max())
    print("\nNombre de thèmes par livre :")
    print(themes_per_book.value_counts().sort_index())

    print("\nLivres associés à plusieurs thèmes :")
    print((themes_per_book > 1).sum())

    print("\nNombre maximum de thèmes pour un livre :")
    print(themes_per_book.max())


def analyze_theme_distribution():

    df = load_themes()

    print("\n========== RÉPARTITION DES THÈMES ==========\n")

    theme_distribution = (
        df.groupby("Theme")["ISBN"]
        .nunique()
        .sort_values(ascending=False)
    )

    distribution("Themes", "Livres par theme", theme_distribution)
    distribution("Themes", "Pourcentage de livres par theme", (theme_distribution / df["ISBN"].nunique() * 100).round(2))
    print("Nombre de livres par thème :")
    print(theme_distribution.to_string())

    print("\nPourcentage de livres par thème :")
    print(
        (theme_distribution / df["ISBN"].nunique() * 100)
        .round(2)
        .to_string()
    )


def analyze_description_quality():

    df = load_themes()

    print("\n========== QUALITÉ DES DESCRIPTIONS ==========\n")

    for col in ("description", "cleaned_description"):
        record("Descriptions", "Textes vides hors NA", df[col].str.strip().eq("").sum(), col)
    for col in ("num_words", "num_chars"):
        distribution("Descriptions", col, df[col].describe())
    print("Descriptions vides :",
          df["description"].str.strip().eq("").sum())

    print("Descriptions nettoyées vides :",
          df["cleaned_description"].str.strip().eq("").sum())

    print("\nStatistiques du nombre de mots :")
    print(df["num_words"].describe())

    print("\nStatistiques du nombre de caractères :")
    print(df["num_chars"].describe())

    print("\nDescriptions les plus courtes :")
    print(
        df.nsmallest(10, "num_words")[
            ["ISBN", "Book-Title", "num_words", "description"]
        ].to_string(index=False)
    )


def compare_descriptions():

    df = load_themes()

    print("\n========== COMPARAISON DES DESCRIPTIONS ==========\n")

    # Nombre de caractères
    df["raw_chars"] = df["description"].str.len()
    df["clean_chars"] = df["cleaned_description"].str.len()

    # Nombre de mots
    df["raw_words"] = df["description"].str.split().str.len()
    df["clean_words"] = df["cleaned_description"].str.split().str.len()

    for col in ("raw_chars", "clean_chars", "raw_words", "clean_words"):
        record("Comparaison descriptions", "Moyenne", round(df[col].mean(), 2), col)
    print("Moyenne des caractères :")
    print("Description brute :", round(df["raw_chars"].mean(), 2))
    print("Description nettoyée :", round(df["clean_chars"].mean(), 2))

    print("\nMoyenne des mots :")
    print("Description brute :", round(df["raw_words"].mean(), 2))
    print("Description nettoyée :", round(df["clean_words"].mean(), 2))

    print("\nExemples de comparaison :")

    print(
        df[[
            "Book-Title",
            "description",
            "cleaned_description",
            "raw_words",
            "clean_words"
        ]].head(5).to_string(index=False)
    )

def verify_description_metrics():

    df = load_themes()

    df["raw_words"] = df["description"].str.split().str.len()
    df["clean_words"] = df["cleaned_description"].str.split().str.len()

    df["raw_chars"] = df["description"].str.len()
    df["clean_chars"] = df["cleaned_description"].str.len()

    print("\n========== VÉRIFICATION DES MÉTRIQUES ==========\n")

    for metric, cols in [("num_words", ("raw_words", "clean_words")), ("num_chars", ("raw_chars", "clean_chars"))]:
        for col in cols:
            record("Verification metriques", "Correspondances", (df[metric] == df[col]).sum(), f"{metric} / {col}")
    record("Verification metriques", "Lignes", len(df))
    print("Correspondance num_words / description brute :",
          (df["num_words"] == df["raw_words"]).sum(), "/", len(df))

    print("Correspondance num_words / description nettoyée :",
          (df["num_words"] == df["clean_words"]).sum(), "/", len(df))

    print("\nCorrespondance num_chars / description brute :",
          (df["num_chars"] == df["raw_chars"]).sum(), "/", len(df))

    print("Correspondance num_chars / description nettoyée :",
          (df["num_chars"] == df["clean_chars"]).sum(), "/", len(df))

def inspect_description_metrics_errors():

    df = load_themes()

    df["raw_words"] = df["description"].str.split().str.len()
    df["raw_chars"] = df["description"].str.len()

    print("\n========== ÉCARTS SUR NUM_WORDS ==========\n")

    errors_words = df[df["num_words"] != df["raw_words"]]

    print(errors_words[
        ["Book-Title", "description", "num_words", "raw_words"]
    ].head(3).to_string(index=False))

    print("\n========== ÉCARTS SUR NUM_CHARS ==========\n")

    errors_chars = df[df["num_chars"] != df["raw_chars"]]

    print(errors_chars[
        ["Book-Title", "description", "num_chars", "raw_chars"]
    ].head(3).to_string(index=False))


def analyze_negations():

    df = load_themes()

    negations = ["not", "no", "never", "without", "neither", "nor"]

    print("\n========== ANALYSE DES NÉGATIONS ==========\n")

    for word in negations:

        raw_count = df["description"].str.contains(
            rf"\b{word}\b", case=False, na=False, regex=True
        ).sum()

        clean_count = df["cleaned_description"].str.contains(
            rf"\b{word}\b", case=False, na=False, regex=True
        ).sum()

        record("Negations", "Brut", raw_count, word)
        record("Negations", "Nettoye", clean_count, word)
        print(f"{word:10} | Brut : {raw_count:6} | Nettoyé : {clean_count:6}")

def inspect_remaining_negations():

    df = load_themes()

    remaining = df[
        df["cleaned_description"].str.contains(
            r"\bno\b", case=False, na=False
        )
    ]

    print("\n========== OCCURRENCES DE NO ==========\n")

    print(remaining[
        ["Book-Title", "description", "cleaned_description"]
    ].to_string(index=False))



def analyze_description_languages():

    df = load_themes()

    print("\n========== ANALYSE DES LANGUES ==========\n")

    # Une seule ligne par ISBN pour ne pas surreprésenter
    # les livres ayant beaucoup d'observations
    books = df.drop_duplicates(subset="ISBN").copy()

    def detect_language(text):

        if pd.isna(text):
            return "vide"

        text = str(text).strip()

        # Les textes courts sont difficiles à identifier
        if len(text) < 100 or len(text.split()) < 20:
            return "trop_court"

        try:
            return detect(text)

        except LangDetectException:
            return "indetermine"

    books["language"] = books["description"].apply(detect_language)

    # Répartition des langues
    distribution = books["language"].value_counts()

    percentages = (
        books["language"].value_counts(normalize=True) * 100
    )

    results = pd.DataFrame({
        "Nombre de livres": distribution,
        "Pourcentage": percentages.round(2)
    })

    record("Langues", "Livres analyses", len(books))
    for language, count in distribution.items():
        record("Langues", "Nombre de livres", count, language)
        record("Langues", "Pourcentage", round(percentages[language], 2), language)

    print("Nombre de livres analysés :", len(books))

    print("\nRépartition des langues :")
    print(results.to_string())

    # Quelques exemples de langues identifiées
    print("\nExemples de descriptions par langue :")

    for language in distribution.index:

        if language in ["trop_court", "indetermine", "vide"]:
            continue

        example = books.loc[
            books["language"] == language,
            ["Book-Title", "description"]
        ].head(2)

        print(f"\nLangue : {language}")
        print(example.to_string(index=False))


def inspect_short_descriptions():

    df = load_themes()

    books = df.drop_duplicates(subset="ISBN").copy()

    books["word_count"] = (
        books["description"].str.split().str.len()
    )

    short_books = books[books["word_count"] < 20]

    print("\n========== DESCRIPTIONS COURTES ==========\n")

    record("Descriptions courtes", "Livres", len(short_books))
    distribution("Descriptions courtes", "Nombre de mots", short_books["word_count"].value_counts().sort_index())
    print("Nombre de livres :", len(short_books))

    print("\nRépartition par nombre de mots :")
    print(short_books["word_count"].value_counts().sort_index())

    print("\nExemples de descriptions courtes :")

    print(
        short_books[
            ["Book-Title", "word_count", "description"]
        ].head(15).to_string(index=False)
    )



def analyze_short_description_content():

    df = load_themes()

    books = df.drop_duplicates(subset="ISBN").copy()

    books["word_count"] = (
        books["description"].str.split().str.len()
    )

    genres = [
        "thriller", "romance", "fantasy", "fiction",
        "mystery", "drama", "horror", "suspense",
        "donation", "donated", "biography"
    ]

    simple_labels = books[
        books["description"].str.strip()
        .str.lower()
        .str.rstrip(".")
        .isin(genres)
    ]

    print("\n========== DESCRIPTIONS = GENRES / ÉTIQUETTES ==========\n")

    record("Etiquettes", "Livres", len(simple_labels))
    distribution("Etiquettes", "Descriptions", simple_labels["description"].value_counts())
    print("Nombre de livres :", len(simple_labels))

    print("\nRépartition des étiquettes :")

    print(
        simple_labels["description"]
        .value_counts()
        .to_string()
    )


def analyze_general_data():
    """Analyse descriptive des sources brutes, sans correction métier."""
    def load(filename, columns):
        return pd.read_csv(
            DATA_DIR / filename, encoding=ENCODING,
            sep=SEPARATORS[filename], usecols=columns,
            dtype="string", low_memory=False
        )

    books = load("Books.csv", ["ISBN", "Book-Author", "Publisher", "Year-Of-Publication"])
    users = load("Users.csv", ["User-ID", "Age", "Location"])
    ratings = load("Ratings.csv", ["User-ID", "ISBN", "Book-Rating"])

    # Normalisation simple, sans correction des zéros ni fusion des éditions.
    for df in (books, ratings):
        df["ISBN"] = df["ISBN"].str.strip().str.upper().replace("", pd.NA)
    for df in (users, ratings):
        df["User-ID"] = df["User-ID"].str.strip().replace("", pd.NA)

    notes = pd.to_numeric(ratings["Book-Rating"], errors="coerce")
    explicit = notes.isin(range(1, 11))
    implicit = notes.eq(0).fillna(False)
    print("\n========== RÉPARTITION DES NOTES (SOURCE BRUTE) ==========\n")
    for label, value in [("Interactions totales", len(ratings)), ("Implicites", implicit.sum()), ("Explicites", explicit.sum()), ("Autres ou manquantes", (~(explicit | implicit)).sum()), ("Moyenne explicite", notes[explicit].mean())]:
        record("Notes brutes", label, value)
    distribution("Notes brutes", "Distribution explicite", notes[explicit].value_counts().sort_index())
    print("Interactions totales :", len(ratings))
    print("Implicites :", int(implicit.sum()))
    print("Explicites :", int(explicit.sum()))
    print("Autres ou manquantes :", int((~(explicit | implicit)).sum()))
    print("Distribution explicite :\n", notes[explicit].value_counts().sort_index().to_string())
    print("Moyenne explicite :", notes[explicit].mean())

    # Compter les interactions uniquement pour les identifiants du référentiel.
    for key, reference, label in [("ISBN", books, "LIVRES"), ("User-ID", users, "UTILISATEURS")]:
        ids = pd.Index(reference[key].dropna().unique())
        print(f"\n========== ACTIVITÉ DES {label} ==========\n")
        for name, subset in [("Toutes interactions", ratings), ("Notes explicites", ratings[explicit])]:
            counts = subset[key].value_counts().reindex(ids, fill_value=0)
            category = f"Activite {label} / {name}"
            record(category, "Identifiants du referentiel", len(ids))
            record(category, "Sans interaction", counts.eq(0).sum())
            record(category, "Interactions hors referentiel ou sans identifiant", (~subset[key].isin(ids)).sum())
            distribution(category, "Statistiques", counts.describe())
            distribution(category, "Top 10", counts.nlargest(10))
            distribution(category, "10 moins actifs parmi les actifs", counts[counts.gt(0)].nsmallest(10))
            print("\n", name)
            print("Identifiants du référentiel :", len(ids))
            print("Sans interaction de ce type :", int(counts.eq(0).sum()))
            print("Interactions hors référentiel ou sans identifiant :", int((~subset[key].isin(ids)).sum()))
            print("Statistiques par identifiant :\n", counts.describe().to_string())
            print("Top 10 :\n", counts.nlargest(10).to_string())
            print("10 moins actifs parmi les actifs :\n", counts[counts.gt(0)].nsmallest(10).to_string())

    print("\n========== CATALOGUE (LIGNES BOOKS) ==========\n")
    years = pd.to_numeric(books["Year-Of-Publication"], errors="coerce")
    distribution("Catalogue", "Annees 1900 a 2004", years[years.between(1900, 2004)].value_counts().sort_index())
    record("Catalogue", "Hors fenetre ou non numeriques", (~years.between(1900, 2004).fillna(False)).sum())
    print("Années 1900 à 2004 :\n", years[years.between(1900, 2004)].value_counts().sort_index().to_string())
    print("Lignes hors de cette fenêtre ou non numériques :", int((~years.between(1900, 2004).fillna(False)).sum()))
    for col in ("Book-Author", "Publisher"):
        values = books[col].str.strip().replace("", pd.NA)
        record("Catalogue", "Valeurs distinctes", values.nunique(), col)
        record("Catalogue", "Valeurs manquantes", values.isna().sum(), col)
        distribution("Catalogue", f"Top 15 {col}", values.value_counts().head(15))
        print(f"\n{col} : {values.nunique()} valeurs distinctes ; {values.isna().sum()} manquantes")
        print(values.value_counts().head(15).to_string())

    print("\n========== PROFIL DES UTILISATEURS ==========\n")
    ages = pd.to_numeric(users["Age"], errors="coerce")
    valid = ages.between(5, 100).fillna(False)
    groups = pd.cut(ages[valid].astype(float), bins=[5, 18, 25, 35, 45, 55, 65, 101],
                    right=False, labels=["5-17", "18-24", "25-34", "35-44", "45-54", "55-64", "65-100"])
    distribution("Utilisateurs", "Tranches age", groups.value_counts(sort=False))
    record("Utilisateurs", "Ages manquants", users["Age"].isna().sum())
    record("Utilisateurs", "Ages renseignes hors plage ou non numeriques", (users["Age"].notna() & ~valid).sum())
    print("Tranches d'âge :\n", groups.value_counts(sort=False).to_string())
    print("Âges manquants :", int(users["Age"].isna().sum()))
    print("Âges renseignés hors plage ou non numériques :", int((users["Age"].notna() & ~valid).sum()))
    # Dernier segment de Location : pays présumé, non validé.
    locations = users["Location"]
    countries = locations.where(locations.str.contains(",", na=False)).str.rsplit(",", n=1).str[-1].str.strip().str.lower().replace(["", "n/a", "unknown", "null"], pd.NA)
    distribution("Utilisateurs", "Pays presumes top 20", countries.value_counts().head(20))
    record("Utilisateurs", "Pays non renseignes ou non extraits", countries.isna().sum())
    print("Pays présumés (top 20) :\n", countries.value_counts().head(20).to_string())
    print("Pays non renseignés ou non extraits :", int(countries.isna().sum()))


if __name__ == "__main__":

    analyze_general_data()

    analyze_themes_per_book()
    analyze_theme_distribution()
    analyze_description_quality()
    compare_descriptions()
    verify_description_metrics()
    inspect_description_metrics_errors()
    analyze_negations()
    inspect_remaining_negations()
    analyze_description_languages()
    inspect_short_descriptions()
    analyze_short_description_content()
    export_descriptive_analysis()
