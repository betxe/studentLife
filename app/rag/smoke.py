"""Comprueba el retriever híbrido con las preguntas de control del plan."""

from __future__ import annotations

import sys

from app.rag.index_store import RagStore
from app.rag.retriever import retrieve

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

QUERIES = [
    "how to open a bank account in Poland as international student",
    "What should I do if I miss an examination because of illness?",
    "price of a single room in a student dormitory",
]


def main() -> None:
    store = RagStore()
    store.ensure_index()
    for query in QUERIES:
        print("\n" + "=" * 88)
        print("Q:", query)
        for i, chunk in enumerate(retrieve(store, query), start=1):
            meta = chunk["metadata"]
            title = meta.get("document_title") or meta.get("topic") or meta.get("source_document")
            print(f"  {i}. rrf={chunk['rrf_score']:.4f}  {meta.get('chunk_type')}  {str(title)[:70]}")


if __name__ == "__main__":
    main()
