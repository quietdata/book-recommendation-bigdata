# Guide d'utilisation et de déploiement

**Book Recommendation — projet Big Data**  
Version E4 · 10 décembre 2026

Ce guide distingue le lancement quotidien de la démonstration et la reconstruction du catalogue. Le moteur final utilise 5 193 documents bibliographiques déjà vectorisés et stockés dans MongoDB Atlas. Les notebooks 10 et 11 consolidés ont été contrôlés localement mais leur exécution intégrale reste à confirmer ; les mesures et captures de référence proviennent des versions exécutées et corrigées dans Colab.

## 1. Démarrage rapide — soutenance

**Ne relancer ni le DataPrep, ni le notebook 09, ni le notebook 10 si le catalogue Atlas est déjà disponible.**

1. Ouvrir MongoDB Atlas et vérifier que le cluster est accessible, que `book_recommendation_db.books_enriched` contient 5 193 documents et que `vector_index` est `READY` / queryable.
2. Ouvrir Google Colab et importer `7_notebooks/11_books_enriched_rag.ipynb` (version consolidée E2). Menu Exécution → Modifier le type d'exécution → GPU T4 (ou autre GPU compatible). Enregistrer une copie si nécessaire.
3. Dans les secrets Colab (icône clé), vérifier `MONGODB_URI_TEMPLATE` et `MONGODB_PASSWORD`, puis autoriser l'accès du notebook aux deux secrets. Voir § 3.
4. Laisser `RUN_VALIDATION = False` et `RUN_CUSTOM_DEMO = False` pour éviter de rejouer automatiquement les requêtes. Exécution → Tout exécuter. Attendre la fin effective des cellules, notamment les messages `MongoDB connection: PASS`, `Enriched schema and identifiers: PASS`, `Index: PASS`, `Embedding model validation: PASS`, `SLM loading: PASS`, `Book cover interface: READY`.
5. Dans l'interface, choisir le mode, saisir une demande, régler le nombre de livres (1–5) et, éventuellement, les filtres Auteur et Catégorie. Cliquer sur Rechercher.
6. Pour conserver un résultat RAG, utiliser le bouton de sauvegarde. Garder les captures d'écran et les fichiers JSON hors du dépôt tant que leur contenu n'a pas été vérifié.

Pour la soutenance, effectuer ces vérifications avant de présenter. Les temps historiques de 1 à 3 secondes mesurent les requêtes après chargement des modèles, pas le démarrage de Colab.

## 2. Environnements et outils

| Outil | Usage | Configuration |
|---|---|---|
| PyCharm / Python | Audit, DataPrep, scripts, versionnement | Interpréteur du projet et `requirements.txt` ; vérifier `ftfy==6.3.1` et `langdetect==1.0.9` pour l'orchestrateur DataPrep |
| Colab GPU T4 | Notebooks 09 et 11 | Connexion Internet et GPU ; modèles téléchargés depuis Hugging Face |
| Colab CPU | Notebook 10 | Accès Atlas, fichier ZIP des embeddings |
| MongoDB Atlas | Stockage et Vector Search | Cluster utilisé pendant le projet, collection `books_enriched`, index `vector_index` |
| MongoDB Compass | Exploration et pipelines d'agrégation | Connexion au même cluster, onglet Aggregations |
| Git / GitHub | Code, notebooks, documentation | Pas de secrets, données brutes ou embeddings volumineux |

Le notebook 11 installe notamment `pymongo==4.20.2` et `sentence-transformers==5.7.0`. Il utilise PyTorch et Transformers de l'environnement Colab. Ne pas modifier les versions arbitrairement avant la soutenance. Le mode CPU de Qwen n'a pas été validé comme solution interactive ; un essai historique CPU était très lent.

## 3. Configuration Atlas et secrets Colab

| Paramètre | Valeur |
|---|---|
| Base | `book_recommendation_db` |
| Collection finale | `books_enriched` |
| Nombre de documents | 5 193 |
| Index Vector Search | `vector_index` |
| Champ vectoriel | `embedding` |
| Dimensions | 768 |
| Similarity cosine | `cosine` |
| Modèle d'embedding | `intfloat/multilingual-e5-base` |
| SLM | `Qwen/Qwen2.5-1.5B-Instruct` |
| Utilisateur de base de données | `book_reco_app` (adapter dans les notebooks si le compte change) |

Dans Atlas, vérifier le compte sous Database Access et l'accès réseau sous Network Access. Autoriser uniquement les accès nécessaires à la connexion, conformément à la politique du compte. Compass et Colab peuvent nécessiter des autorisations réseau différentes. Ne pas publier de mot de passe, de token ni d'URI contenant des identifiants.

Dans Colab, créer ou vérifier les secrets suivants :

- `MONGODB_URI_TEMPLATE` : URI modèle Atlas de type `mongodb+srv://<db_username>:<db_password>@HOTE_DU_CLUSTER/...` ; conserver les marqueurs pour le notebook 10.
- `MONGODB_PASSWORD` : mot de passe brut du compte MongoDB, sans encodage manuel. Le notebook 11 extrait l'hôte et transmet les identifiants séparément ; le notebook 10 encode les identifiants dans l'URI.

Les valeurs réelles doivent rester dans les secrets Colab. Aucun secret Hugging Face n'est configuré dans les notebooks 09–11 ; les modèles utilisés sont publics. En cas de changement d'accès, vérifier les conditions de téléchargement.

### Définition de l'index (reconstruction seulement)

Dans Atlas, sélectionner Vector Search / JSON Editor, base `book_recommendation_db`, collection `books_enriched`, nom **`vector_index`**.

```json
{
  "fields": [
    {"type": "vector", "path": "embedding", "numDimensions": 768, "similarity": "cosine"},
    {"type": "filter", "path": "author_filter"},
    {"type": "filter", "path": "category_filter"},
    {"type": "filter", "path": "theme_filter"},
    {"type": "filter", "path": "vectorization_strategy"}
  ]
}
```

Les deux index de prototypes (`books_vector_index`, `books_sample_vector_index`) sont conservés. Le troisième emplacement a été libéré en supprimant l'index de démonstration `sample_mflix.movies.default`. La suppression d'un index ne supprime pas ses documents. Ne pas créer un quatrième index sur ce cluster gratuit.

## 4. Utiliser l'interface de recherche

| Mode | Fonctionnement |
|---|---|
| Recherche sémantique en direct | E5-base encode la demande, Atlas retourne les plus proches vecteurs ; déduplication simple ; pas de sélection Qwen |
| RAG complet (GPU) | E5-base + Atlas + sélection contrôlée par Qwen ; un candidat peut être rejeté ; jusqu'à 5 résultats |
| Résultat RAG enregistré | Affiche un résultat historique, sans recalculer la demande |

**Demande** : phrase en français ou en anglais. Préciser le contenu, le genre, l'ambiance et les contraintes utiles. La limite E5 est de 512 tokens, préfixe compris.

**Auteur** : champ facultatif, nom exact du catalogue. La casse et les espaces sont normalisés ; les variantes orthographiques ne sont pas toutes fusionnées.

**Catégorie** : champ facultatif, libellé exact du catalogue, généralement en anglais. Les deux filtres sont combinés (ET logique) et appliqués avant le classement vectoriel. Laisser les champs vides pour une recherche libre. Le texte de la demande peut aussi mentionner un genre ou un auteur, mais cela ne remplace pas un filtre exact.

**Thèmes** : ils sont affichés dans les résultats. Le notebook 11 consolidé ne présente pas de champ Thème dans son interface, même si `theme_filter` est indexé dans Atlas. Ne pas saisir `space adventures` dans Catégorie en supposant qu'il s'agit du même champ.

**Score Atlas** : proximité vectorielle, pas une note attribuée par les lecteurs ni une probabilité de pertinence. Les couvertures sont chargées depuis des URL externes et peuvent être indisponibles.

## 5. Configurations de recherche prêtes à essayer

Les effectifs ci-dessous ont été calculés sur les 5 193 documents de `books_enriched_prepared.json` avec les mêmes règles de normalisation que l'import Atlas. Ils attestent la présence des valeurs de filtres, mais pas la pertinence des futures réponses ni le nombre final de recommandations. Les documents peuvent représenter plusieurs éditions d'un même ouvrage.

### A — Démonstration RAG déjà exécutée (à privilégier)

- **Mode :** RAG complet (GPU)
- **Demande :** Je recherche des romans policiers avec une enquête criminelle, un détective et un meurtre mystérieux.
- **Auteur :** laisser vide
- **Catégorie :** laisser vide
- **Livres :** 5
- **Résultat historique :** cinq recommandations avec couvertures ; quatre évaluées très pertinentes et une partiellement pertinente. Parmi les titres : *Murder in Georgetown*, *Survival of the Fittest*, *Dead Lagoon*, *Booked to Die*, *Twilight Eyes*. Rejouer avant de montrer en direct ; il ne s'agit pas d'une garantie.

### B — Filtre auteur (nouvelle requête proposée)

- **Mode :** Recherche sémantique en direct
- **Demande :** Je recherche des romans policiers avec un meurtre, des suspects et une enquête à résoudre.
- **Auteur :** `Agatha Christie`
- **Catégorie :** laisser vide
- **Livres :** 3
- **Périmètre vérifié :** 7 documents ; exemples présents : *And Then There Were None*, *Three Act Tragedy*, *N or M?*. Vérifier que chaque auteur affiché est Agatha Christie. La déduplication peut réduire le nombre de résultats.

### C — Filtre catégorie (nouvelle requête proposée)

- **Mode :** Recherche sémantique en direct
- **Demande :** Je cherche des romans de science-fiction sur les voyages spatiaux et les rencontres extraterrestres.
- **Auteur :** laisser vide
- **Catégorie :** `science fiction`
- **Livres :** 5
- **Périmètre vérifié :** 34 documents ; exemples présents : *The Light of Other Days*, *K-Pax*, *Year's Best SF 7*. Le filtre ne couvre pas tous les romans de science-fiction, car certains sont classés `fiction`.

### D — Deux filtres combinés (nouvelle requête proposée)

- **Mode :** Recherche sémantique en direct
- **Demande :** Je recherche des histoires de science-fiction avec des voyages dans l'espace et des vaisseaux mystérieux.
- **Auteur :** `Arthur C. Clarke`
- **Catégorie :** `fiction`
- **Livres :** 3
- **Périmètre vérifié :** 9 documents ; exemples présents : *Childhood's End*, *2061: Odyssey Three*, *3001: The Final Odyssey*. Vérifier la concordance de l'auteur et, dans Atlas/Compass, de la catégorie ; l'interface n'affiche pas la catégorie sur les cartes.

### E — Deux filtres combinés, exemple policier (nouvelle requête proposée)

- **Mode :** Recherche sémantique en direct, puis RAG complet pour comparer
- **Demande :** Je cherche des enquêtes de police avec le détective Harry Bosch, des indices et des crimes mystérieux.
- **Auteur :** `Michael Connelly`
- **Catégorie :** `fiction`
- **Livres :** 3
- **Périmètre vérifié :** 18 documents ; exemples présents : *The Black Echo*, *The Black Ice*, *The Concrete Blonde*.

### F — Recherche de voyages (nouvelle requête proposée)

- **Mode :** Recherche sémantique en direct
- **Demande :** Je recherche des récits de voyages en voiture à travers les États-Unis, à la découverte de petites villes et de paysages.
- **Auteur :** laisser vide
- **Catégorie :** `travel`
- **Livres :** 3
- **Périmètre vérifié :** 21 documents ; exemples présents : *The Lost Continent: Travels in Small-Town America*, *Travels With Charley: In Search of America*, *Route 66 Postcards*.

### G — Abstention RAG déjà exécutée

- **Mode :** RAG complet (GPU)
- **Demande :** Je cherche un manuel technique en français consacré exclusivement à la réparation des moteurs de tracteurs de 2026.
- **Auteur et Catégorie :** laisser vides
- **Livres :** 5
- **Résultat historique :** dix candidats récupérés, aucun retenu, statut `model_abstained`, temps total 2,32 s. Ce test montre une abstention sur un cas, pas une garantie universelle.

### Ordre conseillé à l'oral

Présenter A (RAG en direct), B ou D (filtres et recherche vectorielle), puis G (abstention). Les autres exemples servent de réserve. Tester les nouvelles configurations avant la soutenance, et conserver les résultats effectivement obtenus. Ne pas présenter les exemples de titres présents comme un classement déjà calculé.

## 6. Rejouer la validation et conserver un secours

- Pour rejouer les trois requêtes D4 historiques, passer `RUN_VALIDATION = True` dans la cellule D4.2, garder `RUN_ALL_REFERENCE_TESTS = True`, puis l'exécuter sur GPU. Le fichier `rag_validation_D4.json` est exporté à la fin. Repasser à `False` pour la démonstration ordinaire.
- Pour relire un résultat : bouton « Importer un résultat enregistré », sélectionner un fichier JSON du RAG. Le fichier de validation contient une liste et l'interface prend son premier résultat. Le mode archive affiche la demande et les recommandations historiques, sans recalcul.
- Le mode archive du notebook 11 nécessite le démarrage du notebook ; ce n'est pas un mode autonome hors connexion. Si Atlas, Internet ou Colab sont indisponibles, utiliser les captures d'écran ou les résultats JSON conservés localement. Indiquer clairement qu'il s'agit d'une exécution antérieure.
- La démonstration de secours ne doit pas être présentée comme une recherche en direct.

## 7. Reconstruire la chaîne de traitement (uniquement si nécessaire)

### Étape 1 — Audit et DataPrep dans PyCharm

Placer les quatre sources originales dans `1_data/raw/` : `Books.csv`, `Users.csv`, `Ratings.csv`, `BookCrossingThemes.csv`. Le fichier `2_src/common/config.py` centralise les chemins, l'encodage UTF-8 et les séparateurs (point-virgule pour BookCrossingThemes, virgule pour les autres).

Depuis la racine du dépôt, dans l'environnement Python du projet :

```shell
python -m pip install -r requirements.txt
python 2_src/1_audit/run_audit.py
python 2_src/2_dataprep/run_dataprep.py
```

Avant le dernier appel, vérifier `AUDIT_REFERENCE` dans `run_dataprep.py` : la version archivée référence `20261202_210702_178594`. L'inventaire correspondant doit être disponible, ou la référence doit être adaptée après validation du nouvel audit. L'orchestrateur DataPrep exécute deux passes et vérifie leur reproductibilité ; il exige notamment les versions exactes de ftfy et langdetect. Ne pas relancer sur des fichiers de travail non sauvegardés. Les rapports sont sous `4_reports/audit/` et `4_reports/dataprep/`.

### Étape 2 — Préparer les textes D1

Les quatre fichiers bibliographiques traités utilisés sont `books_clean.csv`, `book_enrichment.csv`, `book_categories.csv`, `book_themes.csv`. Les scripts `01_build_book_sample.py` et `02_prepare_embedding_texts.py` de `2_src/5_machine_learning/` portent sur le prototype et ses règles de préparation. Le catalogue enrichi a été construit séparément en réutilisant ces règles. Le fichier d'entrée final à conserver est `books_enriched_prepared.json` (5 193 livres). La régénération automatisée D1 depuis les CSV n'est pas encore livrée sous forme de script autonome dans le dépôt ; conserver ce JSON validé pour reproduire les étapes suivantes.

### Étape 3 — Vectorisation (notebook 09, Colab GPU)

Importer `books_enriched_prepared.json` lorsque demandé. Exécuter le notebook 09. Vérifier 5 193 ISBN, dimensions 768, valeurs finies, normes L2, puis télécharger `books_enriched_embeddings.zip` (contient `books_enriched_embedded.json` et `books_enriched_embedding_report.json`). Le notebook contrôle l'empreinte SHA-256 exacte du fichier préparé validé.

### Étape 4 — Importation / indexation (notebook 10 consolidé, Colab CPU)

**Attention : cette étape écrit dans Atlas.** Les documents sont remplacés ou ajoutés par ISBN ; ne pas relancer pour simplement rechercher des livres. Utiliser l'archive des embeddings validée, autoriser les secrets, exécuter dans l'ordre. Le notebook vérifie l'empreinte SHA-256 historique des embeddings ; si une nouvelle génération produit des différences numériques, analyser et valider le nouveau rapport avant d'actualiser cette empreinte. Ne pas désactiver les contrôles pour contourner une erreur.

Si la création automatique de l'index échoue, vérifier le quota, puis créer l'index via Atlas selon § 3. Relancer uniquement le contrôle de disponibilité et D3.5/D3.6 après avoir confirmé `queryable: True`. Télécharger `books_enriched_mongodb_report.json` et vérifier `status: PASS`. Le test de référence doit retrouver son ISBN avec un score de 1 (à la tolérance numérique près).

### Étape 5 — Recommandation (notebook 11 consolidé, Colab GPU)

Reprendre le démarrage rapide du § 1. Aucune écriture MongoDB n'est nécessaire pour la recherche. Les notebooks 01–08 documentent les expérimentations ; ils ne sont pas des prérequis d'exécution du moteur final.

## 8. Agrégations et Compass

Ouvrir Compass, se connecter via la chaîne de connexion Atlas en saisissant les identifiants localement, ouvrir `book_recommendation_db` → `books_enriched` → Aggregations → TEXT. Charger/coller le contenu de chaque JSON, puis Run. Les trois pipelines sont consultatifs.

| Fichier (destination proposée : `3_database/mongodb/`) | Contrôle |
|---|---|
| `01_vectorization_strategies.json` | 4 510 description seule ; 681 description + métadonnées ; 2 métadonnées seules |
| `02_top_10_themes.json` | Thèmes dominants : family dynamics and relationships (846), crime thrillers and detective drama (590) |
| `03_top_10_crime_authors.json` | Regroupement par auteur normalisé, top 10 du thème policier |

Ces pipelines ont été exécutés dans Compass. Les deux premiers ont également été exécutés dans le notebook 10 via PyMongo. Les JSON livrés ont été reconstitués à partir des requêtes validées. Les effectifs comptent des documents, pas nécessairement des œuvres uniques.

## 9. Résolution des incidents fréquents

| Symptôme | Action |
|---|---|
| Colab a perdu sa session | Les variables et fichiers de `/content` peuvent avoir disparu ; relancer uniquement le notebook 11 pour la démonstration, réimporter le JSON historique si nécessaire |
| Secret absent / accès refusé | Vérifier les deux noms de secrets et l'autorisation d'accès du notebook ; vérifier le compte MongoDB et l'accès réseau |
| `Index ready: False` | Interroger `collection.list_search_indexes()` ; vérifier la collection, le nom exact `vector_index`, le statut et `queryable` |
| Aucun index détecté | Vérifier le quota et la collection dans Atlas ; ne pas réimporter les données |
| Champ `embedding_model` absent | Incident corrigé dans le notebook 10 consolidé. Vérifier la provenance du modèle avant d'ajouter la métadonnée ; ne pas relancer l'import si la collection actuelle a déjà été corrigée |
| Aucun résultat avec filtre | Contrôler le libellé exact de la catégorie et le nom de l'auteur ; essayer sans filtre ou avec un seul filtre ; le RAG peut aussi s'abstenir |
| GPU indisponible | Ne pas forcer Qwen sur CPU pour une démonstration ; utiliser des résultats historiques et captures. La recherche vectorielle seule peut fonctionner sur CPU si le notebook a pu être initialisé |
| Couverture absente | Dépendance externe ; utiliser le titre, l'auteur, l'ISBN et la description |
| Résultats peu pertinents | Affiner la demande, essayer un filtre exact et comparer la recherche vectorielle avec le RAG. Ne pas assimiler le score à une probabilité |

## 10. Intégration dans GitHub et contrôle avant publication

- À la racine : `README.md` définitif.
- `7_notebooks/` : notebooks 09, 10 et 11 (10 et 11 consolidés) ; conserver 01–08.
- `3_database/mongodb/` : les trois JSON des pipelines.
- `6_documentation/` : ce fichier `GUIDE_UTILISATION.md`, études et bilans. Conserver séparément les supports de soutenance selon leur taille.
- Conserver les rapports de validation non sensibles et les captures vérifiées ; ne pas publier les gros fichiers de données ni les secrets. Le `.gitignore` ignore `*.json` : ajouter en fin de fichier l'exception ciblée `!3_database/mongodb/*.json` si les pipelines sont à cet emplacement. Ne pas supprimer l'exclusion globale.
- Examiner les changements dans PyCharm ou avec `git status`, vérifier le contenu des notebooks (y compris les sorties), des captures et des fichiers de configuration. Ne sélectionner que les fichiers attendus. Effectuer un commit puis un push lorsque les livrables sont prêts.

## 11. Checklist avant soutenance

- [ ] Atlas disponible ; 5 193 documents ; `vector_index` queryable.
- [ ] Notebook 11 consolidé exécuté de bout en bout sur GPU.
- [ ] Requête A, un filtre auteur ou catégorie, et G testés.
- [ ] Résultats historiques et captures disponibles localement.
- [ ] PowerPoint et texte oral disponibles localement.
- [ ] Aucun secret visible à l'écran ou publié sur GitHub.
- [ ] Le statut des versions consolidées et les limites de pertinence sont expliqués.

**Sources internes :** notebooks 09 et 10/11 consolidés E2, `books_enriched_prepared.json`, `books_enriched_mongodb_report.json`, `rag_validation_D4.json`, captures de la démonstration et de Compass, archive PyCharm. Les exemples nouveaux sont des scénarios à valider, pas des résultats mesurés.
