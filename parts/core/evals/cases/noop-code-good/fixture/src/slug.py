import re
import unicodedata


def slugify(text: str) -> str:
    """Return a lowercase ASCII slug: words joined by single hyphens."""
    normalized = unicodedata.normalize("NFKD", text)
    ascii_text = normalized.encode("ascii", "ignore").decode()
    words = re.findall(r"[a-z0-9]+", ascii_text.lower())
    return "-".join(words)
