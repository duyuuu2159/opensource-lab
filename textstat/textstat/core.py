"""Unicode text counting with documented token rules."""
from collections import Counter
import unicodedata


def _is_word_character(character):
    category = unicodedata.category(character)
    return category[0] in {"L", "N", "M"} or character == "_"


def _is_han(character):
    code = ord(character)
    return (0x3400 <= code <= 0x4DBF or 0x4E00 <= code <= 0x9FFF
            or 0xF900 <= code <= 0xFAFF or 0x20000 <= code <= 0x2FA1F)


def analyze_text(text, top=10):
    if top < 0:
        raise ValueError("top must be non-negative")
    words = []
    current = []
    for character in text:
        if _is_word_character(character):
            current.append(character.casefold())
        elif current:
            words.append("".join(current))
            current = []
    if current:
        words.append("".join(current))
    counts = Counter(words)
    lines = text.splitlines()
    return {
        "characters": len(text),
        "characters_without_whitespace": sum(not char.isspace() for char in text),
        "lines": len(lines),
        "nonempty_lines": sum(bool(line.strip()) for line in lines),
        "words": len(words),
        "han_characters": sum(_is_han(char) for char in text),
        "top_words": [{"word": word, "count": count} for word, count in sorted(counts.items(), key=lambda item: (-item[1], item[0]))[:top]],
    }
