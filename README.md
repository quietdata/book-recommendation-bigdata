# Book Recommendation — Moteur de recommandation de livres

**Projet Big Data · Python · Google Colab · MongoDB Atlas · Hugging Face · RAG**

Ce projet prolonge une première analyse exploratoire du jeu de données Book-Crossing réalisée avec SQL, Navicat et Power BI. Il vise à passer de la visualisation descriptive des habitudes de lecture à un moteur de recommandation fondé sur le contenu des livres et capable de traiter une demande en langage naturel.

Le prototype final exploite **5 193 références bibliographiques vectorisées** dans MongoDB Atlas. Il associe recherche sémantique multilingue et sélection de recommandations par un Small Language Model (SLM), avec une interface interactive dans Google Colab.

## 1. Problématique et objectifs

**Quelle méthode de vectorisation est la plus adaptée à un moteur de recommandation de livres, compte tenu des caractéristiques du catalogue et des contraintes techniques du projet ?**

Les objectifs sont de fiabiliser les données, comparer les représentations lexicales et sémantiques, stocker les embeddings dans une base documentaire, exploiter la Similarity cosine et proposer des ouvrages réellement présents dans le catalogue. Le moteur peut également s'abstenir lorsque les sources disponibles ne suffisent pas à justifier une recommandation.

Le périmètre retenu après cadrage est une recommandation *content-based*, et non une prédiction personnalisée des préférences à partir de l'historique des lecteurs. Spark, Databricks, le filtrage collaboratif, le clustering, la régression et Neo4j ne sont pas utilisés dans la solution finale.

## 2. Sources et volumétrie

Source principale : [Book Recommendation Dataset — Kaggle](https://www.kaggle.com/datasets/arashnic/book-recommendation-dataset/data), issu de Book-Crossing (collecte historique en 2004).

Source complémentaire : `BookCrossingThemes.csv` (descriptions, catégories et thèmes). Le lien original, les conditions de réutilisation et la méthode de constitution des thèmes restent à documenter avant redistribution.

| Fichier source | Contenu | Enregistrements bruts |
|---|---|---:|
| `Books.csv` | ISBN, titre, auteur, année, éditeur, couvertures | 271 360 |
| `Users.csv` | Identifiant, localisation, âge | 278 858 |
| `Ratings.csv` | Interactions et notes | 1 149 780 |
| `BookCrossingThemes.csv` | Enrichissement textuel et thématique | 70 622 |
| **Total** | | **1 770 620** |

Le volume brut est d'environ 174,10 Mio (182,5 Mo). Les données sources sont statiques ; le projet ne prétend pas démontrer un traitement distribué industriel ni une ingestion temps réel. Son intérêt Big Data réside dans la chaîne reproductible de préparation, le stockage NoSQL, la vectorisation par lots et la recherche sur un catalogue enrichi.

## 3. Audit et préparation des données

Sept scripts Python spécialisés réalisent l'inventaire, l'analyse des valeurs manquantes, des doublons, de la validité, des relations, des distributions et de la faisabilité ML. Un orchestrateur centralise leur exécution et leurs rapports.

Le DataPrep repose sur neuf scripts de traitement et de contrôle, pilotés par `run_dataprep.py` :

- Validation UTF-8 et réparation de trois lignes structurellement incorrectes.
- Normalisation des ISBN et des textes ; rapprochement conditionnel des ISBN ayant perdu leurs zéros initiaux.
- Consolidation des collisions bibliographiques et des interactions ; isolement des contradictions.
- Traitement des âges, localisations et années aberrantes sans inventer les valeurs manquantes.
- Distinction des interactions implicites (0) et des notes explicites (1 à 10).
- Enrichissement des livres, évaluation de la qualité descriptive, contrôles d'intégrité et de reproductibilité.

### Résultats définitifs du DataPrep

| Indicateur | Valeur |
|---|---:|
| Livres consolidés | 271 045 |
| Utilisateurs conservés | 278 858 |
| Interactions consolidées | 1 031 618 |
| Interactions implicites | 647 554 |
| Notes explicites | 384 064 |
| Livres enrichis | 5 229 |
| Descriptions utilisables | 4 510 |
| Descriptions limitées | 683 |
| Descriptions non utilisables | 36 |

La double exécution isolée du DataPrep et les comparaisons d'empreintes documentées dans le bilan permettent de contrôler la reproductibilité des fichiers produits. Les descriptions utilisables ou limitées représentent 1,916 % du catalogue consolidé. Les utilisateurs et interactions sont conservés pour des analyses ultérieures, mais ne servent pas au classement du moteur actuel.

Voir [bilan DataPrep](6_documentation/DATAPREP_SUMMARY.md), [bilan d'audit](4_reports/audit/AUDIT_SUMMARY.md) et [règles DataPrep](4_reports/dataprep/DATAPREP_RULES.md).

## 4. Architecture technique

```mermaid
flowchart TD
    A[Sources CSV] --> B[Audit et DataPrep Python / PyCharm]
    B --> C[Catalogue enrichi et textes préparés]
    C --> D[Google Colab GPU : E5-base]
    D --> E[(MongoDB Atlas : books_enriched)]
    E --> F[Index Vector Search : vector_index]
    Q[Demande utilisateur] --> G[E5-base : embedding de requête]
    G --> F
    F --> H[Candidats et scores Atlas]
    H --> I[Qwen : sélection de sources]
    I --> J[Interface Colab : recommandations ou abstention]
    H --> J
    E --> K[PyMongo et Compass : agrégations]
```

| Outil | Rôle |
|---|---|
| Python / PyCharm | Audit, DataPrep, préparation et organisation du code |
| Google Colab | Expérimentations, vectorisation GPU et démonstration |
| Hugging Face / Sentence Transformers / Transformers | Modèles préentraînés E5-base et Qwen |
| MongoDB Atlas | Stockage documentaire et recherche vectorielle |
| PyMongo / MongoDB Compass | Connexion, requêtes et pipelines d'agrégation |
| Git / GitHub | Versionnement du code et documentation |

## 5. Étude de la vectorisation

CountVectorizer (Bag of Words) et TF-IDF ont été expérimentés comme références lexicales. Les embeddings contextualisés permettent de rapprocher des formulations différentes et de traiter des requêtes dans une autre langue que les descriptions.

Quatre modèles ont été comparés sur un catalogue pédagogique de six livres fictifs : multilingual-MiniLM, multilingual-e5-small, multilingual-e5-base et BGE-M3. Sur neuf requêtes de ce corpus, E5-base et MiniLM atteignent tous deux 100 % de Precision@2 et Recall@2. Ce résultat limité ne constitue pas un benchmark généralisable. L'analyse de la troncature et le compromis entre pertinence observée, multilinguisme, dimensions et ressources ont conduit à retenir **`intfloat/multilingual-e5-base`**.

| Configuration E5-base | Valeur |
|---|---|
| Dimensions | 768 |
| Longueur maximale | 512 tokens |
| Préfixe des documents | `passage: ` |
| Préfixe des requêtes | `query: ` |
| Normalisation | L2 |
| Mesure de proximité | Similarity cosine (`cosine` dans Atlas) |

Voir [étude de vectorisation](6_documentation/VECTORIZATION_STUDY.md) et [évaluation du prototype réel](6_documentation/VECTOR_SEARCH_EVALUATION.md).

### Passage à l'échelle

Après un prototype de six livres et un échantillon de 100 livres réels, le catalogue final est constitué des 5 193 descriptions initialement classées utilisables ou limitées. Les 36 descriptions non utilisables sont exclues de ce périmètre. Deux descriptions limitées ont finalement été traitées par métadonnées seules selon les règles de préparation.

| Stratégie | Documents | Part |
|---|---:|---:|
| Description seule | 4 510 | 86,85 % |
| Description et métadonnées | 681 | 13,11 % |
| Métadonnées seules | 2 | 0,04 % |
| **Total** | **5 193** | **100 %** |

Les métadonnées constituent une solution de repli, mais ne prouvent pas le contenu d'une intrigue en l'absence de résumé exploitable.

## 6. Stockage et exploitation MongoDB

La base `book_recommendation_db` conserve trois étapes du développement : `books_prototype` (6 livres), `books_sample` (100 livres) et `books_enriched` (5 193 livres).

Chaque document du catalogue enrichi comporte notamment un ISBN, un titre, un auteur, un éditeur, des catégories, des thèmes, des descriptions, une stratégie de vectorisation, un embedding et la référence du modèle utilisé. L'ISBN identifie une édition, pas nécessairement une œuvre unique.

L'index Vector Search final est `vector_index`, sur `embedding` (768 dimensions, `cosine`). Les champs de préfiltrage de l'index sont `author_filter`, `category_filter`, `theme_filter` et `vectorization_strategy`. La recherche exacte est utilisée dans le moteur final ; un test sur un vecteur de référence a retrouvé le document initial avec un score de 1 et cinq résultats, et le filtre auteur a été validé.

Le cluster Atlas Free utilisé possède trois emplacements Search/Vector Search ; un index de démonstration sans rapport avec le projet a été supprimé afin de préserver les deux prototypes et de créer l'index final. Le schéma initial du formateur indique trois nœuds pour Atlas Free ; le nombre effectif de nœuds du cluster n'a pas été mesuré ici. Aucun résultat de performance distribuée n'est revendiqué.

### Pipelines d'agrégation

Les agrégations sont exécutées avec PyMongo dans Colab et avec l'éditeur graphique MongoDB Compass. Les résultats des stratégies de vectorisation concordent exactement ; les neuf premiers thèmes visibles dans Compass concordent également avec le rapport Python.

- `01_vectorization_strategies.json` : `$group`, `$sort`.
- `02_top_10_themes.json` : `$unwind`, `$group`, `$sort`, `$limit`.
- `03_top_10_crime_authors.json` : `$match`, `$group`, `$sort`, `$limit`, `$project`.

Exemples : 846 références associées à `family dynamics and relationships`, 590 à `crime thrillers and detective drama`, 191 à `space adventures`. Le comptage concerne les documents et peut inclure plusieurs éditions d'une même œuvre. Les libellés thématiques ne sont pas toujours fiables.

## 7. SLM et RAG

Le moteur utilise `Qwen/Qwen2.5-1.5B-Instruct` dans une architecture RAG (*Retrieval-Augmented Generation*) à sélection contrôlée :

1. La demande est encodée par E5-base.
2. MongoDB récupère des candidats classés par proximité vectorielle.
3. Qwen sélectionne une source du document (description ou métadonnée) parmi des choix autorisés, ou refuse le candidat.
4. Deux sélections avec permutation des choix doivent désigner la même source pour retenir le livre.
5. L'interface affiche les références effectivement récupérées, leur score et la source retenue, ou une abstention.

Le SLM ne rédige pas librement les références ou les résumés : les sources affichées proviennent du catalogue. Ce contrôle limite l'invention de références, sans garantir la pertinence. Le moteur inclut une déduplication simple par titre et auteur normalisés, qui ne résout pas toutes les variantes éditoriales.

## 8. Résultats expérimentaux

| Indicateur mesuré | Résultat |
|---|---:|
| Embeddings générés | 5 193 / 5 193 |
| Valeurs vectorielles | 3 988 224 |
| Vectorisation sur Tesla T4 (hors chargement du modèle) | 49,09 s |
| Débit | 105,78 livres/s |
| Textes tronqués | 7 (0,135 %) |
| Importation MongoDB | 30,66 s |
| Test Vector Search et filtre auteur | PASS |

Les contrôles des vecteurs (dimensions, valeurs finies, norme L2) sont réussis. Les mesures sont issues des rapports D2 et D3, et non d'un benchmark de charge.

### Requêtes RAG sur le catalogue enrichi

| Scénario | Livres retournés | Temps total | Observation |
|---|---:|---:|---|
| Romans policiers, crime mystérieux, suspense | 5 | 2,98 s | Pertinence variable |
| Science-fiction, voyages spatiaux | 5 | 1,03 s | Un résultat clairement hors sujet (`The Art of Travel`) |
| Manuel de réparation de tracteurs de 2026 | 0 | 2,32 s | Abstention correcte sur ce cas |

Moyenne des trois temps : **2,11 s**. Aucune erreur d'exécution n'est enregistrée. Une autre requête interactive orientée enquête criminelle a produit cinq recommandations avec couvertures, dont quatre jugées très pertinentes et une partiellement pertinente sur la base des descriptions affichées. Il ne s'agit pas d'une mesure globale de précision.

## 9. Lancer la démonstration

Si la collection `books_enriched` et son index `vector_index` sont déjà disponibles, **seul le notebook 11 est nécessaire**. Ne pas relancer l'importation ni la vectorisation pour une simple utilisation.

1. Ouvrir [`11_books_enriched_rag.ipynb`](7_notebooks/11_books_enriched_rag.ipynb) dans Google Colab et sélectionner un environnement GPU (T4 utilisé lors des essais).
2. Autoriser la connexion du client au cluster Atlas (accès réseau et compte de base de données).
3. Configurer les secrets Colab `MONGODB_URI_TEMPLATE` et `MONGODB_PASSWORD`. Le notebook utilise le compte de base de données `book_reco_app` ; adapter ce nom si nécessaire. Ne jamais publier les valeurs des secrets.
4. Exécuter les cellules dans l'ordre et utiliser l'interface interactive. Les tests RAG automatiques sont désactivés par défaut dans la version consolidée (`RUN_VALIDATION`).

Modes proposés : recherche vectorielle directe, RAG complet et consultation d'un résultat enregistré. Le mode enregistré ne recalcule pas la demande et nécessite le démarrage du notebook ; il ne constitue pas une application hors connexion autonome.

Exemple de demande : « Je recherche des romans policiers avec une enquête criminelle, un détective et un meurtre mystérieux. »

**État de validation :** les résultats réels et captures proviennent de la version expérimentale corrigée en session. Les notebooks 10 et 11 consolidés intègrent les corrections de configuration, mais leur réexécution intégrale reste à confirmer ; les nouveaux contrôles d'interface ne doivent pas être considérés comme validés sur Atlas.

## 10. Organisation du dépôt

```text
1_data/                   # données locales, non versionnées
2_src/
  1_audit/                # audit et orchestrateur
  2_dataprep/             # nettoyage, intégrité, orchestrateur
  5_machine_learning/    # construction de l'échantillon et préparation textuelle
  7_mongodb/              # scripts MongoDB du prototype
  common/config.py       # configuration des données et chemins
3_database/mongodb/      # destination des pipelines JSON
4_reports/               # rapports locaux et bilans documentaires
5_visualizations/        # restitution
6_documentation/         # études, bilans et documentation
7_notebooks/             # notebooks 01 à 11
requirements.txt
README.md
```

| Notebooks | Fonction |
|---|---|
| 01–04 | Découverte, embeddings, troncature et prototype vectoriel |
| 05–06 | Vectorisation et recherche sur 100 livres |
| 07–08 | Préparation et expérimentation RAG |
| 09 | Vectorisation du catalogue enrichi (GPU) |
| 10 | Importation, indexation et agrégations (CPU) |
| 11 | Recherche, RAG et démonstration (GPU) |

Pour reconstruire la chaîne, placer les quatre sources dans `1_data/raw/`, respecter les dépendances et la référence d'audit indiquées dans le bilan DataPrep, puis exécuter les orchestrateurs `2_src/1_audit/run_audit.py` et `2_src/2_dataprep/run_dataprep.py`. La préparation des textes du catalogue enrichi doit produire `books_enriched_prepared.json` avant le notebook 09 ; les scripts historiques de préparation portent sur l'échantillon. Le notebook 09 génère l'archive `books_enriched_embeddings.zip` utilisée par le notebook 10. Le notebook 10 est réservé à la reconstruction de la collection, car il remplace les documents existants de même ISBN. Le guide d'utilisation détaillé complétera cette procédure.

Les données volumineuses, rapports contenant des données individuelles, secrets et environnements virtuels sont exclus du versionnement. Les pipelines et rapports de validation non sensibles peuvent être versionnés explicitement après contrôle du `.gitignore`.

## 11. Regard critique et perspectives

- **Couverture limitée :** seuls 5 193 des 271 045 livres sont exploités par le moteur final, soit environ 1,92 % du catalogue. Le corpus enrichi peut être biaisé vers les ouvrages populaires et anglophones.
- **Qualité des sources :** certains thèmes sont incohérents avec les descriptions ; les descriptions courtes ou absentes limitent la recommandation.
- **Score et pertinence :** un score Atlas élevé n'est pas une probabilité de pertinence. `The Art of Travel` a été sélectionné à tort pour une recherche spatiale malgré un score supérieur à 0,91.
- **SLM :** la cohérence des sources sélectionnées et l'abstention ne garantissent pas la justesse du classement. Trois requêtes ne suffisent pas à mesurer la performance globale.
- **Éditions multiples et ressources :** la déduplication reste partielle et le GPU Colab est important pour la latence. La disponibilité des couvertures externes n'est pas garantie.

Les perspectives sont l'amélioration de l'enrichissement du catalogue, une évaluation sur des requêtes annotées indépendamment, un reclassement plus robuste, une recherche hybride lexicale et sémantique et une meilleure consolidation des éditions. Une extension aux métadonnées du catalogue complet ou à une architecture distribuée reste une piste, non une fonctionnalité réalisée.

## 12. Références techniques

- [E5-base multilingue](https://huggingface.co/intfloat/multilingual-e5-base)
- [Qwen2.5-1.5B-Instruct](https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct)
- [MongoDB Atlas Vector Search](https://www.mongodb.com/docs/atlas/atlas-vector-search/)
- [MongoDB Compass](https://www.mongodb.com/docs/compass/)
- [Google Colab](https://colab.research.google.com/)

**Conclusion.** Ce projet démontre la faisabilité technique d'un moteur de recherche sémantique et de recommandation fondée sur des sources bibliographiques réelles, avec une chaîne de préparation traçable et une démonstration interactive. E5-base représente un compromis adapté aux contraintes étudiées ; l'amélioration de la pertinence reste une perspective essentielle.
