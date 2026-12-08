import re
from datetime import datetime
from urllib.parse import urlparse

from pydantic import BaseModel, Field, HttpUrl, field_validator


class LinkCreate(BaseModel):
    target_url: HttpUrl = Field(
        ...,
        description="Adresse à raccourcir, avec http:// ou https://",
        examples=["https://github.com"],
    )
    title: str | None = Field(
        default=None,
        max_length=200,
        description="Titre affiché dans la liste ; par défaut le nom de domaine",
    )
    custom_slug: str | None = Field(
        default=None,
        min_length=3,
        max_length=64,
        description="Fin de l'adresse courte : lettres, chiffres, - et _",
    )

    @field_validator("custom_slug")
    @classmethod
    def validate_slug(cls, v: str | None) -> str | None:
        if v is None:
            return None
        cleaned = v.strip().lower()
        if not cleaned:
            return None

        # On accepte aussi une adresse collée en entier : http://hote/r/abc -> abc
        if cleaned.startswith(("http://", "https://")):
            parsed = urlparse(cleaned)
            path = parsed.path.strip("/")
            if path.startswith("r/"):
                cleaned = path[2:].strip("/")
            elif path:
                cleaned = path
            elif parsed.netloc:
                cleaned = parsed.netloc.split(":")[0]

        cleaned = cleaned.lstrip("/")
        if cleaned.startswith("r/"):
            cleaned = cleaned[2:].lstrip("/")

        if not cleaned:
            return None

        if len(cleaned) < 3 or len(cleaned) > 64:
            raise ValueError("L'identifiant court doit comporter entre 3 et 64 caractères.")

        if not re.match(r"^[a-zA-Z0-9_-]+$", cleaned):
            raise ValueError(
                f"L'identifiant '{cleaned}' est invalide : seuls les lettres, chiffres, tirets (-) et underscores (_) sont autorisés."
            )

        reserved = {"api", "r", "docs", "health", "static", "openapi.json", "submit"}
        if cleaned in reserved:
            raise ValueError(f"'{cleaned}' est un mot-clé réservé par l'application et ne peut pas servir d'identifiant.")

        return cleaned


class LinkUpdate(BaseModel):
    """L'adresse courte ne change pas : seuls la destination et le titre sont modifiables."""
    target_url: HttpUrl = Field(..., description="Nouvelle adresse de destination")
    title: str | None = Field(default=None, max_length=200, description="Vide : le nom de domaine")


class LinkResponse(BaseModel):
    id: int
    slug: str
    target_url: str
    title: str
    created_at: datetime
    short_url: str
    clicks: int = 0
    in_redis_cache: bool = False


class PopularLink(BaseModel):
    slug: str
    clicks: int


class DashboardData(BaseModel):
    total_links: int
    total_clicks: int
    links: list[LinkResponse]
    popular_links: list[PopularLink]
