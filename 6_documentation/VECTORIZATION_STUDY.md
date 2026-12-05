# Étude comparative des méthodes de vectorisation

**Projet :** Book Recommendation  
**Date :** 5 décembre 2026  
**Version :** 2  
**Statut :** E5-base validé provisoirement pour le prototype ; validation sur catalogue réel et intégration Atlas à réaliser.

## 1. Contexte et problématique

Le projet vise à développer un moteur de recommandation de livres capable de répondre à une requête formulée en langage naturel.

L'objectif est de retrouver les ouvrages dont le contenu correspond le mieux aux attentes exprimées par l'utilisateur.

La solution envisagée repose sur la vectorisation des descriptions des livres, leur stockage dans MongoDB Atlas et leur comparaison avec une requête utilisateur à l'aide de la Cosine Similarity.

À terme, un Small Language Model (SLM) pourra exploiter les résultats de la recherche vectorielle pour formuler une réponse contextualisée selon une architecture RAG (Retrieval-Augmented Generation).

La problématique étudiée est la suivante :

**Quelle méthode de vectorisation est la plus adaptée à notre moteur de recommandation de livres, compte tenu des caractéristiques du catalogue et des contraintes techniques du projet ?**

## 2. Critères de sélection

| Critère | Importance | Justification |
|---|---|---|
| Pertinence sémantique | Très élevée | Comprendre le sens des descriptions et des requêtes |
| Multilinguisme | Très élevée | Permettre des recherches dans différentes langues |
| Dimensions des embeddings | Élevée | Maîtriser le volume des données vectorielles |
| Longueur maximale des séquences | Élevée | Limiter la perte d'information par troncature |
| Ressources de calcul | Élevée | Permettre une utilisation dans Google Colab |
| Compatibilité technique | Élevée | Intégrer les vecteurs dans MongoDB Atlas |
| Licence | Élevée | Disposer de conditions d'utilisation compatibles avec le projet |
| Documentation | Moyenne | Faciliter l'intégration et la reproductibilité |

Le multilinguisme constitue une exigence fonctionnelle du système, sans imposer initialement une solution technique particulière.

Deux stratégies sont envisageables : utiliser directement des embeddings multilingues ou traduire les textes et les requêtes vers une langue commune.

La première stratégie est privilégiée pour le prototype afin de limiter les transformations et de conserver les descriptions dans leur langue originale.

## 3. Comparaison des méthodes de vectorisation

### 3.1. Bag of Words

Bag of Words représente un document à partir des occurrences des termes de son vocabulaire.

Cette méthode est simple à mettre en œuvre et relativement interprétable. Elle ne représente toutefois pas directement le sens des mots ni leur contexte.

Elle produit généralement des vecteurs creux (sparse vectors).

### 3.2. TF-IDF

TF-IDF (Term Frequency – Inverse Document Frequency) pondère les termes en fonction de leur fréquence dans un document et de leur importance relative dans le corpus.

Cette méthode permet de réduire l'influence des termes très fréquents et de valoriser les termes discriminants.

Elle constitue une référence pertinente pour la recherche lexicale.

Ses principales limites concernent la dépendance au vocabulaire, la difficulté à rapprocher des formulations différentes et la dimension potentiellement élevée des vecteurs.

### 3.3. Embeddings statiques

Les méthodes Word2Vec, GloVe et FastText représentent les mots sous forme de vecteurs denses.

Elles permettent de capturer certaines relations sémantiques entre les mots.

La représentation d'un document nécessite cependant une agrégation des vecteurs de ses mots. Cette approche peut entraîner une perte d'information contextuelle.

Ces méthodes ont été étudiées qualitativement, sans expérimentation spécifique dans le cadre de cette étude.

### 3.4. Embeddings sémantiques contextualisés

Les modèles de type Sentence Transformers permettent de construire une représentation vectorielle dense d'une phrase ou d'un document.

Ils facilitent le rapprochement de textes dont le sens est similaire, même lorsque leur vocabulaire diffère.

Cette propriété présente un intérêt particulier pour les requêtes formulées en langage naturel.

Les principales contraintes concernent les ressources de calcul, les caractéristiques du modèle préentraîné et la longueur maximale des séquences.

### 3.5. Synthèse comparative

| Méthode | Type de représentation | Prise en compte du sens | Positionnement |
|---|---|---|---|
| Bag of Words | Creuse | Limitée | Référence pédagogique |
| TF-IDF | Creuse | Principalement lexicale | Baseline expérimentale |
| Embeddings statiques | Dense | Partielle | Alternative étudiée |
| Sentence Transformers | Dense | Contextualisée | Approche privilégiée |

Une recherche hybride combinant recherche lexicale et recherche sémantique constitue également une perspective intéressante.

Il s'agit d'une stratégie de recherche combinée et non d'une méthode de vectorisation unique.

## 4. Expérimentation pédagogique

### 4.1. Protocole

Un catalogue fictif de six livres répartis en trois thèmes a été construit :

- Romans policiers.
- Science-fiction.
- Jardinage.

Les mêmes descriptions ont été utilisées pour comparer TF-IDF et les embeddings sémantiques produits par le modèle paraphrase-multilingual-MiniLM-L12-v2.

La Cosine Similarity a été utilisée pour comparer les représentations vectorielles.

### 4.2. Comparaison des similarités entre livres

| Indicateur | TF-IDF initial | TF-IDF avec Stop Words | MiniLM |
|---|---:|---:|---:|
| Premier voisin appartenant au même thème | 4/6 | 6/6 | 6/6 |
| Similarité minimale entre livres du même thème | 0,088 | 0,131 | 0,697 |
| Similarité maximale entre thèmes différents | 0,243 | 0,000 | 0,231 |

Les deux approches permettent de rapprocher les ouvrages appartenant à un même thème après adaptation du traitement lexical.

Les valeurs absolues de similarité ne sont toutefois pas directement assimilables à des mesures de performance comparables entre modèles.

### 4.3. Recherche à partir d'une requête utilisateur

La requête étudiée est :

« Je recherche un livre sur une mission spatiale. »

Deux livres du catalogue sont considérés comme pertinents.

| Indicateur | TF-IDF avec Stop Words | MiniLM |
|---|---:|---:|
| Precision@2 | 50 % | 100 % |
| Recall@2 | 50 % | 100 % |

Une reformulation de la requête TF-IDF utilisant des termes connus du catalogue a également permis d'atteindre 100 % pour les deux indicateurs.

Cette reformulation illustre l'importance du vocabulaire dans une recherche lexicale, mais introduit un biais lié à la connaissance préalable des descriptions.

### 4.4. Interprétation

Les embeddings sémantiques présentent un intérêt pour la recherche en langage naturel, notamment lorsque les termes utilisés dans la requête diffèrent de ceux du catalogue.

Cette expérimentation reste pédagogique. Elle repose sur six livres fictifs et une requête principale. Elle ne permet pas de généraliser les performances observées à l'ensemble du catalogue.

## 5. Comparaison des modèles préentraînés

Quatre modèles disponibles sur Hugging Face ont été retenus pour une comparaison documentaire.

| Modèle | Dimensions | Longueur maximale | Multilinguisme | Licence |
|---|---:|---:|---|---|
| paraphrase-multilingual-MiniLM-L12-v2 | 384 | 128 tokens | 50 langues | Apache 2.0 |
| multilingual-e5-small | 384 | 512 tokens | Environ 100 langues | MIT |
| multilingual-e5-base | 768 | 512 tokens | Environ 100 langues | MIT |
| BGE-M3 | 1 024 | 8 192 tokens | Plus de 100 langues | MIT |

Les caractéristiques sont issues des Model Cards officielles.

Pour les modèles E5, les métadonnées Hugging Face recensent 94 langues, tandis que la documentation présente une couverture linguistique d'environ 100 langues. Cette couverture ne garantit pas des performances uniformes dans toutes les langues.

### 5.1. Impact des dimensions sur le stockage

Pour une représentation brute en float32, chaque dimension nécessite quatre octets.

| Modèle | Octets par vecteur | Volume pour 5 229 vecteurs |
|---|---:|---:|
| MiniLM | 1 536 | 8,03 Mo |
| E5-small | 1 536 | 8,03 Mo |
| E5-base | 3 072 | 16,06 Mo |
| BGE-M3 | 4 096 | 21,42 Mo |

Le nombre de 5 229 correspond à une estimation de référence issue de l'audit initial du catalogue enrichi, avant consolidation définitive.

Ces volumes théoriques n'incluent ni les métadonnées, ni les structures BSON, ni les index vectoriels de MongoDB.

Les coûts de calcul et les performances réelles des quatre modèles n'ont pas fait l'objet d'un benchmark comparatif.

### 5.2. Protocole comparatif complémentaire

Après le choix initial d’E5-small fondé sur la documentation et la troncature, les quatre modèles ont été exécutés sur CPU dans Google Colab avec Sentence Transformers 5.7.0. Les six descriptions fictives de la section 4 ont été conservées. Les catégories servent aux jugements de pertinence, non à la vectorisation.

Le jeu commun comprend neuf requêtes, trois par catégorie, avec une formulation directe, indirecte et en anglais pour chaque catégorie. Les descriptions sont en français.

| ID | Catégorie | Type | Requête | Livres pertinents (ID) |
|---|---|---|---|---|
| 1 | Policier | Directe | Je recherche un roman policier. | 1, 2 |
| 2 | Policier | Indirecte | Une histoire dans laquelle il faut découvrir qui a commis un crime. | 1, 2 |
| 3 | Policier | Interlingue | I would like to read a detective story. | 1, 2 |
| 4 | Science-fiction | Directe | Je recherche un livre sur une mission spatiale. | 3, 4 |
| 5 | Science-fiction | Indirecte | Une histoire de découverte de mondes lointains. | 3, 4 |
| 6 | Science-fiction | Interlingue | I am looking for a book about a space mission. | 3, 4 |
| 7 | Jardinage | Directe | Je recherche un livre sur le jardinage. | 5, 6 |
| 8 | Jardinage | Indirecte | Comment faire pousser ses propres végétaux ? | 5, 6 |
| 9 | Jardinage | Interlingue | I would like to learn how to grow plants. | 5, 6 |

Les embeddings sont normalisés L2. Les modèles E5 utilisent les préfixes `passage: ` et `query: ` ; MiniLM et BGE-M3 sont évalués sans ces préfixes. BGE-M3 est testé uniquement en représentation dense. Les livres sont classés par Cosine Similarity décroissante.

Precision@2 = nombre de livres pertinents parmi les deux premiers / 2. Recall@2 = nombre de livres pertinents retrouvés parmi les deux premiers / nombre total de livres pertinents. Ici, les deux indicateurs coïncident car chaque requête possède exactement deux livres pertinents. Le Top-1 mesure la proportion de requêtes dont le premier résultat est pertinent.

### 5.3. Résultats comparatifs

| Modèle | Résultats pertinents sur 18 | Precision@2 moyenne | Recall@2 moyen | Top-1 pertinent |
|---|---:|---:|---:|---:|
| MiniLM | 18 | 100 % | 100 % | 100 % |
| E5-small | 16 | 88,89 % | 88,89 % | 100 % |
| E5-base | 18 | 100 % | 100 % | 100 % |
| BGE-M3 | 17 | 94,44 % | 94,44 % | 100 % |

E5-small classe un livre de jardinage en deuxième position pour la requête 4 et un roman policier pour la requête 5. BGE-M3 commet également cette seconde erreur. MiniLM et E5-base retrouvent les deux livres pertinents pour les neuf requêtes. Les trois requêtes en anglais réussissent pour les quatre modèles (Precision@2 et Recall@2 de 100 %).

L’exploration préalable d’E5-small sur cinq formulations de science-fiction avait donné 90 % de Precision@2 et de Recall@2 moyens. Ce résultat ne constitue pas un benchmark commun et ne doit pas être confondu avec celui des neuf requêtes.

Les jugements de pertinence reposent sur les catégories du catalogue fictif ; deux requêtes avaient déjà été utilisées lors de l’exploration. Ce protocole ne constitue donc pas un test indépendant ni une preuve de supériorité générale. Les scores absolus de Cosine Similarity ne sont pas directement comparables entre espaces vectoriels.

## 6. Analyse quantitative du risque de troncature

### 6.1. Objectif

La longueur maximale des séquences constitue un critère déterminant pour le choix du modèle.

Une description trop longue peut être tronquée lors de sa vectorisation, entraînant une perte potentielle d'informations utiles à la recommandation.

Une expérimentation complémentaire a donc été réalisée sur les descriptions réelles du fichier BookCrossingThemes.csv.

### 6.2. Population étudiée

| Indicateur | Résultat |
|---|---:|
| Lignes sources | 70 622 |
| Descriptions manquantes | 0 |
| Descriptions vides | 0 |
| Descriptions exploitables | 70 622 |
| Descriptions textuelles distinctes | 4 880 |

La déduplication des descriptions est uniquement utilisée pour optimiser l'expérimentation. Elle ne constitue pas une déduplication des livres.

### 6.3. Longueur des descriptions avant tokenisation

Le nombre cumulé de mots et de signes de ponctuation a été estimé à l'aide d'une expression régulière.

| Longueur | Lignes sources | Textes distincts | Proportion des textes distincts |
|---|---:|---:|---:|
| Moins de 250 | 63 824 | 4 439 | 90,96 % |
| 250 à 349 | 5 831 | 374 | 7,66 % |
| 350 à 450 | 960 | 66 | 1,35 % |
| Plus de 450 | 7 | 1 | 0,02 % |

La longueur maximale observée est de 458 éléments textuels.

Cette mesure reste approximative, car elle inclut également certains chiffres et symboles et ne reproduit pas le fonctionnement d'un tokenizer.

### 6.4. Protocole de tokenisation

Les tokenizers de MiniLM, d’E5-small et d’E5-base ont été chargés à l'aide de la bibliothèque Transformers.

La tokenisation a été réalisée :

- Sans troncature.
- Sans padding.
- Avec les tokens spéciaux.
- Avec le préfixe passage: pour les deux modèles E5.
- Par lots de 128 descriptions.

Aucun embedding n'a été généré durant cette expérimentation.

### 6.5. Résultats sur les descriptions distinctes

| Indicateur | MiniLM | E5-small | E5-base |
|---|---:|---:|---:|
| Limite maximale | 128 | 512 | 512 |
| Longueur moyenne | 138,19 | 140,19 | 140,19 |
| Longueur médiane | 93 | 95 | 95 |
| Troisième quartile | 217,25 | 219,25 | 219,25 |
| Longueur maximale | 554 | 556 | 556 |
| Descriptions dépassant la limite | 2 131 | 6 | 6 |
| Proportion concernée | 43,6680 % | 0,1230 % | 0,1230 % |
| Total des tokens | 674 391 | 684 151 | 684 151 |
| Tokens potentiellement perdus | 256 098 | 156 | 156 |
| Proportion de tokens potentiellement perdus | 37,9747 % | 0,0228 % | 0,0228 % |
| Dépassement maximal | 426 | 44 | 44 |
| Dépassement moyen des textes concernés | 120,18 | 26 | 26 |

Les deux modèles E5 permettent de traiter intégralement 99,877 % des descriptions distinctes étudiées.

Le nombre de descriptions concernées par la troncature diminue de 99,72 % par rapport à MiniLM, avec 384 dimensions pour E5-small et 768 pour E5-base.


### 6.6. Confirmation sur les lignes sources

| Indicateur | MiniLM | E5-small | E5-base |
|---|---:|---:|---:|
| Lignes concernées | 31 568 | 96 | 96 |
| Proportion concernée | 44,70 % | 0,1359 % | 0,1359 % |
| Proportion de tokens potentiellement perdus | 39,1166 % | 0,0220 % | 0,0220 % |

Les tokens potentiellement perdus sur les lignes sources sont au nombre de 3 860 271 pour MiniLM et de 2 203 pour chacun des deux modèles E5.

Les résultats sur les lignes sources confirment la tendance observée sur les descriptions distinctes.


### 6.7. Analyse qualitative des exceptions

Les six descriptions dépassant la limite d'E5-small ont été inspectées.

Les dépassements observés sont compris entre 9 et 44 tokens, représentant entre 1,73 % et 7,91 % de la longueur des descriptions concernées.

Les contenus potentiellement tronqués comprennent des commentaires critiques, des références à d'autres ouvrages ainsi que certaines informations relatives aux personnages et aux genres littéraires.

Certaines de ces informations pourraient être utiles à la recommandation.

Une faible proportion de tokens perdus ne garantit donc pas une absence de conséquences sémantiques.

### 6.8. Conclusion de l'expérimentation

La capacité maximale de 512 tokens apparaît adaptée à la quasi-totalité des descriptions du corpus actuel.

Le recours à un modèle de capacité supérieure n'est donc pas justifié par le seul critère de longueur des descriptions.

La mesure complémentaire d’E5-base confirme des longueurs identiques à E5-small pour les 4 880 descriptions distinctes (aucune différence, écart maximal nul). Les indicateurs de troncature sont identiques sur les deux périmètres. Les deux tokenizers sont de type XLMRobertaTokenizer, avec un vocabulaire de 250 002 entrées. L’identité des longueurs ne prouve pas l’identité des identifiants de tokens.

Par rapport à MiniLM, E5-base réduit de 99,72 % le nombre de descriptions distinctes tronquées et de 99,94 % le nombre de tokens potentiellement perdus. Les six exceptions identifiées pour E5-small sont également les six exceptions d’E5-base en matière de longueur ; leur contenu tronqué n’a pas été inspecté séparément avec E5-base. La troncature de BGE-M3 n’a pas été mesurée.

## 7. Choix technique retenu

Le choix initial d’E5-small, documenté dans la V1, est révisé à la suite des expérimentations complémentaires. Le modèle `intfloat/multilingual-e5-base` est retenu provisoirement pour le prototype.

| Critère | MiniLM | E5-small | E5-base | BGE-M3 |
|---|---:|---:|---:|---:|
| Precision@2 / Recall@2 | 100 % | 88,89 % | 100 % | 94,44 % |
| Descriptions distinctes tronquées | 43,6680 % | 0,1230 % | 0,1230 % | Non mesuré |
| Dimensions | 384 | 384 | 768 | 1 024 |
| Stockage brut estimé (5 229 vecteurs) | 8,03 Mo | 8,03 Mo | 16,06 Mo | 21,42 Mo |
| Exécution CPU sur catalogue fictif | Validée | Validée | Validée | Validée |

E5-base associe la meilleure pertinence observée (à égalité avec MiniLM), une couverture textuelle presque intégrale, un entraînement orienté recherche d’informations, une capacité multilingue et une licence MIT. Ses 768 dimensions doublent le stockage brut par rapport à E5-small, mais restent inférieures aux 1 024 dimensions de BGE-M3. L’acceptabilité du coût réel reste à vérifier.

MiniLM reste la référence comparative prioritaire sur les livres réels. E5-small reste une alternative plus compacte et BGE-M3 une piste pour des recherches plus complexes, notamment hybrides. Aucun cinquième modèle n’est évalué à ce stade.

Le choix constitue un compromis argumenté, non une démonstration de supériorité absolue. Il a été validé provisoirement après la mesure complémentaire de troncature.

## 8. Configuration technique

| Paramètre | Valeur retenue |
|---|---|
| Modèle | intfloat/multilingual-e5-base |
| Type de représentation | Dense embeddings |
| Dimensions | 768 |
| Longueur maximale | 512 tokens |
| Normalisation L2 | Activée |
| Préfixe des descriptions | passage: |
| Préfixe des requêtes | query: |
| Mesure de similarité | Cosine Similarity |
| Bibliothèque | Sentence Transformers |
| Environnement de calcul | Google Colab |
| Stockage et recherche | MongoDB Atlas |

Les préfixes sont ajoutés lors de la préparation des textes pour le modèle, indépendamment de leur langue.

Ils ne sont pas intégrés aux descriptions sources.

Les descriptions et les requêtes doivent être vectorisées avec le même modèle et une configuration compatible.

Les embeddings des autres modèles ne seront pas réutilisés avec E5-base, même lorsque deux modèles partagent une dimension identique. Un changement de modèle impose de régénérer les vecteurs du catalogue et des requêtes et de vérifier ou recréer l’index selon sa configuration.

L’index vectoriel Atlas devra être configuré avec `numDimensions: 768` et `similarity: "cosine"`. Cette configuration est prévue, mais l’index n’a pas encore été créé.

Le notebook 04 a validé six vecteurs E5-base de forme (6, 768), de type float32, finis et de norme L2 unitaire, sur CPU. Les paramètres sont centralisés dans le notebook ; leur externalisation reste à réaliser.

Le nom du modèle, sa révision et les paramètres de vectorisation devront être conservés pour assurer la traçabilité.

## 9. Stratégie de traitement des descriptions

Les descriptions originales seront conservées intégralement.

Le nettoyage général des données sera séparé de la préparation spécifique à la vectorisation, conformément à la règle RG15 du projet.

La stratégie retenue prévoit :

- La conservation de la langue originale.
- L'identification de la langue des descriptions lors du DataPrep.
- L'absence de traduction systématique.
- L'absence de suppression systématique des Stop Words pour les embeddings sémantiques.
- La mesure des longueurs avant vectorisation.
- L'identification et la documentation des dépassements.
- Une troncature contrôlée pour le prototype.

Le Chunking sélectif des descriptions dépassant 512 tokens constitue une perspective d'amélioration.

Pour les livres dépourvus de description, une représentation fondée sur les métadonnées disponibles pourra être étudiée.

Cette représentation ne devra pas être assimilée à une description sémantique complète du contenu du livre.

## 10. Architecture cible

Le processus envisagé comprend les étapes suivantes :

1. Nettoyage et consolidation des données dans PyCharm.
2. Préparation des descriptions dans Google Colab.
3. Génération des embeddings avec E5-base.
4. Stockage des documents et des vecteurs dans MongoDB Atlas.
5. Création d'un index de recherche vectorielle.
6. Vectorisation de la requête utilisateur.
7. Recherche des livres les plus pertinents par Cosine Similarity.
8. Application éventuelle de filtres sur les métadonnées.
9. Transmission des résultats à un SLM.
10. Génération d'une réponse contextualisée selon une architecture RAG.

Les étapes relatives à MongoDB Atlas et au SLM constituent la cible technique à valider lors des prochains prototypes.

## 11. Limites de l'étude

- L'expérimentation comparative initiale repose sur un catalogue fictif de six livres.
- Les quatre modèles ont été comparés sur neuf requêtes fictives ; la pertinence sur les livres réels reste à mesurer.
- Les jugements de pertinence sont fondés sur les catégories et le jeu de test n’est pas indépendant.
- La troncature de BGE-M3 n’a pas été mesurée.
- L'analyse de troncature porte sur les descriptions brutes.
- Les descriptions distinctes ne correspondent pas nécessairement à des livres distincts.
- La distribution linguistique réelle du catalogue reste à mesurer.
- Trois requêtes en anglais sur des descriptions fictives françaises ont été testées avec succès ; les performances multilingues sur le catalogue réel restent inconnues.
- Les révisions exactes des modèles et des tokenizers n'ont pas été figées.
- Les ressources de calcul et les temps de traitement n'ont pas été comparés expérimentalement.
- La perte de tokens ne constitue pas une mesure directe de la perte d'information sémantique.

## 12. Perspectives d'amélioration

- Comparer E5-base et MiniLM sur un échantillon de 50 à 100 livres réels après DataPrep.
- Construire plusieurs requêtes de test avec des jugements de pertinence.
- Mesurer Precision@K et Recall@K.
- Tester des requêtes et descriptions de langues différentes.
- Reproduire l'analyse de troncature après le DataPrep.
- Expérimenter le Chunking sélectif.
- Comparer la recherche sémantique à une recherche hybride.
- Étudier une stratégie de traduction si les performances multilingues sont insuffisantes.
- Évaluer les ressources de calcul et les coûts de stockage réels.

## 13. Références documentaires

### Méthodes de vectorisation

- Scikit-learn — Feature extraction, Text feature extraction.  
  https://scikit-learn.org/stable/modules/feature_extraction.html

- Reimers, N. et Gurevych, I. (2019). Sentence-BERT: Sentence Embeddings using Siamese BERT-Networks.  
  https://aclanthology.org/D19-1410/

### Model Cards officielles

- Sentence Transformers — paraphrase-multilingual-MiniLM-L12-v2.  
  https://huggingface.co/sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2

- Intfloat — multilingual-e5-small.  
  https://huggingface.co/intfloat/multilingual-e5-small

- Intfloat — multilingual-e5-base.  
  https://huggingface.co/intfloat/multilingual-e5-base

- Beijing Academy of Artificial Intelligence — BGE-M3.  
  https://huggingface.co/BAAI/bge-m3

Date de consultation indiquée dans la V1 : 5 décembre 2026. Références conservées sans nouvelle consultation pour cette mise à jour.

## 14. Traçabilité expérimentale

Les expérimentations sont destinées au dossier 7_notebooks du dépôt GitHub. Les références ci-dessous distinguent les versions déjà sauvegardées des mises à jour en cours.

| Notebook | Objet | Commit de référence |
|---|---|---|
| 01_decouverte_vectorisation.ipynb | Bag of Words, TF-IDF et Cosine Similarity | 6bcf72d |
| 02_decouverte_embeddings.ipynb | Embeddings sémantiques et recommandation | ec8c941 |
| 03_analyse_troncature.ipynb | Analyse quantitative et qualitative de la troncature | 1262b76 |

| 03_analyse_troncature.ipynb (version enrichie) | Mesure complémentaire E5-base | À committer |
| 04_mongodb_vector_search.ipynb | Comparaison des quatre modèles et configuration E5-base | À télécharger et committer |

Les trois versions initiales des notebooks ont fait l’objet d’une validation par redémarrage de l’environnement et exécution complète. Les nouvelles cellules du notebook 03 ont été exécutées avec succès et les six contrôles de sauvegarde ont été confirmés. Le notebook 04 a été exécuté progressivement jusqu’à la validation de la configuration E5-base. Le redémarrage et l’exécution intégrale de ces nouvelles versions restent à réaliser. La connexion Atlas n’est pas encore établie.

La V1 de cette étude est référencée par le commit `2ce980d`. La V2 sera sauvegardée avec les notebooks actualisés ; aucun identifiant de commit futur n’est anticipé.

## 15. Conclusion générale

L’étude documentaire et les expérimentations réalisées conduisent à privilégier les embeddings sémantiques denses pour le moteur de recommandation de livres.

Le choix initial d’E5-small a été révisé après comparaison des quatre modèles. E5-base atteint 100 % de Precision@2 et de Recall@2 sur les neuf requêtes fictives, à égalité avec MiniLM, tout en permettant de traiter sans troncature 99,877 % des 4 880 descriptions distinctes du corpus brut.

E5-base est donc retenu provisoirement pour le prototype MongoDB Atlas, avec 768 dimensions, une limite de 512 tokens, une normalisation L2 et la Cosine Similarity.

La pertinence sur les livres réels, la reproductibilité complète des notebooks actualisés, les ressources de calcul et de stockage ainsi que l’intégration Atlas et RAG restent à valider.
