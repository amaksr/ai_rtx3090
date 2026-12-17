"""Write the product description that the model splits into stories itself (--set self).

    python scripts/make_product.py

writes stories/en/PRODUCT.md, stories/ru/PRODUCT.md and stories/PRODUCT-criteria.json.
The requirements of US-01..US-06 are kept word for word, but without the story
boundaries: all API requirements in one section, all UI requirements in another,
all acceptance criteria in a third, renumbered AC-01..AC-39 in backlog order. The
ids US-0N.M would show the split we made, so the model sees only AC-NN;
PRODUCT-criteria.json maps them back to the ids the acceptance tests are marked with.
The "As a ..." lines of the stories go too: there is one per story of ours. A
reference to another story is replaced by what it refers to (REWORD).
"""
import json
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
STORIES = ["US-01", "US-02", "US-03", "US-04", "US-05", "US-06"]
CRITERION = re.compile(r"^- \*\*(US-\d\d\.\d+)\*\*")

INTRO = {
    "en": ("# Family shopping list\n\n"
           "A web app for a family's shared shopping list. One person, the shopper, creates a "
           "list and shares its ID; family members join it and add what they need, with "
           "quantity and a note. The shopper ticks items off in the shop and finishes the trip; "
           "bought items leave the list and go to the history, from which a past trip can be "
           "put back on the list.\n"),
    "ru": ("# Семейный список покупок\n\n"
           "Веб-приложение для общего списка покупок семьи. Один человек, шоппер, создаёт список "
           "и делится его ID; члены семьи присоединяются к нему и добавляют то, что им нужно, с "
           "количеством и заметкой. Шоппер отмечает купленное в магазине и завершает поход; "
           "купленное уходит из списка в историю, откуда прошлый поход можно вернуть в список.\n"),
}
# References to our stories, which the product has no longer.
REWORD = {
    "en": {"Validation is the same as in US-02.": "Validation is the same as when adding an item."},
    "ru": {"Проверки те же, что в US-02.": "Проверки те же, что при добавлении товара."},
}
# Section headings of a story and of the product, per language: API, UI, criteria.
SECTIONS = {
    "en": ["## API", "## UI", "## Acceptance criteria"],
    "ru": ["## API", "## Интерфейс", "## Критерии приёмки"],
}


def sections(text: str, heads: list[str]) -> dict[str, list[str]]:
    """The lines under each of `heads`, up to the next `## ` heading."""
    out, current = {h: [] for h in heads}, None
    for line in text.splitlines():
        if line.startswith("## "):
            current = line.strip() if line.strip() in out else None
        elif current:
            out[current].append(line)
    return out


def strip(lines: list[str]) -> list[str]:
    while lines and not lines[0].strip():
        lines = lines[1:]
    while lines and not lines[-1].strip():
        lines = lines[:-1]
    return lines


def product(lang: str) -> tuple[str, dict[str, str]]:
    heads = SECTIONS[lang]
    merged = {h: [] for h in heads}
    for story_id in STORIES:
        text = (REPO / "stories" / lang / f"{story_id}.md").read_text(encoding="utf-8")
        for head, lines in sections(text, heads).items():
            lines = strip(lines)
            if not lines:
                sys.exit(f"{lang} {story_id}: no section {head}")
            merged[head] += lines
    mapping, criteria = {}, []
    for line in merged[heads[2]]:
        m = CRITERION.match(line)
        if m:
            ac = f"AC-{len(mapping) + 1:02d}"
            mapping[ac] = m.group(1)
            line = line.replace(f"**{m.group(1)}**", f"**{ac}**", 1)
        criteria.append(line)
    merged[heads[2]] = criteria
    for old, new in REWORD[lang].items():
        merged[heads[0]] = [line.replace(old, new) for line in merged[heads[0]]]
    parts = [INTRO[lang]] + [f"{h}\n\n" + "\n".join(merged[h]) + "\n" for h in heads]
    return "\n".join(parts), mapping


def main() -> int:
    maps = {}
    for lang in INTRO:
        text, maps[lang] = product(lang)
        out = REPO / "stories" / lang / "PRODUCT.md"
        if re.search(r"US-\d\d", text):
            sys.exit(f"{lang}: a story id is left in the product")
        out.write_text(text, encoding="utf-8", newline="\n")
        print(out.relative_to(REPO), len(maps[lang]), "criteria")
    if maps["en"] != maps["ru"]:
        sys.exit("the en and ru criteria differ in order")
    out = REPO / "stories" / "PRODUCT-criteria.json"
    out.write_text(json.dumps(maps["en"], indent=1) + "\n", encoding="utf-8", newline="\n")
    print(out.relative_to(REPO))
    return 0


if __name__ == "__main__":
    sys.exit(main())
