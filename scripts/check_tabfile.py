# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
"""Validate WordNet HTML Tabfile structure and conversion residue."""

import argparse
import re
from pathlib import Path
from typing import NamedTuple


class Issue(NamedTuple):
    line: int
    category: str
    detail: str


ENTITY = re.compile(r"&(?:[a-zA-Z][a-zA-Z0-9]{1,31}|#\d{1,7}|#[xX][0-9a-fA-F]{1,6});")
TAG = re.compile(r"</?\s*[a-zA-Z][^>]*>|</?\s*[a-zA-Z][^>\n]*$|<!--")
LINK_OPEN = re.compile(r'<a\s+href="[^"]*">')
ALLOWED_TAGS = {
    "<br>",
    "<i>",
    "</i>",
    "<small>",
    "</small>",
    '<span style="color:green;">',
    "</span>",
    '<font class="pos grammar" color="green">',
    "</font>",
    "</a>",
}


def read_lf(path: Path) -> str:
    with open(path, encoding="utf-8", newline="") as f:
        return f.read()


def split_raw_lines(text: str) -> list[str]:
    lines = text.split("\n")
    if lines and lines[-1] == "":
        lines.pop()
    return lines


def snippet(text: str, pos: int, radius: int = 30) -> str:
    return repr(text[max(0, pos - 15) : pos + radius])


def base_issues(text: str) -> list[Issue]:
    issues = []
    entries = 0
    for number, line in enumerate(split_raw_lines(text), 1):
        if "\r" in line:
            issues.append(Issue(number, "crlf", "carriage return (CR) in line"))
        if line.startswith("#"):
            continue
        fields = line.split("\t")
        if len(fields) != 2:
            issues.append(
                Issue(
                    number,
                    "entry-fields",
                    f"expected 2 tab-separated fields, got {len(fields)}",
                )
            )
        elif not all(field.strip() for field in fields):
            issues.append(
                Issue(number, "entry-empty", "headword or definition is blank")
            )
        else:
            entries += 1
    if entries == 0:
        issues.append(Issue(1, "no-entries", "Tabfile has no dictionary entries"))
    return sorted(issues, key=lambda issue: issue.line)


def format_issues(issues: list[Issue], path=None) -> str:
    if path is not None:
        return "\n".join(
            f"{path}:{issue.line}: [{issue.category}] {issue.detail}"
            for issue in issues
        )
    return "\n".join(
        f"line {issue.line}: [{issue.category}] {issue.detail}" for issue in issues
    )


def find_issues(text: str) -> list[Issue]:
    issues = list(base_issues(text))
    for number, line in enumerate(split_raw_lines(text), 1):
        for match in TAG.finditer(line):
            tag = match.group(0)
            if tag not in ALLOWED_TAGS and not LINK_OPEN.fullmatch(tag):
                issues.append(
                    Issue(number, "html-tag", f"unsupported HTML tag {tag!r}")
                )
        # shortcut: literal `<`/`>` are valid WordNet punctuation, so only tag-like
        # forms are checked; upgrade to a parser if source data gains richer HTML.
        entity = ENTITY.search(line)
        if entity:
            issues.append(
                Issue(number, "html-entity", f"HTML entity {entity.group(0)!r}")
            )
        pos = line.find(r"\n")
        if pos != -1:
            issues.append(
                Issue(
                    number,
                    "literal-backslash-n",
                    f"literal \\n in HTML Tabfile near {snippet(line, pos)}",
                )
            )
        pos = line.find("\x1b")
        if pos != -1:
            issues.append(
                Issue(
                    number,
                    "ansi-escape",
                    f"ANSI ESC in HTML Tabfile near {snippet(line, pos)}",
                )
            )
    return sorted(issues, key=lambda issue: issue.line)


def check(text: str) -> None:
    issues = find_issues(text)
    if issues:
        raise ValueError(format_issues(issues))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tabfile", type=Path)
    args = parser.parse_args()
    try:
        text = read_lf(args.tabfile)
    except (OSError, UnicodeError) as error:
        raise SystemExit(f"{args.tabfile}: {error}") from error
    issues = find_issues(text)
    if issues:
        raise SystemExit(format_issues(issues, args.tabfile))
    print(f"OK: {args.tabfile}")


if __name__ == "__main__":
    main()
