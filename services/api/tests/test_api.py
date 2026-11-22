from uuid import uuid4

from fastapi.testclient import TestClient


def test_health_and_unauthenticated_access(app_with_accounts):
    with TestClient(app_with_accounts, base_url="https://testserver") as client:
        assert client.get("/api/v1/health").json() == {"status": "ok", "database": "ok"}
        assert client.get("/api/v1/companies").status_code == 401
        credentials = {"email": "alpha@example.com", "password": "wrong-password"}
        assert client.post("/api/v1/auth/login", json=credentials).status_code == 403
        login = client.post("/api/v1/auth/login", headers={"X-GlobalLead-Request": "1"}, json=credentials)
        assert login.status_code == 401
        assert "set-cookie" not in login.headers


def test_crud_and_tenant_isolation(app_with_accounts):
    headers = {"X-GlobalLead-Request": "1"}
    with (
        TestClient(app_with_accounts, base_url="https://testserver", headers=headers) as alpha,
        TestClient(app_with_accounts, base_url="https://testserver", headers=headers) as beta,
    ):
        for client, label in ((alpha, "alpha"), (beta, "beta")):
            response = client.post("/api/v1/auth/login", json={
                "email": f"{label}@example.com", "password": "integration-test-password",
            })
            assert response.status_code == 200
            assert response.json()["organization"] == label
            assert "HttpOnly" in response.headers["set-cookie"]
            assert client.get("/api/v1/auth/me").status_code == 200

        payload = {"name": "Integration test company", "domain": "https://WWW.Example.COM/products"}
        assert alpha.post("/api/v1/companies", json={"name": " "}).status_code == 422
        assert alpha.post("/api/v1/companies", json={**payload, "organization_id": str(uuid4())}).status_code == 422
        created = alpha.post("/api/v1/companies", json=payload)
        assert created.status_code == 201, created.text
        assert created.json()["domain"] == "example.com"
        assert alpha.post("/api/v1/companies", json=payload).status_code == 409
        path = f"/api/v1/companies/{created.json()['id']}"
        assert alpha.get(path).json()["name"] == payload["name"]
        assert alpha.get("/api/v1/companies", params={"q": "EXAMPLE", "page_size": 1}).json()["total"] == 1
        assert alpha.get("/api/v1/companies", params={"q": "%"}).json()["total"] == 0

        assert beta.get("/api/v1/companies").json()["total"] == 0
        assert beta.get(path).status_code == 404
        assert beta.put(path, json=payload).status_code == 404
        assert beta.delete(path).status_code == 404
        assert beta.post("/api/v1/companies", json=payload).status_code == 201

        edited = alpha.put(path, json={**payload, "name": "Updated company"})
        assert edited.status_code == 200
        assert alpha.get(path).json()["name"] == "Updated company"
        assert alpha.delete(path).status_code == 204
        assert alpha.get(path).status_code == 404

        prior_cookie = dict(alpha.cookies)
        assert alpha.post("/api/v1/auth/logout").status_code == 204
        alpha.cookies.update(prior_cookie)
        assert alpha.get("/api/v1/companies").status_code == 401
