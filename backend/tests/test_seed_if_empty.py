"""The hosted demo loads Sandbox data only into an empty database and never erases anything."""

import sys

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.models import Business
from scripts import seed_demo
from tests import factories as f


def test_if_empty_skips_a_database_with_businesses(
    db: Session, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    f.business(db, "Already Here")
    db.commit()
    monkeypatch.setattr(sys, "argv", ["seed_demo", "--if-empty"])
    monkeypatch.setattr(seed_demo, "_session_factory", lambda: lambda: db)
    monkeypatch.setattr("alembic.command.upgrade", lambda *a, **k: None)
    seed_demo.main()
    assert "skipped" in capsys.readouterr().out
    assert db.execute(select(func.count(Business.id))).scalar_one() == 1
