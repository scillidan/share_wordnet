# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
"""WordNet-specific conversion baselines and Tabfile checks."""

import ast
import subprocess
import sys
import tempfile
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPTS))

import check_tabfile
import check_tabfile_ansi
import gen_patch
import gen_tabfile
import gen_tabfile_ansi

RAW_SAMPLE = 'sample\t<h1>Heading</h1><span class="x">A</span><i class="pos grammar">pos</i><small class="co">note</small><cite class="ex">example</cite>\\nnext<br/><br /> <br>  spaced &amp; &quot;quoted&quot;\nlists\t<ol><li> first  item </li><li>second &amp; third</li></ol>\nstyles\t<font class="pos grammar" color="green">green</font> <a href="https://example.com/a?x=1&amp;y=2">link</a> <i>italic</i> <small>small</small>\n'
HTML_BASELINE = 'sample\tA<i>pos</i><small>note</small><span style="color:green;">example</span><br>next<br>spaced & "quoted"\nlists\t1. first item<br><br>2. second & third\nstyles\t<font class="pos grammar" color="green">green</font> <a href="https://example.com/a?x=1&y=2">link</a> <i>italic</i> <small>small</small>'
ANSI_BASELINE = 'sample\tA\x1b[3mpos\x1b[0m\x1b[2mnote\x1b[0m\x1b[32mexample\x1b[0m\\nnext\\nspaced & "quoted"\nlists\t1. first item\\n\\n2. second & third\nstyles\t\x1b[32mgreen\x1b[0m \x1b[4;34mlink\x1b[0m \x1b[3mitalic\x1b[0m \x1b[2msmall\x1b[0m\n'


def assert_raises(fn, *args, category=None):
    try:
        fn(*args)
    except ValueError as error:
        if category is not None and f"[{category}]" not in str(error):
            raise AssertionError(
                f"expected [{category}] from {fn.__name__}, got: {error}"
            ) from error
        return
    raise AssertionError(f"expected ValueError from {fn.__name__}{args!r}")


def check_rules() -> None:
    assert gen_tabfile.match_remove("<h1>x</h1><span a='b'>y</span>") == "y"
    assert gen_tabfile.match_replace("<br/><br />x\xa0y  z") == "<br>x\xa0y z"
    assert gen_tabfile.match_convert("<ol><li> a </li><li>b</li></ol>") == (
        "1. a<br><br>2. b"
    )
    assert gen_tabfile.format('word\t<cite class="ex">x</cite>') == (
        'word\t<span style="color:green;">x</span>'
    )
    assert gen_tabfile_ansi.convert_links('<a  href="url">text</a>') == (
        "\x1b[4;34mtext\x1b[0m"
    )
    assert gen_tabfile_ansi.convert_links('<a class="x">text</a>') == (
        '<a class="x">text</a>'
    )
    ansi_tree = ast.parse((SCRIPTS / "gen_tabfile_ansi.py").read_text(encoding="utf-8"))
    for node in ast.walk(ansi_tree):
        assert not (
            isinstance(node, ast.Import)
            and any(alias.name == "re" for alias in node.names)
        ), "ANSI conversion must not use regex"
        assert not (isinstance(node, ast.ImportFrom) and node.module == "re")


def check_validation() -> None:
    for text, category in (
        ("", "no-entries"),
        ("##name WordNet\n", "no-entries"),
        ("word-only\n", "entry-fields"),
        ("\tdefinition\n", "entry-empty"),
        ("word\t\n", "entry-empty"),
        ("word\tdefinition\textra\n", "entry-fields"),
        ("word\tbad\x1b[31m\n", "ansi-escape"),
        ("word\tdef\r\n", "crlf"),
        ("word\t<ul><li>x</li></ul>\n", "html-tag"),
        ("word\t< font>bad</ font>\n", "html-tag"),
        ("word\t<br/>x<br />y<BR>\n", "html-tag"),
        ("word\ta&nbsp;b\n", "html-entity"),
        ("word\ta\\nb\n", "literal-backslash-n"),
    ):
        assert_raises(check_tabfile.check, text, category=category)
    check_tabfile.check(HTML_BASELINE)

    check_tabfile_ansi.check_ansi(ANSI_BASELINE)
    for bad_ansi in (
        "word\t<br>bad\n",
        "word\t< font>bad</ font>\n",
        "word\t<!-- comment -->\n",
        "word\tbad < angle\n",
    ):
        assert_raises(check_tabfile_ansi.check_ansi, bad_ansi, category="html-tag")
    for bad_esc in (
        "word\tlone \x1b esc\n",
        "word\tincomplete \x1b[31\n",
        "word\tnon-sgr \x1b[2J clear\n",
        "word\tunlisted \x1b[1m bold\n",
    ):
        assert_raises(check_tabfile_ansi.check_ansi, bad_esc, category="ansi-escape")
    assert_raises(check_tabfile_ansi.check_ansi, "word\tdef\r\n", category="crlf")

    check_tabfile_ansi.check_roundtrip(HTML_BASELINE, ANSI_BASELINE)
    assert_raises(
        check_tabfile_ansi.check_roundtrip,
        HTML_BASELINE,
        ANSI_BASELINE.replace(r"\n", "<br>", 1),
        category="roundtrip-inverse",
    )
    assert_raises(
        check_tabfile_ansi.check_roundtrip,
        HTML_BASELINE,
        ANSI_BASELINE + "extra\tline\n",
        category="roundtrip-line-count",
    )
    assert_raises(
        check_tabfile_ansi.check_roundtrip,
        HTML_BASELINE,
        ANSI_BASELINE.replace("sample\t", "changed\t", 1),
        category="roundtrip-headword",
    )
    assert_raises(
        check_tabfile_ansi.check_roundtrip,
        HTML_BASELINE + "\n",
        ANSI_BASELINE,
        category="roundtrip-eof-newline",
    )


def check_shared_baseline() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        raw = tmp_path / "raw.txt"
        html = tmp_path / "html.txt"
        ansi = tmp_path / "ansi.txt"
        raw.write_text(RAW_SAMPLE, encoding="utf-8", newline="\n")
        subprocess.run(
            [sys.executable, str(SCRIPTS / "gen_tabfile.py"), str(raw), str(html)],
            check=True,
        )
        subprocess.run(
            [
                sys.executable,
                str(SCRIPTS / "gen_tabfile_ansi.py"),
                str(html),
                str(ansi),
            ],
            check=True,
            stdout=subprocess.DEVNULL,
        )
        assert html.read_bytes() == HTML_BASELINE.encode("utf-8")
        assert ansi.read_bytes() == ANSI_BASELINE.encode("utf-8")
        assert b"\r" not in html.read_bytes()
        assert b"\r" not in ansi.read_bytes()
        check_tabfile.check(check_tabfile.read_lf(html))
        check_tabfile_ansi.check_roundtrip(
            check_tabfile.read_lf(html), check_tabfile.read_lf(ansi)
        )

        empty = tmp_path / "empty.txt"
        empty.write_bytes(b"##name WordNet\n")
        result = subprocess.run(
            [sys.executable, str(SCRIPTS / "check_tabfile.py"), str(empty)],
            check=False,
            capture_output=True,
            text=True,
        )
        assert result.returncode != 0
        assert f"{empty}:1: [no-entries]" in result.stderr, result.stderr


def check_ifo() -> None:
    assert gen_patch.make_description("3.1").startswith("WordNet 3.1 | Copyright 2011")
    for version in ("20261231", "v3.1", "3", "3.1.1"):
        assert_raises(gen_patch.make_description, version)
    md_text = (SCRIPTS.parent / "data" / "description.md").read_text(encoding="utf-8")
    assert "WordNet 3.1" not in md_text
    with tempfile.TemporaryDirectory() as tmp:
        ifo = Path(tmp) / "sample.ifo"
        ifo.write_bytes(b"bookname=WordNet\r\ndescription=old\r\nidxfilesize=10\r\n")
        subprocess.run(
            [sys.executable, str(SCRIPTS / "gen_patch.py"), str(ifo), "3.1"],
            check=True,
        )
        description = f"WordNet 3.1 | {' '.join(md_text.split())}"
        expected = f"bookname=WordNet\ndescription={description}\nidxfilesize=10\n"
        assert ifo.read_bytes() == expected.encode("utf-8")


def main() -> None:
    check_rules()
    check_validation()
    check_shared_baseline()
    check_ifo()
    print("OK: WordNet conversion baselines, Tabfile and IFO checks")


if __name__ == "__main__":
    main()
