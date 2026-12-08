"""Servidor FastAPI: StudentLife (front estático) + RAG híbrido + Groq."""

from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path

import markdown
from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from app.rag.generate import generate_answer
from app.rag.index_store import RagStore
from app.rag.retriever import retrieve

PROJECT_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(PROJECT_ROOT / ".env")

FRONTEND_DIR = PROJECT_ROOT / "studentlife"

store: RagStore | None = None


def get_store() -> RagStore:
    global store
    if store is None:
        store = RagStore()
        store.ensure_index()
    return store


@asynccontextmanager
async def lifespan(_app: FastAPI):
    get_store()
    yield


app = FastAPI(title="PWr Erasmus RAG", lifespan=lifespan)


def render_markdown(text: str) -> str:
    return markdown.markdown(
        text,
        extensions=["tables", "nl2br", "sane_lists", "fenced_code"],
    )


def collect_sources(chunks: list[dict]) -> list[dict]:
    sources = []
    seen: set[str] = set()
    for chunk in chunks:
        meta = chunk["metadata"]
        urls = []
        if meta.get("direct_url"):
            urls.append(meta["direct_url"])
        urls.extend(meta.get("urls_on_page") or [])
        title = (
            meta.get("document_title")
            or meta.get("topic")
            or meta.get("source_document")
            or chunk["id"]
        )
        for url in urls:
            if url and url not in seen:
                seen.add(url)
                sources.append({
                    "title": str(title)[:90],
                    "url": url,
                    "chunk_type": meta.get("chunk_type"),
                })
                break
        else:
            if not urls:
                sources.append({
                    "title": str(title)[:90],
                    "url": "",
                    "chunk_type": meta.get("chunk_type"),
                })
    return sources[:8]


def run_rag(question: str) -> dict:
    question = question.strip()
    if not question:
        return {
            "answer": "Please type a question.",
            "answer_html": "<p>Please type a question.</p>",
            "sources": [],
            "error": True,
        }

    rag = get_store()
    chunks = retrieve(rag, question)
    error = False
    try:
        answer = generate_answer(question, chunks)
    except Exception as exc:
        error = True
        answer = str(exc)

    return {
        "answer": answer,
        "answer_html": render_markdown(answer),
        "sources": collect_sources(chunks),
        "error": error,
    }


class AskBody(BaseModel):
    q: str | None = None
    question: str | None = None


@app.post("/api/ask")
async def api_ask(body: AskBody):
    question = (body.q or body.question or "").strip()
    return JSONResponse(await run_in_threadpool(run_rag, question))


@app.post("/api/index")
async def rebuild_index():
    rag = get_store()
    rag.ensure_index(force=True)
    return {"ok": True, "chunks": len(rag.chunks)}


if FRONTEND_DIR.is_dir():
    app.mount("/", StaticFiles(directory=str(FRONTEND_DIR), html=True), name="frontend")


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("app.main:app", host="127.0.0.1", port=8000, reload=True)
