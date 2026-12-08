#!/usr/bin/env python3
"""
Troceador del corpus principal del RAG de PWr (Wrocław Tech).

Convierte el contenido de los 91 PDFs de `Documents/` en chunks listos para indexar:
extrae el texto página a página, elimina el *boilerplate* de navegación que repiten los PDFs
generados por impresión web, normaliza el idioma a inglés y adjunta a cada chunk los enlaces
directos presentes en su página, para que el chatbot pueda responder con contenido y enlace.

Genera además `pwr_rag_index.json`, la unión de estos chunks de contenido con los chunks de
enlaces de `pwr_rag_extractor_and_downloader.py`: es el único fichero que hay que indexar.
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

# pdfminer (bajo pdfplumber) avisa de fuentes sin FontBBox en estos PDFs; es inocuo.
logging.getLogger("pdfminer").setLevel(logging.ERROR)

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DOCUMENTS_DIR = PROJECT_ROOT / "Documents"
OUTPUT_DIR = PROJECT_ROOT / "rag_dataset"

CHUNK_CHARS = 1200
CHUNK_OVERLAP = 200
# Por debajo de este tamaño un chunk es ruido (restos de cabecera, pies de página sueltos).
MIN_CHUNK_CHARS = 120
# Máximo de enlaces que se adjuntan a un chunk: hay páginas de horarios con casi 100.
MAX_LINKS_PER_CHUNK = 8

# Chrome de las webs de PWr/Wrocław que no aporta nada al RAG y contamina la recuperación.
BOILERPLATE_PATTERNS = [
    re.compile(r"^\s*(cookie|cookies|privacy policy|polityka|deklaracja dost)", re.IGNORECASE),
    re.compile(r"^\s*(strona|page)\s+\d+\s+(z|of)\s+\d+\s*$", re.IGNORECASE),
    re.compile(r"^\s*\d{1,2}\s*/\s*\d{1,2}\s*/\s*\d{2,4}.{0,20}$"),
    re.compile(r"^\s*https?://\S+\s*$"),
    re.compile(r"^\s*\d+\s*/\s*\d+\s*$"),
]


def document_title(pdf_path: Path) -> str:
    """Convierte el nombre de archivo en un título legible (los PDFs vienen de títulos web)."""
    name = pdf_path.stem
    name = name.replace(" _ ", " — ").replace("_", " ")
    return re.sub(r"\s+", " ", name).strip()


def extract_pages(pdf_path: Path) -> list[str]:
    """Devuelve el texto de cada página del PDF."""
    try:
        reader = pypdf.PdfReader(str(pdf_path))
    except Exception as e:
        print(f"  [!] No se pudo abrir {pdf_path.name}: {e}")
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
    Convierte una tabla de pdfplumber en Markdown, traduciendo celda a celda.

    Nunca se envía la tabla montada al traductor: el modelo es->en convierte la barra
    vertical en el número 124 y destruye la estructura.
    """
    cleaned = []
    for row in rows:
        cells = [" ".join((cell or "").split()) for cell in row]
        if any(cells):
            cleaned.append(cells)
    # Hacen falta encabezado y datos, y al menos dos columnas: pdfplumber marca como tabla
    # cualquier caja con borde, y una "tabla" de una columna es solo ruido.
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
    Parte una tabla demasiado grande repitiendo el encabezado en cada trozo, de modo que
    ninguna fila quede huérfana de sus nombres de columna al cruzar un límite de chunk.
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
    Detecta las tablas con rejilla de cada página y las devuelve en Markdown.

    Solo se usa la estrategia por líneas: la estrategia por texto trata la página entera
    como una tabla y produce basura. Las tablas que la web ya renderizó como filas de texto
    (p. ej. las tarifas de UrbanCard) no tienen rejilla y se quedan como texto plano, que
    en esos casos ya es correcto.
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
        print(f"  [!] No se pudieron leer tablas de {pdf_path.name}: {e}")

    return tables_by_page


def strip_boilerplate(pages: list[str]) -> list[str]:
    """
    Elimina las líneas que se repiten en la mayoría de las páginas (menús, migas de pan,
    pies de página) y el chrome web conocido. Solo se aplica con suficientes páginas para
    que la frecuencia sea significativa.
    """
    cleaned_pages = []
    repeated: set[str] = set()

    if len(pages) >= 5:
        counts = collections.Counter()
        for page in pages:
            # Una línea cuenta una vez por página, no por aparición.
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
    Parte el texto en las unidades mínimas que no conviene romper: párrafos, y si un
    párrafo no cabe en un chunk (tablas, artículos de reglamento), sus frases.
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
    Limpia el texto que arrastra el solape para que no empiece con filas de tabla sueltas.
    El recorte de 200 caracteres puede caer dentro de una tabla, y unas filas sin su
    encabezado son justo lo que esta reconstrucción trata de evitar.
    """
    if "|" not in tail:
        return tail
    return "\n".join(line for line in tail.splitlines() if not line.lstrip().startswith("|"))


def chunk_units(units: list[tuple[str, int | None]], size: int = CHUNK_CHARS,
                overlap: int = CHUNK_OVERLAP) -> list[tuple[str, int | None]]:
    """
    Agrupa unidades etiquetadas con su página en chunks de hasta `size` caracteres y
    devuelve (texto, página donde empieza el chunk).

    Las unidades llegan en el flujo continuo del documento completo, no página a página:
    así el solape también cruza las fronteras de página y una frase partida por un salto
    de hoja queda íntegra en al menos uno de los dos chunks.
    """
    chunks: list[tuple[str, int | None]] = []
    current = ""
    start_page: int | None = None

    for unit_text, page in units:
        if current and len(current) + len(unit_text) + 1 > size:
            chunks.append((current.strip(), start_page))
            current = _trim_overlap(current[-overlap:]) if overlap else ""
            # El texto arrastrado por el solape no decide la página: la fija la primera
            # unidad completa del nuevo chunk.
            start_page = None
        if start_page is None:
            start_page = page
        current += unit_text + "\n"

    if current.strip():
        chunks.append((current.strip(), start_page))

    return [(text, page) for text, page in chunks if len(text) >= MIN_CHUNK_CHARS]


def chunk_text(text: str) -> list[str]:
    """Trocea un texto sin paginación (los PDFs anidados se guardan ya concatenados)."""
    return [body for body, _ in chunk_units([(unit, None) for unit in split_units(text)])]


def links_by_page(pdf_path: Path) -> dict[int, list[str]]:
    """Agrupa por número de página los enlaces incrustados del PDF."""
    grouped: dict[int, list[str]] = collections.defaultdict(list)
    for item in extract_links_and_text_from_pdf(pdf_path):
        url = item["url"]
        if url not in grouped[item["page"]]:
            grouped[item["page"]].append(url)
    return grouped


def build_corpus_chunks(documents_dir: Path, translate: bool = True,
                        tables_enabled: bool = True) -> list[dict]:
    """Construye los chunks de contenido de todos los PDFs del corpus, en inglés."""
    pdf_files = sorted(documents_dir.glob("*.pdf"))
    documents = []
    chunk_id = 0

    for n, pdf_path in enumerate(pdf_files, start=1):
        pages = extract_pages(pdf_path)
        if not any(p.strip() for p in pages):
            print(f"  [{n:>3}/{len(pdf_files)}] {pdf_path.name[:62]:<62} -> sin capa de texto")
            continue

        pages = strip_boilerplate(pages)
        page_links = links_by_page(pdf_path)
        title = document_title(pdf_path)
        languages = set()
        units: list[tuple[str, int | None]] = []

        # Se traduce página a página (mantiene la caché y los números de página), pero las
        # unidades se acumulan en un único flujo por documento antes de trocear.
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

        # Las tablas con rejilla se añaden en Markdown al final de su página: el texto plano
        # las aplana y rompe la correspondencia entre encabezado, fila y valor.
        tables = extract_tables_markdown(pdf_path, page_languages) if tables_enabled else {}
        tables_found = 0

        for page_num in sorted(page_texts):
            units.extend((unit, page_num) for unit in split_units(page_texts[page_num]))
            # Cada tabla entra como una sola unidad para que el troceador no la rompa.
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
        extra = f" +{tables_found} pag. con tabla" if tables_found else ""
        print(f"  [{n:>3}/{len(pdf_files)}] {pdf_path.name[:56]:<56} -> "
              f"{doc_chunks:>3} chunks [{langs}]{extra}")

    return documents


def build_nested_pdf_chunks() -> list[dict]:
    """
    Trocea el texto de los PDFs anidados descargados (ya normalizado a inglés en
    `extracted_text/`). Cada chunk lleva su URL de descarga directa, de modo que el chatbot
    pueda citar el contenido y ofrecer el enlace al mismo tiempo.
    """
    links_path = OUTPUT_DIR / "pwr_links_index.json"
    if not links_path.exists():
        print(f"  [!] No se encontró {links_path.name}; sin chunks de PDFs anidados.")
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
        # Se quita el prefijo de hash que añade el descargador para evitar colisiones.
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
    """Une los chunks de contenido con los chunks de enlaces ya generados por el extractor."""
    link_path = OUTPUT_DIR / "pwr_rag_chunks.json"
    if not link_path.exists():
        print(f"  [!] No se encontró {link_path.name}; el índice solo tendrá contenido.")
        return corpus_chunks

    link_chunks = json.loads(link_path.read_text(encoding="utf-8"))
    for chunk in link_chunks:
        chunk["metadata"].setdefault("chunk_type", "link_resource")

    print(f"  {len(link_chunks)} chunks de enlaces + {len(corpus_chunks)} chunks de contenido")
    return link_chunks + corpus_chunks


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--documents-dir", type=Path, default=DOCUMENTS_DIR)
    parser.add_argument("--no-translate", action="store_true",
                        help="No normalizar el texto a inglés.")
    parser.add_argument("--no-tables", action="store_true",
                        help="No reconstruir las tablas con rejilla en Markdown.")
    args = parser.parse_args()

    if not args.documents_dir.is_dir():
        print(f"No se encontró la carpeta de documentos: {args.documents_dir}")
        return

    print(f"1. Troceando el contenido de los PDFs en: {args.documents_dir}\n")
    corpus_chunks = build_corpus_chunks(args.documents_dir,
                                        translate=not args.no_translate,
                                        tables_enabled=not args.no_tables)

    print("\n2. Troceando el contenido de los PDFs anidados descargados...\n")
    nested_chunks = build_nested_pdf_chunks()
    corpus_chunks += nested_chunks

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    corpus_path = OUTPUT_DIR / "pwr_corpus_chunks.json"
    corpus_path.write_text(json.dumps(corpus_chunks, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\n[OK] Chunks de contenido guardados en: {corpus_path}")

    print("\n3. Construyendo el índice unificado para la base vectorial...")
    full_index = merge_with_link_chunks(corpus_chunks)
    index_path = OUTPUT_DIR / "pwr_rag_index.json"
    index_path.write_text(json.dumps(full_index, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"[OK] Índice unificado guardado en: {index_path}")

    chars = sum(c["metadata"].get("char_count", 0) for c in corpus_chunks)
    by_lang = collections.Counter(c["metadata"]["original_language"] for c in corpus_chunks)
    docs = len({c["metadata"]["source_document"] for c in corpus_chunks})
    sizes = sorted(len(c["text"]) for c in full_index)
    print("\n--- Resumen ---")
    print(f"  Documentos con contenido indexado: {docs}")
    print(f"  Chunks del corpus principal: {len(corpus_chunks) - len(nested_chunks)}")
    print(f"  Chunks de PDFs anidados: {len(nested_chunks)}")
    print(f"  Media de caracteres por chunk de contenido: {chars // max(len(corpus_chunks), 1)}")
    print(f"  Idioma original de los chunks: {dict(by_lang.most_common())}")
    print(f"  TOTAL en el índice unificado: {len(full_index)} chunks")
    print(f"  Tamaño de chunk (todo el índice): mediana {sizes[len(sizes) // 2]}, máximo {sizes[-1]}")


if __name__ == "__main__":
    main()
