from fastapi.testclient import TestClient

from api.main import app

client = TestClient(app)


def test_embedding_recommendations():
    source = "SYN-001777"

    response = client.get(
        f"/companies/{source}/similar",
        params={"limit": 5},
    )

    assert response.status_code == 200

    body = response.json()
    results = body["recommendations"]

    assert body["count"] == len(results) == 5
    assert all(row["registration_number"] != source for row in results)
    assert all(row["status"] == "active" for row in results)
    assert all(row["method"] == "embedding" for row in results)

    scores = [row["similarity"] for row in results]
    assert scores == sorted(scores, reverse=True)


def test_industry_fallback():
    response = client.get("/companies/SYN-001869/similar")
    assert response.status_code == 200

    results = response.json()["recommendations"]

    assert results
    assert all(row["industry"].strip().lower() == "manufacturing"
               for row in results)
    assert all(row["similarity"] is None for row in results)
    assert all(row["method"] == "industry" for row in results)
    assert all(row["status"] == "active" for row in results)


def test_unknown_company():
    response = client.get("/companies/SYN-999999/similar")

    assert response.status_code == 404


def test_invalid_limit():
    response = client.get(
        "/companies/SYN-001777/similar",
        params={"limit": 21},
    )

    assert response.status_code == 422