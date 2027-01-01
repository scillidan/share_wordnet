# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
# Usage: uv run scripts/gen_tabfile_ansi.py <input_file> <output_file>

import sys

REPLACEMENTS = {
    "<br>": r"\n",
    '<span style="color:green;">': "\033[32m",
    "</span>": "\033[0m",
    "<i>": "\033[3m",
    "</i>": "\033[0m",
    "<small>": "\033[2m",
    "</small>": "\033[0m",
    '<font class="pos grammar" color="green">': "\033[32m",
    "</font>": "\033[0m",
}


def convert_links(text):
    """Convert the original simple <a href="...">text</a> form without regex."""
    result = []
    pos = 0
    while True:
        start = text.find("<a", pos)
        if start == -1:
            result.append(text[pos:])
            return "".join(result)
        result.append(text[pos:start])
        cursor = start + 2
        if cursor == len(text) or not text[cursor].isspace():
            result.append("<a")
            pos = cursor
            continue
        while cursor < len(text) and text[cursor].isspace():
            cursor += 1
        if not text.startswith('href="', cursor):
            result.append("<a")
            pos = start + 2
            continue
        href_end = text.find('"', cursor + 6)
        if href_end == -1 or not text.startswith(">", href_end + 1):
            result.append("<a")
            pos = start + 2
            continue
        inner_start = href_end + 2
        close = text.find("</a>", inner_start)
        if close == -1 or "<" in text[inner_start:close]:
            result.append("<a")
            pos = start + 2
            continue
        inner = text[inner_start:close]
        result.append(f"\033[4;34m{inner}\033[0m")
        pos = close + 4


def convert_meaning(meaning):
    for html, ansi in REPLACEMENTS.items():
        meaning = meaning.replace(html, ansi)
    return convert_links(meaning)


def convert(input_file, output_file):
    with (
        open(input_file, encoding="utf-8") as f_in,
        open(output_file, "w", encoding="utf-8", newline="\n") as f_out,
    ):
        for line in f_in:
            if "\t" not in line:
                continue
            parts = line.strip().split("\t", 1)
            if len(parts) < 2:
                continue
            word, meaning = parts
            f_out.write(f"{word}\t{convert_meaning(meaning)}\n")


def main():
    if len(sys.argv) != 3:
        print(f"Usage: python {sys.argv[0]} <input_file> <output_file>")
        sys.exit(1)
    input_file, output_file = sys.argv[1:]
    convert(input_file, output_file)
    print(f"Conversion completed: {input_file} to {output_file}")


if __name__ == "__main__":
    main()
