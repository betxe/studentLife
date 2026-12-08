#!/usr/bin/env python3
"""
Linguistic normalization layer for the RAG: ensures every indexed text is in English.

Detects the language of each document or fragment and, if it is not English, translates it
with Argos Translate (local neural models, no API key). Translations are cached on disk by
hash so re-running the pipeline does not re-translate work that is already done.
"""

import hashlib
import re
from pathlib import Path

from langdetect import DetectorFactory, detect_langs

# Make language detection reproducible across runs.
DetectorFactory.seed = 0

PROJECT_ROOT = Path(__file__).resolve().parent.parent
CACHE_DIR = PROJECT_ROOT / "rag_dataset" / "translations_cache"

# Source languages present in the PWr / Wrocław corpus.
SUPPORTED_SOURCES = {"pl", "es"}
# Below this length, detection is unreliable (very short texts or numeric tables).
MIN_CHARS_FOR_DETECTION = 40
MIN_CONFIDENCE = 0.80
# Between this floor and MIN_CONFIDENCE, translate only if there is also lexical evidence.
# `topic` values are often row fragments ("Website: | ... | Facebook: | ...") where langdetect
# fails: it marks as Polish or Spanish text that is actually English with URLs.
LOW_CONFIDENCE_FLOOR = 0.40

# Polish-only diacritics ('ó' is omitted because it also exists in Spanish).
POLISH_CHARS = set("ąćęłńśźżĄĆĘŁŃŚŹŻ")
SPANISH_MARKERS = {
    "de", "del", "la", "el", "los", "las", "por", "para", "con", "una",
    "correo", "electrónico", "dirección", "sitio", "página", "hace", "año", "años",
}
POLISH_MARKERS = {
    "na", "dla", "oraz", "nie", "jest", "są", "się", "do", "od", "przez", "przy",
    "wniosek", "opłat", "opłaty", "studentów", "bilety", "okresowe", "studia", "roku",
}
# Argos translates sentence by sentence; very large blocks spike memory use.
MAX_BLOCK_CHARS = 2000
# If the translation is shorter than this fraction of the original, assume the model
# collapsed/truncated and keep the original.
MIN_LENGTH_RATIO = 0.4

_URL_PATTERN = re.compile(r"(https?://\S+|www\.\S+|[\w.+-]+@[\w-]+\.[\w.]+)")

_translator_cache: dict[tuple[str, str], object] = {}


def detect_language(text: str) -> tuple[str, float]:
    """Return (language code, confidence). 'unknown' when there is not enough text."""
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
    Confirm with lexical evidence that a short fragment is really Polish or Spanish.
    Avoids translating English rows that langdetect confuses because they are full of URLs and emails.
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
    """Fetch (and memoize) the installed Argos model for the requested language pair."""
    key = (from_code, to_code)
    if key not in _translator_cache:
        import argostranslate.translate as argos

        languages = {lang.code: lang for lang in argos.get_installed_languages()}
        if from_code not in languages or to_code not in languages:
            raise LookupError(
                f"Missing Argos model {from_code}->{to_code}. "
                f"Install it with: python Script/translate_to_english.py --install"
            )
        _translator_cache[key] = languages[from_code].get_translation(languages[to_code])
    return _translator_cache[key]


def _split_blocks(text: str) -> list[str]:
    """Split text into translatable blocks while respecting newlines."""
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
    """Translate while masking URLs and emails so the model does not alter them."""
    urls: list[str] = []

    def mask(match: re.Match) -> str:
        urls.append(match.group(0))
        # Alphanumeric placeholder: MT models keep it better than an unusual symbol.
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
            # The es->en model collapses on text with repeated markers and returns only
            # the first words. If too much content is lost, keep the original.
            if len(translated.strip()) < len(block.strip()) * MIN_LENGTH_RATIO:
                print(f"    [!] Truncated translation ({len(block)} -> {len(translated)} chars); "
                      f"keeping the original.")
                translated = block
            translated_blocks.append(translated)
        except Exception as e:
            print(f"    [!] Block left untranslated ({e}); keeping the original.")
            translated_blocks.append(block)

    result = "\n".join(translated_blocks)
    for idx, url in enumerate(urls):
        result = re.sub(rf"\s*URLTOKEN\s*{idx}\s*X\s*", f" {url} ", result)
    return result


def _cached_translate(text: str, lang: str) -> str:
    """Translate to English from a known language, with on-disk cache by hash."""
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
    Translate each fragment separately so the joining separator never reaches the model.

    Required for table cells and for context rows joined by `|`: the es->en model turns
    the vertical bar into the number 124 and, with repeated markers, can truncate the whole
    sentence. If the structure never enters the model, it cannot be corrupted.
    """
    if lang not in SUPPORTED_SOURCES:
        return fragments

    translated = []
    for fragment in fragments:
        clean = fragment.strip()
        # No letters (digits, prices, residence codes) means nothing to translate.
        if not clean or not re.search(r"[^\W\d_]", clean, flags=re.UNICODE):
            translated.append(fragment)
            continue
        translated.append(_cached_translate(clean, lang).strip())
    return translated


def ensure_english(text: str, cache_key_hint: str = "") -> dict:
    """
    Ensure English text. Return a dict with the final text, detected language, and whether
    translation happened. If the language is unsupported or undetected, keep the original.
    """
    if not text or not text.strip():
        return {"text": text, "original_language": "unknown", "translated": False}

    lang, confidence = detect_language(text)

    if lang in ("en", "unknown"):
        return {"text": text, "original_language": lang, "translated": False}
    if lang not in SUPPORTED_SOURCES:
        # Languages without a model: usually English mis-detected in short fragments.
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

    label = cache_key_hint or f"{len(text)} characters"
    print(f"    [translating {lang}->en] {label} ({len(text)} characters)...")
    english = _translate_raw(text, lang)
    cached.write_text(english, encoding="utf-8")

    return {"text": english, "original_language": lang, "translated": True, "from_cache": False}


def install_models(pairs: tuple[tuple[str, str], ...] = (("pl", "en"), ("es", "en"))):
    """Download and install the Argos models required for the corpus."""
    import argostranslate.package as pkg
    import argostranslate.translate as argos

    pkg.update_package_index()
    available = pkg.get_available_packages()
    installed = {lang.code for lang in argos.get_installed_languages()}

    for from_code, to_code in pairs:
        if from_code in installed:
            print(f"[already installed] {from_code}->{to_code}")
            continue
        match = next((p for p in available if p.from_code == from_code and p.to_code == to_code), None)
        if not match:
            print(f"[!] No Argos package {from_code}->{to_code}")
            continue
        print(f"[installing] {from_code}->{to_code} ...")
        pkg.install_from_path(match.download())

    print("Available languages:", sorted(lang.code for lang in argos.get_installed_languages()))


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--install", action="store_true", help="Download Argos models pl->en and es->en.")
    args = parser.parse_args()

    if args.install:
        install_models()
    else:
        parser.print_help()
