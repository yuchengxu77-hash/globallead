from datetime import datetime, timedelta, timezone

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import inspect, text


def test_0001_upgrade_preserves_company_user_organization_and_session(setup_database):
    from app.auth import cookie, digest, passwords
    from app.main import app

    config = Config("alembic.ini")
    command.upgrade(config, "0001")
    token = "a" * 43
    with setup_database.begin() as db:
        org = db.scalar(text("INSERT INTO organizations (id,name) VALUES (gen_random_uuid(),'Before') RETURNING id"))
        user = db.scalar(text(
            "INSERT INTO users (id,organization_id,email,password_hash,role) "
            "VALUES (gen_random_uuid(),:org,'before@example.com',:hash,'admin') RETURNING id"
        ), {"org": org, "hash": passwords.hash("before-deploy-password")})
        db.execute(text(
            "INSERT INTO companies (id,organization_id,name,domain,country,industry,notes) "
            "VALUES (gen_random_uuid(),:org,'Before company','before.invalid','','','')"
        ), {"org": org})
        db.execute(text(
            "INSERT INTO login_sessions (id,user_id,token_hash,expires_at) "
            "VALUES (gen_random_uuid(),:user,:hash,:expires)"
        ), {"user": user, "hash": digest(token), "expires": datetime.now(timezone.utc) + timedelta(hours=1)})
    command.upgrade(config, "head")
    command.check(config)
    with TestClient(app, base_url="https://testserver", cookies={cookie: token}) as client:
        profile = client.get("/api/v1/auth/me").json()
        assert profile["id"] == str(user) and profile["organization"] == "Before"
        companies = client.get("/api/v1/companies").json()["items"]
        assert [c["name"] for c in companies] == ["Before company"]
        assert client.get("/api/v1/search-jobs").json()["total"] == 0
    command.downgrade(config, "0001")
    assert not inspect(setup_database).has_table("search_jobs")
    with setup_database.connect() as db:
        assert db.scalar(text("SELECT count(*) FROM companies")) == 1
        assert db.scalar(text("SELECT count(*) FROM login_sessions")) == 1
