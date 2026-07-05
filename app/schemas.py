from dataclasses import dataclass


@dataclass(frozen=True)
class Language:
    code: str
    name: str


LANGUAGES: list[Language] = sorted(
    [
        Language("en", "English"),
        Language("es", "Spanish"),
        Language("fr", "French"),
        Language("de", "German"),
        Language("it", "Italian"),
        Language("pt", "Portuguese"),
        Language("ja", "Japanese"),
        Language("ko", "Korean"),
        Language("zh", "Chinese"),
        Language("ar", "Arabic"),
        Language("hi", "Hindi"),
        Language("ru", "Russian"),
        Language("nl", "Dutch"),
        Language("sv", "Swedish"),
        Language("pl", "Polish"),
        Language("tr", "Turkish"),
        Language("vi", "Vietnamese"),
        Language("th", "Thai"),
        Language("id", "Indonesian"),
        Language("uk", "Ukrainian"),
        Language("el", "Greek"),
        Language("he", "Hebrew"),
        Language("cs", "Czech"),
        Language("ro", "Romanian"),
        Language("hu", "Hungarian"),
        Language("fi", "Finnish"),
        Language("da", "Danish"),
        Language("no", "Norwegian"),
    ],
    key=lambda lang: lang.name,
)

_LANGUAGE_BY_CODE = {lang.code: lang for lang in LANGUAGES}

RTL_LANGUAGE_CODES = {"ar", "he"}


def language_name(code: str) -> str:
    lang = _LANGUAGE_BY_CODE.get(code)
    return lang.name if lang else code


def is_valid_language(code: str) -> bool:
    return code in _LANGUAGE_BY_CODE


def is_rtl_language(code: str) -> bool:
    return code in RTL_LANGUAGE_CODES


@dataclass(frozen=True)
class FontSizeOption:
    code: str
    name: str
    description: str


FONT_SIZES: list[FontSizeOption] = [
    FontSizeOption("small", "Small", "Best for printing"),
    FontSizeOption("medium", "Medium", "Reading on a tablet"),
    FontSizeOption("large", "Large", "Reading on a phone"),
]

DEFAULT_FONT_SIZE = "small"
_FONT_SIZE_CODES = {opt.code for opt in FONT_SIZES}


def is_valid_font_size(code: str) -> bool:
    return code in _FONT_SIZE_CODES
