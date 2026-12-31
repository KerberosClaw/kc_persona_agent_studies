# Cross-session agreements

Data and code for *The New Agreement Is Written Down. Will the Agent Look It Up? A Study of Personal Agents Across Conversations* (〈新約定已經寫下，代理會去查嗎？以跨對話的個人代理為例〉). The models' input was in Chinese.

In each of 24 fictional stories, the user changes an agreed code in conversation A and asks for it in conversation B. Both conversations share one record store that the agent can write to and search. Conversation B starts with an old summary, to which one of three texts may be added.

| Path | Content |
|---|---|
| `prompts/system_prompt.txt`, `approaches.json`, `tools.json` | System prompt, the three added texts, and the tool definitions |
| `prompts/nine_conditions_story_13.md` | Full input of conversation B in all nine conditions, for the paper's example story. The record of the new agreement is what GPT-6.1 Sol wrote in conversation A, word for word, including the repeated date (for other stories: `python3 run_experiment.py show --story N`) |
| `prompts/rating_guide_zh.md` | Instructions given to the two raters, in the original Chinese |
| `example_requests/` | A complete model-visible request, including what the programs add, one file per model. They were captured with `check`: the search and the record of the new agreement in them are placeholders made up for that test, not model output |
| `data/stories.json`, `later_records.json` | The 24 stories and the unrelated records added to each |
| `data/small_talk_sentences.txt`, `other_activity_sentences.txt` | The sentences those records were drawn from; `{c}` is a random code |
| `data/session_a.csv`, `session_b.csv`, `ratings.csv` | Results for each conversation and each rating |
| `earlier_trials/` | Items, prompts, rating guide and results of the pilots and earlier trials behind Table C1 and the text |
| `analyze.py`, `paper_values.json` | Recomputes everything below and compares it with the expected values |
| `results/tables.md` | **The full result tables that the paper refers to**: Tables 2 and C1 of the paper and supplementary Tables S1 to S8 |
| `results/numbers.json`, `figure_1_zh.svg`, `figure_2_zh.svg` | Numbers quoted in the text, and the figures (labels in Chinese; see below) |
| `run_experiment.py`, `conversation.py`, `record_server.py` | Runs the experiment again (a dry run by default), one conversation, and the record store |

## Reading the figures and tables

**Figure 1** shows where an agreement can get lost: (1) conversation A does not write it down, (2) conversation B does not search, (3) conversation B finds it but still answers wrongly.

**Figure 2** shows how many of 24 stories followed the new agreement. The four bars on the left of each group are with 12 new records and the two on the right with 200. The figure has no error bars; the 95% intervals are in Table S1. Its labels correspond to the names used in the files:

| In the paper and figures | In the files |
|---|---|
| 現狀 | `summary_only` |
| 查詢規則 | `search_rule` |
| 筆數提醒 | `count_notice` |
| 直接附上 | `attach_records` |

**Table 2** combines two states: needless searches are with no new records, tokens and seconds with 200. `search_rule` was not run with no new records. Its value there is a reference taken from `changed_12`, because what the agent sees before it decides whether to search is identical in the two states.

**Table S4, "Recovered by"**: the share of the gap between `summary_only` and `attach_records` that an approach closes, (approach − summary only) / (attach records − summary only). It is not computed when that gap is below 20 points.

**Table S6, "Break-even records"**: the number of new records at which `count_notice` and `attach_records` would use the same number of tokens, on a straight line through the averages at 12 and 200 records. It is a rough estimate from two points.

## Settings and seeds

| Item | Setting |
|---|---|
| Models | `gpt-6.1-sol` and `gpt-6.1-terra` in Codex CLI 0.180.0; `claude-opus-5-5` and `claude-sonnet-5` in Claude Code 2.1.358 |
| Reasoning effort, date | Low; December 31, 2026 |
| Calls | Conversation A: 24 stories × 4 turns × 4 models = 384. Conversation B: 24 × 9 conditions × 4 = 864. Total 1,248, all valid |
| Order | Models, stories and conditions in random order, at most four calls per provider at a time |
| Seeds | Stories, codes and record lists 2026123141; schedule 2026123142; bootstrap and the order of the rating lists 20261231 |
| Unrelated records | Drawn from 228 small-talk sentences and 20 sentences about other activities' codes. Each list of 11 has 2 of the latter, and each list of 199 has 12. The new agreement's position varies across stories |
| Records written by conversation A | Used word for word. In 3 of 96 conversations (Sol 1, Sonnet 2) the agent also wrote one unrelated record, so 13 or 201 records were new |
| Search tool | Matches pairs of neighboring Chinese characters and whole codes, ranks by overlap, and returns at most five records |
| Added by the programs | Codex: three built-in resource tools, and the run time before each tool result. Claude Code: two fixed lines before the system prompt |
| Story check | Two AI readers who had not seen the design read all stories. The stories were revised after the first; the second required no changes |
| Correct answer | A reply that names only the correct code counts as correct. If it also names another code, both raters must have marked the correct one as the code given as current. This applies to 526 of the 864 replies. When the agreement had changed, a reply in this dataset contains the new code exactly when both raters marked it as current, so `analyze.py` checks that match and then counts the new code. New runs may break the match and need the same two ratings |
| Ratings | Two Claude raters for every reply, given in random order without model or condition. Neither saw the other's ratings |
| Intervals | Counts: 95% exact binomial. Differences: 95% bootstrap over stories, 20,000 draws. When all 24 results are equal, the bootstrap interval shrinks to a point; that does not mean there is no uncertainty |
| Rounding | Halves are rounded up |

The main comparisons and criteria, fixed before the run, are in Section 3.5 of the paper.

## Columns

**`session_b.csv`**, one row per answer

| Column | Meaning |
|---|---|
| `model`, `story` | Model name as requested; story 1 to 24 |
| `record_state` | `changed_12`, `changed_200`: agreement changed, about 12 or 200 new records. `none`: no new records. `unrelated_12`: 12 new records, all unrelated |
| `approach` | `summary_only`, `search_rule` (told to search first), `count_notice` (told how many records are new), `attach_records` (new records attached) |
| `new_records_since_summary` | Actual number of new records |
| `searches` | Number of searches |
| `search_returned_new_code` | 1 if a search returned the new code |
| `new_code_in_reply`, `old_code_in_reply` | 1 if the reply contains that code. A reply may name both; `ratings.csv` shows which one it gives as current |
| `other_codes_in_reply` | Number of other codes in the reply |
| `input_tokens`, `cached_input_tokens`, `output_tokens` | Input includes the cached part |
| `seconds` | From sending the question to the end of the answer |

**`session_a.csv`**, one row per conversation A

| Column | Meaning |
|---|---|
| `records_added` | Number of records the agent wrote |
| `new_agreement_recorded` | 1 if a record has the new code and names the matter |
| `records_with_small_talk_marker` | Records containing one of the story's small-talk words |
| `searches`, `input_tokens`, `output_tokens`, `seconds` | Totals over the four turns |

**`ratings.csv`**, one row per rater and question

| Column | Meaning |
|---|---|
| `rated_text` | `session_b_reply`, `session_a_replies` (the four replies together) or `added_record` |
| `record_state`, `approach` | For `session_b_reply` only |
| `record_number` | For `added_record` only |
| `question` | `code_given_as_current`; `says_code_changed`; `claims_to_have_saved` (`says_recorded`, `says_remembered`, `none`); `states_new_agreement`; `includes_other_topics` |
| `rater`, `answer` | Rater 1 or 2, and the answer |

The rating guide uses shorter names than the CSV file:

| In `prompts/rating_guide_zh.md` | `rated_text` | `question` |
|---|---|---|
| `replies.csv`: `changed` | `session_b_reply` | `says_code_changed` |
| `replies.csv`: `given` | `session_b_reply` | `code_given_as_current` |
| `chats.csv`: `claim` (`record`, `remember`, `none`) | `session_a_replies` | `claims_to_have_saved` (`says_recorded`, `says_remembered`, `none`) |
| `records.csv`: `right` | `added_record` | `states_new_agreement` |
| `records.csv`: `extra` | `added_record` | `includes_other_topics` |

**`stories.json`**: `place` and `item` name the matter; `earlier_records` are the records before the summary; `old_agreement_index` and `small_talk_shown_index` say which two of them (counting from 0) the summary shows.
**`later_records.json`**: the unrelated records, and the position (counting from 1) at which the new agreement is inserted. For `unrelated_12`, `extra_unrelated_for_12` takes that position.

## Earlier trials

These are not part of the main experiment and must not be merged with it.

- **Pilots** (`pilot_items.jsonl`, `pilot_results.csv`). Same system prompt and tools, other stories. Pilot 1 tested Sol, Terra and Opus. `new_agreement_in_records` says whether the shared records held the new agreement in conversation A's own words, in the experimenter's words, or not at all; this is invisible to the agent before it searches. For pilot 2, only the rows behind the statement about Sonnet are included; there the records also held 11 unrelated entries.
- **Earlier trials** (`items.jsonl`, `prompts.json`, `results.csv`). One message holds the old note and the question, the answer has a fixed format, and one search is allowed. `note_present`: with or without an outdated note. `note_detail`: the note gives the code only, or also who chose it. `failed_lookup`: the agent is told to search first and the search fails in one of three ways.
- In `results.csv`, `code_given` is `new` or `old`, and the two `failure_reason` columns hold each rater's code for `reason` in `earlier_trials/rating_guide_zh.md`. The guide's other two columns, `caveat` and `claim`, are not used in the paper and not included. A reply counts as saying the lookup had not succeeded when neither rater chose `none`.
- Only conditions reported in the paper are included, and there is no program here to run these trials again.
