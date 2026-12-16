# Decisions

What was tried, what was learned and what changed. Checkpoint IDs can be opened with
`entire checkpoint explain <id>`.

## Give each question its own session (2026-12-15)

- **Tried:** `ask` called Cognee's `recall` without a session ID. Checkpoint `01M9XM458KG55B8FAWVSC2AD1F`.
- **Learned:** during the restart test, a new process answered "Earlier I said you had no
  Subsets attempt". Cognee saves every question and answer in one shared default session and
  adds them to later questions. The right answer could have come from that chat history, so
  the test did not prove that the stored attempts were being recalled.
- **Changed:** every question now gets a session ID of its own. The restart test was run again
  with a new attempt (Permutations): unknown before `record`, recalled by a new process after it.
  Checkpoint `01M9XMHZ2WEXFP0Q25CCEJPFFE`.

## Turn off Cognee's automatic feedback detection (2026-12-15)

- **Tried:** Cognee's default settings. Checkpoint `01M9XM458KG55B8FAWVSC2AD1F`.
- **Learned:** every `ask` made two extra model calls that failed. Anthropic rejected the
  answer format Cognee asked for ("'discriminator' is not supported"). Answers still came back,
  so only a vague LiteLLM notice showed.
- **Changed:** `AUTO_FEEDBACK` is off, and the learner's feedback is saved with
  `record feedback`. Checkpoint `01M9XMHZ2WEXFP0Q25CCEJPFFE`.

## Name attempts instead of counting them (2026-12-15)

- **Tried:** a coaching prompt that said nothing about totals.
- **Learned:** the coach said "all four" binary search problems were solved alone. The sample
  data has three.
- **Changed:** the prompt asks for attempts by name, not totals. The answers checked since then
  gave no totals, but a prompt does not guarantee it. Checkpoint `01M9XMHZ2WEXFP0Q25CCEJPFFE`.

## Show what the answer names, not only what Cognee cites (2026-12-15)

- **Tried:** the page listed only the stored items Cognee gave as evidence for an answer.
  Checkpoint `01M9XQRC1G7SBZ3R1ZKV4AT7MZ`.
- **Learned:** Cognee picks at most five items, by the words they share with the answer. With six
  items stored, an answer used the learner's feedback ("drawings help") and the list left it out.
  Every recorded attempt is one more item, so more would go missing over time.
- **Changed:** a stored attempt or topic note is also shown when the answer names its title.
  Feedback has no title to look for, so it can still be missing from the list.

## Draw the map from Cognee's links, and the levels from the attempts (2026-12-15)

- **Tried:** the prototype's skill map had its topics and links typed into the page. We looked at
  what Cognee had stored, to see if the map could come from memory instead.
- **Learned:** Cognee had made every "builds on" link from the topic notes, and one more that we had
  not planned: dynamic programming "often has gap in" recursion. But it named the results of attempts
  in different ways ("solved alone", "solved", "attempted"), so those links can't be counted on.
- **Changed:** topics and lines come only from Cognee's graph. Levels come from the stored attempts.
  Without Cognee there is no map. Checkpoint `01M9Y0HRTND4YJ9S579H89B315`.
- **Left out:** the prototype's code editor and scripted hints. That coaching was typed in, not
  recalled from memory.

## Guess the topic from the problem, not from the learner's code (2026-12-15)

- **Tried:** the form asked for a topic, but someone stuck on a problem rarely knows it. So the model
  now works it out when the box is left empty, first by the technique in the pasted solution.
- **Learned:** a slow two-loop answer to Two Sum was filed under arrays. The lookup the learner had
  missed is the whole point of that problem, so the map hid the gap it should show.
- **Changed:** the topic is the technique the problem is meant to train. The code only decides when
  several fit. Two Sum with the same slow answer then gave hash maps, and five other problems gave
  the topics we expected.
