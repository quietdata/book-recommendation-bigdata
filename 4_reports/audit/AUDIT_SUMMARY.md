# Rapport de synthèse — Audit des données

**Projet :** Book Recommendation — Big Data  
**Date :** 2 décembre 2026  
**Statut :** audit technique terminé ; règles DataPrep validées ; diagnostic d’encodage validé.

## 1. Objectifs et méthode

Évaluer la structure, la qualité et les relations des données Book-Crossing et BookCrossingThemes avant leur préparation pour MongoDB, Neo4j, les modèles de recommandation, K-Means, la régression et Power BI. L'audit observe les sources sans appliquer de nettoyage définitif.

Sept scripts Python réalisent l'inventaire, l'analyse des valeurs manquantes, des doublons, de la validité, des relations, les statistiques descriptives et l'étude de faisabilité. `run_audit.py` centralise les sorties dans un dossier horodaté.

## 2. Validation technique et inventaire

L'exécution de référence UTF-8 `20261202_210702_178594` contient 16 fichiers non vides : sept TXT, sept CSV d'analyse, `execution_status.csv` et `execution_summary.md`. Les sept scripts sont déclarés OK (code retour nul et CSV unique non vide). Ce statut ne garantit pas la validité métier de chaque calcul.

| Source | Lignes | Colonnes | Taille (Mo, base 1024) |
|---|---:|---:|---:|
| Books.csv | 271 360 | 8 | 69,90 |
| Users.csv | 278 858 | 3 | 10,51 |
| Ratings.csv | 1 149 780 | 3 | 21,59 |
| BookCrossingThemes.csv | 70 622 | 15 | 72,10 |
| Total | 1 770 620 | — | 174,10 |

Les quatre CSV sont désormais rangés dans `1_data/raw/`. La configuration commune utilise `ENCODING = "utf-8"`.

## 3. Qualité des données

### Valeurs manquantes et doublons

- Users : 110 762 âges manquants (39,72 %).
- Themes : 18 229 âges manquants (25,81 %) et 3 084 catégories manquantes (4,37 %).
- Books : deux auteurs, deux éditeurs et trois URL Image-URL-L manquants.
- Aucun doublon exact ni doublon sur les clés métier testées : ISBN (Books), User-ID (Users), User-ID + ISBN (Ratings), ISBN + User-ID + Theme (Themes). Ce résultat concerne les données brutes et ces clés uniquement.

### Validité

| Contrôle | Nombre |
|---|---:|
| Années non numériques | 3 |
| Années égales à zéro | 4 618 |
| Années positives avant 1900 | 4 |
| Années après 2004 | 72 |
| Dont 2005–2026 | 61 |
| Dont après 2026 | 11 |
| Âges égaux à zéro | 416 |
| Âges supérieurs à 100 | 366 |

L'âge maximal est de 244 ans. Les seuils de dates et d'âges sont des alertes exploratoires, non des règles automatiques de suppression. Les anomalies de texte et d'encodage nécessitent une investigation spécifique ; lire en UTF-8 ne répare pas les textes déjà corrompus.

### Diagnostic d’encodage et comparaison des audits du 2 décembre

Le script `00_encoding_check.py` V1, validé le 2 décembre, a testé les quatre fichiers en UTF-8 strict, Latin-1 et Windows-1252 et enregistré leurs empreintes SHA-256. Les quatre fichiers sont décodables en UTF-8 strict ; Windows-1252 échoue pour Themes. Latin-1 accepte tous les octets et son succès ne prouve pas sa pertinence.

| Source | Motifs suspects Latin-1 | Motifs suspects UTF-8 | Contrôles Latin-1 | Contrôles UTF-8 |
|---|---:|---:|---:|---:|
| Books | 34 721 | 12 949 | 21 772 | 0 |
| Users | 11 548 | 11 | 75 | 0 |
| Ratings | 21 | 0 | 7 | 0 |
| Themes | 121 059 | 1 093 | 214 686 | 28 |
| Total | 167 349 | 14 053 | 236 540 | 28 |

La diminution des motifs suspects est de 91,6 %. Ces motifs sont des indices heuristiques, non des erreurs avérées ni des nombres de lignes. La réparation textuelle avec ftfy reste nécessaire à examiner ; les sources brutes ne sont pas réécrites.

La comparaison des sept CSV d’analyse de `20261202_200457_101116` (Latin-1) et `20261202_210702_178594` (UTF-8) montre cinq rapports identiques octet par octet (inventaire, valeurs manquantes, doublons, relations, faisabilité) et deux modifiés (validité, analyse descriptive).

| Longueur ISBN dans Ratings | Latin-1 | UTF-8 |
|---|---:|---:|
| 9 | 5 139 | 5 140 |
| 10 | 1 139 370 | 1 139 377 |
| 11 | 2 139 | 2 136 |
| 12 | 704 | 700 |
| 13 | 1 738 | 1 740 |
| 14 | 12 | 10 |
| 17 | 1 | 0 |

| Métrique des descriptions | Latin-1 | UTF-8 |
|---|---:|---:|
| Moyenne caractères bruts | 550,77 | 547,52 |
| Moyenne caractères nettoyés | 357,46 | 357,42 |
| Moyenne mots bruts | 91,28 | 91,27 |
| Concordances num_words / raw_words | 70 574 | 70 622 |
| Concordances num_chars / raw_chars | 51 850 | 69 886 |
| Occurrences brutes de no | 6 578 | 6 607 |
| Occurrences brutes de nor | 532 | 538 |

Sur 70 622 lignes, la concordance du nombre de caractères passe de 73,42 % à 98,96 % (18 036 concordances supplémentaires) ; celle du nombre de mots atteint 100 %. Les écarts résiduels restent à examiner. Les conclusions de faisabilité sont inchangées.

## 4. Relations et rapprochement des ISBN

La normalisation des espaces et de la casse produit 315 groupes de collision dans Books et 341 dans Ratings. Le catalogue normalisé comporte 271 045 ISBN distincts. Les 70 372 ISBN normalisés de Ratings absents de Books ne doivent pas être confondus avec un nombre de lignes d'interaction.

Les 105 283 utilisateurs distincts de Ratings sont présents dans Users ; 173 575 utilisateurs du référentiel n'ont pas d'interaction brute. Parmi les ISBN du catalogue normalisé, 269 843 ont au moins une interaction et 1 202 n'en ont aucune.

La récupération conditionnelle des zéros initiaux des ISBN numériques courts de Themes, lorsque le candidat existe dans Books, fait passer le nombre d'ISBN enrichis reconnus de 639 à 5 229 (+4 590). Les 70 622 lignes Themes sont rapprochées par ISBN. Ce résultat ne démontre pas à lui seul l'identité de toutes les métadonnées ni la concordance des couples utilisateur-livre.

Les livres enrichis couvrent 1,93 % du catalogue normalisé et concentrent 299 360 lignes Ratings (26,04 % des interactions brutes). Tous ont au moins une interaction. Le sous-ensemble est donc potentiellement biaisé vers les livres populaires.

## 5. Interactions et périmètres

| Indicateur | Valeur |
|---|---:|
| Interactions brutes | 1 149 780 |
| Implicites brutes (0) | 716 109 |
| Explicites brutes (1–10) | 433 671 |
| Interactions admissibles selon l'audit | 1 031 139 |
| Implicites admissibles | 647 296 |
| Explicites admissibles | 383 843 |
| Interactions exclues du périmètre | 118 641 |

Le périmètre admissible représente 89,68 % des lignes brutes. Les zéros représentent des interactions implicites, pas des notes de satisfaction. La moyenne explicite brute est de 7,601/10 et la note modale est 8. La moyenne explicite admissible est de 7,627/10 (écart-type 1,841). Les exclusions de l'audit sont provisoires et devront être justifiées et tracées au DataPrep.

## 6. Faisabilité préliminaire

| Usage | Éléments disponibles | Vigilance |
|---|---|---|
| MongoDB | Catalogue et descriptions | Documents uniques et provenance |
| Neo4j | Relations utilisateurs-livres, auteurs et thèmes | Identifiants canoniques et cardinalités |
| Content-Based | 5 229 ISBN avec description et thème | Faible couverture du catalogue |
| Collaborative Filtering | 92 106 utilisateurs actifs, 269 843 ISBN actifs, 1 031 139 couples admissibles déclarés | Densité active de 0,004149 % |
| Hybride | Intersection contenu et interactions | Biais de sélection et périmètre commun |
| K-Means | 5 229 textes nettoyés non vides ; 3 583 d'au moins 20 mots ; médiane de 34 mots ; 25 thèmes | Qualité textuelle, choix de k et validation des clusters |
| Régression | 383 843 notes explicites admissibles | Déséquilibre, fuite de données, évaluation hors entraînement |
| Power BI | Rapports structurés et futurs jeux préparés | Périmètres, types et formats numériques |

Sur le périmètre explicite, l'audit dénombre 68 091 utilisateurs actifs et 149 717 ISBN actifs ; 12 787 utilisateurs et 13 790 ISBN ont au moins cinq interactions explicites. Le seuil de cinq reste exploratoire. La faisabilité ne constitue pas une preuve de performance.

## 7. Évolution des audits

| Indicateur | 13:51 | 17:37 | 19:48 |
|---|---:|---:|---:|
| ISBN enrichis reconnus | 639 | 5 229 | 5 229 |
| Couverture du catalogue (%) | 0,2358 | 1,9292 | 1,9292 |
| Interactions admissibles | 1 031 139 | 1 031 139 | 1 031 139 |
| Explicites admissibles | 383 843 | 383 843 | 383 843 |

Les rapports de faisabilité des trois exécutions confirment la stabilité des volumes admissibles et le gain de rapprochement à partir du deuxième audit. La dernière exécution ajoute la centralisation des CSV.

## 8. Réserves et décisions proposées pour le DataPrep

- Conserver les sources intactes et distinguer valeurs originales, normalisées et préparées.
- Résoudre les collisions ISBN avant les jointures et vérifier les cardinalités ; ne pas fusionner automatiquement des métadonnées contradictoires.
- Tester `ftfy` sur les champs textuels, mesurer les modifications et conserver les valeurs manquantes.
- Examiner les lignes à année non numérique, les années suspectes et les âges atypiques ; valider les règles avant application.
- Conserver les utilisateurs même lorsque l'âge est absent ; traiter les pays extraits de Location comme présumés.
- Séparer interactions implicites et explicites ; produire des rejets motivés et contrôler les doublons après normalisation.
- Vérifier les descriptions, catégories, thèmes et métriques textuelles ; éviter les multiplications de lignes lors de l'enrichissement.
- Harmoniser les formats décimaux et préciser les périmètres des indicateurs de relations ; ne pas confondre les statistiques du sous-ensemble enrichi et celles de Ratings.
- Vérifier les données préparées avant import ou entraînement ; documenter les transformations et les écarts de volumes.

Ces propositions sont désormais encadrées par le référentiel `DATAPREP_RULES.md` validé. Aucun nettoyage définitif n’est attesté par ce rapport seul.

## 9. Conclusion et traçabilité

L'audit technique est terminé. Les résultats justifient la poursuite du DataPrep selon les règles validées, en commençant par la réparation structurelle après le diagnostic d’encodage. La présente synthèse repose sur les rapports générés, et non sur un recalcul indépendant exhaustif des sources.

Archives de référence : `20261201_135110_869798.zip`, `20261201_173732_589444.zip`, `20261201_194852_935811.zip`. Pour les chiffres détaillés, consulter les rapports `inventory.csv`, `missing_values.csv`, `duplicates.csv`, `validity.csv`, `relationships.txt`, `descriptive_analysis.csv`, `feasibility.txt` et `execution_summary.md` de la dernière exécution.

Archives complémentaires du 2 décembre : `20261202_200457_101116.zip` (Latin-1), `20261202_205746_386544.zip` (diagnostic d’encodage), `20261202_210702_178594.zip` (audit UTF-8 de référence). Les empreintes sont consignées dans `encoding_check.csv` ; elles n’ont pas été recalculées indépendamment sur les fichiers locaux de l’utilisateur.
