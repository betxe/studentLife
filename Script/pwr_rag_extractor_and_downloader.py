#!/usr/bin/env python3
"""
Hidden-link extractor and automatic downloader for the PWr (Wrocław Tech) RAG.
Walks ALL PDFs in `Documents/`, extracts annotations (/Annots -> /URI), pairs each URL with
its text row, and downloads only resources that are actually PDFs.
Other links (web pages, videos, emails) are not downloaded: they are kept as direct links in
the dataset so the RAG chatbot can return them in the answer.
"""

import argparse
import hashlib
import json
import os
import re
import sys
import time
from pathlib import Path
from urllib.parse import unquote, urlparse
import urllib.error
import urllib.request
import pypdf

from translate_to_english import (LOW_CONFIDENCE_FLOOR, MIN_CONFIDENCE, SUPPORTED_SOURCES,
                                  detect_language, ensure_english, has_language_signal,
                                  translate_fragments)

ROW_SEPARATOR = " | "

# The Windows console uses cp1252 and would break when printing Polish names (ł, ą, ś...).
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DOCUMENTS_DIR = PROJECT_ROOT / "Documents"
OUTPUT_DIR = PROJECT_ROOT / "rag_dataset"
DOWNLOAD_DIR = OUTPUT_DIR / "downloaded_pdfs"
TEXT_DIR = OUTPUT_DIR / "extracted_text"
SOURCE_TEXT_DIR = OUTPUT_DIR / "source_text_en"

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) PWr-RAG-Bot/1.0",
    "Accept": "application/pdf,*/*",
}
REQUEST_TIMEOUT = 30
DELAY_BETWEEN_DOWNLOADS = 0.4


def classify_resource(uri: str) -> str:
    """Classify the resource type of a URL before attempting any download."""
    low = uri.lower()
    if low.startswith("mailto:"):
        return "email"
    if low.startswith("tel:"):
        return "phone"
    if low.split("?")[0].split("#")[0].endswith(".pdf"):
        return "pdf_file"
    if "youtube.com" in low or "youtu.be" in low or "sharepoint.com/:v:" in low:
        return "video"
    # /d/ links on crm.pwr.edu.pl are downloads served without a visible extension:
    # they are PDF candidates and are confirmed via the Content-Type header.
    if "/d/" in low:
        return "maybe_pdf"
    return "webpage"


def extract_links_and_text_from_pdf(pdf_path: Path) -> list[dict]:
    """
    Extract text and hidden hyperlinks (/Annots -> /URI) from a PDF file, pairing each link
    with the matching text line by vertical coordinate (Y).
    """
    extracted_items = []
    try:
        reader = pypdf.PdfReader(str(pdf_path))
    except Exception as e:
        print(f"  [!] Could not open {pdf_path.name}: {e}")
        return extracted_items

    for page_num, page in enumerate(reader.pages, start=1):
        if "/Annots" not in page:
            continue

        # 1. Collect all text fragments with their approximate Y coordinate
        text_lines = []

        def visitor_body(text, cm, tm, font_dict, font_size):
            clean = text.strip()
            if not clean:
                return
            # The real page position is the text origin (tm[4], tm[5]) transformed
            # by the current graphics matrix (cm). Using tm alone fails on PDFs produced by
            # web printing, where text lives inside XObjects with their own translation.
            x = cm[0] * tm[4] + cm[2] * tm[5] + cm[4]
            y = cm[1] * tm[4] + cm[3] * tm[5] + cm[5]
            text_lines.append({"text": clean, "x": float(x), "y": float(y)})

        try:
            page.extract_text(visitor_text=visitor_body)
        except Exception as e:
            print(f"  [!] Error reading text from {pdf_path.name} p.{page_num}: {e}")

        # 2. Extract all URI annotations on the page
        try:
            annots = page["/Annots"]
        except Exception:
            continue

        for annot in annots:
            try:
                obj = annot.get_object()
            except Exception:
                continue
            if "/A" not in obj or "/URI" not in obj["/A"]:
                continue

            uri = str(obj["/A"]["/URI"]).strip()
            if not uri or not re.match(r"^(https?://|mailto:|tel:)", uri, re.IGNORECASE):
                continue

            rect = obj.get("/Rect", [0, 0, 0, 0])
            y_min, y_max = float(rect[1]), float(rect[3])
            if y_min > y_max:
                y_min, y_max = y_max, y_min
            y_center = (y_min + y_max) / 2.0

            # Find text in the same horizontal band (+-22 pt Y tolerance)
            matching_texts = [
                item["text"]
                for item in text_lines
                if (y_min - 22.0) <= item["y"] <= (y_max + 22.0)
            ]
            if not matching_texts and text_lines:
                # Fallback: nearest vertical line, if reasonably close.
                nearest = min(text_lines, key=lambda item: abs(item["y"] - y_center))
                if abs(nearest["y"] - y_center) <= 80.0:
                    matching_texts = [nearest["text"]]
            row_context = " | ".join(matching_texts)[:600]

            extracted_items.append({
                "source_pdf": pdf_path.name,
                "page": page_num,
                "row_context": row_context,
                "url": uri,
                "resource_type": classify_resource(uri),
                "y_coord": round(y_center, 2),
            })

    return extracted_items


def scan_all_documents(documents_dir: Path) -> list[dict]:
    """Walk every PDF in the documents folder and collect embedded links."""
    pdf_files = sorted(p for p in documents_dir.glob("*.pdf"))
    all_items = []

    for n, pdf_path in enumerate(pdf_files, start=1):
        items = extract_links_and_text_from_pdf(pdf_path)
        print(f"  [{n:>3}/{len(pdf_files)}] {pdf_path.name[:70]:<70} -> {len(items):>4} links")
        all_items.extend(items)

    return all_items


def group_items_by_url(items: list[dict]) -> list[dict]:
    """Group repeated links across documents into one resource per URL."""
    grouped: dict[str, dict] = {}

    for item in items:
        url = item["url"]
        entry = grouped.setdefault(url, {
            "url": url,
            "resource_type": item["resource_type"],
            "contexts": [],
            "sources": [],
        })
        if item["row_context"] and item["row_context"] not in entry["contexts"]:
            entry["contexts"].append(item["row_context"])
        entry["sources"].append({"source_pdf": item["source_pdf"], "page": item["page"]})

    for entry in grouped.values():
        # The longest context is usually the full table row: it makes the best "topic".
        entry["topic"] = max(entry["contexts"], key=len) if entry["contexts"] else ""

    return sorted(grouped.values(), key=lambda e: e["url"])


def _safe_filename(url: str, content_disposition: str | None) -> str:
    """Derive a readable unique .pdf filename from the URL or HTTP header."""
    name = ""
    if content_disposition:
        match = re.search(r'filename\*?=(?:UTF-8\'\')?"?([^";]+)"?', content_disposition)
        if match:
            name = unquote(match.group(1)).strip()
    if not name:
        name = unquote(os.path.basename(urlparse(url).path)).strip()

    name = re.sub(r"[^A-Za-z0-9._-]", "_", name).strip("_")
    if name.lower().endswith(".pdf"):
        name = name[:-4]
    # Truncate the name, not the extension, so the .pdf suffix is kept.
    stem = name[:100].strip("_") or "document"

    # Short URL-derived prefix to avoid collisions between same-named files.
    digest = hashlib.sha1(url.encode("utf-8")).hexdigest()[:8]
    return f"{digest}_{stem}.pdf"


def download_pdf_resources(resources: list[dict], download_dir: Path) -> list[dict]:
    """
    Download only resources that are really PDFs (confirmed by Content-Type or %PDF header).
    If a link is not a PDF it is left undownloaded and only its direct URL is kept.
    """
    download_dir.mkdir(parents=True, exist_ok=True)
    candidates = [r for r in resources if r["resource_type"] in ("pdf_file", "maybe_pdf")]
    print(f"   PDF candidates: {len(candidates)} of {len(resources)} unique links\n")

    for n, resource in enumerate(candidates, start=1):
        url = resource["url"]
        resource["local_file"] = None

        existing = next(iter(download_dir.glob(f"{hashlib.sha1(url.encode()).hexdigest()[:8]}_*")), None)
        if existing:
            resource["local_file"] = str(existing.relative_to(PROJECT_ROOT))
            resource["resource_type"] = "pdf_file"
            print(f"  [{n:>3}/{len(candidates)}] [already exists] {existing.name}")
            continue

        try:
            req = urllib.request.Request(url, headers=HEADERS)
            with urllib.request.urlopen(req, timeout=REQUEST_TIMEOUT) as response:
                content_type = (response.headers.get("Content-Type") or "").lower()
                payload = response.read()
                filename = _safe_filename(url, response.headers.get("Content-Disposition"))

            is_pdf = payload[:5] == b"%PDF-" or "application/pdf" in content_type
            if not is_pdf:
                # Not a PDF: keep it as a direct link so the RAG can return it.
                resource["resource_type"] = "webpage"
                resource["link_only_reason"] = f"not a PDF (Content-Type: {content_type or 'unknown'})"
                print(f"  [{n:>3}/{len(candidates)}] [link only] {url[:80]} ({content_type or 'no type'})")
                continue

            local_path = download_dir / filename
            local_path.write_bytes(payload)
            resource["local_file"] = str(local_path.relative_to(PROJECT_ROOT))
            resource["resource_type"] = "pdf_file"
            print(f"  [{n:>3}/{len(candidates)}] [downloaded] {filename} ({len(payload) / 1024:.0f} KB)")

        except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError, OSError) as e:
            # Unreachable link: mark it so the chatbot does not offer it as a valid download.
            resource["resource_type"] = "unresolved_link"
            resource["link_only_reason"] = f"download failed: {e}"
            print(f"  [{n:>3}/{len(candidates)}] [!] Error downloading {url[:80]}: {e}")

        time.sleep(DELAY_BETWEEN_DOWNLOADS)

    return resources


def translate_row_context(topic: str) -> str:
    """
    Normalize a context row to English by translating each fragment separately.

    Language is detected on the full row, which gives much more signal than an isolated
    fragment, but translation runs fragment by fragment so the `|` separator never reaches
    the model: the Spanish model turns it into the number 124 and corrupts the text.
    """
    lang, confidence = detect_language(topic)
    if lang not in SUPPORTED_SOURCES:
        return topic
    if confidence < MIN_CONFIDENCE:
        if confidence < LOW_CONFIDENCE_FLOOR or not has_language_signal(topic, lang):
            return topic

    fragments = topic.split(ROW_SEPARATOR)
    return ROW_SEPARATOR.join(translate_fragments(fragments, lang))


def build_rag_chunks_with_links(resources: list[dict], parse_downloaded_pdfs: bool = True,
                                translate: bool = True) -> list[dict]:
    """
    Build documents/chunks ready to index in the vector store.
    Each chunk includes the direct link in the text and metadata so the LLM can provide it
    in chat. All indexed text is normalized to English.
    """
    if parse_downloaded_pdfs:
        TEXT_DIR.mkdir(parents=True, exist_ok=True)

    rag_documents = []

    for idx, resource in enumerate(resources, start=1):
        url = resource["url"]
        topic = resource["topic"]
        res_type = resource["resource_type"]
        mentioned_in = sorted({s["source_pdf"] for s in resource["sources"]})
        doc_language = "en"

        if translate and topic:
            topic = translate_row_context(topic)

        local_pdf = resource.get("local_file")
        text_file = None
        if parse_downloaded_pdfs and local_pdf and (PROJECT_ROOT / local_pdf).exists():
            try:
                sub_reader = pypdf.PdfReader(str(PROJECT_ROOT / local_pdf))
                full_text = "\n".join(p.extract_text() or "" for p in sub_reader.pages).strip()
                if full_text:
                    if translate:
                        result = ensure_english(full_text, cache_key_hint=Path(local_pdf).name)
                        full_text = result["text"]
                        if result["translated"]:
                            doc_language = result["original_language"]
                    # extracted_text/ stores the text already in English. It is not embedded here:
                    # pwr_corpus_chunker.py chunks it, because a whole PDF in one chunk
                    # exceeds the embedding model window and overwhelms other chunks.
                    text_path = TEXT_DIR / (Path(local_pdf).stem + ".txt")
                    text_path.write_text(full_text, encoding="utf-8")
                    text_file = str(text_path.relative_to(PROJECT_ROOT))
            except Exception as e:
                print(f"  [!] Could not extract text from {local_pdf}: {e}")

        # Short resource card: enough for the chatbot to deliver the link.
        chunk_text = (
            f"Topic / Section: {topic}\n"
            f"Resource Type: {res_type}\n"
            f"Direct Link / Download URL: {url}\n"
            f"Mentioned in: {', '.join(mentioned_in)}\n"
        )

        rag_documents.append({
            "id": f"pwr_link_{idx:04d}",
            "text": chunk_text,
            "metadata": {
                "topic": topic,
                "direct_url": url,
                "resource_type": res_type,
                "downloaded_file": local_pdf,
                "extracted_text_file": text_file,
                "mentioned_in": mentioned_in,
                "occurrences": len(resource["sources"]),
                "link_only_reason": resource.get("link_only_reason"),
                "original_language": doc_language,
                "indexed_language": "en",
            },
        })

    return rag_documents


def export_to_markdown_and_json(rag_docs: list[dict], out_folder: Path = OUTPUT_DIR):
    """
    Save the result both as JSON (for LangChain / LlamaIndex / Chroma / Qdrant)
    and as Markdown enriched with clickable links.
    """
    out_folder.mkdir(parents=True, exist_ok=True)
    json_path = out_folder / "pwr_rag_chunks.json"
    md_path = out_folder / "pwr_important_info_with_links.md"
    links_path = out_folder / "pwr_links_index.json"

    json_path.write_text(json.dumps(rag_docs, indent=2, ensure_ascii=False), encoding="utf-8")

    # Lightweight link index (without PDF body text) for fast chatbot lookups.
    links_index = [doc["metadata"] for doc in rag_docs]
    links_path.write_text(json.dumps(links_index, indent=2, ensure_ascii=False), encoding="utf-8")

    by_type: dict[str, list[dict]] = {}
    for doc in rag_docs:
        by_type.setdefault(doc["metadata"]["resource_type"], []).append(doc)

    with open(md_path, "w", encoding="utf-8") as f:
        f.write("# Wrocław Tech (PWr) - Nested Resources & Direct Links\n\n")
        for res_type in sorted(by_type):
            f.write(f"## {res_type} ({len(by_type[res_type])})\n\n")
            for doc in by_type[res_type]:
                meta = doc["metadata"]
                title = meta["topic"][:160] or meta["direct_url"]
                f.write(f"### {title}\n")
                f.write(f"- **Direct Link / Download**: [{meta['direct_url']}]({meta['direct_url']})\n")
                if meta["downloaded_file"]:
                    f.write(f"- **Local file**: `{meta['downloaded_file']}`\n")
                f.write(f"- **Mentioned in**: {', '.join(meta['mentioned_in'])}\n\n")

    print(f"\n[OK] Dataset JSON saved to: {json_path}")
    print(f"[OK] Link index saved to: {links_path}")
    print(f"[OK] Markdown document with links saved to: {md_path}")


def normalize_source_documents(documents_dir: Path) -> list[dict]:
    """
    Translate source PDF text that is in Polish or Spanish into English.
    Results are stored in rag_dataset/source_text_en/ so the full corpus can be indexed
    in a single language.
    """
    SOURCE_TEXT_DIR.mkdir(parents=True, exist_ok=True)
    report = []

    for pdf_path in sorted(documents_dir.glob("*.pdf")):
        try:
            reader = pypdf.PdfReader(str(pdf_path))
            raw_text = "\n".join(p.extract_text() or "" for p in reader.pages).strip()
        except Exception as e:
            print(f"  [!] Could not read {pdf_path.name}: {e}")
            continue
        if not raw_text:
            continue

        result = ensure_english(raw_text, cache_key_hint=pdf_path.name)
        if not result["translated"]:
            continue

        out_path = SOURCE_TEXT_DIR / (pdf_path.stem + ".en.txt")
        out_path.write_text(result["text"], encoding="utf-8")
        report.append({
            "source_pdf": pdf_path.name,
            "original_language": result["original_language"],
            "english_text_file": str(out_path.relative_to(PROJECT_ROOT)),
        })
        print(f"  [{result['original_language']}->en] {pdf_path.name[:80]}")

    if report:
        (OUTPUT_DIR / "translated_sources.json").write_text(
            json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
        print(f"  -> {len(report)} source documents translated "
              f"({SOURCE_TEXT_DIR.relative_to(PROJECT_ROOT)})")
    else:
        print("  All source PDFs were already in English.")

    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--documents-dir", type=Path, default=DOCUMENTS_DIR,
                        help="Folder with the source PDFs.")
    parser.add_argument("--no-download", action="store_true",
                        help="Only extract links, without downloading nested PDFs.")
    parser.add_argument("--no-parse-downloaded", action="store_true",
                        help="Do not index the body text of downloaded PDFs (link only).")
    parser.add_argument("--no-translate", action="store_true",
                        help="Do not normalize text to English (leave Polish/Spanish as-is).")
    args = parser.parse_args()

    if not args.documents_dir.is_dir():
        print(f"Documents folder not found: {args.documents_dir}")
        return

    print(f"1. Extracting hidden links from PDFs in: {args.documents_dir}\n")
    items = scan_all_documents(args.documents_dir)
    resources = group_items_by_url(items)
    print(f"\n   Total: {len(items)} embedded links -> {len(resources)} unique URLs\n")

    if args.no_download:
        print("2. Download disabled (--no-download): all resources remain as links.\n")
        for resource in resources:
            resource["local_file"] = None
    else:
        print("2. Downloading only resources that are PDFs...")
        resources = download_pdf_resources(resources, DOWNLOAD_DIR)

    print("\n3. Building chunk structure (normalized to English) for the RAG...")
    rag_docs = build_rag_chunks_with_links(resources,
                                           parse_downloaded_pdfs=not args.no_parse_downloaded,
                                           translate=not args.no_translate)
    export_to_markdown_and_json(rag_docs)

    if not args.no_translate:
        print("\n4. Normalizing non-English source PDFs to English...")
        normalize_source_documents(args.documents_dir)

    counts: dict[str, int] = {}
    for doc in rag_docs:
        counts[doc["metadata"]["resource_type"]] = counts.get(doc["metadata"]["resource_type"], 0) + 1
    downloaded = sum(1 for doc in rag_docs if doc["metadata"]["downloaded_file"])
    translated = sum(1 for doc in rag_docs if doc["metadata"]["original_language"] != "en")
    print("\n--- Summary ---")
    for res_type, count in sorted(counts.items(), key=lambda kv: -kv[1]):
        print(f"  {res_type:<12} {count}")
    print(f"  PDFs downloaded in {DOWNLOAD_DIR.relative_to(PROJECT_ROOT)}: {downloaded}")
    print(f"  Documents translated to English: {translated}")


if __name__ == "__main__":
    main()
