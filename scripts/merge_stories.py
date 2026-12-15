"""Merge backlog stories into one bigger story, to look for the size a model cannot close.

    python scripts/merge_stories.py US-00 US-01 US-02 US-03 US-04 US-05 US-06

writes stories/en/US-00.md and stories/ru/US-00.md. The texts of the stories are
kept word for word: each becomes a section of the new story, its headings one
level down; only the "Depends on" lines go, as the parts are built together.
"""
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent

INTRO = {
    "en": ("# {id} Family shopping list: {ids}\n\n"
           "This story is {ids} in one story: build all of its parts together, in one go. "
           "The parts below are the texts of those stories.\n"),
    "ru": ("# {id} Семейный список покупок: {ids}\n\n"
           "Эта story — {ids} в одной story: все её части делаются вместе, за один раз. "
           "Части ниже — тексты этих stories.\n"),
}
DEPENDS = ("Depends on:", "Зависит от:")


def merge(lang: str, new_id: str, ids: list[str]) -> str:
    span = f"{ids[0]}..{ids[-1]}" if len(ids) > 2 else " + ".join(ids)
    parts = [INTRO[lang].format(id=new_id, ids=span)]
    for story_id in ids:
        lines = (REPO / "stories" / lang / f"{story_id}.md").read_text(encoding="utf-8").splitlines()
        body = ["#" + line if line.startswith("#") else line
                for line in lines if not line.startswith(DEPENDS)]
        text = "\n".join(body).strip()
        while "\n\n\n" in text:
            text = text.replace("\n\n\n", "\n\n")
        parts.append(text + "\n")
    return "\n".join(parts)


def main() -> int:
    if len(sys.argv) < 4:
        sys.exit(__doc__)
    new_id, ids = sys.argv[1], sys.argv[2:]
    for lang in INTRO:
        out = REPO / "stories" / lang / f"{new_id}.md"
        out.write_text(merge(lang, new_id, ids), encoding="utf-8", newline="\n")
        print(out.relative_to(REPO))
    return 0


if __name__ == "__main__":
    sys.exit(main())
