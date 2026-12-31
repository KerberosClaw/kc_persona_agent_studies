# Persona Agent Studies

[正體中文](README_zh.md)

I keep a few long-running AI agents around, and two things about them started to annoy me.

First, I moved one of them to a smaller model. It was faster, it used fewer resources, and I felt I was personally saving the polar bears. Then it began to message me less. Second, I changed an agreement with an agent in one conversation. It dutifully wrote the change down. Then, in another conversation, it gave me the old answer with full confidence and never looked at its own records.

A reasonable person would complain and move on. I complained, ran experiments, and wrote two papers. The data, prompts and code are all here.

| Folder | Paper | Question |
|---|---|---|
| [`proactive_contact/`](proactive_contact/) | *Do Synthetic Tests Understate the Effect of Replacing a Model? A Case Study of Proactive Contact in AI Agents* | If you replace the model behind an agent, do short, self-written test cases show how much its decisions to message the user will change? |
| [`cross_session/`](cross_session/) | *The New Agreement Is Written Down. Will the Agent Look It Up? A Study of Personal Agents Across Conversations* | If a user changes an agreement in one conversation, does the same agent follow it in another, and what helps? |

Papers (English, version of record, with DOIs, so the complaints are now citable): [Proactive Contact](https://doi.org/10.5281/zenodo.25824574) and [Cross-Session Agreements](https://doi.org/10.5281/zenodo.25824580), both on Zenodo. Chinese versions are in [`papers/`](papers/); if they differ, the English version applies. Neither paper has been peer reviewed.

## Main findings (or: was it the model's fault?)

**Proactive contact.** The obvious check is to write a few test cases and see whether the old and new models agree. The trouble is that on a tidy exam, everyone looks like a good student. Given the same scenario, Claude Opus 5.5 and Claude Sonnet 5 made different decisions 8.3% of the time in 24 synthetic scenarios and 47.9% of the time in 24 scenarios recorded in actual use. Before blaming the new model, though: ask the same model the same question twice and it may change its own mind. After adjusting for this, the gap falls from 39.6 to 20.8 percentage points and the evidence is weaker. For GPT-6.1 Terra and GPT-6.1 Sol, the direction is the same but the difference between the two sets is uncertain. This is an exploratory comparison of two different sets of inputs, not an estimate of a causal effect. In other words, my original complaint remains unproven.

**Cross-session agreements.** The good news: all four models wrote the new agreement into the shared records every time. The bad news: writing it down is not the same as looking at it. With only an old summary at hand, the second conversation still gave the old answer in 44 of 96 cases, and it had not searched the records in any of them, much like leaving yourself a sticky note and forgetting that you own sticky notes. Opus 5.5 searched, and answered correctly, every time. The most reliable fix we tested is also the least clever: attaching the new records worked in every case. Saying only how many records were new helped the three models that had failed, but not always enough. Compared with attaching the new records, it saved tokens only when there were many of them.

## Recompute the results (healthy distrust welcome)

Don't take my word for the numbers; checking them is quicker. You need Python 3.9 or later. There is nothing to install, no model is called, and it takes a few seconds:

```
python3 reproduce.py
```

This rewrites the tables and figures in each `results/` folder and compares them with the values in the papers. It reports any difference, and exits with an error if it finds one.

## Run the experiments again (the first three commands are free, the fourth is not)

Each folder has a `run_experiment.py`. By default it is a dry run that prints the plan and starts nothing, so a stray Enter will not cost you anything.

| Command | What it does | Calls to models |
|---|---|---:|
| `python3 run_experiment.py` | Shows the plan and one example input | 0 |
| `python3 run_experiment.py check` | Starts both command-line programs against a local stand-in server and compares every message with the intended text | 0 |
| `python3 run_experiment.py rehearse FOLDER` | Runs the whole schedule against the stand-in, with made-up replies; output files are named `REHEARSAL_made_up_*` | 0 |
| `python3 run_experiment.py live FOLDER --i-accept-costs` | Runs the experiment | 192 or 1,248, plus resends |

All modes except the dry run need both programs installed, and Codex's saved model list (`~/.codex/models_cache.json`, or the same file under `CODEX_HOME`). Codex creates it when you log in and start it once.

`FOLDER` must be private and outside this repository. It must not exist yet, be empty, or come from an interrupted run of the same program, mode and versions, which is then continued. The program lists the files it makes in `persona_agent_run.json` and does not overwrite or delete anything else.

`check` and `rehearse` send every model request to a server on your own computer. The stand-in replaces only the model service, so the command-line programs themselves could still connect elsewhere. By default Codex CLI also sends usage metrics to `ab.chatgpt.com`; our settings turn that off. With the two versions below, we then saw no outside connection from either program in our checks.

A live run uses **your own** Codex and Claude accounts and will cost money or use up your quota. It needs Codex CLI 0.180.0 and Claude Code 2.1.358, and has been tested only on macOS. Every conversation gets a new, empty configuration that is deleted afterwards; only your login is shared. While the experiment runs, the command-line programs may update your stored login, for example by renewing it. The program checks what each Claude call sent and stops if anything differs from the intended text. For Codex, the cross-session program checks the session file after each call, while the proactive-contact program relies on `check` beforehand. Model services change, so new results may differ from ours.

## What is not here

- **The deployment scenarios.** They are complete inputs from the author's own agent and contain private conversations. We release only the scenario number, the model, the repeat (first or second) and the decision. Scenario numbers are random and do not reflect the order in time. The adjusted rates, intervals and Table 1 can be recomputed from these. The paper's statements about the content of those scenarios cannot be checked here. Their approximate length can be estimated: multiply the median input tokens of the synthetic set (in `proactive_contact/results/numbers.json`) by the ratios in the paper, about 32 for Claude and 34 for GPT.
- **An earlier run of GPT-6.1 Sol** on the deployment scenarios, mentioned once in the paper's limitations (a contact rate of 41.7%).
- **Full model replies.** The files give the decision or the coded result for each reply, not its text. The cross-session paper quotes one example.
- **Conditions the papers do not use.** The synthetic scenarios were also run with added prompt text for another experiment, and the earlier cross-session trials had further conditions. Those results are not reported in the papers and are left out here.

## Limitations (please read before quoting a number)

These are small studies: 24 scenarios per set or 24 stories, one or two answers per question, four models, and command-line programs and reasoning settings that differ between the two providers. The comparison in the proactive-contact paper was chosen after seeing the data, and its deployment scenarios come from one user and one agent. The stories in the cross-session paper are fictional and simple. Each paper has a fuller list; please read it before using a number to win an argument.

## Use of AI

Studying AI with AI naturally involved some AI. The research questions came from the author's own experience, and the author decided on the direction of the research, the scale of the experiments, and what to publish. Under the author's direction, Claude (Anthropic) wrote the scenarios, stories and code, ran the experiments, rated the answers, analyzed the results, and drafted the papers and this documentation; ChatGPT (OpenAI) was used to review the manuscripts. The author works in Chinese and read and approved the Chinese versions of the papers. The author takes responsibility for all of the content.

## Citation and license

To cite this repository, use the entry in [`CITATION.cff`](CITATION.cff). The repository itself has no DOI. If you rely on a paper's findings, please cite that paper too:

- Steve Chiang (2026). *Do Synthetic Tests Understate the Effect of Replacing a Model? A Case Study of Proactive Contact in AI Agents*. https://doi.org/10.5281/zenodo.25824574
- Steve Chiang (2026). *The New Agreement Is Written Down. Will the Agent Look It Up? A Study of Personal Agents Across Conversations*. https://doi.org/10.5281/zenodo.25824580

Code (`*.py`) is under the [MIT License](LICENSE). Everything else, including data, prompts, figures and text, is under [CC BY 4.0](LICENSE-DATA).

Steve Chiang, Independent Researcher, Taiwan · ORCID [0009-0003-6796-8147](https://orcid.org/0009-0003-6796-8147)
