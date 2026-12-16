# Pattern Coach

A LeetCode tutor that remembers your habits: which topics you find hard, the mistakes you repeat and
the help that worked. Log a LeetCode problem by its number, paste your solution, and ask what to
practice next and why. It is not affiliated with LeetCode, and it stores no problem text. Memory is built with Cognee, and the repo is built with Entire.

## Trailer & Guide
https://github.com/user-attachments/assets/4916427a-2bb1-4b79-9d93-9ab4f7be3324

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

To record an attempt, the LeetCode number is enough: type `1` for Two Sum. `data/leetcode.json` holds
the numbers and titles of 4,142 problems, never their text. Links are made from the titles, so a
problem that LeetCode renamed may not open. You don't need to know the topic: press **Guess**, or leave it empty and
the model works it out from the problem and your solution, which takes one extra model call. You can paste
one solution. It is stored with the attempt and later answers can use it. It is never run, and it is
sent to the model provider.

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

## Checkpoint highlight

Entire checkpoint `01M9XMHZ2WEXFP0Q25CCEJPFFE`. Our restart test looked like a pass, but the answer
could have come from Cognee's saved chat history instead of the stored attempts. We gave every
question its own session and ran the test again with a new attempt.

This and our other choices are in [docs/decisions.md](docs/decisions.md).
