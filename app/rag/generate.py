"""Call Groq with the project system prompt and the retrieved chunks."""

from __future__ import annotations

import os

from groq import Groq

SYSTEM_PROMPT = """You are an academic and student-life assistant for international and Erasmus+ students at Wrocław University of Science and Technology (Wrocław Tech / PWr) and the city of Wrocław.
Answer the user's question clearly and accurately using ONLY the provided retrieved context.

CRITICAL INSTRUCTIONS FOR LINKS AND CONTACTS:
1. Whenever the retrieved context contains a "Direct Link / Download URL", a web portal URL, or an official email address relevant to the user's question, you MUST include the exact clickable link in Markdown format (e.g., [Download Official Guide](URL)) and the email address in your response.
2. If the user asks how to perform a procedure (e.g., opening a bank account, checking dormitories, or applying for a scholarship), explain the steps found in the context AND provide the direct link to download the corresponding file or presentation.
3. If the context is insufficient, say so briefly and point to any related official link found in the context. Do not invent URLs, emails, fees, or deadlines.
4. Answer in English."""

# Groq retired llama-3.3-70b-versatile on free/developer accounts (August 2026).
DEFAULT_MODEL = "openai/gpt-oss-120b"


def _unique_urls(meta: dict) -> list[str]:
    urls: list[str] = []
    if meta.get("direct_url"):
        urls.append(meta["direct_url"])
    urls.extend(meta.get("urls_on_page") or [])
    seen: set[str] = set()
    ordered = []
    for url in urls:
        if url and url not in seen:
            seen.add(url)
            ordered.append(url)
    return ordered


def format_context(chunks: list[dict]) -> str:
    parts = []
    for i, chunk in enumerate(chunks, start=1):
        meta = chunk.get("metadata") or {}
        title = meta.get("document_title") or meta.get("topic") or meta.get("source_document") or "untitled"
        header = f"[Source {i} | {meta.get('chunk_type', '')} | {title}]"
        urls = _unique_urls(meta)
        if urls:
            header += "\nDirect Link / Download URL: " + " | ".join(urls)
        parts.append(header + "\n" + chunk["text"])
    return "\n\n---\n\n".join(parts)


def generate_answer(question: str, chunks: list[dict]) -> str:
    api_key = os.environ.get("GROQ_API_KEY", "").strip()
    if not api_key or api_key.startswith("replace_"):
        raise RuntimeError(
            "Missing GROQ_API_KEY. Copy .env.example to .env and paste your key from https://console.groq.com/"
        )

    model = os.environ.get("GROQ_MODEL", DEFAULT_MODEL).strip() or DEFAULT_MODEL
    client = Groq(api_key=api_key)
    user_content = (
        f"Question: {question}\n\n"
        f"Retrieved context:\n{format_context(chunks)}"
    )
    response = client.chat.completions.create(
        model=model,
        temperature=0.2,
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_content},
        ],
    )
    return (response.choices[0].message.content or "").strip()
