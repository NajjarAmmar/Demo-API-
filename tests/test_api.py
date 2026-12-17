import os

os.environ.pop("LLM_API_KEY", None)  # tests use the keyword engine (no network needed)
os.environ["RATE_LIMIT"] = "5/minute"

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402

client = TestClient(app)

POSTING = (
    "Wij zoeken een Junior Data Analyst. Je hebt ervaring met Python en SQL, kent Power BI "
    "en bent een echte teamplayer met goede communicatieve vaardigheden. "
    "Je spreekt vloeiend Nederlands en Engels. 1-2 jaar ervaring is een pre."
)


def test_health():
    r = client.get("/health")
    assert r.status_code == 200 and r.json()["status"] == "ok"


def test_extract_ok():
    r = client.post("/v1/extract", json={"text": POSTING})
    assert r.status_code == 200
    d = r.json()
    assert {"Python", "SQL", "Power BI"} <= set(d["hard_skills"])
    assert "teamwork" in d["soft_skills"] and "communication" in d["soft_skills"]
    assert set(d["languages"]) == {"Dutch", "English"}
    assert d["experience_level"] == "junior"
    assert d["years_of_experience"] == 1
    assert d["meta"]["engine"] == "keyword"


def test_validation_too_short():
    r = client.post("/v1/extract", json={"text": "Python dev"})
    assert r.status_code == 422 and r.json()["error"] == "invalid_input"


def test_validation_missing_and_extra_fields():
    assert client.post("/v1/extract", json={}).status_code == 422
    r = client.post("/v1/extract", json={"text": POSTING, "admin": True})
    assert r.status_code == 422


def test_validation_not_text():
    r = client.post("/v1/extract", json={"text": "1234567890 " * 10})
    assert r.status_code == 422


def test_payload_too_large():
    r = client.post("/v1/extract", content=b"x" * 30000, headers={"Content-Type": "application/json"})
    assert r.status_code == 413


def test_rate_limit():
    codes = [client.post("/v1/extract", json={"text": POSTING}).status_code for _ in range(8)]
    assert 429 in codes


def test_normalise_messy_llm_output():
    from app.extractor import normalise
    d = normalise({"job_title": "  ", "hard_skills": ["Python", "python", 5, ""],
                   "experience_level": "Expert", "years_of_experience": "abc"})
    assert d["hard_skills"] == ["Python"] and d["job_title"] is None
    assert d["experience_level"] == "unknown" and d["years_of_experience"] is None
    assert d["soft_skills"] == [] and d["languages"] == []
