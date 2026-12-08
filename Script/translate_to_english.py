#!/usr/bin/env python3
"""
Capa de normalización lingüística del RAG: garantiza que todo el texto que se indexa esté en inglés.

Detecta el idioma de cada documento o fragmento y, si no es inglés, lo traduce con Argos Translate
(modelos neuronales locales, sin API key). Las traducciones se cachean en disco por hash para que
reejecutar el pipeline no vuelva a traducir lo ya resuelto.
"""

import hashlib
import re
from pathlib import Path

from langdetect import DetectorFactory, detect_langs

# Resultados de detección reproducibles entre ejecuciones.
DetectorFactory.seed = 0

PROJECT_ROOT = Path(__file__).resolve().parent.parent
CACHE_DIR = PROJECT_ROOT / "rag_dataset" / "translations_cache"

# Idiomas de origen presentes en el corpus de PWr / Wrocław.
SUPPORTED_SOURCES = {"pl", "es"}
# Por debajo de este umbral la detección no es fiable (textos muy cortos o tablas de cifras).
MIN_CHARS_FOR_DETECTION = 40
MIN_CONFIDENCE = 0.80
# Entre este suelo y MIN_CONFIDENCE solo se traduce si además hay señal léxica del idioma.
# Los `topic` son fragmentos de fila ("Website: | ... | Facebook: | ...") donde langdetect
# falla a menudo: marca como polaco o español texto que en realidad es inglés con URLs.
LOW_CONFIDENCE_FLOOR = 0.40

# Diacríticos exclusivos del polaco (se omite 'ó', que también existe en español).
POLISH_CHARS = set("ąćęłńśźżĄĆĘŁŃŚŹŻ")
SPANISH_MARKERS = {
    "de", "del", "la", "el", "los", "las", "por", "para", "con", "una",
    "correo", "electrónico", "dirección", "sitio", "página", "hace", "año", "años",
}
POLISH_MARKERS = {
    "na", "dla", "oraz", "nie", "jest", "są", "się", "do", "od", "przez", "przy",
    "wniosek", "opłat", "opłaty", "studentów", "bilety", "okresowe", "studia", "roku",
}
# Argos traduce frase a frase; bloques demasiado grandes disparan el uso de memoria.
MAX_BLOCK_CHARS = 2000
# Si la traducción queda por debajo de esta fracción del original, se asume que el modelo
# ha colapsado y truncado el texto, y se conserva el original.
MIN_LENGTH_RATIO = 0.4

_URL_PATTERN = re.compile(r"(https?://\S+|www\.\S+|[\w.+-]+@[\w-]+\.[\w.]+)")

_translator_cache: dict[tuple[str, str], object] = {}


def detect_language(text: str) -> tuple[str, float]:
    """Devuelve (código de idioma, confianza). 'unknown' si no hay texto suficiente."""
    clean = " ".join(text.split())
    if len(clean) < MIN_CHARS_FOR_DETECTION:
        return ("unknown", 0.0)
    try:
        best = detect_langs(clean[:6000])[0]
        return (best.lang, best.prob)
    except Exception:
        return ("unknown", 0.0)


def has_language_signal(text: str, lang: str) -> bool:
    """
    Confirma con evidencia léxica que un fragmento corto es realmente polaco o español.
    Evita traducir filas en inglés que langdetect confunde por estar llenas de URLs y correos.
    """
    if lang == "pl":
        if any(char in POLISH_CHARS for char in text):
            return True
        markers = POLISH_MARKERS
    elif lang == "es":
        markers = SPANISH_MARKERS
    else:
        return False

    words = set(re.findall(r"[^\W\d_]+", text.lower(), flags=re.UNICODE))
    return len(words & markers) >= 2


def _get_translator(from_code: str, to_code: str = "en"):
    """Obtiene (y memoiza) el modelo Argos instalado para el par de idiomas pedido."""
    key = (from_code, to_code)
    if key not in _translator_cache:
        import argostranslate.translate as argos

        languages = {lang.code: lang for lang in argos.get_installed_languages()}
        if from_code not in languages or to_code not in languages:
            raise LookupError(
                f"Falta el modelo Argos {from_code}->{to_code}. "
                f"Instálalo con: python Script/translate_to_english.py --install"
            )
        _translator_cache[key] = languages[from_code].get_translation(languages[to_code])
    return _translator_cache[key]


def _split_blocks(text: str) -> list[str]:
    """Parte el texto en bloques traducibles respetando los saltos de línea."""
    blocks, current = [], ""
    for line in text.splitlines(keepends=True):
        if len(current) + len(line) > MAX_BLOCK_CHARS and current:
            blocks.append(current)
            current = ""
        current += line
    if current:
        blocks.append(current)
    return blocks


def _translate_raw(text: str, from_code: str) -> str:
    """Traduce protegiendo URLs y correos para que el modelo no los altere."""
    urls: list[str] = []

    def mask(match: re.Match) -> str:
        urls.append(match.group(0))
        # Marcador alfanumérico: los modelos de MT lo conservan mejor que un símbolo raro.
        return f" URLTOKEN{len(urls) - 1}X "

    translator = _get_translator(from_code)
    translated_blocks = []
    for block in _split_blocks(text):
        if not block.strip():
            translated_blocks.append(block)
            continue
        masked = _URL_PATTERN.sub(mask, block)
        try:
            translated = translator.translate(masked)
            # El modelo es->en colapsa ante texto con marcadores repetidos y devuelve solo
            # las primeras palabras. Si se pierde demasiado contenido, es más seguro el original.
            if len(translated.strip()) < len(block.strip()) * MIN_LENGTH_RATIO:
                print(f"    [!] Traducción truncada ({len(block)} -> {len(translated)} chars); "
                      f"se conserva el original.")
                translated = block
            translated_blocks.append(translated)
        except Exception as e:
            print(f"    [!] Bloque sin traducir ({e}); se conserva el original.")
            translated_blocks.append(block)

    result = "\n".join(translated_blocks)
    for idx, url in enumerate(urls):
        result = re.sub(rf"\s*URLTOKEN\s*{idx}\s*X\s*", f" {url} ", result)
    return result


def _cached_translate(text: str, lang: str) -> str:
    """Traduce al inglés desde un idioma ya conocido, con caché en disco por hash."""
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    digest = hashlib.sha1(f"{lang}:{text}".encode("utf-8")).hexdigest()[:16]
    cached = CACHE_DIR / f"{lang}_{digest}.txt"
    if cached.exists():
        return cached.read_text(encoding="utf-8")

    english = _translate_raw(text, lang)
    cached.write_text(english, encoding="utf-8")
    return english


def translate_fragments(fragments: list[str], lang: str) -> list[str]:
    """
    Traduce cada fragmento por separado, sin que el separador que los une llegue al modelo.

    Es la vía obligatoria para celdas de tabla y para las filas de contexto unidas por `|`:
    el modelo es->en convierte la barra vertical en el número 124 y, con marcadores
    repetidos, llega a truncar la frase entera. Si la estructura no entra, no se corrompe.
    """
    if lang not in SUPPORTED_SOURCES:
        return fragments

    translated = []
    for fragment in fragments:
        clean = fragment.strip()
        # Sin letras (cifras, precios, códigos de residencia) no hay nada que traducir.
        if not clean or not re.search(r"[^\W\d_]", clean, flags=re.UNICODE):
            translated.append(fragment)
            continue
        translated.append(_cached_translate(clean, lang).strip())
    return translated


def ensure_english(text: str, cache_key_hint: str = "") -> dict:
    """
    Garantiza texto en inglés. Devuelve un dict con el texto final, el idioma detectado
    y si hubo traducción. Si el idioma no se soporta o no se detecta, conserva el original.
    """
    if not text or not text.strip():
        return {"text": text, "original_language": "unknown", "translated": False}

    lang, confidence = detect_language(text)

    if lang in ("en", "unknown"):
        return {"text": text, "original_language": lang, "translated": False}
    if lang not in SUPPORTED_SOURCES:
        # Idiomas sin modelo: casi siempre es inglés mal detectado en fragmentos cortos.
        return {"text": text, "original_language": lang, "translated": False}
    if confidence < MIN_CONFIDENCE:
        if confidence < LOW_CONFIDENCE_FLOOR or not has_language_signal(text, lang):
            return {"text": text, "original_language": lang, "translated": False}

    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    digest = hashlib.sha1(f"{lang}:{text}".encode("utf-8")).hexdigest()[:16]
    cached = CACHE_DIR / f"{lang}_{digest}.txt"
    if cached.exists():
        return {
            "text": cached.read_text(encoding="utf-8"),
            "original_language": lang,
            "translated": True,
            "from_cache": True,
        }

    label = cache_key_hint or f"{len(text)} caracteres"
    print(f"    [traduciendo {lang}->en] {label} ({len(text)} caracteres)...")
    english = _translate_raw(text, lang)
    cached.write_text(english, encoding="utf-8")

    return {"text": english, "original_language": lang, "translated": True, "from_cache": False}


def install_models(pairs: tuple[tuple[str, str], ...] = (("pl", "en"), ("es", "en"))):
    """Descarga e instala los modelos Argos necesarios para el corpus."""
    import argostranslate.package as pkg
    import argostranslate.translate as argos

    pkg.update_package_index()
    available = pkg.get_available_packages()
    installed = {lang.code for lang in argos.get_installed_languages()}

    for from_code, to_code in pairs:
        if from_code in installed:
            print(f"[ya instalado] {from_code}->{to_code}")
            continue
        match = next((p for p in available if p.from_code == from_code and p.to_code == to_code), None)
        if not match:
            print(f"[!] No existe paquete Argos {from_code}->{to_code}")
            continue
        print(f"[instalando] {from_code}->{to_code} ...")
        pkg.install_from_path(match.download())

    print("Idiomas disponibles:", sorted(lang.code for lang in argos.get_installed_languages()))


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--install", action="store_true", help="Descargar los modelos Argos pl->en y es->en.")
    args = parser.parse_args()

    if args.install:
        install_models()
    else:
        parser.print_help()
