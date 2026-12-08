#!/usr/bin/env python3
"""
Extractor de enlaces ocultos en PDFs y descargador automático para el RAG de PWr (Wrocław Tech).
Recorre TODOS los PDFs de la carpeta `Documents/`, extrae las anotaciones (/Annots -> /URI),
asocia cada URL con su fila de texto y descarga únicamente los recursos que realmente son PDF.
El resto de enlaces (páginas web, vídeos, correos) no se descargan: se conservan como enlace
directo en el dataset para que el chatbot RAG los devuelva en la respuesta.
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

# La consola de Windows usa cp1252 y rompería al imprimir nombres polacos (ł, ą, ś...).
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
    """Clasifica el tipo de recurso de una URL antes de intentar cualquier descarga."""
    low = uri.lower()
    if low.startswith("mailto:"):
        return "email"
    if low.startswith("tel:"):
        return "phone"
    if low.split("?")[0].split("#")[0].endswith(".pdf"):
        return "pdf_file"
    if "youtube.com" in low or "youtu.be" in low or "sharepoint.com/:v:" in low:
        return "video"
    # Los enlaces /d/ de crm.pwr.edu.pl son descargas servidas sin extensión visible:
    # son candidatos a PDF y se confirman con la cabecera Content-Type.
    if "/d/" in low:
        return "maybe_pdf"
    return "webpage"


def extract_links_and_text_from_pdf(pdf_path: Path) -> list[dict]:
    """
    Extrae el texto y los hipervínculos ocultos (/Annots -> /URI) de un archivo PDF,
    emparejando cada enlace con la línea de texto correspondiente según su coordenada vertical (Y).
    """
    extracted_items = []
    try:
        reader = pypdf.PdfReader(str(pdf_path))
    except Exception as e:
        print(f"  [!] No se pudo abrir {pdf_path.name}: {e}")
        return extracted_items

    for page_num, page in enumerate(reader.pages, start=1):
        if "/Annots" not in page:
            continue

        # 1. Recopilar todos los fragmentos de texto con su coordenada Y aproximada
        text_lines = []

        def visitor_body(text, cm, tm, font_dict, font_size):
            clean = text.strip()
            if not clean:
                return
            # La posición real en la página es el origen del texto (tm[4], tm[5]) transformado
            # por la matriz gráfica actual (cm). Usar solo tm falla en los PDFs generados por
            # impresión web, donde el texto vive dentro de XObjects con su propia traslación.
            x = cm[0] * tm[4] + cm[2] * tm[5] + cm[4]
            y = cm[1] * tm[4] + cm[3] * tm[5] + cm[5]
            text_lines.append({"text": clean, "x": float(x), "y": float(y)})

        try:
            page.extract_text(visitor_text=visitor_body)
        except Exception as e:
            print(f"  [!] Error leyendo texto de {pdf_path.name} p.{page_num}: {e}")

        # 2. Extraer todas las anotaciones con URI de la página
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

            # Buscar el texto que está en la misma franja horizontal (tolerancia de +-22 pt en Y)
            matching_texts = [
                item["text"]
                for item in text_lines
                if (y_min - 22.0) <= item["y"] <= (y_max + 22.0)
            ]
            if not matching_texts and text_lines:
                # Respaldo: la línea más cercana verticalmente, si está razonablemente cerca.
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
    """Recorre todos los PDFs de la carpeta de documentos y acumula sus enlaces incrustados."""
    pdf_files = sorted(p for p in documents_dir.glob("*.pdf"))
    all_items = []

    for n, pdf_path in enumerate(pdf_files, start=1):
        items = extract_links_and_text_from_pdf(pdf_path)
        print(f"  [{n:>3}/{len(pdf_files)}] {pdf_path.name[:70]:<70} -> {len(items):>4} enlaces")
        all_items.extend(items)

    return all_items


def group_items_by_url(items: list[dict]) -> list[dict]:
    """Agrupa los enlaces repetidos en los distintos documentos en un único recurso por URL."""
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
        # El contexto más largo suele ser la fila completa de la tabla: es el mejor "topic".
        entry["topic"] = max(entry["contexts"], key=len) if entry["contexts"] else ""

    return sorted(grouped.values(), key=lambda e: e["url"])


def _safe_filename(url: str, content_disposition: str | None) -> str:
    """Deriva un nombre de archivo .pdf legible y único a partir de la URL o la cabecera HTTP."""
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
    # Se recorta el nombre, no la extensión, para no perder el sufijo .pdf.
    stem = name[:100].strip("_") or "document"

    # Prefijo corto derivado de la URL para evitar colisiones entre archivos homónimos.
    digest = hashlib.sha1(url.encode("utf-8")).hexdigest()[:8]
    return f"{digest}_{stem}.pdf"


def download_pdf_resources(resources: list[dict], download_dir: Path) -> list[dict]:
    """
    Descarga solo los recursos que son realmente PDF (confirmado por Content-Type o cabecera %PDF).
    Si un enlace no es PDF se deja sin descargar y se conserva únicamente su URL directa.
    """
    download_dir.mkdir(parents=True, exist_ok=True)
    candidates = [r for r in resources if r["resource_type"] in ("pdf_file", "maybe_pdf")]
    print(f"   Candidatos a PDF: {len(candidates)} de {len(resources)} enlaces únicos\n")

    for n, resource in enumerate(candidates, start=1):
        url = resource["url"]
        resource["local_file"] = None

        existing = next(iter(download_dir.glob(f"{hashlib.sha1(url.encode()).hexdigest()[:8]}_*")), None)
        if existing:
            resource["local_file"] = str(existing.relative_to(PROJECT_ROOT))
            resource["resource_type"] = "pdf_file"
            print(f"  [{n:>3}/{len(candidates)}] [ya existe] {existing.name}")
            continue

        try:
            req = urllib.request.Request(url, headers=HEADERS)
            with urllib.request.urlopen(req, timeout=REQUEST_TIMEOUT) as response:
                content_type = (response.headers.get("Content-Type") or "").lower()
                payload = response.read()
                filename = _safe_filename(url, response.headers.get("Content-Disposition"))

            is_pdf = payload[:5] == b"%PDF-" or "application/pdf" in content_type
            if not is_pdf:
                # No es un PDF: se queda como enlace directo para que el RAG lo devuelva.
                resource["resource_type"] = "webpage"
                resource["link_only_reason"] = f"no es PDF (Content-Type: {content_type or 'desconocido'})"
                print(f"  [{n:>3}/{len(candidates)}] [solo enlace] {url[:80]} ({content_type or 'sin tipo'})")
                continue

            local_path = download_dir / filename
            local_path.write_bytes(payload)
            resource["local_file"] = str(local_path.relative_to(PROJECT_ROOT))
            resource["resource_type"] = "pdf_file"
            print(f"  [{n:>3}/{len(candidates)}] [descargado] {filename} ({len(payload) / 1024:.0f} KB)")

        except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError, OSError) as e:
            # Enlace inaccesible: se marca para que el chatbot no lo ofrezca como descarga válida.
            resource["resource_type"] = "unresolved_link"
            resource["link_only_reason"] = f"descarga fallida: {e}"
            print(f"  [{n:>3}/{len(candidates)}] [!] Error descargando {url[:80]}: {e}")

        time.sleep(DELAY_BETWEEN_DOWNLOADS)

    return resources


def translate_row_context(topic: str) -> str:
    """
    Normaliza a inglés una fila de contexto, traduciendo cada fragmento por separado.

    El idioma se detecta sobre la fila completa, que da mucha más señal que un fragmento
    aislado, pero la traducción va fragmento a fragmento para que el separador `|` no pase
    por el modelo: el de español lo convierte en el número 124 y corrompe el texto.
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
    Construye los documentos/chunks listos para indexar en la base de datos vectorial.
    Cada chunk incluye el enlace directo en el texto y en los metadatos para que el LLM
    pueda proporcionarlo en el chat. Todo el texto indexado se normaliza a inglés.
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
                    # extracted_text/ guarda el texto ya en inglés. No se incrusta aquí:
                    # lo trocea pwr_corpus_chunker.py, porque un PDF entero en un solo chunk
                    # excede la ventana del modelo de embeddings y arrolla a los demás.
                    text_path = TEXT_DIR / (Path(local_pdf).stem + ".txt")
                    text_path.write_text(full_text, encoding="utf-8")
                    text_file = str(text_path.relative_to(PROJECT_ROOT))
            except Exception as e:
                print(f"  [!] No se pudo extraer texto de {local_pdf}: {e}")

        # Ficha breve del recurso: lo que hace falta para que el chatbot entregue el enlace.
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
    Guarda el resultado tanto en JSON (para LangChain / LlamaIndex / Chroma / Qdrant)
    como en Markdown enriquecido con enlaces clicables.
    """
    out_folder.mkdir(parents=True, exist_ok=True)
    json_path = out_folder / "pwr_rag_chunks.json"
    md_path = out_folder / "pwr_important_info_with_links.md"
    links_path = out_folder / "pwr_links_index.json"

    json_path.write_text(json.dumps(rag_docs, indent=2, ensure_ascii=False), encoding="utf-8")

    # Índice ligero de enlaces (sin el texto de los PDFs) para consultas rápidas del chatbot.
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

    print(f"\n[OK] Dataset JSON guardado en: {json_path}")
    print(f"[OK] Índice de enlaces guardado en: {links_path}")
    print(f"[OK] Documento Markdown con enlaces guardado en: {md_path}")


def normalize_source_documents(documents_dir: Path) -> list[dict]:
    """
    Traduce al inglés el texto de los PDFs fuente que están en polaco o español.
    El resultado se guarda en rag_dataset/source_text_en/ para que el corpus completo
    pueda indexarse en un solo idioma.
    """
    SOURCE_TEXT_DIR.mkdir(parents=True, exist_ok=True)
    report = []

    for pdf_path in sorted(documents_dir.glob("*.pdf")):
        try:
            reader = pypdf.PdfReader(str(pdf_path))
            raw_text = "\n".join(p.extract_text() or "" for p in reader.pages).strip()
        except Exception as e:
            print(f"  [!] No se pudo leer {pdf_path.name}: {e}")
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
        print(f"  -> {len(report)} documentos fuente traducidos "
              f"({SOURCE_TEXT_DIR.relative_to(PROJECT_ROOT)})")
    else:
        print("  Todos los PDFs fuente ya estaban en inglés.")

    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--documents-dir", type=Path, default=DOCUMENTS_DIR,
                        help="Carpeta con los PDFs de origen.")
    parser.add_argument("--no-download", action="store_true",
                        help="Solo extraer enlaces, sin descargar los PDFs anidados.")
    parser.add_argument("--no-parse-downloaded", action="store_true",
                        help="No indexar el texto interno de los PDFs descargados (solo el enlace).")
    parser.add_argument("--no-translate", action="store_true",
                        help="No normalizar el texto a inglés (deja el polaco/español tal cual).")
    args = parser.parse_args()

    if not args.documents_dir.is_dir():
        print(f"No se encontró la carpeta de documentos: {args.documents_dir}")
        return

    print(f"1. Extrayendo enlaces ocultos de los PDFs en: {args.documents_dir}\n")
    items = scan_all_documents(args.documents_dir)
    resources = group_items_by_url(items)
    print(f"\n   Total: {len(items)} enlaces incrustados -> {len(resources)} URLs únicas\n")

    if args.no_download:
        print("2. Descarga desactivada (--no-download): todos los recursos quedan como enlace.\n")
        for resource in resources:
            resource["local_file"] = None
    else:
        print("2. Descargando únicamente los recursos que son PDF...")
        resources = download_pdf_resources(resources, DOWNLOAD_DIR)

    print("\n3. Generando estructura de chunks (normalizados a inglés) para el RAG...")
    rag_docs = build_rag_chunks_with_links(resources,
                                           parse_downloaded_pdfs=not args.no_parse_downloaded,
                                           translate=not args.no_translate)
    export_to_markdown_and_json(rag_docs)

    if not args.no_translate:
        print("\n4. Normalizando a inglés los PDFs fuente que no están en inglés...")
        normalize_source_documents(args.documents_dir)

    counts: dict[str, int] = {}
    for doc in rag_docs:
        counts[doc["metadata"]["resource_type"]] = counts.get(doc["metadata"]["resource_type"], 0) + 1
    downloaded = sum(1 for doc in rag_docs if doc["metadata"]["downloaded_file"])
    translated = sum(1 for doc in rag_docs if doc["metadata"]["original_language"] != "en")
    print("\n--- Resumen ---")
    for res_type, count in sorted(counts.items(), key=lambda kv: -kv[1]):
        print(f"  {res_type:<12} {count}")
    print(f"  PDFs descargados en {DOWNLOAD_DIR.relative_to(PROJECT_ROOT)}: {downloaded}")
    print(f"  Documentos traducidos al inglés: {translated}")


if __name__ == "__main__":
    main()
