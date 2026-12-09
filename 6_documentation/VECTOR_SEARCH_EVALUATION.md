
# Évaluation de la recherche vectorielle sur 100 livres réels

## 1. Objectif

Évaluer le fonctionnement et les premières recommandations du système
E5-base + MongoDB Atlas sur un échantillon de 100 livres réels.

Cette évaluation distingue les contrôles techniques des observations
qualitatives. Les scores cosine ne constituent pas une mesure de
pertinence humaine.

## 2. Configuration validée

- Modèle : `intfloat/multilingual-e5-base`
- Dimensions : 768
- Préfixe des documents : `passage: `
- Préfixe des requêtes : `query: `
- Embeddings normalisés : oui
- Similarité : cosine
- Base MongoDB : `book_recommendation_db`
- Collection : `books_sample`
- Index : `books_sample_vector_index`
- Documents importés et indexés : 100
- État de l'index : READY, QUERYABLE

## 3. Tests techniques

| Test | Résultat |
|---|---|
| Intégrité du fichier d'embeddings | Réussi |
| Importation de 100 livres et 100 ISBN uniques | Réussi |
| Recherche d'un livre par son propre embedding | Réussi |
| Recherche à partir d'une demande utilisateur | Réussi |
| Filtre exact par auteur | Réussi |
| Filtre exact par catégorie | Réussi |
| Filtres contradictoires | Aucun résultat, comportement attendu |
| Requête indirecte | Cinq résultats |
| Requête en anglais | Cinq résultats |
| Requêtes invalides | 4 tests sur 4 réussis |

La recherche d'un livre à partir de son propre embedding a retrouvé
*Eyes of Prey* en première position avec un score de 1.000000.

## 4. Recherche directe en français

Requête :

> Je cherche un roman policier avec une enquête criminelle.

Résultats :

| Rang | Livre | Score cosine | Stratégie |
|---|---|---:|---|
| 1 | The Poet | 0.911774 | description_only |
| 2 | Wild Justice | 0.907725 | metadata_only |
| 3 | The Ripper's Apprentice | 0.906830 | metadata_only |
| 4 | Nerve | 0.906772 | description_only |
| 5 | Unfit to Practice | 0.904363 | description_only |

Observation : plusieurs titres semblent cohérents avec une recherche
policière, mais leur pertinence précise n'a pas été jugée à partir
de l'ensemble de leurs descriptions.

Deux résultats reposent exclusivement sur les métadonnées.

## 5. Recherche indirecte en français

Requête :

> Je cherche une histoire où un détective tente de résoudre un meurtre mystérieux.

| Rang | Livre | Score cosine |
|---|---|---:|
| 1 | Eyes of Prey | 0.920556 |
| 2 | The Poet | 0.908346 |
| 3 | Without A Trace | 0.906152 |
| 4 | Privileged Information | 0.905962 |
| 5 | The Green Mile: Coffey's Hands | 0.904382 |

Les cinq résultats utilisent la stratégie `description_only`.

Cette recherche montre que le moteur récupère des candidats liés au crime
et au mystère sans exiger la formulation exacte de la requête directe.

## 6. Recherche multilingue

Requête en anglais :

> I am looking for a detective story about solving a mysterious murder.

| Rang | Livre | Score cosine |
|---|---|---:|
| 1 | Eyes of Prey | 0.927369 |
| 2 | Without A Trace | 0.913689 |
| 3 | The Green Mile: Coffey's Hands | 0.913056 |
| 4 | The Poet | 0.912528 |
| 5 | Privileged Information | 0.911787 |

Les requêtes française et anglaise de sens proche ont retourné
les cinq mêmes livres, dans un ordre différent.

Chevauchement des résultats dans le top 5 : 5 sur 5.

Ce constat indique une cohérence multilingue sur cette paire de
requêtes. Il ne prouve pas une performance multilingue générale.

## 7. Filtres

### Auteur

Avec `author = Michael Connelly`, la recherche a retourné un seul
livre : *The Poet*, ISBN `0446602612`.

### Catégorie

Avec `categories = fiction`, cinq résultats ont été retournés.
Les cinq documents possédaient bien la catégorie `fiction`.

### Filtres contradictoires

Avec `categories = gardening` et `author = Michael Connelly`,
le système a affiché :

`No matching books found.`

Aucun résultat n'a été inventé pour compléter artificiellement la liste.

## 8. Robustesse

Les quatre entrées invalides testées ont été rejetées :

- Requête vide.
- Requête composée uniquement d'espaces.
- Requête numérique.
- Requête dépassant la longueur maximale autorisée.

Résultat : 4 tests réussis sur 4.

## 9. Limites méthodologiques

Cette évaluation constitue une validation fonctionnelle accompagnée
de premières observations qualitatives.

Elle ne constitue pas un benchmark scientifique ni une validation
complète de la pertinence.

Limites principales :

- Échantillon limité à 100 livres réels.
- Absence de jugements de pertinence indépendants et systématiques.
- Absence de Precision@K ou Recall@K : les jugements nécessaires
  ne sont pas encore disponibles.
- Certains livres possèdent uniquement des métadonnées.
- Les catégories peuvent être larges ou absentes.
- Un score cosine élevé ne garantit pas la pertinence narrative.
- La cohérence entre deux langues n'a été testée que sur une
  paire de requêtes.
- Les filtres testés sont des correspondances exactes.

Les recommandations devront être examinées en consultant leurs
descriptions disponibles avant toute conclusion définitive sur
la qualité du classement.

## 10. Conclusion provisoire

Le prototype E5-base + MongoDB Atlas fonctionne techniquement
sur les 100 livres réels de l'échantillon.

Les recherches en langage naturel, les filtres et les contrôles
d'entrée ont été validés. La première comparaison français-anglais
présente un chevauchement de cinq livres sur cinq.

Le choix d'E5-base demeure provisoirement cohérent avec les
objectifs du projet et l'étude de vectorisation déjà réalisée.

La pertinence réelle des recommandations reste à évaluer plus
rigoureusement avec des jugements indépendants et un corpus élargi.

