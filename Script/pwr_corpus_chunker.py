#!/usr/bin/env python3
"""
Main corpus chunker for the PWr (Wrocław Tech) RAG.

Turns the 91 PDFs in `Documents/` into index-ready chunks: extracts text page by page,
strips navigation boilerplate repeated by web-print PDFs, normalizes language to English,
and attaches the direct links found on each page so the chatbot can answer with content and links.

Also writes `pwr_rag_index.json`, the merge of these content chunks with the link chunks from
`pwr_rag_extractor_and_downloader.py`: that is the only file that must be indexed.
"""

import argparse
import collections
import json
import logging
import re
import sys
from pathlib import Path

import pdfplumber
import pypdf

from pwr_rag_extractor_and_downloader import extract_links_and_text_from_pdf
from translate_to_english import ensure_english, translate_fragments

# pdfminer (under pdfplumber) warns about fonts without FontBBox in these PDFs; it is harmless.
logging.getLogger("pdfminer").setLevel(logging.ERROR)

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DOCUMENTS_DIR = PROJECT_ROOT / "Documents"
OUTPUT_DIR = PROJECT_ROOT / "rag_dataset"

CHUNK_CHARS = 1200
CHUNK_OVERLAP = 200
# Below this size a chunk is noise (leftover headers, orphan footers).
MIN_CHUNK_CHARS = 120
# Max links attached to a chunk: timetable pages can have almost 100.
MAX_LINKS_PER_CHUNK = 8

# Web chrome from PWr/Wrocław sites that adds nothing to the RAG and pollutes retrieval.
BOILERPLATE_PATTERNS = [
    re.compile(r"^\s*(cookie|cookies|privacy policy|polityka|deklaracja dost)", re.IGNORECASE),
    re.compile(r"^\s*(strona|page)\s+\d+\s+(z|of)\s+\d+\s*$", re.IGNORECASE),
    re.compile(r"^\s*\d{1,2}\s*/\s*\d{1,2}\s*/\s*\d{2,4}.{0,20}$"),
    re.compile(r"^\s*https?://\S+\s*$"),
    re.compile(r"^\s*\d+\s*/\s*\d+\s*$"),
]


def document_title(pdf_path: Path) -> str:
    """Turn a filename into a readable title (PDFs come from web page titles)."""
    name = pdf_path.stem
    name = name.replace(" _ ", " — ").replace("_", " ")
    return re.sub(r"\s+", " ", name).strip()


def extract_pages(pdf_path: Path) -> list[str]:
    """Return the text of each PDF page."""
    try:
        reader = pypdf.PdfReader(str(pdf_path))
    except Exception as e:
        print(f"  [!] Could not open {pdf_path.name}: {e}")
        return []

    pages = []
    for page in reader.pages:
        try:
            pages.append(page.extract_text() or "")
        except Exception:
            pages.append("")
    return pages


def _table_to_markdown(rows: list[list[str | None]], language: str) -> str:
    """
    Convert a pdfplumber table to Markdown, translating cell by cell.

    Never send the assembled table to the translator: the es->en model turns the vertical
    bar into the number 124 and destroys the structure.
    """
    cleaned = []
    for row in rows:
        cells = [" ".join((cell or "").split()) for cell in row]
        if any(cells):
            cleaned.append(cells)
    # Need a header and data, and at least two columns: pdfplumber marks as a table
    # any bordered box, and a one-column "table" is just noise.
    if len(cleaned) < 2 or max(len(row) for row in cleaned) < 2:
        return ""

    if language != "en":
        cleaned = [translate_fragments(row, language) for row in cleaned]

    width = max(len(row) for row in cleaned)
    cleaned = [row + [""] * (width - len(row)) for row in cleaned]

    lines = ["| " + " | ".join(cleaned[0]) + " |",
             "| " + " | ".join(["---"] * width) + " |"]
    lines += ["| " + " | ".join(row) + " |" for row in cleaned[1:]]
    return "\n".join(lines)


def split_markdown_table(markdown: str, size: int = CHUNK_CHARS) -> list[str]:
    """
    Split an oversized table by repeating the header in each piece so no data row loses
    its column names when crossing a chunk boundary.
    """
    lines = markdown.splitlines()
    if len(lines) <= 2:
        return [markdown]

    header, pieces, current = lines[:2], [], []
    header_len = sum(len(line) + 1 for line in header)

    for row in lines[2:]:
        used = header_len + sum(len(line) + 1 for line in current)
        if current and used + len(row) + 1 > size:
            pieces.append("\n".join(header + current))
            current = []
        current.append(row)

    if current:
        pieces.append("\n".join(header + current))
    return pieces


def extract_tables_markdown(pdf_path: Path,
                            languages_by_page: dict[int, str]) -> dict[int, list[str]]:
    """
    Detect grid tables on each page and return them as Markdown.

    Only the line strategy is used: the text strategy treats the whole page as a table and
    produces garbage. Tables already rendered as text rows (e.g. UrbanCard fares) have no
    grid and stay as plain text, which is correct in those cases.
    """
    tables_by_page: dict[int, list[str]] = {}
    try:
        with pdfplumber.open(str(pdf_path)) as pdf:
            for page_num, page in enumerate(pdf.pages, start=1):
                blocks = []
                for table in page.find_tables():
                    markdown = _table_to_markdown(table.extract(),
                                                  languages_by_page.get(page_num, "en"))
                    if markdown:
                        blocks.extend(split_markdown_table(markdown))
                if blocks:
                    tables_by_page[page_num] = blocks
    except Exception as e:
        print(f"  [!] Could not read tables from {pdf_path.name}: {e}")

    return tables_by_page


def strip_boilerplate(pages: list[str]) -> list[str]:
    """
    Drop lines that repeat on most pages (menus, breadcrumbs, footers) and known web chrome.
    Applied only when there are enough pages for the frequency to be meaningful.
    """
    cleaned_pages = []
    repeated: set[str] = set()

    if len(pages) >= 5:
        counts = collections.Counter()
        for page in pages:
            # A line counts once per page, not per occurrence.
            counts.update({line.strip() for line in page.splitlines() if line.strip()})
        threshold = max(3, int(len(pages) * 0.4))
        repeated = {
            line for line, count in counts.items()
            if count >= threshold and len(line) < 120
        }

    for page in pages:
        kept = []
        for line in page.splitlines():
            stripped = line.strip()
            if not stripped or stripped in repeated:
                continue
            if any(pattern.match(stripped) for pattern in BOILERPLATE_PATTERNS):
                continue
            kept.append(stripped)
        cleaned_pages.append("\n".join(kept))

    return cleaned_pages


def split_units(text: str, size: int = CHUNK_CHARS) -> list[str]:
    """
    Split text into the smallest units that should not be broken: paragraphs, and if a
    paragraph does not fit in a chunk (tables, regulation articles), its sentences.
    """
    units = []
    for paragraph in (p.strip() for p in re.split(r"\n\s*\n|\n", text)):
        if not paragraph:
            continue
        if len(paragraph) <= size:
            units.append(paragraph)
            continue
        units.extend(s.strip() for s in re.split(r"(?<=[.!?;:])\s+", paragraph) if s.strip())
    return units


def _trim_overlap(tail: str) -> str:
    """
    Clean overlap tail text so it does not start with orphan table rows.
    A 200-character trim can land inside a table, and header-less rows are exactly what
    this reconstruction tries to avoid.
    """
    if "|" not in tail:
        return tail
    return "\n".join(line for line in tail.splitlines() if not line.lstrip().startswith("|"))


def chunk_units(units: list[tuple[str, int | None]], size: int = CHUNK_CHARS,
                overlap: int = CHUNK_OVERLAP) -> list[tuple[str, int | None]]:
    """
    Group page-tagged units into chunks of up to `size` characters and return
    (text, page where the chunk starts).

    Units arrive in one continuous document stream, not page by page: overlap therefore
    also crosses page boundaries and a sentence split by a page break stays whole in at
    least one of the two chunks.
    """
    chunks: list[tuple[str, int | None]] = []
    current = ""
    start_page: int | None = None

    for unit_text, page in units:
        if current and len(current) + len(unit_text) + 1 > size:
            chunks.append((current.strip(), start_page))
            current = _trim_overlap(current[-overlap:]) if overlap else ""
            # Overlap tail text does not decide the page: the first complete
            # unit of the new chunk does.
            start_page = None
        if start_page is None:
            start_page = page
        current += unit_text + "\n"

    if current.strip():
        chunks.append((current.strip(), start_page))

    return [(text, page) for text, page in chunks if len(text) >= MIN_CHUNK_CHARS]


def chunk_text(text: str) -> list[str]:
    """Chunk text without pagination (nested PDFs are already stored concatenated)."""
    return [body for body, _ in chunk_units([(unit, None) for unit in split_units(text)])]


def links_by_page(pdf_path: Path) -> dict[int, list[str]]:
    """Group embedded PDF links by page number."""
    grouped: dict[int, list[str]] = collections.defaultdict(list)
    for item in extract_links_and_text_from_pdf(pdf_path):
        url = item["url"]
        if url not in grouped[item["page"]]:
            grouped[item["page"]].append(url)
    return grouped


def build_corpus_chunks(documents_dir: Path, translate: bool = True,
                        tables_enabled: bool = True) -> list[dict]:
    """Build content chunks for every corpus PDF, in English."""
    pdf_files = sorted(documents_dir.glob("*.pdf"))
    documents = []
    chunk_id = 0

    for n, pdf_path in enumerate(pdf_files, start=1):
        pages = extract_pages(pdf_path)
        if not any(p.strip() for p in pages):
            print(f"  [{n:>3}/{len(pdf_files)}] {pdf_path.name[:62]:<62} -> no text layer")
            continue

        pages = strip_boilerplate(pages)
        page_links = links_by_page(pdf_path)
        title = document_title(pdf_path)
        languages = set()
        units: list[tuple[str, int | None]] = []

        # Translate page by page (keeps the cache and page numbers), but
        # units accumulate in one stream per document before chunking.
        page_texts: dict[int, str] = {}
        page_languages: dict[int, str] = {}
        for page_num, page_text in enumerate(pages, start=1):
            if not page_text.strip():
                continue

            language = "en"
            if translate:
                result = ensure_english(page_text, cache_key_hint=f"{pdf_path.name} p.{page_num}")
                page_text = result["text"]
                if result["translated"]:
                    language = result["original_language"]
            languages.add(language)
            page_texts[page_num] = page_text
            page_languages[page_num] = language

        # Grid tables are appended as Markdown at the end of their page: plain text
        # flattens them and breaks the header/row/value correspondence.
        tables = extract_tables_markdown(pdf_path, page_languages) if tables_enabled else {}
        tables_found = 0

        for page_num in sorted(page_texts):
            units.extend((unit, page_num) for unit in split_units(page_texts[page_num]))
            # Each table enters as one unit so the chunker does not split it.
            page_tables = tables.get(page_num)
            if page_tables:
                tables_found += 1
                units.extend((markdown, page_num) for markdown in page_tables)

        doc_language = next((lang for lang in sorted(languages) if lang != "en"), "en")
        doc_chunks = 0

        for part_index, (body, page_num) in enumerate(chunk_units(units)):
            chunk_id += 1
            urls = page_links.get(page_num, [])[:MAX_LINKS_PER_CHUNK]
            header = f"Document: {title}\nPage: {page_num}\n"
            if urls:
                header += "Related links: " + " , ".join(urls) + "\n"

            documents.append({
                "id": f"pwr_doc_{chunk_id:05d}",
                "text": header + "\n" + body,
                "metadata": {
                    "chunk_type": "document_content",
                    "source_document": pdf_path.name,
                    "document_title": title,
                    "page": page_num,
                    "chunk_index": part_index,
                    "urls_on_page": urls,
                    "original_language": doc_language,
                    "indexed_language": "en",
                    "char_count": len(body),
                },
            })
            doc_chunks += 1

        langs = ",".join(sorted(languages)) or "-"
        extra = f" +{tables_found} pages with tables" if tables_found else ""
        print(f"  [{n:>3}/{len(pdf_files)}] {pdf_path.name[:56]:<56} -> "
              f"{doc_chunks:>3} chunks [{langs}]{extra}")

    return documents


def build_nested_pdf_chunks() -> list[dict]:
    """
    Chunk text from downloaded nested PDFs (already normalized to English in
    `extracted_text/`). Each chunk carries its direct download URL so the chatbot can cite
    the content and offer the link at the same time.
    """
    links_path = OUTPUT_DIR / "pwr_links_index.json"
    if not links_path.exists():
        print(f"  [!] Could not find {links_path.name}; no nested-PDF chunks.")
        return []

    documents = []
    chunk_id = 0

    for entry in json.loads(links_path.read_text(encoding="utf-8")):
        text_file = entry.get("extracted_text_file")
        if not text_file:
            continue
        text_path = PROJECT_ROOT / text_file
        if not text_path.exists():
            continue

        pdf_name = Path(entry["downloaded_file"]).name
        # Strip the hash prefix added by the downloader to avoid name collisions.
        title = re.sub(r"^[0-9a-f]{8}_", "", Path(pdf_name).stem).replace("_", " ")
        pages = strip_boilerplate(text_path.read_text(encoding="utf-8").splitlines(keepends=True))
        body_text = "\n".join(pages)

        doc_chunks = 0
        for part_index, body in enumerate(chunk_text(body_text)):
            chunk_id += 1
            header = (
                f"Document: {title} (downloadable PDF)\n"
                f"Direct Link / Download URL: {entry['direct_url']}\n"
            )
            documents.append({
                "id": f"pwr_pdf_{chunk_id:05d}",
                "text": header + "\n" + body,
                "metadata": {
                    "chunk_type": "nested_pdf_content",
                    "source_document": pdf_name,
                    "document_title": title,
                    "direct_url": entry["direct_url"],
                    "downloaded_file": entry["downloaded_file"],
                    "chunk_index": part_index,
                    "mentioned_in": entry.get("mentioned_in", []),
                    "original_language": entry.get("original_language", "en"),
                    "indexed_language": "en",
                    "char_count": len(body),
                },
            })
            doc_chunks += 1

        print(f"  {title[:66]:<66} -> {doc_chunks:>3} chunks")

    return documents


def merge_with_link_chunks(corpus_chunks: list[dict]) -> list[dict]:
    """Merge content chunks with the link chunks already produced by the extractor."""
    link_path = OUTPUT_DIR / "pwr_rag_chunks.json"
    if not link_path.exists():
        print(f"  [!] Could not find {link_path.name}; the index will contain content only.")
        return corpus_chunks

    link_chunks = json.loads(link_path.read_text(encoding="utf-8"))
    for chunk in link_chunks:
        chunk["metadata"].setdefault("chunk_type", "link_resource")

    print(f"  {len(link_chunks)} link chunks + {len(corpus_chunks)} content chunks")
    return link_chunks + corpus_chunks


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--documents-dir", type=Path, default=DOCUMENTS_DIR)
    parser.add_argument("--no-translate", action="store_true",
                        help="Do not normalize text to English.")
    parser.add_argument("--no-tables", action="store_true",
                        help="Do not rebuild grid tables as Markdown.")
    args = parser.parse_args()

    if not args.documents_dir.is_dir():
        print(f"Documents folder not found: {args.documents_dir}")
        return

    print(f"1. Chunking PDF content in: {args.documents_dir}\n")
    corpus_chunks = build_corpus_chunks(args.documents_dir,
                                        translate=not args.no_translate,
                                        tables_enabled=not args.no_tables)

    print("\n2. Chunking downloaded nested PDF content...\n")
    nested_chunks = build_nested_pdf_chunks()
    corpus_chunks += nested_chunks

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    corpus_path = OUTPUT_DIR / "pwr_corpus_chunks.json"
    corpus_path.write_text(json.dumps(corpus_chunks, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\n[OK] Content chunks saved to: {corpus_path}")

    print("\n3. Building the unified index for the vector store...")
    full_index = merge_with_link_chunks(corpus_chunks)
    index_path = OUTPUT_DIR / "pwr_rag_index.json"
    index_path.write_text(json.dumps(full_index, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"[OK] Unified index saved to: {index_path}")

    chars = sum(c["metadata"].get("char_count", 0) for c in corpus_chunks)
    by_lang = collections.Counter(c["metadata"]["original_language"] for c in corpus_chunks)
    docs = len({c["metadata"]["source_document"] for c in corpus_chunks})
    sizes = sorted(len(c["text"]) for c in full_index)
    print("\n--- Summary ---")
    print(f"  Documents with indexed content: {docs}")
    print(f"  Main corpus chunks: {len(corpus_chunks) - len(nested_chunks)}")
    print(f"  Nested PDF chunks: {len(nested_chunks)}")
    print(f"  Average characters per content chunk: {chars // max(len(corpus_chunks), 1)}")
    print(f"  Original language of chunks: {dict(by_lang.most_common())}")
    print(f"  TOTAL in the unified index: {len(full_index)} chunks")
    print(f"  Chunk size (full index): median {sizes[len(sizes) // 2]}, max {sizes[-1]}")


if __name__ == "__main__":
    main()
