# Bilan final du DataPrep — Book Recommendation

**Version 1.0 — 8 décembre 2026**  
**Statut : validation technique du DataPrep acquise sur le périmètre contrôlé ; document soumis à validation.**  
Exécution de référence : `20261208_195804_099659` — commit de l'orchestrateur : `f28c922`.

## 1. Objectifs et périmètre du DataPrep

Le projet vise à construire un outil de recommandation de livres à partir d'une description exprimée par l'utilisateur, en associant vectorisation textuelle, recherche vectorielle MongoDB Atlas et, dans une phase ultérieure, génération de réponses fondées sur les résultats de recherche (SLM/RAG).

Le DataPrep fournit des données cohérentes, traçables et reproductibles avant leur exploitation. Il comprend la vérification de l'encodage, la réparation structurelle, la normalisation, la consolidation des entités et interactions, l'enrichissement descriptif et les contrôles d'intégrité et de qualité. Il conserve aussi les données relatives aux utilisateurs et interactions, même si la recommandation collaborative ne relève plus du périmètre prioritaire.

Ce bilan complète `AUDIT_SUMMARY.md` (diagnostic initial) et `DATAPREP_RULES.md` (référentiel méthodologique V1.1). Il décrit les traitements effectivement exécutés, non les seuls objectifs initiaux. La préparation spécifique aux modèles, les embeddings, les index vectoriels sur données réelles et l'évaluation de la recommandation restent des étapes distinctes.

## 2. Sources et environnement technique

### 2.1 Sources

| Source brute | Rôle | Enregistrements | Colonnes |
|---|---|---:|---:|
| `Books.csv` | Référence bibliographique | 271 360 | 8 |
| `Users.csv` | Référence utilisateurs et démographie | 278 858 | 3 |
| `Ratings.csv` | Référence interactions utilisateur–livre | 1 149 780 | 3 |
| `BookCrossingThemes.csv` | Enrichissement : descriptions, catégories, thèmes | 70 622 | 15 |
| **Total** | | **1 770 620** | — |

Le volume brut est d'environ 174,10 Mio selon l'inventaire d'audit. Les sources sont statiques ; le projet met en œuvre une chaîne de traitement de données structurées et textuelles, sans prétendre démontrer un traitement distribué industriel ni un flux temps réel.

La référence d'audit est `20261202_210702_178594`, après validation de la lecture UTF-8. Les liens de provenance originaux et les conditions de réutilisation des jeux de données, notamment la méthode de constitution des thèmes, restent à documenter précisément avant toute diffusion des données.

### 2.2 Environnement constaté

| Composant | Configuration |
|---|---|
| Exécution locale | Windows / PyCharm |
| Python | 3.10.11, 64 bits |
| ftfy | 6.3.1 |
| langdetect | 1.0.9 |
| Configuration commune | `2_src/common/config.py` |
| Encodage sources | UTF-8 strict |
| Séparateurs sources | Virgule pour Books, Users, Ratings ; point-virgule pour Themes |
| Versionnement | Git / GitHub, branche `main` |

Les versions proviennent de `environment.csv`. Le script 00 vérifie UTF-8, Latin-1 et Windows-1252 ; UTF-8 est retenu pour les quatre sources. La réussite du décodage n'implique pas l'absence de texte déjà corrompu.

## 3. Architecture et organisation des fichiers

```text
1_data/
    raw/                       # sources préservées
    intermediate/              # fichiers structurés puis normalisés
    processed/                 # huit fichiers finaux
    rejected/                  # données isolées et motifs
    .dataprep_runs/             # espaces de travail isolés
    DATAPREP_VALIDATED.txt      # marqueur de publication
2_src/
    common/config.py
    2_dataprep/
        00_encoding_check.py
        01_structural_repair.py
        02_normalization.py
        03_clean_books.py
        04_clean_users.py
        05_clean_ratings.py
        06_clean_themes.py
        07_referential_integrity.py
        08_quality_checks.py
        run_dataprep.py
4_reports/
    audit/20261202_210702_178594/
    dataprep/20261208_195804_099659/
        audit_reference/
        pass_1/
        pass_2/
        execution_status.csv
        execution_summary.md
        reproducibility.csv
        report_reproducibility.csv
        raw_hashes.csv
        code_hashes.csv
        environment.csv
6_documentation/
7_notebooks/
```

La séparation des données brutes, intermédiaires, finales et rejetées garantit la lisibilité des étapes et facilite leur reprise. Les données générées et les rapports détaillés horodatés restent locaux, hors du versionnement Git courant. Les rapports peuvent contenir des identifiants utilisateurs, des valeurs originales ou des chemins locaux : ne pas les publier sans contrôle.

## 4. Description des dix scripts

| Script | Version validée dans le projet | Fonction principale |
|---|---|---|
| `00_encoding_check.py` | V1 | Diagnostic d'encodage et empreintes des sources |
| `01_structural_repair.py` | V1 | Vérification des champs, réparation et conservation des lignes |
| `02_normalization.py` | V3 | Normalisation ISBN, espaces et corrections textuelles contrôlées |
| `03_clean_books.py` | V1 | Consolidation bibliographique, années, URL et collisions ISBN |
| `04_clean_users.py` | V2 | Nettoyage des âges et normalisation géographique |
| `05_clean_ratings.py` | V2 | Rapprochement ISBN et consolidation des interactions |
| `06_clean_themes.py` | V2 | Enrichissement, catégories, thèmes, langue et qualité descriptive |
| `07_referential_integrity.py` | V1 | Contrôles en lecture seule des huit fichiers finaux |
| `08_quality_checks.py` | V2 | Contrôles globaux, traçabilité, conservation et vigilance |
| `run_dataprep.py` | V1 | Double exécution isolée, comparaison et publication contrôlée |

Les versions désignent les itérations validées au cours du développement ; les fichiers intégrés conservent leurs noms canoniques. Books et Users sont consolidés avant Ratings ; Themes s'appuie sur ces trois références. Les scripts 07 et 08 ne modifient pas les fichiers de données contrôlés.

## 5. Règles de transformation effectivement appliquées

### 5.1 Encodage, structure et normalisation

Les quatre sources sont décodables en UTF-8 strict. Trois enregistrements Books présentant un décalage de colonnes ont été reconstruits et tracés ; aucun enregistrement n'a été isolé à cette étape. Les 1 770 620 enregistrements traversent la réparation et la normalisation.

Les ISBN restent des chaînes : suppression des espaces et tirets ciblés, normalisation du x terminal en X. Aucun ajout de zéro n'est effectué pendant la normalisation générale. Les rapprochements conditionnels sont réservés aux étapes métier.

| Indicateur de normalisation | Books | Users | Ratings | Themes | Total |
|---|---:|---:|---:|---:|---:|
| ISBN modifiés | 414 | 0 | 647 | 0 | 1 061 |
| Champs textuels modifiés | 7 548 | 230 | 0 | 1 661 | 9 439 |
| Corrections ftfy acceptées | 3 773 | 4 | 0 | 392 | 4 169 |
| Corrections ftfy refusées | 6 309 | 0 | 0 | 0 | 6 309 |
| Champs avec motifs suspects résiduels | 6 692 | 0 | 0 | 0 | 6 692 |

Les corrections sont stabilisées et contrôlées pour éviter d'introduire de nouveaux caractères de remplacement U+FFFD. Les motifs suspects restent des indicateurs heuristiques et non des erreurs toutes confirmées. La V3 corrige les difficultés rencontrées lors des versions précédentes, notamment la convergence de la normalisation. Les empreintes avant/après de `normalization_summary.csv` concernent les entrées structurelles préservées, non l'identité entre les fichiers structurés et normalisés.

### 5.2 Books

- 315 groupes de collision ISBN : 314 groupes identiques et une variante de titre explicitement arbitrée (ISBN `051513628X`, titre retenu `Key of Light (Key Trilogy (Paperback))`). Les variantes restent tracées.
- 271 045 livres conservés, sans rejet de livre à cette étape.
- 4 618 années égales à zéro et 11 années futures par rapport à 2026 rendues manquantes : 4 629 lignes sources concernées. Après consolidation de sept lignes, 4 622 livres présentent une année manquante.
- Les quatre années antérieures à 1900 et les 61 années de 2005 à 2026 sont conservées et signalées.
- 117 ISBN finaux de format atypique sont conservés ; 270 928 ISBN finaux sont classés `valid10`.
- Les 814 080 URL contrôlées avant consolidation sont syntaxiquement valides. Cela ne garantit pas que les images soient accessibles sur Internet.

### 5.3 Users

Les 278 858 utilisateurs sont conservés. Les identifiants sont entiers et uniques. La localisation originale et la localisation nettoyée sont préservées ; ville, région et pays sont extraits de manière conservatrice, sans inventer une localisation inconnue. Les alias connus sont harmonisés (889 cas signalés).

Les âges manquants ou hors de la convention de validité (entiers de 5 à 100 ans) restent ou deviennent manquants. Les classes d'âge sont dérivées des âges valides. Aucun utilisateur n'est supprimé pour inactivité ou données démographiques manquantes.

| Indicateur | Valeur |
|---|---:|
| Âges initialement manquants | 110 762 |
| Âges hors plage | 1 248 |
| Âges manquants après nettoyage | 112 010 |
| Âges valides | 166 848 |
| Pays identifiés | 273 215 |
| Pays non résolus | 5 643 |

### 5.4 Ratings

Les identifiants sont rapprochés des références Books et Users. Un ISBN numérique de 7 à 9 caractères n'est complété à gauche par des zéros que si la correspondance avec Books est obtenue après échec du rapprochement direct. Les notes entières de 0 à 10 sont distinguées en interactions implicites (0) et notes explicites (1 à 10). Une note de 0 n'exprime pas une appréciation négative.

| Indicateur | Valeur |
|---|---:|
| Rapprochements directs ISBN | 1 031 151 |
| Récupérations conditionnelles de zéros | 480 |
| ISBN non rapprochés (lignes) | 118 149 |
| Lignes consolidées avec note identique | 6 |
| Lignes consolidées par priorité à la note explicite | 3 |
| Couples avec notes explicites contradictoires | 2 |
| Lignes isolées pour contradiction explicite | 4 |
| Interactions finales uniques | 1 031 618 |

Les contradictions explicites sont isolées sans calcul arbitraire de moyenne. Les interactions finales sont uniques par couple User-ID–ISBN. Les deux sous-ensembles implicite et explicite forment une partition exacte de `ratings_clean.csv`.

### 5.5 Themes

Le rapprochement de 70 622 lignes donne 8 402 correspondances directes et 62 220 récupérations conditionnelles de zéros. Toutes sont rattachées à Books ; 5 229 ISBN sont enrichis. Les références bibliographiques, démographiques et d'interactions ne sont pas écrasées par les colonnes redondantes de Themes.

Les descriptions identiques d'un même ISBN sont consolidées. Treize groupes de descriptions divergentes ont fait l'objet d'un choix manuel ; les 18 variantes non retenues restent tracées dans `themes_conflicts.csv`. Les choix ne constituent pas une vérification bibliographique externe. Les catégories sont harmonisées (casse, espaces, listes et URI identifiées), sans fusion sémantique arbitraire des libellés ; les associations distinctes sont conservées. Les thèmes restent des associations séparées.

Les textes originaux, nettoyés et la description nettoyée fournie par la source sont conservés séparément. Les longueurs sont recalculées ; 12 écarts de nombre de mots et 1 988 écarts de nombre de caractères sont documentés au niveau des lignes Themes. La détection de langue utilise langdetect avec graine 0. Un score inférieur à 0,90 ou une description courte entraîne un signal d'incertitude. Les 718 descriptions courtes ont moins de 20 mots ; elles ne sont pas automatiquement exclues.

La qualité descriptive est évaluée par des règles restrictives : textes vides ou libellés non descriptifs identifiés (`unusable`), textes courts non exclus (`limited`), textes sans anomalie connue (`usable`). Les champs `description_quality`, `description_is_usable` et `description_quality_reason` matérialisent cette décision. Cette classification ne garantit pas la pertinence sémantique réelle du texte. Il n'y a ni traduction systématique ni suppression générale des stop words dans le DataPrep.

## 6. Bilan quantitatif avant et après nettoyage

### 6.1 Conservation des enregistrements sources

| Source | Entrée | Conservés | Consolidés | Isolés | Inexpliqués |
|---|---:|---:|---:|---:|---:|
| Books | 271 360 | 271 045 | 315 | 0 | 0 |
| Users | 278 858 | 278 858 | 0 | 0 | 0 |
| Ratings | 1 149 780 | 1 031 618 | 9 | 118 153 | 0 |
| Themes | 70 622 | 5 229 | 65 393 | 0 | 0 |
| **Total** | **1 770 620** | **1 586 750** | **65 717** | **118 153** | **0** |

L'égalité entrée = conservés + consolidés + isolés est vérifiée pour chaque source. Le total conservé est un total de statuts sources hétérogènes, non le nombre de livres ni la somme de toutes les tables finales. Les associations dérivées et partitions Ratings ne sont pas recomptées dans cette conservation. Source : `row_conservation.csv`.

### 6.2 Interactions

| Type | Avant | Après |
|---|---:|---:|
| Implicite | 716 109 | 647 554 |
| Explicite | 433 671 | 384 064 |
| Total | 1 149 780 | 1 031 618 |

La proportion finale implicite est d'environ 62,77 %. Les 118 153 lignes isolées ne doivent pas être confondues avec les ISBN distincts non rapprochés de l'audit initial. Le résultat final remplace les estimations d'admissibilité provisoires de l'audit.

### 6.3 Couverture descriptive

| Qualité | Livres | Part des 271 045 livres |
|---|---:|---:|
| Utilisable (`usable`) | 4 510 | 1,664 % |
| Limitée (`limited`) | 683 | 0,252 % |
| Non utilisable (`unusable`) | 36 | 0,013 % |
| Absente (`absent`) | 265 816 | 98,071 % |
| **Total** | **271 045** | **100 %** |

5 229 livres enrichis (1,929 %), dont 5 193 descriptions utilisables ou limitées (1,916 % du catalogue). Les 265 852 livres sans description exploitable constituent 98,084 % du catalogue. Les valeurs sont arrondies. Les 5 878 associations de catégories et 5 229 associations de thèmes ne correspondent pas nécessairement à autant de libellés distincts.

## 7. Intégrité référentielle

Le script 07 effectue 15 contrôles bloquants, tous PASS sans violation enregistrée, et deux contrôles de vigilance INFO. Les contrôles portent sur les clés Books et Users, les références des interactions, de l'enrichissement et des associations, l'unicité des couples, la partition Ratings, les indicateurs descriptifs, la structure des fichiers et leurs empreintes.

| Population finale | Actifs | Inactifs | Total |
|---|---:|---:|---:|
| Livres | 269 843 | 1 202 | 271 045 |
| Utilisateurs | 92 141 | 186 717 | 278 858 |

Actif signifie ici présent dans au moins une interaction finale admissible, implicite ou explicite. Avant nettoyage, 1 209 lignes Books étaient sans ISBN exactement présent dans Ratings et 173 575 utilisateurs n'avaient aucune interaction brute. Les métriques brutes et finales n'ont pas la même définition de rapprochement. L'inactivité n'entraîne pas la suppression des entités.

Les contrôles IR08 à IR10 sont complétés dans le script 08 : isolement des références non résolues, traçabilité des identifiants originaux et des rapprochements, comparaison des champs redondants. Les 607 divergences recalculées (354 âges et 253 années de publication) sont toutes documentées, sans divergence inexpliquée.

## 8. Contrôles qualité et traçabilité

### 8.1 Résultats globaux

Le script 08 V2 réalise, dans chacun des deux passages, **25 contrôles bloquants PASS et 12 indicateurs de vigilance INFO**. Aucun échec bloquant n'est signalé.

| Groupe | Portée | Résultat |
|---|---|---|
| CQ01–CQ14 | Sources, structure, clés, relations, notes, conservation, âges et années | 14 PASS |
| IR08–IR10 | Références isolées, identifiants et divergences redondantes | 3 PASS |
| Contrôles complémentaires | Intégrité préalable, empreintes des entrées, normalisation, années, conflits, lecture seule | 8 PASS |
| CQ15–CQ26 | Manquants, formats atypiques, années, texte, géographie, langue, couverture, notes, conservation et conflits | 12 INFO |

Un indicateur INFO signale un point à interpréter, pas une validation de qualité parfaite. Les contrôles bloquants des scripts 07 et 08 se recouvrent en partie et ne doivent pas être présentés comme des preuves indépendantes simplement additionnées.

### 8.2 Principales preuves conservées

| Rapport | Utilité |
|---|---|
| `structural_repairs.csv` | Reconstruction des lignes |
| `isbn_mapping.csv`, `isbn_collisions.csv`, `text_repairs.csv` | Normalisation et variantes |
| `books_row_status.csv`, `users_row_status.csv`, `ratings_row_status.csv`, `themes_row_status.csv` | Devenir des enregistrements |
| `books_collisions.csv`, `ratings_conflicts.csv`, `themes_conflicts.csv` | Arbitrages et contradictions |
| `themes_description_quality.csv` | Qualité et langue des descriptions |
| `integrity_checks.csv`, `integrity_violations.csv` | Intégrité et violations |
| `quality_checks.csv`, `quality_metrics.csv` | Bilan des contrôles et indicateurs |
| `row_conservation.csv`, `before_after.csv` | Réconciliation des volumes |
| `quality_report_provenance.csv` | Provenance des rapports utilisés |
| `year_reconciliation.csv` | Réconciliation des années manquantes |
| `missing_values.csv`, `geographic_representativeness.csv` | Limites et représentativité |

Les rapports d'étape enregistrent les empreintes des entrées et permettent de contrôler leur cohérence avec les fichiers utilisés. Les contrôles de lecture seule confirment l'absence de modification des entrées et rapports de référence pendant les vérifications globales.

## 9. Orchestration et reproductibilité

### 9.1 Fonctionnement

Depuis la racine du projet, avec l'environnement Python configuré :

```powershell
python 2_src/2_dataprep/run_dataprep.py
```

L'orchestrateur requiert les quatre sources, les neuf scripts, les versions attendues de ftfy et langdetect et l'inventaire `4_reports/audit/20261202_210702_178594/inventory.csv`. Cet inventaire local doit être disponible ou régénéré conformément à la référence attendue : le code seul ne suffit pas à rejouer le pipeline.

Un verrou empêche deux orchestrations simultanées. Le marqueur de validation précédent est retiré au début du traitement. Deux passages indépendants utilisent les mêmes entrées brutes et des répertoires de travail distincts ; les neuf scripts sont exécutés dans l'ordre 00 à 08. Les statuts, codes retour et durées sont journalisés. Les rapports du script 08 proviennent du passage courant. Les empreintes des sources, du code et de l'inventaire sont vérifiées avant publication.

En cas d'erreur bloquante ou de différence de reproductibilité, le traitement échoue et ne laisse pas de marqueur valide. La publication prépare les répertoires de remplacement et prévoit une restauration en cas d'exception ; ce mécanisme n'est pas une garantie transactionnelle contre une coupure brutale du système. Après succès, les fichiers publiés sont contrôlés et le marqueur est créé. Les espaces de travail et rapports conservés nécessitent de l'espace disque.

### 9.2 Exécution du 8 décembre 2026

| Indicateur | Résultat |
|---|---|
| Identifiant | `20261208_195804_099659` |
| Statut | PASS |
| Étapes réussies | 18/18 (9 par passage), codes retour 0 |
| Durée globale | 383,086 s (6 min 23 s) |
| Sources inchangées | 4/4 |
| Fichiers intermédiaires reproductibles | 8/8 |
| Fichiers finaux reproductibles | 8/8 |
| Fichiers de rejet reproductibles | 5/5 |
| Rapports analytiques sélectionnés reproductibles | 6/6 |
| Fichiers publiés conformes au marqueur | 8/8 |

| Étape | Passage 1 (s) | Passage 2 (s) |
|---|---:|---:|
| 00 Encodage | 7,287 | 8,374 |
| 01 Structure | 9,070 | 7,743 |
| 02 Normalisation | 34,793 | 34,671 |
| 03 Books | 17,300 | 16,932 |
| 04 Users | 8,887 | 7,324 |
| 05 Ratings | 42,379 | 41,027 |
| 06 Themes | 24,803 | 23,229 |
| 07 Intégrité | 8,872 | 7,553 |
| 08 Qualité | 38,933 | 40,369 |

Les temps globaux incluent les opérations d'orchestration, de comparaison et de publication, en plus des durées des scripts. Ces mesures décrivent une exécution locale, non un benchmark matériel général.

### 9.3 Vérifications complémentaires et portée de la preuve

Les empreintes SHA-256 des quatre CSV de `data.zip` ont été recalculées et comparées à `raw_hashes.csv` : 4/4 concordent. Les huit CSV de l'archive antérieure `processed_final.zip` ont été contrôlés de la même manière : 8/8 concordent avec `reproducibility.csv`, sans régression binaire des fichiers définitifs par rapport à cette référence.

Les six rapports analytiques (`before_after.csv`, `row_conservation.csv`, `missing_values.csv`, `geographic_representativeness.csv`, `quality_metrics.csv`, `year_reconciliation.csv`) ont été directement hachés dans les deux passages de l'archive de référence : leurs empreintes concordent avec `report_reproducibility.csv`. Les journaux, chemins locaux et durées ne sont pas soumis à une exigence d'identité binaire générale.

Les 21 empreintes de données entre passages sont attestées par le rapport d'orchestration ; les fichiers de travail des deux passages ne sont pas fournis dans l'archive de rapports. Les huit empreintes des fichiers réellement publiés ont été recalculées localement par PowerShell et communiquées lors de la validation, puis comparées au marqueur : 8/8 concordent. La preuve porte sur ces sources, ces règles et cet environnement ; elle ne garantit pas une identité binaire sur tous les systèmes ou versions de dépendances.

Le scénario d'arrêt sur erreur a été déclaré testé en simulation lors du développement. Aucune panne volontaire n'a été provoquée sur les données réelles. La simulation de non-reproductibilité n'a pas été confirmée comme terminée. Ces limites ne sont pas assimilées à un échec du double passage réel réussi.

## 10. Biais, limites et points de vigilance

### 10.1 Représentativité géographique

Les populations inscrites et actives présentent des répartitions différentes. Extraits de `geographic_representativeness.csv` (pourcentages de chaque population, arrondis).

| Pays déclaré/normalisé | Inscrits | Actifs |
|---|---:|---:|
| États-Unis | 50,11 % | 63,05 % |
| Canada | 7,77 % | 9,63 % |
| Allemagne | 6,13 % | 5,51 % |
| Royaume-Uni | 6,66 % | 4,56 % |
| Australie | 4,23 % | 2,91 % |
| Espagne | 4,78 % | 2,55 % |
| France | 1,26 % | 1,15 % |
| Pays non identifié | 2,02 % | 3,29 % |

La prédominance américaine est renforcée chez les actifs. Aucun rééquilibrage artificiel n'a été réalisé. Les utilisateurs actifs ne constituent pas un échantillon représentatif de tous les lecteurs. Le pays de résidence ne détermine ni la langue lue ni celle du livre.

### 10.2 Limites descriptives et textuelles

- 5 185 des 5 229 descriptions sont détectées en anglais (99,16 %), dont certaines avec incertitude ; 720 détections sont signalées incertaines. Les descriptions courtes (718) et les descriptions non utilisables (36) ne constituent pas des groupes disjoints de l'incertitude linguistique.
- La langue détectée est celle du texte descriptif, non nécessairement celle de l'ouvrage. La prédominance anglophone et la faible couverture descriptive limitent la généralisation des futurs tests.
- 6 692 champs Books conservent des motifs suspects après normalisation. Une correction forcée risquerait de dégrader l'information ; ces champs sont tracés.
- 4 622 années finales sont manquantes (1,71 %), un auteur et deux éditeurs sont manquants au sens des champs CSV vides du rapport final. Les conventions de valeurs manquantes peuvent différer de celles de l'audit initial.
- 112 010 âges sont manquants (40,17 %), 5 643 pays ne sont pas résolus (2,02 %).
- Les ISBN atypiques, années atypiques et descriptions classées utilisables ne sont pas pour autant certifiés par une source bibliographique externe. Les thèmes et catégories hérités ne constituent pas une vérité terrain indépendante.
- Les interactions contradictoires et orphelines sont isolées ; leur exclusion peut modifier la population observable. Les notes implicites ne prouvent pas une préférence positive.

### 10.3 Portée méthodologique

Le DataPrep démontre la cohérence interne et la reproductibilité technique, pas l'exactitude de toutes les informations sources, ni la qualité future des recommandations. Les règles de qualité descriptive sont heuristiques et certaines décisions sont manuelles. Les seuils de dates, d'âges, de longueur et de confiance sont des conventions documentées du projet.

L'évaluation future devra éviter les fuites de données : ne pas utiliser la catégorie ou le thème servant de vérité terrain pour orienter une recherche prétendument sémantique sans le signaler. Les requêtes d'évaluation doivent être distinctes des descriptions utilisées pour construire les vecteurs ; les éventuels filtres doivent être évalués séparément. La conformité juridique de la diffusion des données et la qualité d'un modèle sur un corpus représentatif ne sont pas établies par ces contrôles.

## 11. Catalogue final des fichiers exploitables

Les huit fichiers sont disponibles dans `1_data/processed/`. Le grain décrit ce que représente une ligne.

| Fichier | Lignes | Grain / clé | Usage |
|---|---:|---|---|
| `books_clean.csv` | 271 045 | ISBN | Catalogue bibliographique de référence |
| `users_clean.csv` | 278 858 | User-ID | Démographie et analyses de population |
| `ratings_clean.csv` | 1 031 618 | User-ID + ISBN | Interactions consolidées |
| `ratings_implicit.csv` | 647 554 | User-ID + ISBN | Partition des interactions à note 0 |
| `ratings_explicit.csv` | 384 064 | User-ID + ISBN | Partition des notes 1–10 |
| `book_enrichment.csv` | 5 229 | ISBN | Description, langue, qualité, provenance |
| `book_categories.csv` | 5 878 | ISBN + category | Associations de catégories |
| `book_themes.csv` | 5 229 | ISBN + Theme | Associations de thèmes |

Les fichiers définitifs archivés totalisent 177 195 127 octets (environ 169 Mio). Les cinq fichiers rejetés sont `structural_rejected.csv`, `books_rejected.csv`, `users_rejected.csv`, `ratings_rejected.csv` et `themes_rejected.csv`. Les rejets restent accessibles localement pour analyse ; ils ne sont pas destinés à l'importation standard.

Pour le moteur de recommandation textuelle, Books, Enrichment, Categories et Themes constituent les sources utiles. Une jointure sur ISBN doit préserver le grain livre : agréger catégories et thèmes en listes avant de constituer un document par ISBN, plutôt que multiplier les livres par jointure des associations. Les données Users et Ratings ne sont pas nécessaires à cette première recherche de contenu et ne doivent pas être envoyées au service de vectorisation sans besoin justifié.

## 12. Conditions de passage à la vectorisation et à MongoDB Atlas

### 12.1 Autorisation d'exploitation

Avant toute importation, le futur script devra vérifier l'existence de `1_data/DATAPREP_VALIDATED.txt`, le statut `PASS`, l'identifiant de l'exécution et la correspondance des empreintes SHA-256 enregistrées avec les huit fichiers finaux actuels. Tout fichier manquant, modifié ou marqueur absent/invalide doit empêcher l'importation. Ce contrôle reste à implémenter dans le futur code d'importation ; le marqueur n'interdit pas une importation manuelle.

L'ISBN doit rester une chaîne lors des lectures CSV et de l'importation. Les types, valeurs nulles et booléens devront être interprétés explicitement ; une chaîne `False` n'est pas un booléen faux en Python. Ne pas importer les rapports de traçabilité ni les données personnelles non nécessaires. Les secrets Atlas doivent rester en dehors du code et de Git.

### 12.2 Stratégie descriptive proposée pour la phase suivante

| Population | Effectif | Texte de vectorisation à expérimenter |
|---|---:|---|
| Descriptions utilisables | 4 510 | Description nettoyée |
| Descriptions limitées | 683 | Description et métadonnées bibliographiques |
| Descriptions absentes ou non utilisables | 265 852 | Métadonnées disponibles (titre, auteur, éditeur, catégories si présentes) |

Cette stratégie est une proposition de préparation spécifique au modèle, non une transformation déjà exécutée. Une représentation à base de métadonnées ne remplace pas un résumé : elle doit être identifiée comme telle et évaluée séparément. Ne pas fabriquer de descriptions manquantes. La vectorisation exhaustive des 271 045 livres n'est pas un prérequis à la validation du prototype.

### 12.3 Étapes de validation à venir

1. Constituer un échantillon de 50 à 100 livres réels, contrôlés manuellement, documenter sa sélection et ses limites ; inclure des cas de descriptions courtes et de métadonnées seules pour tester le repli.
2. Préparer les textes d'entrée et tracer la stratégie appliquée à chaque ISBN. Recalculer les longueurs en tokens sur le texte effectivement vectorisé et mesurer la troncature.
3. Appliquer le choix provisoire `intfloat/multilingual-e5-base` (768 dimensions, 512 tokens, préfixes `passage: ` et `query: `, normalisation L2, Cosine Similarity), conformément à `VECTORIZATION_STUDY.md`. Garder MiniLM et TF-IDF comme références comparatives pertinentes. Le choix reste à confirmer sur des livres réels.
4. Vérifier la dimension, la finitude, les normes, la cohérence modèle–requête–index et les métadonnées de provenance des vecteurs. Importer l'échantillon dans une collection dédiée et configurer un index vectoriel compatible.
5. Évaluer la pertinence avec des requêtes indépendantes, distinguer la recherche sémantique des filtres exacts et examiner les résultats non pertinents. Étendre ensuite au catalogue enrichi selon les ressources disponibles.
6. Connecter le SLM à la recherche pour générer une réponse fondée sur les documents récupérés, sans inventer de titres, auteurs ni descriptions. Tester le refus de conclure lorsque les résultats sont insuffisants.

Le prototype sur six livres fictifs et le choix provisoire du modèle ne constituent pas encore une validation de la recommandation sur les données réelles.

## 13. Conclusion et validation du DataPrep

La chaîne DataPrep comporte neuf scripts métier et de contrôle et un orchestrateur. Le double passage complet du 8 décembre 2026 s'est terminé avec le statut PASS, 18 étapes réussies, 21 fichiers de données déclarés reproductibles, six rapports analytiques vérifiés identiques et huit fichiers publiés conformes à leur marqueur. Les quatre sources originales sont préservées. Les 1 770 620 enregistrements bruts sont entièrement réconciliés, y compris les consolidations et rejets.

La phase technique DataPrep est validée dans le périmètre décrit et l'orchestrateur est sauvegardé sur GitHub (`f28c922`). Les limites de couverture, de langue, de représentativité et de qualité résiduelle sont conservées pour guider l'exploitation. La validation du présent document et son versionnement clôtureront la phase documentaire.

### Références internes et éléments de preuve

- `AUDIT_SUMMARY.md`, version actualisée du 2 décembre 2026 (copie de travail fournie : `AUDIT_SUMMARY(2).md`).
- `DATAPREP_RULES.md`, V1.1 du 2 décembre 2026 (copie fournie : `DATAPREP_RULES(2).md`).
- `VECTORIZATION_STUDY.md`, V2 (copie fournie : `VECTORIZATION_STUDY_V2.md`).
- `config.py`, scripts DataPrep validés et `run_dataprep.py` V1 ; référence Git `f28c922`.
- Archive `20261208_195804_099659.zip` : rapports globaux et rapports des passages 1 et 2, source principale des résultats chiffrés de ce bilan.
- Archives `data.zip` et `processed_final.zip` : références dont les empreintes ont été recalculées pour cette documentation.
- Résultats PowerShell du marqueur et des huit empreintes publiées, communiqués pendant l'étape 155 ; confirmation de synchronisation GitHub.

Les archives et rapports détaillés sont des preuves locales de travail, non des fichiers à publier automatiquement sur GitHub. Les chemins personnels et les données individuelles ne sont pas reproduits dans ce document.
