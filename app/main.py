"""Job Skills Extractor API — turns a job posting into structured skills data."""
import logging
import os
import time

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, RedirectResponse
from slowapi import Limiter
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address

from .extractor import (
    LLM_MODEL, ExtractionError, extract_with_keywords, extract_with_llm, llm_enabled,
)
from .schemas import ErrorResponse, ExtractRequest, ExtractResponse

VERSION = "1.0.0"
RATE_LIMIT = os.getenv("RATE_LIMIT", "10/minute")      # per IP, on /v1/extract
MAX_BODY_BYTES = int(os.getenv("MAX_BODY_BYTES", "20000"))

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("job-skills-api")

limiter = Limiter(key_func=get_remote_address, default_limits=["60/minute"])

app = FastAPI(
    title="Job Skills Extractor API",
    version=VERSION,
    description=(
        "Send the text of a job posting, get back the required hard skills, soft skills, "
        "languages and experience level as clean JSON. Works with Dutch and English postings.\n\n"
        f"**Rate limit:** {RATE_LIMIT} per IP on `/v1/extract`. "
        f"**Max body:** {MAX_BODY_BYTES} bytes."
    ),
)
app.state.limiter = limiter
app.add_middleware(
    CORSMiddleware, allow_origins=["*"], allow_methods=["GET", "POST"], allow_headers=["Content-Type"]
)


# ------------------------------------------------------------------ security middleware
@app.middleware("http")
async def limit_body_size(request: Request, call_next):
    length = request.headers.get("content-length")
    if length and length.isdigit() and int(length) > MAX_BODY_BYTES:
        return JSONResponse(status_code=413, content={"error": "payload_too_large",
                            "detail": f"Maximum request size is {MAX_BODY_BYTES} bytes."})
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response


# ------------------------------------------------------------------ error handlers
@app.exception_handler(RateLimitExceeded)
async def rate_limit_handler(request: Request, exc: RateLimitExceeded):
    return JSONResponse(status_code=429, headers={"Retry-After": "60"},
                        content={"error": "rate_limit_exceeded", "detail": f"Limit: {exc.detail}"})


@app.exception_handler(RequestValidationError)
async def validation_handler(request: Request, exc: RequestValidationError):
    problems = [{"field": ".".join(str(p) for p in e["loc"][1:]) or "body", "message": e["msg"]}
                for e in exc.errors()]
    return JSONResponse(status_code=422, content={"error": "invalid_input", "detail": problems})


@app.exception_handler(Exception)
async def unexpected_handler(request: Request, exc: Exception):
    log.exception("Unhandled error")
    return JSONResponse(status_code=500, content={"error": "internal_error", "detail": None})


# ------------------------------------------------------------------ routes
@app.get("/", include_in_schema=False)
async def root():
    return RedirectResponse("/docs")


@app.get("/health", tags=["status"])
async def health():
    return {"status": "ok", "version": VERSION, "engine": "llm" if llm_enabled() else "keyword"}


@app.post(
    "/v1/extract",
    response_model=ExtractResponse,
    tags=["extraction"],
    summary="Extract skills from a job posting",
    responses={422: {"model": ErrorResponse}, 429: {"model": ErrorResponse},
               502: {"model": ErrorResponse}},
)
@limiter.limit(RATE_LIMIT)
async def extract(request: Request, body: ExtractRequest):
    start = time.perf_counter()
    if llm_enabled():
        try:
            data, engine, model = await extract_with_llm(body.text), "llm", LLM_MODEL
        except ExtractionError as exc:
            log.warning("LLM failed (%s), using keyword fallback", exc)
            data, engine, model = extract_with_keywords(body.text), "keyword", None
    else:
        data, engine, model = extract_with_keywords(body.text), "keyword", None
    ms = int((time.perf_counter() - start) * 1000)
    log.info("extract engine=%s chars=%d ms=%d", engine, len(body.text), ms)
    return {**data, "meta": {"engine": engine, "model": model, "processing_ms": ms}}
