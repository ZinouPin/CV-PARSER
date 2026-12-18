"""Criteria loading and CV matching utilities."""

from __future__ import annotations

import json
import logging
import re
from collections.abc import Mapping
from pathlib import Path

logger = logging.getLogger(__name__)

DEFAULT_CASE_SENSITIVE = False


def _coerce_text(value: object) -> str:
    if isinstance(value, str):
        return value
    return "" if value is None else str(value)


def normalize_whitespace(text: str) -> str:
    """Collapse whitespace runs to single spaces and trim the ends."""
    return " ".join(_coerce_text(text).split())


def _clean_string_list(value: object, key: str, *, strip_items: bool) -> list[str]:
    if value is None:
        return []
    if isinstance(value, str):
        candidates: list[object] = [value]
    elif isinstance(value, (list, tuple)):
        candidates = list(value)
    else:
        logger.warning("Criteria key %r must be a list of strings; using []", key)
        return []

    cleaned: list[str] = []
    seen: set[str] = set()
    for item in candidates:
        if not isinstance(item, str) or not item.strip():
            logger.warning("Ignoring invalid or empty entry %r in criteria key %r", item, key)
            continue
        cleaned_item = item.strip() if strip_items else item
        if cleaned_item in seen:
            continue
        seen.add(cleaned_item)
        cleaned.append(cleaned_item)
    return cleaned


def validate_criteria(criteria: object) -> dict:
    """Return a criteria dict, applying sensible defaults for missing/invalid values."""
    if isinstance(criteria, Mapping):
        source: Mapping = criteria
    else:
        if criteria is not None:
            logger.warning("Criteria must be a mapping; using defaults")
        source = {}

    raw_case_sensitive = source.get("case_sensitive", DEFAULT_CASE_SENSITIVE)
    if isinstance(raw_case_sensitive, bool):
        case_sensitive = raw_case_sensitive
    else:
        logger.warning("Criteria key 'case_sensitive' must be a boolean; using False")
        case_sensitive = DEFAULT_CASE_SENSITIVE

    return {
        "case_sensitive": case_sensitive,
        "required_words": _clean_string_list(
            source.get("required_words"), "required_words", strip_items=True
        ),
        "target_words": _clean_string_list(
            source.get("target_words"), "target_words", strip_items=True
        ),
        "target_sentences": _clean_string_list(
            source.get("target_sentences"), "target_sentences", strip_items=True
        ),
        "exclude_words": _clean_string_list(
            source.get("exclude_words"), "exclude_words", strip_items=True
        ),
        "regex_patterns": _clean_string_list(
            source.get("regex_patterns"), "regex_patterns", strip_items=False
        ),
    }


def load_criteria(path: str | Path | None = None) -> dict:
    """Load and validate criteria.json, falling back to defaults on read errors."""
    try:
        criteria_path = (
            Path(path)
            if path is not None
            else Path(__file__).resolve().with_name("criteria.json")
        )
    except TypeError as exc:
        logger.warning("Invalid criteria path %r: %s; using defaults", path, exc)
        return validate_criteria({})

    try:
        with criteria_path.open("r", encoding="utf-8") as handle:
            raw_criteria = json.load(handle)
    except FileNotFoundError:
        logger.warning("Criteria file not found at %s; using defaults", criteria_path)
        return validate_criteria({})
    except (OSError, TypeError, ValueError) as exc:
        logger.warning("Could not read criteria from %s: %s; using defaults", criteria_path, exc)
        return validate_criteria({})

    return validate_criteria(raw_criteria)


def _phrase_key(phrase: str, case_sensitive: bool) -> str:
    normalized = normalize_whitespace(phrase)
    return normalized if case_sensitive else normalized.casefold()


def _phrase_regex(phrase: str) -> str:
    parts = [re.escape(part) for part in normalize_whitespace(phrase).split(" ")]
    return r"(?<!\w)" + r"\s+".join(parts) + r"(?!\w)"


def match_phrases(text: str, phrases: list[str], case_sensitive: bool) -> list[str]:
    """Return phrases found in text as whole words/phrases.

    Whitespace is normalized before matching so phrases spanning line breaks or
    repeated spaces still match. Hits preserve input order without duplicates.
    """
    haystack = normalize_whitespace(text)
    if not haystack or phrases is None:
        return []

    if isinstance(phrases, str):
        phrase_items: list[object] = [phrases]
    elif isinstance(phrases, (list, tuple)):
        phrase_items = list(phrases)
    else:
        logger.warning("Phrases must be a list of strings; ignoring %r", phrases)
        return []

    flags = 0 if case_sensitive else re.IGNORECASE
    hits: list[str] = []
    seen: set[str] = set()
    for phrase in phrase_items:
        if not isinstance(phrase, str):
            logger.warning("Ignoring invalid phrase %r: expected a string", phrase)
            continue
        if not normalize_whitespace(phrase):
            continue
        key = _phrase_key(phrase, case_sensitive)
        if key in seen:
            continue
        seen.add(key)
        if re.search(_phrase_regex(phrase), haystack, flags):
            hits.append(phrase.strip())
    return hits


def _match_regex_with_warnings(
    raw_text: str, patterns: list[str], case_sensitive: bool
) -> tuple[list[str], list[str]]:
    text = _coerce_text(raw_text)
    flags = 0 if case_sensitive else re.IGNORECASE
    hits: list[str] = []
    warnings: list[str] = []

    if patterns is None:
        pattern_items: list[object] = []
    elif isinstance(patterns, str):
        pattern_items = [patterns]
    elif isinstance(patterns, (list, tuple)):
        pattern_items = list(patterns)
    else:
        message = f"Regex patterns must be a list of strings; got {type(patterns).__name__}"
        warnings.append(message)
        logger.warning(message)
        pattern_items = []

    seen: set[str] = set()
    for pattern in pattern_items:
        if not isinstance(pattern, str) or not pattern:
            message = f"Invalid regex pattern {pattern!r}: expected a non-empty string"
            warnings.append(message)
            logger.warning(message)
            continue
        if pattern in seen:
            continue
        seen.add(pattern)
        try:
            compiled = re.compile(pattern, flags)
        except re.error as exc:
            message = f"Invalid regex pattern {pattern!r}: {exc}"
            warnings.append(message)
            logger.warning(message)
            continue
        if compiled.search(text):
            hits.append(pattern)

    return hits, warnings


def match_regex(raw_text: str, patterns: list[str], case_sensitive: bool) -> list[str]:
    """Return regex patterns matching raw_text; invalid patterns are skipped and logged."""
    hits, _ = _match_regex_with_warnings(raw_text, patterns, case_sensitive)
    return hits


def evaluate_cv(file_path: str, text: str, criteria: dict) -> dict:
    """Evaluate one CV and return matching details and score.

    passed_filters is True only when every required word is present and no
    excluded word is present. Score is:
    len(word_hits) + 2 * len(sentence_hits) + len(regex_hits).
    Phrase checks use whitespace-normalized text; regex checks use raw text.
    """
    validated = validate_criteria(criteria)
    raw_text = _coerce_text(text)
    case_sensitive = validated["case_sensitive"]

    required_words = validated["required_words"]
    required_hits = match_phrases(raw_text, required_words, case_sensitive)
    matched_required_keys = {
        _phrase_key(phrase, case_sensitive) for phrase in required_hits
    }
    missing_required = [
        word
        for word in required_words
        if _phrase_key(word, case_sensitive) not in matched_required_keys
    ]

    word_hits = match_phrases(raw_text, validated["target_words"], case_sensitive)
    sentence_hits = match_phrases(
        raw_text, validated["target_sentences"], case_sensitive
    )
    excluded_hits = match_phrases(
        raw_text, validated["exclude_words"], case_sensitive
    )
    regex_hits, warnings = _match_regex_with_warnings(
        raw_text, validated["regex_patterns"], case_sensitive
    )

    passed_filters = not missing_required and not excluded_hits
    score = len(word_hits) + 2 * len(sentence_hits) + len(regex_hits)

    return {
        "file": str(file_path),
        "passed_filters": passed_filters,
        "score": score,
        "missing_required": missing_required,
        "excluded_hits": excluded_hits,
        "word_hits": word_hits,
        "sentence_hits": sentence_hits,
        "regex_hits": regex_hits,
        "warnings": warnings,
        "extracted_chars": len(raw_text),
    }
