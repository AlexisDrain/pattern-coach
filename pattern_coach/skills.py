"""The skill map: topics, how Cognee linked them, and how the learner did in each.

Ordinary code, no model and no Cognee import. Every topic and every line comes from Cognee's
graph. The levels come from the stored attempts.
"""

import json
from pathlib import Path

from pattern_coach.leetcode import link

# Titles to suggest for each topic, from easier to harder. Titles only, never problem text.
PROBLEMS = json.loads(
    (Path(__file__).resolve().parent.parent / "data" / "problems.json").read_text(encoding="utf-8")
)
SCORE = {"solved alone": 1, "solved with help": 0.5, "got stuck": 0}
BUILDS_ON = "builds_on"


def skill_map(graph: dict, attempts: list[dict]) -> dict:
    """graph is what Cognee stores: {"nodes": [{id, label, type}], "edges": [{source, target, label}]}.

    attempts are the stored attempts, newest source first. A later attempt at the same problem replaces an earlier one.
    """
    names = {n["id"]: n["label"].lower() for n in graph["nodes"] if n["type"] == "Entity"}
    edges = [
        (names[e["source"]], e["label"], names[e["target"]])
        for e in graph["edges"]
        if e["source"] in names and e["target"] in names
    ]
    topics = {t for a, label, b in edges if label == BUILDS_ON for t in (a, b)}
    topics |= {b for _, label, b in edges if label == "has_topic"}
    links = sorted({edge for edge in edges if {edge[0], edge[2]} <= topics and edge[0] != edge[2]})
    below = {t: sorted({b for a, label, b in links if a == t and label == BUILDS_ON}) for t in topics}

    latest = {a["problem"]: a for a in sorted(reversed(attempts), key=lambda a: a["date"])}
    tried = {t: [a for a in latest.values() if a["topic"].lower() == t] for t in topics}
    levels = {t: _level(tried[t]) for t in topics}
    columns = {t: len(_chain(t, below)) for t in topics}
    return {
        "topics": [
            {
                "name": t,
                "column": columns[t],
                "level": levels[t],
                "first": [b for b in _before(t, below) if levels[b] == "weak"],
                "attempts": [{**link(a["problem"]), "result": a["result"]} for a in tried[t]],
                "suggested": _suggest(t, levels[t], tried[t]),
            }
            for t in sorted(topics, key=lambda t: (columns[t], t))
        ],
        "links": [{"from": a, "label": label.replace("_", " "), "to": b} for a, label, b in links],
        "next": _next(topics, below, tried, levels),
    }


def _points(attempts: list[dict]) -> float:
    return sum(SCORE.get(a["result"], 0.5) for a in attempts) / len(attempts)


def _level(attempts: list[dict]) -> str:
    if not attempts:
        return "new"
    points = _points(attempts)
    return "strong" if points >= 0.7 else "weak" if points <= 0.4 else "learning"


def _chain(topic: str, below: dict, seen: tuple = ()) -> list[str]:
    """The longest run of topics this one builds on. The model wrote the links, so they can loop."""
    runs = [[b, *_chain(b, below, (*seen, topic))] for b in below[topic] if b not in (*seen, topic)]
    return max(runs, key=len, default=[])


def _before(topic: str, below: dict) -> list[str]:
    """Everything a topic builds on, nearest first."""
    found, queue = [], [topic]
    while queue:
        new = [b for b in below[queue.pop(0)] if b != topic and b not in found]
        found += new
        queue += new
    return found


def _suggest(topic: str, level: str, attempts: list[dict]) -> dict | None:
    """The next problem: an easy one for a weak topic, a hard one for a strong topic."""
    titles = PROBLEMS.get(topic, [])
    done = {a["problem"] for a in attempts if a["result"] != "got stuck"}
    start = {"strong": 2, "learning": 1}.get(level, 0)
    for title in titles[start:] + titles[:start][::-1]:
        if title not in done:
            return link(title)
    return None


def _next(topics: set[str], below: dict, tried: dict, levels: dict) -> list[dict]:
    """Up to three suggestions, each with the reason in memory behind it."""
    found = []

    def weakest_first(level: str) -> list[str]:
        return sorted((t for t in topics if levels[t] == level), key=lambda t: (_points(tried[t]), t))

    weak = weakest_first("weak")
    if weak:
        topic = weak[0]
        root = next((b for b in reversed(_before(topic, below)) if levels[b] == "weak"), None)
        why = f"{_title(topic)} is your weakest topic. Start with an easier problem."
        if root:
            why = f"{_title(topic)} is your weakest topic, but it builds on {root}, which is weak too."
        found.append({"kind": "Fix a weak spot", "topic": root or topic, "why": why})
    ready = [
        t for t in sorted(topics)
        if levels[t] == "new" and below[t] and all(levels[b] == "strong" for b in below[t])
    ]
    if ready:
        groundwork = " and ".join(below[ready[0]])
        why = f"You have the groundwork: it builds on {groundwork}."
        found.append({"kind": "Try something new", "topic": ready[0], "why": why})
    strong = weakest_first("strong")
    if strong:
        topic = max(strong, key=lambda t: (_points(tried[t]), len(tried[t])))
        alone = sum(a["result"] == "solved alone" for a in tried[topic])
        why = f"You solved {alone} of {len(tried[topic])} on your own, so try a harder one."
        found.append({"kind": "Push a strength", "topic": topic, "why": why})
    return found


def _title(topic: str) -> str:
    return topic[:1].upper() + topic[1:]
