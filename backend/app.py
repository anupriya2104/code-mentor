"""Code Mentor API: the browser talks to this server, which holds the API key.

    uvicorn backend.app:app --reload        # then open http://localhost:8000
"""

from __future__ import annotations

import os
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import guardrails
from .llm import LLMClient, UpstreamError, client_from_env

ROOT = Path(__file__).resolve().parents[1]
PROMPTS_DIR = ROOT / "prompts"
FRONTEND_DIR = ROOT / "frontend"


def load_dotenv(path: Path = ROOT / ".env") -> None:
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, value = line.split("=", 1)
            os.environ.setdefault(key.strip(), value.strip().strip("'\""))


def load_prompt(version: str) -> str:
    path = PROMPTS_DIR / f"{version}.txt"
    if not path.exists():
        available = sorted(p.stem for p in PROMPTS_DIR.glob("*.txt"))
        raise RuntimeError(f"unknown PROMPT_VERSION '{version}'. Available: {available}")
    return path.read_text(encoding="utf-8").strip()


class AskRequest(BaseModel):
    question: str = Field(min_length=1, max_length=guardrails.MAX_QUESTION_CHARS)


class AskResponse(BaseModel):
    answer: str
    prompt_version: str
    model: str
    filtered: list[str] = []


def create_app(client: LLMClient | None = None, prompt_version: str | None = None,
               rate_limit_per_min: int | None = None) -> FastAPI:
    load_dotenv()
    client = client or client_from_env()
    version = prompt_version or os.getenv("PROMPT_VERSION", "v3_guarded")
    system_prompt = load_prompt(version)
    limiter = guardrails.RateLimiter(rate_limit_per_min or int(os.getenv("RATE_LIMIT_PER_MIN", "10")))

    app = FastAPI(title="Code Mentor", docs_url="/api/docs", openapi_url="/api/openapi.json")

    @app.get("/api/health")
    def health() -> dict:
        return {"status": "ok", "mode": client.name, "model": client.model, "prompt_version": version}

    @app.post("/api/ask", response_model=AskResponse)
    def ask(body: AskRequest, request: Request) -> AskResponse:
        client_id = request.client.host if request.client else "unknown"
        if not limiter.allow(client_id):
            raise HTTPException(429, "Too many questions in a minute. Please wait a moment and try again.")
        question = guardrails.clean_question(body.question)
        if not question:
            raise HTTPException(422, "Please enter a coding question.")
        try:
            raw = client.generate(system_prompt, guardrails.wrap_question(question))
        except UpstreamError as exc:
            if exc.status == 429:
                raise HTTPException(503, "The AI service is busy or out of quota. Please try again later.") from exc
            raise HTTPException(502, "The AI service is unavailable right now. Please try again.") from exc
        answer, filtered = guardrails.check_output(raw, system_prompt)
        return AskResponse(answer=answer, prompt_version=version, model=client.model, filtered=filtered)

    @app.get("/")
    def index() -> FileResponse:
        return FileResponse(FRONTEND_DIR / "index.html")

    app.mount("/", StaticFiles(directory=FRONTEND_DIR), name="frontend")
    return app


app = create_app()
