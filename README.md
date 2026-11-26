# Moteur de Recommandation de Livres - Architecture Big Data (MongoDB & Apache Spark)

Ce projet s'inscrit dans la continuité d'une première analyse exploratoire réalisée sous **SQL et Power BI** sur le jeu de données *Book crossing* (~271 000 livres, ~278 000 utilisateurs, ~1,15 millions d'interactions).L'objectif est de passer d'un tableau de bord descriptif à un **moteur de recommandation hybride** capable de gérer la volumétrie et l'enrichissement textuel.

## Architecture technique

* **DataPrep et enrichissement (Python) :** Nettoyage des encodages corrompus (`ftfy`), normalisation géographique ISO (`pycountry`) et fusion avec des résumés et thèmes littéraires (*Bookcrossing with Themes*).
* **Stockage NoSQL (MongoDB & Atlas) :** Modélisation orientée document avec dénormalisation des statistiques de votes (`stats`) et des résumés (`enrichment`).
* **Calcul distribué & ML (Apache Spark / Google Colab) :** *(A venir)* Filtrage collaboratif (ALS) sur le million d'interactions et de recommandations par similarité textuelle sur les résumés.

## Modélisation NoSQL (MongoDB)

Contrairement au modèle en étoile relationnel utilisé dans Power BI, les données ont été structurées en **3 collections** :
1. `books` : Catalogue dénormalisé intégrant les métadonnées, les statistiques pré-calculées (notes implicites vs explicites) et les résumés/thèmes lorsqu'ils existent.
2. `users` : Profils lecteurs nettoyés (pays normalisés et tranches d'âges valides).
3. `ratings` : Journal complet des interactions (`user_id`, `isbn`, `ratings`) destiné à alimenter Apache Spark.

## Journal d'avancement

* **Etape 1 (Data Engineering) :** Script `preparer_collections.py` opérationnel. Génération de `books.jsonl`, `users.jsonl`, `ratings.jsonl` en UTF-8 propre.
* **Etape 2 (MongoDB) :** *En cours - Import dans MongoDB Compass/Navicat et requêtes d'agrégation.*
*  **Etape 3 (Spark MLib) :** *A venir.*