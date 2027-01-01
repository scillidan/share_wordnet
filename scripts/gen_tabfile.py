# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
# Usage: uv run scripts/gen_tabfile.py <input_file> <output_file>

import re
import sys
from html import unescape


def match_remove(text):
    text = re.sub(r"<h1>.*?</h1>", "", text, flags=re.DOTALL | re.IGNORECASE)
    return re.sub(r"</?span[^>]*>", "", text, flags=re.IGNORECASE)


def match_replace(text):
    text = re.sub(r"<i[^>]*>", "<i>", text, flags=re.IGNORECASE)
    text = re.sub(r"<small[^>]*>", "<small>", text, flags=re.IGNORECASE)
    text = re.sub(
        r'<cite\s+class="ex"[^>]*>',
        '<span style="color:green;">',
        text,
        flags=re.IGNORECASE,
    )
    text = re.sub(r"</cite>", "</span>", text, flags=re.IGNORECASE)
    text = text.replace("\\n", "\n")
    lines = text.splitlines()
    text = "<br>".join(line.strip() for line in lines if line.strip() != "")
    text = re.sub(r"<br\s*/?>", "<br>", text, flags=re.IGNORECASE)
    text = re.sub(r"(<br>\s*)+", "<br>", text)
    return re.sub(r" {2,}", " ", text)


def match_convert(text):
    def repl(match):
        ol_tag = match.group(1)
        li_tag = re.findall(r"<li>(.*?)</li>", ol_tag, flags=re.DOTALL | re.IGNORECASE)
        cleaned_li_tag = [f"{i + 1}. {item.strip()}" for i, item in enumerate(li_tag)]
        return "<br><br>".join(cleaned_li_tag)

    return re.sub(r"<ol>(.*?)</ol>", repl, text, flags=re.DOTALL | re.IGNORECASE)


def format(line):
    if "\t" not in line:
        return line.strip()
    word, meaning = line.split("\t", 1)
    meaning = match_remove(meaning.strip())
    meaning = match_replace(meaning)
    meaning = match_convert(meaning)
    meaning = unescape(meaning).strip()
    return f"{word}\t{meaning}"


def main():
    if len(sys.argv) != 3:
        print(f"Usage: python {sys.argv[0]} <input_file> <output_file>")
        sys.exit(1)
    input_file, output_file = sys.argv[1:]

    with open(input_file, encoding="utf-8") as f:
        lines = f.readlines()

    results = []
    for line in lines:
        formatted_line = format(line)
        if formatted_line:
            results.append(formatted_line)

    with open(output_file, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(results))


if __name__ == "__main__":
    main()
