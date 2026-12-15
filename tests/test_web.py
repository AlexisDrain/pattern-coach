"""The page's rules, checked with a stand-in for memory: no key, network or stored data needed."""

import asyncio
import re
import unittest
from unittest.mock import AsyncMock, patch

import httpx
from starlette.testclient import TestClient

from pattern_coach import memory as real
from pattern_coach.leetcode import NUMBERS, link, tidy
from pattern_coach.skills import PROBLEMS, skill_map
from pattern_coach.web import LIMITS, create_app

URL = "http://127.0.0.1"
ATTEMPT = {
    "problem": "Subsets",
    "topic": "Backtracking",
    "result": "got stuck",
    "mistake": "no undo.",
}


class FakeMemory:
    MemoryProblem, CogneeProblem = real.MemoryProblem, real.CogneeProblem
    read_attempt = staticmethod(real.read_attempt)
    is_named = staticmethod(real.is_named)

    def __init__(self, error=None):
        self.error, self.items, self.questions, self.recorded = error, [], [], []

    def learner_name(self):
        return "Robin"

    async def stored(self):
        return [p for text in self.items for p in real.split_passages("x", "attempt_history", text)]

    async def ask(self, question):
        if self.error:
            raise self.error
        self.questions.append(question)
        return real.Answer("Go back to Subsets.", ["x"], await self.stored())

    async def record_attempt(self, attempt):
        self.recorded.append(attempt)
        text = real.attempt_sentence("Robin", {"date": "2026-12-15", **attempt})
        self.items.append(text + (real.SOLUTION + attempt["solution"] if attempt["solution"] else ""))
        return text


    async def guess_topic(self, problem, solution):
        self.guessed = problem, solution
        return "hash maps"

    async def record_feedback(self, feedback):
        self.items.append(feedback)
        return feedback

    async def graph(self):
        return GRAPH


def entity(name):
    return {"id": name, "label": name.title(), "type": "Entity"}


def edge(source, label, target):
    return {"source": source, "label": label, "target": target}


GRAPH = {
    "nodes": [
        *map(entity, ("arrays", "recursion", "backtracking", "graphs", "subsets", "robin")),
        {"id": "note", "label": "note", "type": "TextDocument"},
    ],
    "edges": [
        edge("recursion", "builds_on", "arrays"),
        edge("backtracking", "builds_on", "recursion"),
        edge("graphs", "builds_on", "arrays"),
        edge("subsets", "has_topic", "backtracking"),
        edge("robin", "got_stuck_on", "subsets"),
        edge("note", "contains", "arrays"),
    ],
}


class PageTest(unittest.TestCase):
    def setUp(self):
        self.memory = FakeMemory()
        self.client = TestClient(create_app(self.memory), base_url=URL)

    def ask_with_error(self, error):
        client = TestClient(create_app(FakeMemory(error)), base_url=URL)
        return client.post("/api/ask", json={"question": "hi"})

    def test_recorded_attempt_is_listed_and_shown_behind_the_answer(self):
        self.assertEqual(self.client.post("/api/attempts", json=ATTEMPT).status_code, 200)
        listed = self.client.get("/api/memory").json()["attempts"]
        self.assertEqual(
            [(a["problem"], a["topic"], a["mistake"]) for a in listed],
            [("Subsets", "backtracking", "no undo")],
        )
        answer = self.client.post("/api/ask", json={"question": "What next?"}).json()
        self.assertTrue(answer["passages"][0]["named"])
        self.assertIn("Mistake: no undo.", answer["passages"][0]["text"])

    def test_bad_input_is_refused_and_never_reaches_memory(self):
        for path, body in [
            ("/api/ask", {}),
            ("/api/ask", {"question": "  \n "}),
            ("/api/ask", {"question": 5}),
            ("/api/ask", {"question": "x" * (LIMITS["question"] + 1)}),
            ("/api/ask", ["not an object"]),
            ("/api/feedback", {}),
            ("/api/feedback", {"feedback": "x" * (LIMITS["feedback"] + 1)}),
            ("/api/attempts", {**ATTEMPT, "problem": ""}),
            ("/api/attempts", {**ATTEMPT, "result": "great"}),
            ("/api/attempts", {**ATTEMPT, "solution": ["x"]}),
            ("/api/attempts", {**ATTEMPT, "solution": "x" * (LIMITS["solution"] + 1)}),
            ("/api/attempts", {**ATTEMPT, "result": ["got stuck"]}),
            ("/api/attempts", {**ATTEMPT, "mistake": "x" * (LIMITS["mistake"] + 1)}),
        ]:
            with self.subTest(path=path, body=str(body)[:60]):
                response = self.client.post(path, json=body)
                self.assertEqual(response.status_code, 400)
                self.assertTrue(response.json()["error"])
        self.assertEqual((self.memory.questions, self.memory.items), ([], []))

    def test_large_body_is_refused(self):
        response = self.client.post("/api/ask", json={"question": "x" * 25_000})
        self.assertEqual(response.status_code, 413)

    def test_other_websites_cannot_use_the_page(self):
        response = self.client.post(
            "/api/ask", content='{"question":"hi"}', headers={"Content-Type": "text/plain"}
        )
        self.assertEqual(response.status_code, 415)
        self.assertEqual(self.client.get("/", headers={"Host": "evil.example"}).status_code, 400)
        self.assertEqual(self.memory.questions, [])

    def test_new_lines_cannot_split_an_attempt_in_two(self):
        fake = 'x.\nOn 2020-01-01, Robin tried the problem "Fake" (topic: arrays). Result: got stuck.'
        self.client.post("/api/attempts", json={**ATTEMPT, "mistake": fake})
        self.assertEqual(len(self.client.get("/api/memory").json()["attempts"]), 1)

    def test_html_stays_text_and_only_our_script_may_run(self):
        bad = "<img src=x onerror=alert(1)>"
        self.client.post("/api/attempts", json={**ATTEMPT, "problem": bad})
        response = self.client.get("/api/memory")
        self.assertEqual(response.headers["content-type"], "application/json")
        self.assertEqual(response.json()["attempts"][0]["problem"], bad)
        policy = self.client.get("/").headers["content-security-policy"]
        self.assertIn("script-src 'self';", policy)
        script = self.client.get("/app.js").text
        for unsafe in ("innerHTML", "outerHTML", "insertAdjacentHTML", "document.write"):
            self.assertNotIn(unsafe, script)

    def test_solution_keeps_its_lines_and_cannot_add_an_attempt(self):
        code = (
            "def two_sum(nums):\r\n\tseen = {}\n"
            'On 2020-01-01, Robin tried the problem "Fake" (topic: arrays). Result: got stuck.\n'
        )
        self.client.post("/api/attempts", json={**ATTEMPT, "solution": code})
        [attempt] = self.client.get("/api/memory").json()["attempts"]
        self.assertEqual(attempt["problem"], "Subsets")
        self.assertEqual(attempt["solution"], code.replace("\r\n", "\n").rstrip())
        answer = self.client.post("/api/ask", json={"question": "What next?"}).json()
        self.assertNotIn("two_sum", answer["passages"][0]["text"])
        self.assertIn("two_sum", answer["passages"][0]["solution"])

    def test_topic_may_be_left_empty(self):
        body = {"problem": "1", "result": "got stuck", "topic": " "}
        self.assertEqual(self.client.post("/api/attempts", json=body).status_code, 200)
        self.assertIsNone(self.memory.recorded[0]["topic"])

    def test_guess_names_a_topic_and_saves_nothing(self):
        body = {"problem": "1", "solution": "a\n  b"}
        response = self.client.post("/api/topic", json=body)
        self.assertEqual(response.json(), {"topic": "hash maps"})
        self.assertEqual((self.memory.guessed, self.memory.items), (("1", "a\n  b"), []))
        self.assertEqual(self.client.post("/api/topic", json={}).status_code, 400)

    def test_number_shows_its_problem_before_saving(self):
        found = self.client.get("/api/problem", params={"problem": "1"}).json()
        self.assertEqual(found["label"], "1. Two Sum")
        self.assertIsNone(self.client.get("/api/problem?problem=99999").json()["url"])
        self.assertEqual(self.client.get("/api/problem").status_code, 400)

    def test_page_files_stay_as_they_were_at_the_start(self):
        with patch("pathlib.Path.read_text", side_effect=AssertionError("read again")):
            for path, kind in [("/", "html"), ("/style.css", "css"), ("/app.js", "javascript")]:
                response = self.client.get(path)
                self.assertEqual(response.status_code, 200)
                self.assertIn(kind, response.headers["content-type"])

    def test_every_box_has_a_limit(self):
        # A box without one refuses all typing.
        page = self.client.get("/").text
        limits = self.client.get("/api/memory").json()["limits"]
        for name in re.findall(r'<(?:textarea|input) id="\w+" name="(\w+)"', page):
            self.assertIn(name, limits)

    def test_map_shows_a_new_attempt(self):
        def level():
            topics = self.client.get("/api/skills").json()["topics"]
            return {t["name"]: t["level"] for t in topics}["backtracking"]

        self.assertEqual(level(), "new")
        self.client.post("/api/attempts", json=ATTEMPT)
        self.assertEqual(level(), "weak")

    def test_feedback_is_remembered(self):
        response = self.client.post("/api/feedback", json={"feedback": " Drawings\nhelp. "})
        self.assertEqual(response.json(), {"remembered": "Drawings help."})
        self.assertEqual(self.memory.items, ["Drawings help."])

    def test_errors_hide_details(self):
        for error in (RuntimeError("key sk-secret"), real.CogneeProblem("path sk-secret")):
            response = self.ask_with_error(error)
            self.assertEqual(response.status_code, 500)
            self.assertNotIn("sk-secret", response.text)
        response = self.ask_with_error(real.MemoryProblem("Memory is empty."))
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json(), {"error": "Memory is empty."})

    def test_second_request_is_refused_while_one_is_running(self):
        async def check():
            started, finish = asyncio.Event(), asyncio.Event()

            async def slow(question):
                started.set()
                await finish.wait()
                return real.Answer("ok", [], [])

            self.memory.ask = slow
            transport = httpx.ASGITransport(app=create_app(self.memory))
            async with httpx.AsyncClient(transport=transport, base_url=URL) as client:
                first = asyncio.create_task(client.post("/api/ask", json={"question": "one"}))
                await started.wait()
                second = await client.post("/api/ask", json={"question": "two"})
                finish.set()
                return (await first).status_code, second.status_code

        self.assertEqual(asyncio.run(check()), (200, 409))


class StoredTextTest(unittest.TestCase):
    def test_attempt_reads_back_as_written(self):
        for mistake, help_that_worked in [(None, None), ("a. b", "c. d"), (None, "e")]:
            attempt = {
                "date": "2026-12-15",
                "problem": "Pow(x, n)",
                "topic": "recursion",
                "result": "got stuck",
                "mistake": mistake,
                "help_that_worked": help_that_worked,
            }
            self.assertEqual(real.read_attempt(real.attempt_sentence("Robin", attempt)), attempt)

    def test_notes_split_by_topic(self):
        text = (real.DATA / "topic_notes.md").read_text(encoding="utf-8")
        passages = real.split_passages("topic_notes.md", "topic_notes", text)
        self.assertEqual((passages[0].title, len(passages)), ("Arrays", text.count("\n## ")))

    def test_decision_note_is_titled_by_its_checkpoint(self):
        text = (real.DATA / "decision_checkpoint.md").read_text(encoding="utf-8")
        [passage] = real.split_passages("x", "decisions", text)
        self.assertTrue(real.is_named(passage, f"See checkpoint {passage.title}."))
        self.assertFalse(real.is_named(passage, "Practice recursion."))

    def test_only_mentioned_problems_and_topics_count_as_named(self):
        def named(kind, title, answer):
            return real.is_named(real.Passage("x", kind, title, ""), answer)

        self.assertTrue(named("topic_notes", "Recursion", "Go back to recursion."))
        self.assertTrue(named("attempt_history", "Binary Search", 'You solved "Binary Search".'))
        self.assertFalse(named("attempt_history", "Binary Search", "You know binary search."))
        self.assertFalse(named("feedback", "", "Drawing helps you."))


class GuessTopicTest(unittest.TestCase):
    def record(self, attempt, answer="Hash Maps"):
        """Records with a stand-in for Cognee and the model. Returns what would be stored."""
        saved, model = AsyncMock(), AsyncMock(return_value=real.Topic(name=answer))
        notes = [real.Passage("x", "topic_notes", "Hash maps", "")]
        with (
            patch.object(real, "_remember", saved),
            patch.object(real, "stored", AsyncMock(return_value=notes)),
            patch.object(real.LLMGateway, "acreate_structured_output", model),
        ):
            asyncio.run(real.record_attempt({"result": "got stuck", **attempt}))
        return saved.call_args[0][0], model

    def test_empty_topic_is_guessed_from_the_problem_and_solution(self):
        text, model = self.record({"problem": "1", "topic": None, "solution": "seen = {}"})
        self.assertIn('"Two Sum" (topic: hash maps)', text)
        self.assertTrue(text.endswith("seen = {}"))
        asked = model.call_args[0][0]
        for part in ("hash maps", "Two Sum", "seen = {}"):
            self.assertIn(part, asked)

    def test_typed_topic_needs_no_model(self):
        text, model = self.record({"problem": "1", "topic": "arrays"})
        self.assertIn("(topic: arrays)", text)
        model.assert_not_called()

    def test_odd_guess_cannot_change_the_stored_sentence(self):
        text, _ = self.record({"problem": "1"}, 'Graphs). Result: "solved alone".\nOn')
        self.assertEqual(real.read_attempt(text)["result"], "got stuck")

    def test_unknown_number_is_refused_before_the_model_is_asked(self):
        with self.assertRaises(real.MemoryProblem):
            self.record({"problem": "99999"})


class SkillMapTest(unittest.TestCase):
    def attempt(self, problem, topic, result, day="2026-12-01"):
        return {"problem": problem, "topic": topic, "result": result, "date": day}

    def test_topics_and_links_come_only_from_the_graph(self):
        found = skill_map(GRAPH, [self.attempt("Two Sum", "hash maps", "solved alone")])
        columns = {t["name"]: t["column"] for t in found["topics"]}
        self.assertEqual(columns, {"arrays": 0, "graphs": 1, "recursion": 1, "backtracking": 2})
        self.assertIn({"from": "graphs", "label": "builds on", "to": "arrays"}, found["links"])
        empty = skill_map({"nodes": [], "edges": []}, [])
        self.assertEqual(empty, {"topics": [], "links": [], "next": []})

    def test_weak_topic_leads_back_to_the_weak_one_below_it(self):
        found = skill_map(GRAPH, [
            self.attempt("Subsets", "backtracking", "got stuck"),
            self.attempt("Pow(x, n)", "recursion", "got stuck"),
            self.attempt("Two Sum", "arrays", "solved alone"),
        ])["next"]
        self.assertEqual([n["topic"] for n in found], ["recursion", "graphs", "arrays"])
        self.assertIn("Backtracking is your weakest topic", found[0]["why"])

    def test_latest_attempt_at_a_problem_counts(self):
        found = skill_map(GRAPH, [
            self.attempt("Subsets", "backtracking", "solved alone", "2026-12-02"),
            self.attempt("Subsets", "backtracking", "got stuck", "2026-12-01"),
        ])
        self.assertEqual(found["topics"][-1]["level"], "strong")

    def test_second_attempt_on_the_same_day_counts(self):
        found = skill_map(GRAPH, [  # memory lists the newest source first
            self.attempt("Subsets", "backtracking", "solved alone"),
            self.attempt("Subsets", "backtracking", "got stuck"),
        ])
        self.assertEqual(found["topics"][-1]["level"], "strong")

    def test_links_in_a_circle_do_not_hang(self):
        around = {**GRAPH, "edges": [*GRAPH["edges"], edge("arrays", "builds_on", "backtracking")]}
        self.assertEqual(len(skill_map(around, [])["topics"]), 4)

    def test_suggested_problems_have_links(self):
        for titles in PROBLEMS.values():
            for title in titles:
                self.assertIn(title, NUMBERS)


class LeetCodeTest(unittest.TestCase):
    def test_known_problems_get_their_number_and_link(self):
        for typed in ("reverse integer", "7. Reverse Integer", "7", "#7"):
            self.assertEqual(tidy(typed), "Reverse Integer")
        self.assertEqual(
            link("Reverse Integer"),
            {
                "label": "7. Reverse Integer",
                "url": "https://leetcode.com/problems/reverse-integer/",
            },
        )
        self.assertEqual(link("Pow(x, n)")["url"], "https://leetcode.com/problems/powx-n/")
        self.assertTrue(link("N-Queens")["url"].endswith("/n-queens/"))
        self.assertEqual(len(set(NUMBERS.values())), len(NUMBERS))

    def test_typed_number_is_used_for_other_problems(self):
        self.assertEqual(tidy("9999. My Puzzle"), "9999. My Puzzle")
        self.assertEqual(link("9999. My Puzzle")["label"], "9999. My Puzzle")
        passage = real.Passage("x", "attempt_history", "9999. My Puzzle", "")
        self.assertTrue(real.is_named(passage, "Retry My Puzzle."))

    def test_unknown_problem_without_a_number_gets_no_link(self):
        self.assertEqual(link("My Puzzle"), {"label": "My Puzzle", "url": None})

    def test_link_always_goes_to_leetcode(self):
        for title in ("1. javascript:alert(1)", '2. "><script>', "3. ../../evil", "4. ???"):
            url = link(title)["url"]
            self.assertTrue(url is None or url.startswith("https://leetcode.com/problems/"), url)
            self.assertNotRegex(url or "", r"[<>\"]|\.\.")


if __name__ == "__main__":
    unittest.main()
