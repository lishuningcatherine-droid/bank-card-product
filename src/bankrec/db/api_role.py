"""The public API's read-only database role on a cloud database (DESIGN §27.18).

``create_or_reset`` makes the role with a random password and the grants of migrations 0001 and 0015 (SELECT on
``prod``, INSERT/DELETE on ``analytics.ranking_events``, nothing on ``staging``); ``check`` proves those limits by
connecting as the role. Connection strings and passwords are never printed or logged.
"""

from __future__ import annotations

import re
import secrets
from pathlib import Path
from urllib.parse import quote, urlsplit, urlunsplit

import psycopg
from psycopg import sql

ROLE = "bankrec_api"
ENV_KEY = "NEON_API_DATABASE_URL"


def _plain(url: str) -> str:
    """A libpq URL (without SQLAlchemy's ``+psycopg``)."""
    return re.sub(r"^postgresql\+psycopg://", "postgresql://", url)


def role_url(owner_url: str, password: str, role: str = ROLE) -> str:
    """The owner's connection string with the role's name and password (SQLAlchemy form)."""
    u = urlsplit(_plain(owner_url))
    host = u.hostname or ""
    netloc = f"{quote(role, safe='')}:{quote(password, safe='')}@{host}" + (f":{u.port}" if u.port else "")
    return urlunsplit(("postgresql+psycopg", netloc, u.path, u.query, u.fragment))


def _grants(role: str) -> list[sql.Composed]:
    r = sql.Identifier(role)
    return [
        sql.SQL("GRANT USAGE ON SCHEMA prod TO {}").format(r),
        sql.SQL("GRANT SELECT ON ALL TABLES IN SCHEMA prod TO {}").format(r),
        sql.SQL("ALTER DEFAULT PRIVILEGES IN SCHEMA prod GRANT SELECT ON TABLES TO {}").format(r),
        sql.SQL("REVOKE ALL ON SCHEMA staging FROM {}").format(r),
        sql.SQL("REVOKE ALL ON ALL TABLES IN SCHEMA staging FROM {}").format(r),
        sql.SQL("GRANT USAGE ON SCHEMA analytics TO {}").format(r),
        sql.SQL("GRANT INSERT, DELETE ON analytics.ranking_events TO {}").format(r),
        sql.SQL("GRANT SELECT (anon_id) ON analytics.ranking_events TO {}").format(r),
    ]


def create_or_reset(owner_url: str, role: str = ROLE) -> str:
    """Create the role (or set a new password if it exists), apply its grants, return its connection string.

    A role made with SQL is an ordinary role (a role made in the Neon console is a member of neon_superuser)."""
    password = secrets.token_urlsafe(32)  # about 190 bits, above Neon's password-strength minimum
    with psycopg.connect(_plain(owner_url), autocommit=True) as c:
        exists = c.execute("SELECT 1 FROM pg_roles WHERE rolname = %s", (role,)).fetchone()
        verb = "ALTER ROLE {} WITH LOGIN PASSWORD {}" if exists else "CREATE ROLE {} WITH LOGIN PASSWORD {}"
        c.execute(sql.SQL(verb).format(sql.Identifier(role), sql.Literal(password)))
        for g in _grants(role):
            c.execute(g)
    return role_url(owner_url, password, role)


def write_env(path: Path, value: str, key: str = ENV_KEY) -> None:
    """Set ``key=value`` in a dotenv file (replacing an earlier line), readable by the owner only."""
    lines = path.read_text(encoding="utf-8").splitlines() if path.exists() else []
    lines = [ln for ln in lines if not re.match(rf"^\s*{re.escape(key)}\s*=", ln)] + [f"{key}={value}"]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    path.chmod(0o600)


def read_env(path: Path, key: str = ENV_KEY) -> str | None:
    if not path.exists():
        return None
    for ln in path.read_text(encoding="utf-8").splitlines():
        m = re.match(rf"^\s*{re.escape(key)}\s*=\s*(.*)$", ln)
        if m:
            return m.group(1).strip().strip("'\"")
    return None


def check(api_url: str) -> dict[str, bool]:
    """What the role can do: each value must be True for a correctly limited role."""
    out: dict[str, bool] = {}
    with psycopg.connect(_plain(api_url)) as c:

        def ok(q: str) -> bool:
            try:
                with c.transaction():
                    c.execute(q)
                return True
            except psycopg.errors.InsufficientPrivilege:
                return False

        out["reads prod.products"] = ok("SELECT count(*) FROM prod.products")
        out["cannot read staging"] = not ok("SELECT count(*) FROM staging.page_snapshots")
        out["cannot write prod"] = not ok(
            "UPDATE prod.products SET official_name = official_name WHERE false"
        )
        row = c.execute(
            "SELECT r.rolsuper OR r.rolcreaterole OR coalesce(bool_or(pg_has_role(r.oid, n.oid, 'member')), false) "
            "FROM pg_roles r LEFT JOIN pg_roles n ON n.rolname = 'neon_superuser' "
            "WHERE r.rolname = current_user GROUP BY r.rolsuper, r.rolcreaterole"
        ).fetchone()
        out["has no admin rights"] = row is not None and not row[0]
    return out
