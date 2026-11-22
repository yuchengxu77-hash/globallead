import os
from uuid import uuid4

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session
from sqlalchemy.schema import CreateSchema, DropSchema


@pytest.fixture
def isolated_database():
    database_url = os.environ.get("TEST_DATABASE_URL")
    if not database_url:
        pytest.skip("Set TEST_DATABASE_URL to run PostgreSQL integration tests")
    admin_engine = create_engine(database_url)
    schema = "test_" + uuid4().hex
    with admin_engine.begin() as connection:
        connection.execute(CreateSchema(schema))
    scoped = make_url(database_url).update_query_dict({"options": f"-csearch_path={schema}"})
    engine = create_engine(scoped)
    try:
        yield engine
    finally:
        engine.dispose()
        with admin_engine.begin() as connection:
            connection.execute(DropSchema(schema, cascade=True))
        admin_engine.dispose()


@pytest.fixture
def setup_database(isolated_database, monkeypatch):
    monkeypatch.setenv("DATABASE_URL", isolated_database.url.render_as_string(hide_password=False))
    import app.db

    monkeypatch.setattr(app.db, "engine", isolated_database)
    return isolated_database


@pytest.fixture
def app_with_accounts(setup_database, monkeypatch):
    from app.auth import passwords
    from app.main import app
    from app.models import Organization, User

    monkeypatch.setattr("app.main.engine", setup_database)
    config = Config("alembic.ini")
    command.upgrade(config, "head")
    command.check(config)
    with Session(setup_database) as db, db.begin():
        password_hash = passwords.hash("integration-test-password")
        for label in ("alpha", "beta"):
            organization = Organization(name=label)
            db.add(organization)
            db.flush()
            db.add(User(
                organization_id=organization.id, email=f"{label}@example.com",
                password_hash=password_hash, role="admin",
            ))
    return app
