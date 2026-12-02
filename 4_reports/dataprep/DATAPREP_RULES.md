# Référentiel DataPrep — Book-Crossing

Version 1.1 — actualisation du 2 décembre 2026 ; règles initiales validées le 1er décembre 2026.

Ce document formalise les règles convenues avant développement. Il ne constitue pas un rapport d'exécution. Les seuils sont des conventions de projet révisables et les noms de fichiers de sortie restent provisoires.

## 1. Règles générales

| ID | Règle |
|---|---|
| RG01 | Préserver les fichiers sources bruts. |
| RG02 | Respecter les types des identifiants : ISBN en chaîne, User-ID entier. |
| RG03 | Préserver les valeurs manquantes en l'absence de correction fiable. |
| RG04 | Quantifier les transformations. |
| RG05 | Conserver les données rejetées et leurs motifs. |
| RG06 | Réparer les caractères corrompus avec ftfy. |
| RG07 | Ne pas supprimer automatiquement les valeurs atypiques. |
| RG08 | Rendre les traitements reproductibles. |
| RG09 | Identifier et documenter les biais de représentativité. |
| RG10 | Ne pas rééquilibrer artificiellement les données pendant le nettoyage. |
| RG11 | Distinguer résidence, langue du livre et langue de la description. |
| RG12 | Adapter les traitements textuels à la langue détectée. |
| RG13 | Mesurer la géographie des utilisateurs actifs et inscrits. |
| RG14 | Définir une source de référence par type d'information. |
| RG15 | Séparer nettoyage général et préparation spécifique aux modèles ML. |
| RG16 | Prévenir les fuites de données pendant entraînement et évaluation. |
| RG17 | Vérifier et réparer la structure avant toute transformation des valeurs. |
| RG18 | Conserver ligne originale, ligne reconstruite et motif de réparation. |
| RG19 | Isoler les lignes dont la reconstruction est incertaine. |
| RG20 | Comparer les données avant et après nettoyage. |
| RG21 | Distinguer contrôles bloquants et indicateurs de vigilance. |
| RG22 | Justifier le devenir de chaque ligne source. |
| RG23 | Vérifier les fichiers sources par empreinte SHA-256. |
| RG24 | Vérifier la reproductibilité à données, règles et environnement identiques. |
| RG25 | Interdire l'importation tant que les contrôles bloquants échouent. |
| RG26 | Lire les quatre sources en UTF-8 strict, encodage de référence validé après diagnostic ; ne pas réencoder les fichiers bruts. |

## 2. Ordre logique des traitements

Préalable : diagnostic d’encodage et empreintes SHA-256 (`00_encoding_check.py` V1, validé). Les quatre sources sont décodables en UTF-8 strict. Les motifs suspects passent de 167 349 à 14 053 ; ils ne constituent pas des erreurs avérées. Maintenir RG06 pour les corruptions résiduelles.

0. Réparation structurelle : séparateurs, guillemets, nombre de champs, décalages. Examiner notamment les trois lignes signalées dans Books. Reconstruire uniquement si fiable ; sinon isoler. Les lignes réparées suivent ensuite toutes les règles ordinaires.
1. Normalisation des identifiants.
2. Nettoyage textuel.
3. Nettoyage métier.
4. Résolution des doublons et conflits.
5. Intégrité référentielle.
6. Contrôles qualité finaux.

Les rapprochements définitifs utilisent les référentiels consolidés. La numérotation logique ci-dessus est distincte de celle des scripts. Architecture validée :

| Script dans `2_src/2_dataprep/` | Fonction |
|---|---|
| 00_encoding_check.py | Diagnostic préalable (V1 validée) |
| 01_structural_repair.py | Réparation structurelle |
| 02_normalization.py | Normalisation commune |
| 03_clean_books.py | Nettoyage Books |
| 04_clean_users.py | Nettoyage Users |
| 05_clean_ratings.py | Nettoyage Ratings |
| 06_clean_themes.py | Nettoyage Themes |
| 07_referential_integrity.py | Intégrité référentielle |
| 08_quality_checks.py | Contrôles qualité |
| run_dataprep.py | Orchestration |

Les référentiels Books et Users sont consolidés avant la finalisation des interactions et enrichissements. Les sources restent dans `1_data/raw/`, les résultats intermédiaires dans `1_data/intermediate/`, les sorties validées dans `1_data/processed/` et les rejets dans `1_data/rejected/`. Les rapports sont conservés dans `4_reports/dataprep/`. La configuration commune centralise les chemins et l’encodage.

## 3. Books.csv

- ISBN : conserver comme chaîne, normaliser, préserver l'original, contrôler format et checksum, examiner les collisions. Ne pas supprimer pour checksum invalide seul. Ne pas fusionner sur le titre seul.
- Book-Title, Book-Author, Publisher : ftfy, espaces superflus, accents préservés ; conserver les valeurs manquantes sans invention.
- Year-Of-Publication : convertir en numérique après réparation structurelle. Zéro devient null. Valeurs positives antérieures à 1900 conservées et signalées ; 2005–2026 conservées et signalées pour leur incohérence historique potentielle ; au-delà de 2026, conserver la valeur originale et mettre null dans la valeur nettoyée. Les valeurs non numériques non réparables deviennent manquantes. Ne pas supprimer un livre pour année inconnue.
- URL d'images : contrôler le format sans inventer d'adresse.
- Collisions : comparer après nettoyage ; fusionner les doublons identiques ou complémentaires uniquement si la correspondance est fiable ; isoler les contradictions.

## 4. Users.csv

- User-ID : entier, non nul, unique dans le référentiel final.
- Location : conserver Location-Raw et Location-Clean ; ftfy et espaces ; extraire City, State, Country uniquement si fiable ; harmoniser les alias de pays sans deviner.
- Age : conserver la valeur originale ; convertir en numérique ; valeur absente, non numérique, zéro, inférieure à 5 ou supérieure à 100 devient null ; examiner les décimales ; conserver les âges de 5 à 100 selon la convention validée.
- Age-Group : 5–17, 18–24, 25–34, 35–44, 45–54, 55–64, 65–100, inconnu.
- Ne pas supprimer les utilisateurs inactifs ou sans données démographiques ; ne pas imputer les âges.
- Mesurer la distribution géographique des inscrits et des actifs ; documenter les biais sans rééquilibrage artificiel.

## 5. Ratings.csv

- User-ID entier et présent dans Users ; ISBN normalisé et présent dans Books. Conserver les identifiants originaux.
- Book-Rating entier : 0 = interaction implicite ; 1 à 10 = note explicite. Créer Rating-Type. Rejeter les valeurs manquantes, non numériques, non entières, négatives ou supérieures à 10.
- Une note zéro ne signifie ni rejet ni préférence positive certaine.
- Rapprocher les ISBN après normalisation ; pour les identifiants numériques de 7 à 9 caractères, compléter à gauche par des zéros jusqu'à 10 uniquement si la correspondance avec Books est fiable. Isoler les références ambiguës ou non résolues.
- Même utilisateur, même ISBN, même note : dédupliquer avec trace. Si interaction implicite et explicite coexistent, privilégier l'explicite dans la vue consolidée. Notes explicites contradictoires : isoler pour analyse, sans moyenne ni choix chronologique inventé. Préserver les interactions de lecteurs différents.
- Sorties envisagées : ratings_clean.csv (consolidé), ratings_implicit.csv (zéros), ratings_explicit.csv (1–10). Les volumes seront recalculés après résolution des conflits.
- Le filtrage collaboratif implicite peut exploiter toutes les interactions selon le modèle ; la régression de notes et le filtrage explicite utilisent les notes 1–10. Aucun seuil d'activité ni rééquilibrage artificiel dans le nettoyage général.

## 6. BookCrossingThemes.csv

### Sources de référence

Books pour la bibliographie ; Users pour les profils ; Ratings pour les interactions ; BookCrossingThemes pour descriptions, catégories et thèmes. Comparer les champs redondants et tracer les divergences sans écraser automatiquement les référentiels historiques.

### Traitements

| Champ | Règle |
|---|---|
| ISBN | Normaliser et rapprocher de Books. |
| Book-Title, Book-Author, Publisher | ftfy, comparaison avec Books. |
| Year-Of-Publication | Comparer avec Books. |
| User-ID, Location, Age | Comparer avec Users. |
| Book-Rating | Comparer avec Ratings. |
| category, Theme | Réparer caractères, espaces, casse ; préserver les absences ; examiner les synonymes avant regroupement. |
| description | Conserver le texte original et produire une version lisible nettoyée. |
| num_words, num_chars | Vérifier et recalculer. |
| cleaned_description | Conserver pour comparaison avec la préparation NLP future. |

Conserver les associations distinctes ISBN–thème et ISBN–catégorie ; ne pas confondre catégories, thèmes existants et futurs clusters K-Means. Examiner les descriptions contradictoires d'un même ISBN avant sélection ; ne pas fusionner deux ISBN uniquement sur une description identique.

### Texte et NLP

- description_raw : original intégral ; description_clean : ftfy, espaces, éventuelles balises HTML ; description_nlp : préparation spécifique au modèle.
- Détecter la langue, signaler les résultats incertains ; ne pas déduire la langue du livre de celle de la description.
- Minuscules, tokenisation, stop words et lemmatisation selon le modèle et la langue ; préserver les négations ; ne pas supprimer systématiquement accents ou nombres ; pas de traduction automatique par défaut.
- TF-IDF et embeddings relèvent de la phase ML. Ajuster les transformations apprises sur les données d'entraînement selon le protocole d'évaluation.
- Indicateurs envisagés : description_language, description_word_count, description_char_count, description_is_short (moins de 20 mots), description_is_available, description_was_fixed. Ne pas supprimer les descriptions courtes par défaut.
- Sorties envisagées : book_enrichment.csv, book_themes.csv, book_categories.csv, themes_conflicts.csv.
- Vérifier la provenance et la construction des thèmes avant usage ML ; ne pas utiliser la note cible comme prédicteur. La méthode de construction des thèmes reste à vérifier.

## 7. Intégrité référentielle

| ID | Règle |
|---|---|
| IR01 | ISBN unique et non nul dans Books nettoyé. |
| IR02 | User-ID unique et non nul dans Users nettoyé. |
| IR03 | Chaque interaction admissible référence un livre existant. |
| IR04 | Chaque interaction admissible référence un utilisateur existant. |
| IR05 | Chaque enrichissement référence un livre existant. |
| IR06 | Chaque association livre–thème est unique. |
| IR07 | Chaque association livre–catégorie est unique. |
| IR08 | Isoler et documenter les références ambiguës ou non résolues. |
| IR09 | Préserver l'accès aux identifiants originaux. |
| IR10 | Comparer les informations redondantes aux référentiels. |

Clés : ISBN pour livre et enrichissement consolidé ; User-ID pour utilisateur ; couple User-ID–ISBN pour interaction consolidée ; couples ISBN–thème et ISBN–catégorie pour associations. L'ISBN identifie une édition, pas nécessairement une œuvre.

Conserver les livres sans interaction, les utilisateurs inactifs et les livres sans description. Isoler les références orphelines non résolues. Ne jamais choisir arbitrairement la première ligne d'une collision. Prévoir isbn_mapping.csv avec source, identifiant original, normalisé, méthode, statut et motif.

## 8. Contrôles qualité

### Bloquants — objectif zéro anomalie

| ID | Contrôle |
|---|---|
| CQ01 | Fichiers sources modifiés (SHA-256 avant/après). |
| CQ02 | Lignes mal structurées dans les sorties nettoyées. |
| CQ03 | ISBN manquants dans Books. |
| CQ04 | ISBN dupliqués dans Books. |
| CQ05 | User-ID manquants dans Users. |
| CQ06 | User-ID dupliqués dans Users. |
| CQ07 | Notes invalides dans Ratings. |
| CQ08 | Interactions orphelines. |
| CQ09 | Interactions consolidées dupliquées. |
| CQ10 | Enrichissements orphelins. |
| CQ11 | Associations livre–thème ou livre–catégorie dupliquées. |
| CQ12 | Lignes sources dont le devenir n'est pas expliqué. |
| CQ13 | Âges renseignés hors plage validée. |
| CQ14 | Années renseignées non numériques, égales à zéro ou postérieures à 2026. |

Les valeurs manquantes autorisées ne sont pas des anomalies CQ13/CQ14. Aucun import si un contrôle bloquant échoue.

### Vigilance — mesurer et expliquer

| ID | Indicateur |
|---|---|
| CQ15 | Taux de valeurs manquantes. |
| CQ16 | ISBN avec checksum invalide. |
| CQ17 | Années historiquement atypiques. |
| CQ18 | Textes réparés avec ftfy. |
| CQ19 | Taux de localisations non identifiées. |
| CQ20 | Géographie des utilisateurs inscrits et actifs. |
| CQ21 | Langues des descriptions. |
| CQ22 | Taux de descriptions courtes. |
| CQ23 | Couverture du catalogue enrichi. |
| CQ24 | Répartition des notes implicites et explicites. |
| CQ25 | Taux de conservation des données. |
| CQ26 | Conflits non résolus. |

Comparer avec l’audit UTF-8 de référence `20261202_210702_178594`. Une hausse des valeurs manquantes peut améliorer la validité (exemple : âge aberrant remplacé par null), sans garantir l'exactitude. Ne pas rechercher artificiellement 100 % de complétude.

Chaque ligne source doit recevoir un statut final exclusif : conservée (corrigée ou non), consolidée ou isolée. Tracer son devenir ; ne pas compter les corrections comme suppressions ni additionner les sorties dérivées au bilan des lignes sources.

## 9. Rapports envisagés

Dossiers d'exécution horodatés, sur le modèle de l'audit :

- encoding_check.csv
- encoding_check.txt
- structural_repairs.csv
- isbn_mapping.csv
- text_repairs.csv
- rejected_records.csv
- unresolved_conflicts.csv
- quality_checks.csv
- before_after.csv
- execution_status.csv
- execution_summary.md
- DATAPREP_SUMMARY.md

## 10. Suite du projet et limites

Le référentiel est validé ; seul le diagnostic d’encodage est exécuté et validé à ce stade. Le nettoyage reste à réaliser. Les trois lignes décalées, les collisions et la provenance des thèmes restent à examiner. Les statistiques de référence seront reprises de l'audit lors de l'implémentation et non supposées être les résultats du DataPrep.

Prévoir une revue pédagogique : définition, exemple réel vérifié, problème, alternatives, justification, code, conséquences et limites, questions du jury. Le futur METHODOLOGY_GUIDE.md expliquera notamment les compromis entre complétude, validité et exactitude, les biais, les valeurs manquantes et la reproductibilité.

Prochaines étapes : sauvegarder la configuration UTF-8, le script de diagnostic et les documents actualisés sur GitHub, puis développer et valider `01_structural_repair.py` et les scripts suivants. La revue pédagogique, Trello et Gantt restent reportés.

Traçabilité : diagnostic `20261202_205746_386544.zip` ; audit Latin-1 `20261202_200457_101116.zip` ; audit UTF-8 de référence `20261202_210702_178594.zip`. Les cinq rapports CSV d’analyse inchangés et les deux rapports modifiés sont détaillés dans `AUDIT_SUMMARY.md`.
