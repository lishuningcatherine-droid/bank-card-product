"""The read-only API role for a cloud database (DESIGN §27.18): its grants are proved by connecting as it."""

from __future__ import annotations

from pathlib import Path

import psycopg
import pytest

from bankrec.db import api_role

pytestmark = pytest.mark.db
ROLE = "bankrec_api_roletest"


def test_role_url_keeps_host_database_and_options() -> None:
    url = api_role.role_url(
        "postgresql://owner:s3cret@ep-x.us-east-2.aws.neon.tech/neondb?sslmode=require", "p/w+", ROLE
    )
    assert url == f"postgresql+psycopg://{ROLE}:p%2Fw%2B@ep-x.us-east-2.aws.neon.tech/neondb?sslmode=require"
    assert "owner" not in url and "s3cret" not in url


def test_env_file_line_is_replaced_and_owner_only(tmp_path: Path) -> None:
    f = tmp_path / ".env"
    f.write_text("BANKREC_CONTACT_EMAIL=x\nNEON_API_DATABASE_URL=old\n")
    api_role.write_env(f, "new")
    assert f.read_text() == "BANKREC_CONTACT_EMAIL=x\nNEON_API_DATABASE_URL=new\n"
    assert api_role.read_env(f) == "new"
    assert f.stat().st_mode & 0o077 == 0


def test_created_role_reads_prod_and_nothing_more(engine, db_url: str) -> None:  # type: ignore[no-untyped-def]
    url = api_role.create_or_reset(db_url, ROLE)
    try:
        assert api_role.check(url) == {
            "reads prod.products": True,
            "cannot read staging": True,
            "cannot write prod": True,
            "has no admin rights": True,
        }
        # a second call resets the password: the old connection string stops working
        url2 = api_role.create_or_reset(db_url, ROLE)
        assert url2 != url
        with pytest.raises(psycopg.OperationalError):
            psycopg.connect(url.replace("+psycopg", "")).close()
        assert all(api_role.check(url2).values())
    finally:
        with psycopg.connect(db_url.replace("+psycopg", ""), autocommit=True) as c:
            c.execute(f"DROP OWNED BY {ROLE}")
            c.execute(f"DROP ROLE {ROLE}")
