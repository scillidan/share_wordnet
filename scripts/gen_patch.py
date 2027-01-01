# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
"""Set StarDict's description from WordNet, internal version and description.md."""

import argparse
import re
from pathlib import Path

BOOKNAME = "WordNet"
DESCRIPTION_MD = Path(__file__).resolve().parent.parent / "data" / "description.md"


def make_description(version: str) -> str:
    if not re.fullmatch(r"[0-9]+\.[0-9]+", version):
        raise ValueError(f"invalid internal WordNet version: {version!r}")
    body = " ".join(DESCRIPTION_MD.read_text(encoding="utf-8").split())
    if not body:
        raise ValueError(f"empty description source: {DESCRIPTION_MD}")
    return f"{BOOKNAME} {version} | {body}"


def patch_ifo(ifo: Path, version: str) -> None:
    description = make_description(version)
    lines = ifo.read_text(encoding="utf-8").splitlines()
    for index, line in enumerate(lines):
        if line.startswith("description="):
            lines[index] = f"description={description}"
            break
    else:
        lines.append(f"description={description}")
    ifo.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("ifo", type=Path)
    parser.add_argument("version")
    args = parser.parse_args()
    try:
        patch_ifo(args.ifo, args.version)
    except (OSError, UnicodeError, ValueError) as error:
        raise SystemExit(str(error)) from error


if __name__ == "__main__":
    main()
