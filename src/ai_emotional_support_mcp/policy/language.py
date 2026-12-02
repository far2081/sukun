"""Language-neutral conversation policy and multilingual configuration."""

from dataclasses import dataclass


@dataclass(frozen=True)
class LanguageConfig:
    """Configuration for a supported language or mixed-speech style."""

    code: str
    name: str
    is_mixed: bool = False


LANGUAGE_BEHAVIOR_RULES: tuple[str, ...] = (
    "Detect the user's language automatically.",
    "Reply in the same language by default.",
    "Preserve natural mixed-language speech when appropriate.",
    "Do not translate emotional expressions unnaturally.",
    "Preserve the user's cultural context without stereotyping.",
)

INITIAL_SUPPORTED_LANGUAGES: tuple[LanguageConfig, ...] = (
    LanguageConfig("en", "English"),
    LanguageConfig("ur", "Urdu"),
    LanguageConfig("ur-Latn", "Roman Urdu"),
    LanguageConfig("ur-en", "Urdu-English Mixed Speech", is_mixed=True),
)

EXTENSIBLE_LANGUAGE_CODES: tuple[str, ...] = ("de", "fr")

_LANGUAGE_ALIASES: dict[str, str] = {
    "en": "en",
    "english": "en",
    "ur": "ur",
    "urdu": "ur",
    "ur-latn": "ur-Latn",
    "roman urdu": "ur-Latn",
    "roman-urdu": "ur-Latn",
    "ur-en": "ur-en",
    "urdu-english": "ur-en",
    "de": "de",
    "german": "de",
    "fr": "fr",
    "french": "fr",
}


def normalize_language_code(language: str) -> str:
    """Normalize a language name or code to its canonical identifier."""
    cleaned = language.strip().lower()
    return _LANGUAGE_ALIASES.get(cleaned, language.strip() or "en")


def is_supported_language(language: str) -> bool:
    """Return True if the language is in the initial supported set."""
    normalized = normalize_language_code(language)
    return any(lang.code == normalized for lang in INITIAL_SUPPORTED_LANGUAGES)
