# bdnosql-project

consigne du projet : PROJET NOSQL


Le but de ce projet est de constituer une application web simple, avec au moins une page avec un formulaire qui puisse récupérer des données écrites par un utilisateur et qui les persiste dans au moins deux systemes différents parmi : postgresql - redis - mongodb - neo4j - elasticsearch
Le projet doit avoir au moins un fichier docker compose qui orchestre donc au moins 3 docker (un pour la partie server, et un par techno de stockage)
Le format de restitution est un espace sur github - 
Je dois pourvoir git clone, jouer docker compose up pour interagir avec l'interface web, lancer au moins deux terminaux pour me connecter à chacun des systemes de persistance et constater la persistance.
La date limite de publication du projet sur github est le 13 novembre.
Comme discuté nous passerons l'aprés midi du 19 novembre à présenter les projet à la classe pour échanger sur vos réalisations.
Vous pouvez vous mettre par équipe de 2 ou 3 pour faire ces réalisations, merci de remplir le tableau ci aprés avec vos noms et url de projet.

---

# ⚡ SwiftLink — Raccourcisseur d'URL & Analytics Temps Réel

**SwiftLink** est une application web moderne illustrant une **architecture de stockage hybride** conforme aux standards de l'ingénierie logicielle : elle associe un **SGBD relationnel (PostgreSQL 18)** pour la persistance ACID durable et un **magasin NoSQL en mémoire (Redis 8)** pour le cache sub-milliseconde et les compteurs atomiques temps réel.

---

## 🏗️ Architecture & Rôle des Systèmes

Chaque système remplit un rôle technique précis et non redondant :

| Service | Image / Techno | Rôle Architectural | Justification Technique |
| :--- | :--- | :--- | :--- |
| **`api`** | Python 3.13 + FastAPI | Serveur web asynchrone & API REST | Gestion non-bloquante avec `psycopg_pool` async et `redis.asyncio`. |
| **`postgres`** | `postgres:18-alpine` | Stockage relationnel persistant (table `urls`) | **Source de vérité durable** : contrainte d'unicité sur les slugs, horodatage, transactions ACID. |
| **`redis`** | `redis:8-alpine` | Magasin NoSQL clé-valeur en mémoire | **Performance & Analytics** : cache de redirection (`url:{slug}`), compteurs de clics atomiques (`INCR clicks:{slug}`), classement dynamique en direct via Sorted Set (`popular_urls`). |

---

## 🚀 Lancer le Projet

### Prérequis
- Docker et Docker Compose installés sur votre machine.

### Démarrage en 1 commande

```bash
git clone <url-du-repo>
cd bdnosql-project
docker compose up --build
```

L'application démarre et initialise automatiquement les tables et connexions :
- **Interface Web interactive** : [http://localhost:8000](http://localhost:8000)
- **Documentation OpenAPI (Swagger)** : [http://localhost:8000/docs](http://localhost:8000/docs)
- **Endpoint Healthcheck** : [http://localhost:8000/health](http://localhost:8000/health)

---

Terminal 1 — PostgreSQL :

```bash
docker compose exec postgres psql -U app -d nosql
SELECT * FROM submissions;
```

Terminal 2 — MongoDB :

```bash
docker compose exec mongo mongosh -u app -p app --authenticationDatabase admin nosql
db.submissions.find()
```

Les données survivent à un `docker compose down` puis `docker compose up` (volumes nommés). `docker compose down -v` les supprime.

## API

| Méthode | Route               | Description                          |
|---------|---------------------|--------------------------------------|
| GET     | `/`                 | Formulaire + données des deux bases  |
| POST    | `/api/submissions`  | Crée une entrée (JSON `name`, `email`, `message`) |
| GET     | `/api/submissions`  | Liste les entrées des deux bases     |
| GET     | `/health`           | État des connexions                  |
| GET     | `/docs`             | Documentation Swagger                |

## Déploiement

Sur le serveur : copier `.env.example` en `.env`, changer les mots de passe, puis `docker compose up -d --build`. Les bases ne sont pas exposées sur Internet, seul le port de l'API l'est.