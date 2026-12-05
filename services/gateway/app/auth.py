"""Login lookup and JWT issue/verify for the gateway.

The gateway connects as the Postgres owner only for the login lookup (it needs
to read the private tables without a caller identity yet). It never returns PII:
the response carries a masked name and the role/district/language only.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import jwt
import psycopg

from .config import Settings
from .masking import mask_name


def lookup_identity(settings: Settings, login_id: str) -> dict | None:
    dsn = (
        f"host={settings.postgres_host} port={settings.postgres_port} "
        f"dbname={settings.postgres_db} user={settings.postgres_user} "
        f"password={settings.postgres_password}"
    )
    with psycopg.connect(dsn, connect_timeout=3) as conn:
        row = conn.execute(
            "SELECT name, district, preferred_language FROM farmer.farmers WHERE farmer_id = %s",
            (login_id,),
        ).fetchone()
        if row:
            return {
                "role": "farmer",
                "display_name_masked": mask_name(row[0]),
                "district": row[1],
                "language": row[2] or "hi",
            }
        row = conn.execute(
            "SELECT name, role, district, languages FROM app.staff WHERE staff_id = %s",
            (login_id,),
        ).fetchone()
        if row:
            languages = (row[3] or "en").split("|")
            return {
                "role": row[1],
                "display_name_masked": mask_name(row[0]),
                "district": row[2],
                "language": languages[0] or "en",
            }
    return None


def issue_token(settings: Settings, identity: dict) -> str:
    now = datetime.now(timezone.utc)
    claims = {
        "sub": identity["user_id"],
        "role": identity["role"],
        "district": identity.get("district"),
        "language": identity.get("language"),
        "iat": now,
        "exp": now + timedelta(minutes=settings.jwt_ttl_minutes),
    }
    return jwt.encode(claims, settings.jwt_secret, algorithm="HS256")


def decode_token(settings: Settings, token: str) -> dict:
    return jwt.decode(token, settings.jwt_secret, algorithms=["HS256"])
