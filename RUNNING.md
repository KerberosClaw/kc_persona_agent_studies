# Running the experiments again

[正體中文](RUNNING_zh.md) · [Back to the README](README.md)

These notes cover `proactive_contact/` and `cross_session/`.

**The `live` command uses your own accounts and costs money or quota.** The other three commands call no model.

## Commands

Each folder has a `run_experiment.py`. By default it is a dry run that prints the plan and starts nothing.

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

## What is not released

- **The deployment scenarios.** They are complete inputs from the author's own agent and contain private conversations. We release only the scenario number, the model, the repeat (first or second) and the decision. Scenario numbers are random and do not reflect the order in time. The adjusted rates, intervals and Table 1 can be recomputed from these. The paper's statements about the content of those scenarios cannot be checked here. Their approximate length can be estimated: multiply the median input tokens of the synthetic set (in `proactive_contact/results/numbers.json`) by the ratios in the paper, about 32 for Claude and 34 for GPT.
- **An earlier run of GPT-6.1 Sol** on the deployment scenarios, mentioned once in the paper's limitations (a contact rate of 41.7%).
- **Full model replies.** The files give the decision or the coded result for each reply, not its text. The cross-session paper quotes one example.
- **Conditions the papers do not use.** The synthetic scenarios were also run with added prompt text for another experiment, and the earlier cross-session trials had further conditions. Those results are not reported in the papers and are left out here.
