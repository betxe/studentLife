"""
Carga `pwr_rag_index.json`, embebe los chunks con BGE-small y los persiste en Chroma.
El índice BM25 se arma en memoria: 1.801 documentos caben enteros.
"""

from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path

import chromadb
from sentence_transformers import SentenceTransformer

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
JSON_INDEX = PROJECT_ROOT / "rag_dataset" / "pwr_rag_index.json"
CHROMA_DIR = PROJECT_ROOT / "rag_dataset" / "chroma"
FINGERPRINT_PATH = CHROMA_DIR / "fingerprint.txt"
COLLECTION_NAME = "pwr_rag"
EMBEDDING_MODEL = "BAAI/bge-small-en-v1.5"
QUERY_PREFIX = "Represent this sentence for searching relevant passages: "
BATCH_SIZE = 64

BM25_K1 = 1.5
BM25_B = 0.75
STOPWORDS = {
    "what", "where", "when", "which", "how", "does", "the", "and", "for", "are",
    "can", "with", "that", "this", "from", "have", "about", "there", "should",
    "find", "into", "your", "you", "our", "their", "them",
}


def tokenize(text: str) -> list[str]:
    import re

    return [
        token for token in re.findall(r"[a-z0-9]+", text.lower())
        if len(token) > 2 and token not in STOPWORDS
    ]


def _fingerprint(chunks: list[dict]) -> str:
    stat = JSON_INDEX.stat()
    return f"{stat.st_mtime_ns}-{stat.st_size}-{len(chunks)}-{EMBEDDING_MODEL}"


def _chroma_meta(chunk: dict) -> dict:
    """Chroma solo acepta str/int/float/bool; las listas y None se aplanan."""
    meta = chunk.get("metadata") or {}
    urls = meta.get("urls_on_page") or []
    if meta.get("direct_url"):
        urls = [meta["direct_url"], *urls]
    source = meta.get("document_title") or meta.get("topic") or meta.get("source_document") or ""
    page = meta.get("page")
    return {
        "chunk_type": str(meta.get("chunk_type") or ""),
        "source": str(source)[:500],
        "page": int(page) if isinstance(page, int) else 0,
        "direct_url": str(meta.get("direct_url") or ""),
        "urls": json.dumps(urls[:8], ensure_ascii=False),
    }


class RagStore:
    def __init__(self) -> None:
        if not JSON_INDEX.exists():
            raise FileNotFoundError(
                f"No se encontró {JSON_INDEX}. Ejecuta primero python Script/pwr_corpus_chunker.py"
            )
        self.chunks: list[dict] = json.loads(JSON_INDEX.read_text(encoding="utf-8"))
        self.chunks_by_id: dict[str, dict] = {c["id"]: c for c in self.chunks}
        self.embedder: SentenceTransformer | None = None
        self.collection = None
        self._bm25 = None

    def _load_embedder(self) -> SentenceTransformer:
        if self.embedder is None:
            print(f"Cargando embeddings {EMBEDDING_MODEL} ...")
            self.embedder = SentenceTransformer(EMBEDDING_MODEL)
        return self.embedder

    def ensure_index(self, force: bool = False) -> None:
        CHROMA_DIR.mkdir(parents=True, exist_ok=True)
        client = chromadb.PersistentClient(path=str(CHROMA_DIR))
        expected = _fingerprint(self.chunks)
        current = FINGERPRINT_PATH.read_text(encoding="utf-8").strip() if FINGERPRINT_PATH.exists() else ""

        existing_names = [c.name for c in client.list_collections()]
        needs_build = force or current != expected or COLLECTION_NAME not in existing_names
        if not needs_build:
            collection = client.get_collection(COLLECTION_NAME)
            if collection.count() != len(self.chunks):
                needs_build = True

        if needs_build:
            if COLLECTION_NAME in existing_names:
                client.delete_collection(COLLECTION_NAME)
            collection = client.create_collection(
                name=COLLECTION_NAME,
                metadata={"hnsw:space": "cosine"},
            )
            self._embed_all(collection)
            FINGERPRINT_PATH.write_text(expected, encoding="utf-8")
        else:
            collection = client.get_collection(COLLECTION_NAME)
            print(f"Chroma ya indexado: {collection.count()} chunks")

        self.collection = collection
        self._build_bm25()

    def _embed_all(self, collection) -> None:
        model = self._load_embedder()
        total = len(self.chunks)
        print(f"Embebiendo {total} chunks en Chroma ...")
        for start in range(0, total, BATCH_SIZE):
            batch = self.chunks[start:start + BATCH_SIZE]
            texts = [c["text"] for c in batch]
            vectors = model.encode(
                texts,
                normalize_embeddings=True,
                batch_size=BATCH_SIZE,
                show_progress_bar=False,
            )
            collection.add(
                ids=[c["id"] for c in batch],
                documents=texts,
                embeddings=vectors.tolist(),
                metadatas=[_chroma_meta(c) for c in batch],
            )
            print(f"  {min(start + BATCH_SIZE, total)}/{total}")

    def _build_bm25(self) -> None:
        docs = [tokenize(chunk["text"]) for chunk in self.chunks]
        lengths = [len(tokens) or 1 for tokens in docs]
        avgdl = sum(lengths) / len(lengths)
        term_freqs = [Counter(tokens) for tokens in docs]
        doc_freq: Counter[str] = Counter()
        for tokens in docs:
            doc_freq.update(set(tokens))
        self._bm25 = {
            "term_freqs": term_freqs,
            "lengths": lengths,
            "avgdl": avgdl,
            "doc_freq": doc_freq,
            "n": len(self.chunks),
        }

    def embed_query(self, query: str) -> list[float]:
        model = self._load_embedder()
        vector = model.encode(
            QUERY_PREFIX + query,
            normalize_embeddings=True,
        )
        return vector.tolist()

    def dense_ids(self, query: str, k: int = 20) -> list[str]:
        if self.collection is None:
            raise RuntimeError("Llama a ensure_index() antes de buscar.")
        result = self.collection.query(
            query_embeddings=[self.embed_query(query)],
            n_results=min(k, len(self.chunks)),
            include=["documents"],
        )
        return result["ids"][0]

    def bm25_ids(self, query: str, k: int = 20) -> list[str]:
        import math

        if self._bm25 is None:
            raise RuntimeError("Llama a ensure_index() antes de buscar.")
        terms = tokenize(query)
        if not terms:
            return []
        tf_list = self._bm25["term_freqs"]
        lengths = self._bm25["lengths"]
        avgdl = self._bm25["avgdl"]
        df = self._bm25["doc_freq"]
        n = self._bm25["n"]
        scored: list[tuple[float, int]] = []
        for i, tf in enumerate(tf_list):
            score = 0.0
            for term in terms:
                if term not in tf:
                    continue
                idf = math.log(1 + (n - df[term] + 0.5) / (df[term] + 0.5))
                freq = tf[term]
                denom = freq + BM25_K1 * (1 - BM25_B + BM25_B * lengths[i] / avgdl)
                score += idf * freq * (BM25_K1 + 1) / denom
            if score:
                scored.append((score, i))
        scored.sort(key=lambda pair: -pair[0])
        return [self.chunks[i]["id"] for _, i in scored[:k]]


def main() -> None:
    store = RagStore()
    store.ensure_index(force="--force" in sys.argv)
    print(f"Listo: {len(store.chunks)} chunks en {CHROMA_DIR}")


if __name__ == "__main__":
    main()
