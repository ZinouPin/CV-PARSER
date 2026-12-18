"""Parse CV files, evaluate them against criteria, and write CSV/JSON reports."""

from __future__ import annotations

import argparse
import csv
import json
import logging
from pathlib import Path

import extractor
import matcher

logger = logging.getLogger(__name__)

PROJECT_DIR = Path(__file__).resolve().parent
SUPPORTED_EXTENSIONS = frozenset({".pdf", ".docx", ".txt", ".md"})
CSV_FIELDNAMES = (
    "file",
    "passed_filters",
    "score",
    "missing_required",
    "excluded_hits",
    "word_hits",
    "sentence_hits",
    "regex_hits",
    "warnings",
    "extracted_chars",
)


def find_cv_files(cvs_dir: Path) -> list[Path]:
    """Recursively find supported CV files under cvs_dir."""
    directory = Path(cvs_dir)
    if not directory.is_dir():
        logger.warning("CV directory not found or not a directory: %s", directory)
        return []

    try:
        files = [
            path
            for path in directory.rglob("*")
            if path.is_file() and path.suffix.lower() in SUPPORTED_EXTENSIONS
        ]
    except OSError as exc:
        logger.error("Could not scan CV directory %s: %s", directory, exc)
        return []

    files.sort(key=lambda path: (str(path).casefold(), str(path)))
    return files


def evaluate_file(file_path: Path, criteria: dict) -> dict:
    """Extract and evaluate one CV, appending any extraction error to warnings."""
    text, extraction_error = extractor.extract_with_status(file_path)
    result = matcher.evaluate_cv(str(file_path), text, criteria)
    if extraction_error:
        warnings = result.setdefault("warnings", [])
        if isinstance(warnings, list):
            warnings.append(str(extraction_error))
        else:
            result["warnings"] = [str(warnings), str(extraction_error)]
    return result


def _result_sort_key(result: dict) -> tuple[int, int, str, str]:
    file_value = str(result.get("file", ""))
    return (
        0 if result.get("passed_filters") else 1,
        -int(result.get("score", 0)),
        file_value.casefold(),
        file_value,
    )


def sort_results(results: list[dict]) -> list[dict]:
    """Sort by passed_filters desc, score desc, and file asc."""
    return sorted(results, key=_result_sort_key)


def parse_cv_files(cvs_dir: Path, criteria: dict) -> list[dict]:
    """Evaluate all supported CV files recursively and return sorted results."""
    results = [evaluate_file(path, criteria) for path in find_cv_files(cvs_dir)]
    return sort_results(results)


def _csv_value(value: object) -> object:
    if isinstance(value, (list, tuple)):
        return " | ".join(str(item) for item in value)
    if value is None:
        return ""
    return value


def _csv_row(result: dict) -> dict[str, object]:
    return {field: _csv_value(result.get(field, "")) for field in CSV_FIELDNAMES}


def write_reports(results: list[dict], out_dir: Path) -> tuple[Path, Path]:
    """Write report.json and report.csv into out_dir; return their paths."""
    output_directory = Path(out_dir)
    output_directory.mkdir(parents=True, exist_ok=True)
    json_path = output_directory / "report.json"
    csv_path = output_directory / "report.csv"

    with json_path.open("w", encoding="utf-8", newline="\n") as handle:
        json.dump(results, handle, ensure_ascii=False, indent=2)
        handle.write("\n")

    with csv_path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(
            handle, fieldnames=CSV_FIELDNAMES, extrasaction="ignore"
        )
        writer.writeheader()
        for result in results:
            writer.writerow(_csv_row(result))

    return json_path, csv_path


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Evaluate CV files against criteria and write report.csv and report.json."
        )
    )
    parser.add_argument(
        "--cvs-dir",
        type=Path,
        default=PROJECT_DIR / "cvs",
        help="Directory scanned recursively for CV files (default: ./cvs relative to project).",
    )
    parser.add_argument(
        "--criteria",
        type=Path,
        default=PROJECT_DIR / "criteria.json",
        help="Path to criteria JSON (default: ./criteria.json relative to project).",
    )
    parser.add_argument(
        "--out-dir",
        type=Path,
        default=PROJECT_DIR,
        help="Output directory for report.csv and report.json (default: project root).",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    criteria = matcher.load_criteria(args.criteria)
    results = parse_cv_files(args.cvs_dir, criteria)
    json_path, csv_path = write_reports(results, args.out_dir)
    print(
        f"Evaluated {len(results)} CV file(s). "
        f"Wrote {csv_path} and {json_path}."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
