import logging
import secrets
import string
from urllib.parse import urlparse

from psycopg.errors import UniqueViolation

from app.core.config import get_settings
from app.core.database import get_pg_connection, get_redis
from app.models.link import DashboardData, LinkCreate, LinkResponse, LinkUpdate, PopularLink

logger = logging.getLogger(__name__)

ALPHABET = string.ascii_lowercase + string.digits


def _title_or_domain(title: str | None, url: str) -> str:
    if title and title.strip():
        return title.strip()
    return urlparse(url).netloc or url[:50]


def generate_random_slug(length: int = 6) -> str:
    return "".join(secrets.choice(ALPHABET) for _ in range(length))


class SlugAlreadyExistsError(Exception):
    pass


class LinkNotFoundError(Exception):
    pass


async def create_short_link(data: LinkCreate) -> LinkResponse:
    """Insère le lien dans PostgreSQL puis le met en cache dans Redis."""
    settings = get_settings()
    redis = get_redis()
    target_url_str = str(data.target_url)

    title = _title_or_domain(data.title, target_url_str)

    slug = data.custom_slug if data.custom_slug else generate_random_slug()

    # Slug tiré au hasard déjà pris : on retente, 4 essais au total.
    for attempt in range(4):
        try:
            async with get_pg_connection() as conn:
                cursor = await conn.execute(
                    """
                    INSERT INTO urls (slug, target_url, title, created_at)
                    VALUES (%s, %s, %s, NOW())
                    RETURNING id, slug, target_url, title, created_at
                    """,
                    (slug, target_url_str, title),
                )
                row = await cursor.fetchone()
                break
        except UniqueViolation:
            if data.custom_slug:
                raise SlugAlreadyExistsError(f"Le slug '{data.custom_slug}' est déjà utilisé.")
            if attempt == 3:
                raise RuntimeError("Impossible de générer un slug unique. Veuillez réessayer.")
            slug = generate_random_slug()

    # PostgreSQL fait foi ; Redis sert la redirection et compte les visites.
    pipe = redis.pipeline()
    pipe.set(f"url:{row['slug']}", target_url_str)
    pipe.setnx(f"clicks:{row['slug']}", 0)
    pipe.zadd("popular_urls", {row['slug']: 0}, nx=True)
    await pipe.execute()

    short_url = f"{settings.base_url.rstrip('/')}/r/{row['slug']}"
    return LinkResponse(
        id=row["id"],
        slug=row["slug"],
        target_url=row["target_url"],
        title=row["title"],
        created_at=row["created_at"],
        short_url=short_url,
        clicks=0,
        in_redis_cache=True,
    )


async def resolve_slug_and_record_click(slug: str) -> str:
    """Renvoie l'adresse d'origine et compte la visite."""
    redis = get_redis()
    slug = slug.strip().lower()

    target_url = await redis.get(f"url:{slug}")

    if not target_url:  # absent du cache : on relit PostgreSQL
        async with get_pg_connection() as conn:
            cursor = await conn.execute(
                "SELECT target_url FROM urls WHERE slug = %s",
                (slug,),
            )
            row = await cursor.fetchone()
            if not row:
                raise LinkNotFoundError(f"Lien court inexistant pour le slug '{slug}'.")
            target_url = row["target_url"]

        await redis.set(f"url:{slug}", target_url)

    pipe = redis.pipeline()
    pipe.incr(f"clicks:{slug}")
    pipe.zincrby("popular_urls", 1, slug)
    await pipe.execute()

    return target_url


async def get_dashboard_data() -> DashboardData:
    """Les 50 derniers liens (PostgreSQL) avec leurs visites (Redis)."""
    settings = get_settings()
    redis = get_redis()

    async with get_pg_connection() as conn:
        cursor = await conn.execute(
            """
            SELECT id, slug, target_url, title, created_at
            FROM urls
            ORDER BY id DESC
            LIMIT 50
            """
        )
        rows = await cursor.fetchall()

    if not rows:
        return DashboardData(
            total_links=0,
            total_clicks=0,
            links=[],
            popular_links=[],
        )

    # Un seul aller-retour Redis pour tous les compteurs.
    pipe = redis.pipeline()
    for row in rows:
        pipe.get(f"clicks:{row['slug']}")
        pipe.exists(f"url:{row['slug']}")
    redis_results = await pipe.execute()

    total_clicks = 0
    links: list[LinkResponse] = []

    for idx, row in enumerate(rows):
        clicks_raw = redis_results[idx * 2]
        is_cached_raw = redis_results[idx * 2 + 1]

        clicks = int(clicks_raw) if clicks_raw else 0
        total_clicks += clicks

        links.append(
            LinkResponse(
                id=row["id"],
                slug=row["slug"],
                target_url=row["target_url"],
                title=row["title"],
                created_at=row["created_at"],
                short_url=f"{settings.base_url.rstrip('/')}/r/{row['slug']}",
                clicks=clicks,
                in_redis_cache=bool(is_cached_raw),
            )
        )

    # Les 5 plus visités, depuis le sorted set.
    top_raw = await redis.zrevrange("popular_urls", 0, 4, withscores=True)
    popular_links = [
        PopularLink(slug=slug, clicks=int(score))
        for slug, score in top_raw
        if int(score) > 0
    ]

    return DashboardData(
        total_links=len(links),
        total_clicks=total_clicks,
        links=links,
        popular_links=popular_links,
    )


async def delete_link(slug: str) -> None:
    """Supprime le lien de PostgreSQL, puis son cache et ses compteurs dans Redis."""
    slug = slug.strip().lower()
    async with get_pg_connection() as conn:
        cursor = await conn.execute("DELETE FROM urls WHERE slug = %s RETURNING id", (slug,))
        if await cursor.fetchone() is None:
            raise LinkNotFoundError(f"Lien court inexistant pour le slug '{slug}'.")

    pipe = get_redis().pipeline()
    pipe.delete(f"url:{slug}", f"clicks:{slug}")
    pipe.zrem("popular_urls", slug)
    await pipe.execute()


async def update_link(slug: str, data: LinkUpdate) -> None:
    """Met à jour PostgreSQL, puis remplace l'adresse en cache dans Redis."""
    slug = slug.strip().lower()
    target_url = str(data.target_url)
    title = _title_or_domain(data.title, target_url)
    async with get_pg_connection() as conn:
        cursor = await conn.execute(
            "UPDATE urls SET target_url = %s, title = %s WHERE slug = %s RETURNING id",
            (target_url, title, slug),
        )
        if await cursor.fetchone() is None:
            raise LinkNotFoundError(f"Lien court inexistant pour le slug '{slug}'.")

    # Sans ça, la redirection continuerait d'envoyer vers l'ancienne adresse.
    await get_redis().set(f"url:{slug}", target_url)
