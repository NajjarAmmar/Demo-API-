# Job Skills Extractor API

**Turn any job posting into clean, structured skills data with AI.**

Students and job seekers read dozens of vacancies and have to work out, one by one, which skills each
asks for. This API does that in one request: send the text of a job posting (Dutch or English) and get
back the hard skills, soft skills, languages and experience level as JSON. Career tools, CV checkers
and job boards can use it to compare a CV with a vacancy or to show "skills in demand" statistics.

- **Live API:** `https://<your-app>.onrender.com`
- **Interactive docs (Swagger):** `https://<your-app>.onrender.com/docs`
- **Health check:** `https://<your-app>.onrender.com/health`

---

## Quick start

```bash
curl -X POST https://<your-app>.onrender.com/v1/extract \
  -H "Content-Type: application/json" \
  -d '{"text": "We are looking for a Medior Backend Developer. You work with Java, Spring, Docker and AWS. You are analytical and a strong team player. English required, Dutch is a plus. At least 3 years of experience."}'
```

Response `200 OK`:

```json
{
  "job_title": "Medior Backend Developer",
  "hard_skills": ["Java", "Spring", "Docker", "AWS"],
  "soft_skills": ["analytical thinking", "teamwork"],
  "languages": ["English", "Dutch"],
  "experience_level": "medior",
  "years_of_experience": 3,
  "meta": { "engine": "llm", "model": "llama-3.1-8b-instant", "processing_ms": 412 }
}
```

## Endpoints

| Method | Path          | Description                                   |
|--------|---------------|-----------------------------------------------|
| POST   | `/v1/extract` | Extract skills from a job posting             |
| GET    | `/health`     | Status, version and active engine             |
| GET    | `/docs`       | Interactive OpenAPI documentation             |

### `POST /v1/extract`

**Request body**

| Field  | Type   | Required | Rules                          |
|--------|--------|----------|--------------------------------|
| `text` | string | yes      | 50 – 6000 characters, real text |

**Response fields**

| Field                 | Type            | Notes                                                    |
|-----------------------|-----------------|----------------------------------------------------------|
| `job_title`           | string \| null  |                                                          |
| `hard_skills`         | string[]        | Tools, programming languages, certificates (max 20)      |
| `soft_skills`         | string[]        | Personal skills, in English (max 20)                     |
| `languages`           | string[]        | Spoken languages required                                |
| `experience_level`    | enum            | `internship`, `junior`, `medior`, `senior`, `unknown`    |
| `years_of_experience` | int \| null     | Minimum years asked                                      |
| `meta.engine`         | `llm`/`keyword` | `keyword` = fallback when the AI provider is unavailable |

### Errors

All errors are JSON: `{"error": "<code>", "detail": ...}`

| Status | `error`               | When                                         |
|--------|-----------------------|----------------------------------------------|
| 413    | `payload_too_large`   | Request body larger than 20 KB               |
| 422    | `invalid_input`       | Missing/extra fields, text too short/long or not real text |
| 429    | `rate_limit_exceeded` | More than 10 requests per minute from one IP |
| 500    | `internal_error`      | Unexpected server error                      |

## How it works

1. **Validation:** Pydantic checks the input (required field, length, no unknown fields, enough letters).
2. **AI extraction:** the text goes to an LLM (default: Llama 3.1 8B via Groq's OpenAI-compatible API) with
   a strict system prompt and JSON mode, at temperature 0 for consistent results.
3. **Normalisation:** the model output is cleaned before it is returned. That means fixed keys,
   deduplicated lists, length caps and only allowed enum values, so clients always get the same structure.
4. **Fallback:** if no API key is set or the AI provider fails, a keyword engine answers instead, so the API stays up.

## Security

- **Rate limiting:** 10 requests/min per IP on `/v1/extract`, 60/min overall (`slowapi`), returning `429` with a `Retry-After` header.
- **Input validation:** strict schema, 50–6000 characters, unknown fields rejected, body capped at 20 KB.
- **Prompt-injection hardening:** the posting is wrapped in delimiters and the model is told to ignore
  instructions inside it. Output is re-validated, so the model can never change the response shape.
- **Secrets:** the API key is read from an environment variable and never committed (see `.env.example`).
- **Errors:** errors never leak stack traces, and the `X-Content-Type-Options: nosniff` header is set.

## Run locally

```bash
git clone https://github.com/<your-username>/job-skills-api.git
cd job-skills-api
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env        # add your free Groq key (https://console.groq.com/keys)
export $(cat .env | xargs)  # Windows PowerShell: set the variables manually
uvicorn app.main:app --reload
```

Open http://127.0.0.1:8000/docs. Without a key the API runs in `keyword` mode.

### Tests

```bash
pip install pytest
pytest -q
```

## Configuration

| Variable         | Default                           | Description                        |
|------------------|-----------------------------------|------------------------------------|
| `LLM_API_KEY`    | –                                 | API key (Groq, OpenAI, …)          |
| `LLM_BASE_URL`   | `https://api.groq.com/openai/v1`  | Any OpenAI-compatible endpoint     |
| `LLM_MODEL`      | `llama-3.1-8b-instant`            | Model name                         |
| `RATE_LIMIT`     | `10/minute`                       | Per-IP limit on `/v1/extract`      |
| `MAX_BODY_BYTES` | `20000`                           | Max request size                   |

## Deploy (Render, free)

1. Push this repo to GitHub (public).
2. On https://render.com choose **New → Blueprint** and select the repo (it reads `render.yaml`).
3. Fill in `LLM_API_KEY` when asked, then deploy. You get a stable URL like `https://job-skills-api.onrender.com`.

> Free Render services sleep after 15 minutes without traffic, so the first request after that takes ~30–50 s.

## Tech stack

Python 3.12 · FastAPI · Pydantic · slowapi · httpx · Uvicorn · Groq (Llama 3.1) · Render

## License

MIT
