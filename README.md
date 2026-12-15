# Pattern Coach

A coding-practice tutor that remembers your habits: which topics you find hard, the mistakes
you repeat and the help that worked. Memory is built with Cognee, and the repo is built with Entire.

## Run it

Needs Python 3.12 and [uv](https://docs.astral.sh/uv/). Copy `.env.example` to `.env` and fill it in.
On Windows, set `PYTHONUTF8=1` first.

```
uv sync
uv run python -m pattern_coach load
uv run python -m pattern_coach web
uv run python -m pattern_coach ask "What should I practice next, and why?"
uv run python -m pattern_coach record attempt "Subsets" --topic backtracking --result "got stuck" --mistake "did not undo a choice"
uv run python -m pattern_coach record feedback "Drawing the call tree helps me"
```

`web` starts the page at http://127.0.0.1:8000 (`--port` changes the number, Ctrl+C stops it).
There you can ask the coach, see the stored attempts and notes behind each answer, and record a
new attempt that later questions can use, also after a restart. Answers took 17 to 40 seconds when
we tried it. The page only answers on this computer, and it adds no packages: it uses the web
server that Cognee already installs. The other commands do the same from the terminal. Stop the
page before using them, because both open the same memory.

Problems show their LeetCode number and a link. `data/leetcode.json` knows the numbers of 174
well-known problems. For any other, type the number with the title, such as `7. Reverse Integer`.

**Your skill map** draws the topics in Cognee's graph. Every line is a link Cognee made from the
topic notes, and the colors come from your stored attempts. After an answer, the topics it talks
about turn yellow. **What to work on next** follows the links back: if your weakest topic builds on
another weak one, start there. The map uses no model, so it is instant and free. It suggests
problems from `data/problems.json` (titles only). **Teach your coach** saves what kind of help works
for you, and later answers use it.

`load` remembers three sources: `data/topic_notes.md` (how topics build on each other),
`data/attempts.json` (the history of a made-up learner) and `data/decision_checkpoint.md` (one
Entire checkpoint from our own build). Ask "Why does each question get its own session, and which
checkpoint shows that?" to see the coach explain how it was made. `ask` recalls from memory and lists the
sources behind the answer. Memory is kept in `.memory/`, so it survives restarts.

The tests need no key or network: `uv run python -m unittest discover -s tests`

Choices we made and why are in [docs/decisions.md](docs/decisions.md).
