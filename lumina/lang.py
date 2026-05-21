"""Language detection — detect Indonesian, English, or other."""

import re


# Common Indonesian function words (high signal — rare in English)
ID_MARKERS = {
    "yang", "dan", "atau", "tidak", "tetapi", "untuk", "dari", "dengan",
    "akan", "sudah", "sedang", "telah", "bisa", "dapat", "harus", "perlu",
    "ini", "itu", "saya", "kamu", "kita", "kami", "mereka", "dia",
    "apa", "kenapa", "mengapa", "bagaimana", "kapan", "siapa", "dimana",
    "adalah", "ialah", "yaitu", "yakni", "merupakan",
    "lebih", "paling", "sangat", "sekali",
    "juga", "pula", "saja", "hanya", "cuma",
    "gua", "lu", "lo", "gw", "elu", "loe",
    "buat", "bikin", "kek", "kayak", "banget", "bgt",
    "kenapa", "mengapa", "kepada", "tentang",
}

# Common English function words
EN_MARKERS = {
    "the", "and", "or", "but", "for", "from", "with", "what", "why",
    "how", "when", "where", "who", "which", "this", "that", "these",
    "those", "is", "are", "was", "were", "be", "been", "being",
    "have", "has", "had", "do", "does", "did", "will", "would",
    "could", "should", "may", "might", "must", "shall", "can",
    "in", "on", "at", "to", "of", "by", "as", "an", "a",
}


def detect_lang(text: str) -> str:
    """Return 'id' for Indonesian, 'en' for English, 'auto' if uncertain.

    Uses function-word frequency. Single-language detection — for mixed,
    picks dominant. Falls back to 'en' for very short texts.
    """
    if not text or len(text.strip()) < 5:
        return "en"

    # Tokenize: lowercase, split on non-letter
    words = [w for w in re.split(r"[^a-zA-Z']+", text.lower()) if w]
    if len(words) < 2:
        return "en"

    id_count = sum(1 for w in words if w in ID_MARKERS)
    en_count = sum(1 for w in words if w in EN_MARKERS)

    # Strong signal threshold
    if id_count == 0 and en_count == 0:
        # Neither — guess by character heuristic. Default to English.
        return "en"

    # Indonesian if >= 2 markers AND more ID than EN
    if id_count >= 2 and id_count > en_count:
        return "id"
    # Or if any ID marker and very few EN markers (short query)
    if id_count >= 1 and en_count <= 1 and len(words) <= 8:
        return "id"

    return "en"


LANG_NAMES = {
    "id": "Indonesian (Bahasa Indonesia)",
    "en": "English",
    "auto": "the same language as the user's question",
}


def lang_instruction(lang: str) -> str:
    """Return a system-prompt suffix instructing the model what language to use."""
    name = LANG_NAMES.get(lang, "the same language as the user's question")
    if lang == "id":
        return (
            f"\n\nIMPORTANT: Respond ENTIRELY in {name}. "
            "All field values, all sub-questions, all explanations, all article text, "
            "all node labels — everything must be in Indonesian. "
            "Use natural Indonesian, not literal translations of English idioms. "
            "Keep technical terms (e.g. neural network, blockchain) untranslated when "
            "that is the standard Indonesian usage."
        )
    if lang == "en":
        return f"\n\nRespond in {name}."
    return ""
