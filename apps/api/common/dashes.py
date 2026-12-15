"""Replace em dashes in copy with ordinary punctuation (house style: no em dashes anywhere on the site)."""
import re

STARTERS = (
    "we ", "we'", "you ", "you'", "your ", "this ", "it ", "it's", "they ", "every ", "press ", "check ", "try ", "add ", "keep ",
    "double-tap", "mockups", "now ", "photos ", "no ", "use ", "set ", "nothing", "there", "our ", "just ", "pick ", "tap ", "see ",
    "please", "make ", "design ", "printed ", "made ", "save", "change", "don't", "do ", "only ", "all ", "everything", "review", "contact", "if ",
)
_PAIR = re.compile(r"\s+\u2014\s+")
_LEAD = re.compile(r"""[^"'`>({\[\n.:!?]*$""")


def _replace(m: re.Match, text: str) -> str:
    before = _LEAD.search(text[: m.start()]).group(0).strip()
    after = text[m.end():]
    if after[:1] in ("", "\n", '"', "'", "`", "<", "}"):
        return ""
    line = text[text.rfind(chr(10), 0, m.start()) + 1 : m.start()].lstrip()
    if line.startswith(("- ", "* ")) and "—" not in line:
        return ": "  # list item: "- **Term**: explanation"
    if after[:1].isdigit() or after[:1] == "₹":
        return ": "
    low = after.lower()
    if low.startswith(STARTERS) and before:
        return ". " + after[0].upper() if after[0].isalpha() else ". "
    if before and len(before.split()) <= 3 and not before.endswith(","):
        return ": "
    return ", "


def undash(text: str) -> str:
    if "\u2014" not in text:
        return text
    out, pos = [], 0
    for m in _PAIR.finditer(text):
        rep = _replace(m, text)
        out.append(text[pos:m.start()])
        if rep.startswith(". ") and len(rep) == 3:  # capitalised next letter consumed
            out.append(rep)
            pos = m.end() + 1
        else:
            out.append(rep)
            pos = m.end()
    out.append(text[pos:])
    text = "".join(out)
    text = text.replace("\u2014", "-")  # lone dash (e.g. empty-value placeholder, "word-word")
    return text
