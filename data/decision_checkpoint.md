Entire checkpoint 01M9XMHZ2WEXFP0Q25CCEJPFFE: how Pattern Coach was built
Project decision: give each question its own session. Date: 2026-12-15. File changed: pattern_coach/memory.py.
What the Pattern Coach team tried: the ask command called Cognee's recall without a session ID.
What the team learned: in the restart test a new process answered "Earlier I said you had no Subsets attempt". Cognee keeps every question and answer in one shared default session and adds them to later questions. So the right answer could have come from chat history, and the test did not prove that stored attempts were recalled.
What changed: every question now gets a session ID of its own. The restart test was run again with a new attempt and passed with no chat history involved.
