"""LeetCode numbers and links for problem titles.

data/leetcode.json holds only numbers and titles of well-known problems, never problem text.
For any other problem, the learner can type the number too: "7. Reverse Integer".
"""

import json
import re
from pathlib import Path

NUMBERS = json.loads(
    (Path(__file__).resolve().parent.parent / "data" / "leetcode.json").read_text(encoding="utf-8")
)
TITLES = {title.lower(): title for title in NUMBERS}
BY_NUMBER = {number: title for title, number in NUMBERS.items()}


def split_number(text: str) -> tuple[int | None, str]:
    """"7. Reverse Integer" as 7 and "Reverse Integer". The number is None when there is none."""
    match = re.fullmatch(r"(\d{1,5})\. *(\S.*)", text)
    return (int(match[1]), match[2]) if match else (None, text)


def tidy(text: str) -> str:
    """The title to store. Known problems get LeetCode's spelling, also when only 7 is typed."""
    if text.isdecimal() and int(text) in BY_NUMBER:
        return BY_NUMBER[int(text)]
    return TITLES.get(split_number(text)[1].lower(), text)


def link(text: str) -> dict:
    """What to show for a problem. The url is None when we can't tell it is on LeetCode."""
    typed, title = split_number(text)
    number = NUMBERS.get(title, typed)
    if number is None:
        return {"label": title, "url": None}
    # LeetCode's addresses are the title in lower case, without punctuation and with hyphens.
    slug = re.sub(r"[ -]+", "-", re.sub(r"[^a-z0-9 -]", "", title.lower())).strip("-")
    return {
        "label": f"{number}. {title}",
        "url": f"https://leetcode.com/problems/{slug}/" if slug else None,
    }
