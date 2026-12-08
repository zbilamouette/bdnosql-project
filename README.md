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

# SwiftLink

Un raccourcisseur de liens. On colle une adresse dans le formulaire, l'application renvoie une adresse courte (`/r/abc123`) et compte combien de fois elle est ouverte.

Les données vivent dans deux bases :

| Service | Image | Ce qu'il fait |
| :--- | :--- | :--- |
| `api` | Python 3.13, FastAPI | Sert la page web et l'API. |
| `postgres` | `postgres:18-alpine` | Table `urls` : slug unique, adresse d'origine, titre, date de création. C'est la base qui fait foi. |
| `redis` | `redis:8-alpine` | Copie des adresses (`url:{slug}`) pour rediriger sans passer par PostgreSQL, compteur de visites par lien (`clicks:{slug}`) et classement des liens (`popular_urls`, un sorted set). |

Si Redis perd une adresse, la redirection la relit dans PostgreSQL et la remet en cache.

## Lancer le projet

Il faut Docker et Docker Compose.

```bash
git clone <url-du-repo>
cd bdnosql-project
docker compose up --build
```

La table est créée au démarrage. Ensuite :

- la page : http://localhost:8000
- la documentation de l'API : http://localhost:8000/docs
- l'état des connexions : http://localhost:8000/health

## 🔍 Vérifier la Persistance (Démo Soutenance)

Pour valider l'évaluation, ouvrez **deux terminaux distincts** pour vous connecter à chacun des moteurs de stockage.

### Terminal 1 — PostgreSQL (Relationnel ACID)

Connectez-vous au conteneur PostgreSQL :
```bash
docker compose exec postgres psql -U app -d nosql
```

Puis exécutez la requête SQL :
```sql
SELECT id, slug, target_url, created_at FROM urls;
```
> **Constat** : Chaque lien créé via le formulaire y est enregistré avec son identifiant unique auto-incrémenté et son horodatage de création.

---

### Terminal 2 — Redis (NoSQL / En Mémoire)

Connectez-vous au conteneur Redis :
```bash
docker compose exec redis redis-cli
```

Interrogez les clés, compteurs et classements :
```redis
# 1. Lister les clés en cache
KEYS *

# 2. Vérifier la valeur d'une redirection en cache
GET url:<votre_slug>

# 3. Consulter le compteur atomique de clics pour ce lien
GET clicks:<votre_slug>

# 4. Consulter le classement des liens les plus visités (Sorted Set)
ZREVRANGE popular_urls 0 -1 WITHSCORES
```
> **Constat** : Dès qu'un utilisateur clique sur un lien court (`/r/<slug>`), Redis incrémente instantanément le compteur en mémoire via `INCR` sans impacter les performances de la base SQL.

---

### Résistance au Redémarrage

Les deux bases utilisent des volumes Docker nommés (`pg18_data` et `redis_data` avec persistance AOF activée) :
```bash
# Arrêter les conteneurs
docker compose down

# Relancer
docker compose up -d
```
Les données restent intactes. Pour réinitialiser complètement l'environnement, utilisez `docker compose down -v`.

---

## 📡 API REST

| Méthode | Route | Description |
| :--- | :--- | :--- |
| `GET` | `/` | Interface web complète avec formulaire et dashboard interactif |
| `POST` | `/api/links` | Crée un lien court (JSON : `target_url`, `title`, `custom_slug`) |
| `GET` | `/api/links` | Retourne la liste consolidée (PostgreSQL) et les métriques de clics (Redis) |
| `GET` | `/r/{slug}` | Redirection HTTP 307 ultra-rapide vers l'URL d'origine (+ incrément clic) |
| `GET` | `/health` | Diagnostic de connectivité aux deux bases de données |
| `GET` | `/docs` | Documentation interactive Swagger / OpenAPI |

---

## 🌐 Déploiement sur Serveur (VPS)

### GitHub Actions

Le workflow [deploy.yml](.github/workflows/deploy.yml), adapté de celui de
`main`, déploie chaque push sur `main-final` dans `/var/www/nosql`, sur
https://nosql.ggelpm.fr. Il peut aussi être lancé manuellement depuis Actions.
Il remplace donc l'application actuellement déployée à cette adresse.

Il réutilise les secrets `VPS_SSH_KEY` et `POSTGRES_PASSWORD`, ainsi que
`VPS_HOST`, `VPS_USER` et `VPS_PORT` (secrets ou variables, port 22 par défaut).
`POSTGRES_USER`, `POSTGRES_DB` et `API_PORT` gardent les mêmes valeurs par
défaut que le workflow de `main`. Aucun secret MongoDB n'est nécessaire.

L'envoi se fait via tar et SSH, sans rsync. Les fichiers sont écrasés sans
nettoyage global du dossier distant. Docker Compose reconstruit l'API et
retire les conteneurs devenus inutiles, notamment MongoDB. Le contrôle final
vérifie la connexion à PostgreSQL et à Redis.

Le workflow fixe `BASE_URL=https://nosql.ggelpm.fr` et `API_BIND=127.0.0.1`.
La configuration nginx existante reste inchangée si le port de l'API ne
change pas.

**Données :** PostgreSQL 18 utilise le nouveau volume `pg18_data`. Les
anciens volumes `pg_data` et `mongo_data` sont conservés, mais leurs données
ne sont pas migrées vers SwiftLink. Un push ultérieur sur `main` peut
redéployer l'ancienne application au même endroit.

### Déploiement manuel

Pour déployer sur un serveur distant (ex. VPS Debian/Ubuntu) :

1. Cloner le dépôt sur le serveur :
   ```bash
   git clone <url-du-repo> /opt/swiftlink
   cd /opt/swiftlink
   ```
2. Créer le fichier d'environnement :
   ```bash
   cp .env.example .env
   nano .env # Personnalisez vos mots de passe et BASE_URL (ex: https://nosql.votredomaine.fr)
   ```
3. Lancer en tâche de fond :
   ```bash
   docker compose up -d --build
   ```
4. Seul le port HTTP de l'API (8000) est exposé. Configurez un reverse proxy Nginx ou Caddy avec HTTPS (Let's Encrypt) pour pointer sur le port 8000.
