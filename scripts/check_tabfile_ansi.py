# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
"""Validate WordNet ANSI Tabfile and its canonical HTML round-trip."""

import argparse
import re
from html.parser import HTMLParser
from pathlib import Path

from check_tabfile import (
    ENTITY,
    TAG,
    Issue,
    base_issues,
    format_issues,
    read_lf,
    snippet,
    split_raw_lines,
)
from check_tabfile import find_issues as html_find_issues

SGR = re.compile(r"\x1b\[[0-?]*[ -/]*m")
CANONICAL_SGR = {
    "\x1b[32m": '<span style="color:green;">',
    "\x1b[3m": '<span style="font-style:italic;">',
    "\x1b[2m": '<span style="font-variant:small-caps;">',
    "\x1b[4;34m": '<span style="color:blue;text-decoration:underline;">',
    "\x1b[0m": "</span>",
}
CANONICAL_HTML = {
    "br": "<br>",
    "i": '<span style="font-style:italic;">',
    "small": '<span style="font-variant:small-caps;">',
    "span": '<span style="color:green;">',
    "font": '<span style="color:green;">',
    "a": '<span style="color:blue;text-decoration:underline;">',
}


class CanonicalHTML(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=False)
        self.parts = []

    def handle_starttag(self, tag, attrs):
        if tag not in CANONICAL_HTML:
            self.parts.append(f"<{tag}>")
            return
        if tag == "span" and ("style", "color:green;") not in attrs:
            self.parts.append("<span>")
            return
        if tag == "font" and (
            ("class", "pos grammar") not in attrs or ("color", "green") not in attrs
        ):
            self.parts.append("<font>")
            return
        self.parts.append(CANONICAL_HTML[tag])

    def handle_endtag(self, tag):
        self.parts.append("</span>" if tag in CANONICAL_HTML else f"</{tag}>")

    def handle_data(self, data):
        self.parts.append(data)

    def handle_entityref(self, name):
        self.parts.append(f"&{name};")

    def handle_charref(self, name):
        self.parts.append(f"&#{name};")

    def handle_comment(self, data):
        self.parts.append(f"<!--{data}-->")


def canonicalize_html(text: str) -> str:
    parser = CanonicalHTML()
    parser.feed(text)
    parser.close()
    return "".join(parser.parts)


def canonicalize_ansi(text: str) -> str:
    text = text.replace(r"\n", "<br>")
    for ansi, html in CANONICAL_SGR.items():
        text = text.replace(ansi, html)
    return text


def canonical_html_to_ansi(text: str) -> str:
    text = text.replace("<br>", r"\n")
    for ansi, html in CANONICAL_SGR.items():
        text = text.replace(html, ansi)
    return text


def find_issues(text: str) -> list[Issue]:
    issues = list(base_issues(text))
    for number, line in enumerate(split_raw_lines(text), 1):
        match = TAG.search(line)
        if match:
            issues.append(
                Issue(
                    number,
                    "html-tag",
                    f"unconverted HTML tag near {snippet(line, match.start())}",
                )
            )
        entity = ENTITY.search(line)
        if entity:
            issues.append(
                Issue(number, "html-entity", f"HTML entity {entity.group(0)!r}")
            )
        stripped = line
        for match in SGR.finditer(line):
            if match.group(0) not in CANONICAL_SGR:
                issues.append(
                    Issue(
                        number,
                        "ansi-escape",
                        f"SGR outside the WordNet table: {match.group(0)!r}",
                    )
                )
        stripped = SGR.sub("", stripped)
        pos = stripped.find("\x1b")
        if pos != -1:
            issues.append(
                Issue(
                    number,
                    "ansi-escape",
                    f"malformed or non-SGR ANSI escape near {snippet(stripped, pos)}",
                )
            )
    return sorted(issues, key=lambda issue: issue.line)


def roundtrip_issues(html_text: str, ansi_text: str) -> list[Issue]:
    issues = []
    html_lines = split_raw_lines(html_text)
    ansi_lines = split_raw_lines(ansi_text)
    if len(html_lines) != len(ansi_lines):
        issues.append(
            Issue(
                min(len(html_lines), len(ansi_lines)) + 1,
                "roundtrip-line-count",
                f"HTML has {len(html_lines)} lines, ANSI has {len(ansi_lines)} lines",
            )
        )
    for number, (html_line, ansi_line) in enumerate(zip(html_lines, ansi_lines), 1):
        html_fields = html_line.split("\t", 1)
        ansi_fields = ansi_line.split("\t", 1)
        if (
            len(html_fields) == 2
            and len(ansi_fields) == 2
            and html_fields[0] != ansi_fields[0]
        ):
            issues.append(
                Issue(
                    number,
                    "roundtrip-headword",
                    f"headword changed: {html_fields[0]!r} -> {ansi_fields[0]!r}",
                )
            )
        canonical = canonicalize_html(html_line)
        actual = canonicalize_ansi(ansi_line)
        if canonical != actual:
            pos = next(
                (i for i, (a, b) in enumerate(zip(canonical, actual)) if a != b),
                min(len(canonical), len(actual)),
            )
            issues.append(
                Issue(
                    number,
                    "roundtrip-conversion",
                    f"expected canonical {snippet(canonical, pos, 45)} but got {snippet(actual, pos, 45)}",
                )
            )
        inverse = canonical_html_to_ansi(canonical)
        if inverse != ansi_line:
            issues.append(
                Issue(
                    number,
                    "roundtrip-inverse",
                    "canonical HTML -> ANSI does not restore the ANSI line",
                )
            )
    if html_text and ansi_text and html_text.endswith("\n") == ansi_text.endswith("\n"):
        issues.append(
            Issue(
                max(len(html_lines), len(ansi_lines), 1),
                "roundtrip-eof-newline",
                "WordNet HTML must omit the final newline; ANSI must end with LF",
            )
        )
    return sorted(issues, key=lambda issue: issue.line)


def check_ansi(text: str) -> None:
    issues = find_issues(text)
    if issues:
        raise ValueError(format_issues(issues))


def check_roundtrip(html_text: str, ansi_text: str) -> None:
    issues = roundtrip_issues(html_text, ansi_text)
    if issues:
        raise ValueError(format_issues(issues))


def collect_issues(html_text: str, ansi_text: str) -> list[Issue]:
    issues = [
        Issue(issue.line, f"html:{issue.category}", issue.detail)
        for issue in html_find_issues(html_text)
    ]
    issues += find_issues(ansi_text)
    issues += roundtrip_issues(html_text, ansi_text)
    return sorted(issues, key=lambda issue: issue.line)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tabfile", type=Path)
    parser.add_argument("html_tabfile", type=Path, nargs="?")
    args = parser.parse_args()
    try:
        ansi_text = read_lf(args.tabfile)
        html_text = read_lf(args.html_tabfile) if args.html_tabfile else None
    except (OSError, UnicodeError) as error:
        raise SystemExit(str(error)) from error
    issues = (
        collect_issues(html_text, ansi_text)
        if html_text is not None
        else find_issues(ansi_text)
    )
    if issues:
        raise SystemExit(format_issues(issues, args.tabfile))
    print(f"OK: {args.tabfile}")


if __name__ == "__main__":
    main()
