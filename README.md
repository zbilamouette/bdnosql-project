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

## Vérifier la persistance

Créez un ou deux liens depuis la page, ouvrez-les, puis regardez dans chaque base depuis un terminal.

### PostgreSQL

```bash
docker compose exec postgres psql -U app -d nosql
```

```sql
SELECT id, slug, target_url, created_at FROM urls;
```

Chaque lien créé depuis le formulaire a une ligne, avec son identifiant et sa date de création.

### Redis

```bash
docker compose exec redis redis-cli
```

```redis
KEYS *
GET url:<slug>
GET clicks:<slug>
ZREVRANGE popular_urls 0 -1 WITHSCORES
```

Chaque ouverture de `/r/<slug>` fait un `INCR` sur `clicks:<slug>` et un `ZINCRBY` sur `popular_urls`. PostgreSQL n'est pas touché.

### Après un redémarrage

Les deux bases écrivent dans des volumes Docker nommés (`pg18_data`, et `redis_data` avec l'AOF activé) :

```bash
docker compose down
docker compose up -d
```

Les liens et les compteurs sont toujours là. `docker compose down -v` efface tout.

## API

| Méthode | Route | Rôle |
| :--- | :--- | :--- |
| `GET` | `/` | La page avec le formulaire et la liste des liens |
| `POST` | `/api/links` | Crée un lien (JSON : `target_url`, `title`, `custom_slug`) |
| `GET` | `/api/links` | Liste les liens avec leur nombre de visites |
| `PATCH` | `/api/links/{slug}` | Change la destination ou le titre ; met aussi à jour le cache Redis |
| `DELETE` | `/api/links/{slug}` | Supprime le lien de PostgreSQL et ses clés Redis |
| `GET` | `/r/{slug}` | Redirige (307) vers l'adresse d'origine et compte la visite |
| `GET` | `/health` | État des connexions ; répond 503 si une base est injoignable |
| `GET` | `/docs` | Documentation Swagger |

## Déploiement sur un serveur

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
