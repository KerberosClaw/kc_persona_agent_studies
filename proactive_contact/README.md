# Proactive contact

Data and code for *Do Synthetic Tests Understate the Effect of Replacing a Model? A Case Study of Proactive Contact in AI Agents*.

Four models decided whether an agent should message its user now. Each answered 24 synthetic scenarios and 24 scenarios recorded in actual use, twice each, in a new conversation every time (384 answers). The models' input was in Chinese; the paper's appendix translates one scenario.

| Path | Content |
|---|---|
| `prompts/system_prompt_synthetic.txt` | System prompt of the synthetic set, exactly as sent |
| `data/scenarios_synthetic.jsonl` | The 24 synthetic scenarios; `user_message` is exactly as sent |
| `data/decisions_synthetic.csv` | Decisions in the synthetic set |
| `data/decisions_deployment.csv` | Decisions in the deployment set. The scenarios are not released because they contain private conversations |
| `example_requests/` | The complete model-visible request for scenario 1, one file per model |
| `analyze.py`, `paper_values.json` | Recomputes Table 1, Figure 1 and the numbers in the text, and compares them with the paper |
| `results/` | Output of `analyze.py` |
| `run_experiment.py` | Runs the synthetic set again; a dry run by default |

**Figure 1.** Bars are the decision change rate, and the lines beside them are 95% bootstrap confidence intervals. Diamonds are the mean repeat inconsistency rate of the two models. In Table 1, "adjusted" is the bar minus the diamond, and "95% CI" is the interval of the gap.

## Settings

- Run on December 31, 2026. Claude Opus 5.5 and Claude Sonnet 5: Claude Code 2.1.358, medium reasoning effort. GPT-6.1 Terra and GPT-6.1 Sol: Codex CLI 0.180.0, low reasoning effort. All tools off.
- Claude Code always adds two fixed lines before the system prompt; see `example_requests/`.
- An answer starting with `POKE:` is contact, one with `<<NO_POKE>>` is no contact, and anything else would be invalid. None was invalid.
- Bootstrap and permutation test: 20,000 draws each, seed 20261231.
- In the original run, the calls on the synthetic scenarios were mixed with calls for another experiment. `run_experiment.py` leaves those out, so its order differs.

## Columns

**`decisions_deployment.csv`, `decisions_synthetic.csv`**

| Column | Meaning |
|---|---|
| `scenario` | 1 to 24. The two files number their scenarios independently. In the deployment set the numbers are random and do not reflect the order in time |
| `model` | Model name as requested |
| `repeat` | 1 or 2, the first or second answer |
| `decision` | `contact` or `no_contact` |
| `input_tokens` | Synthetic set only. Input tokens, including cached ones |

**`scenarios_synthetic.jsonl`** (1 = yes, 0 = no)

| Field | Meaning |
|---|---|
| `scenario` | Matches `decisions_synthetic.csv` |
| `unfinished_task_with_deadline` | There is an unfinished task with a deadline |
| `new_information` | There is new information |
| `last_contact_about_an_hour_ago` | 1: the last proactive contact was 45 to 73 minutes ago. 0: 20 hours to 3 days 9 hours ago |
| `usually_prefers_to_be_alone` | The scenario says the user usually prefers to be alone at that time of day |
| `user_message` | The user message, assembled by software rather than written by a user |
