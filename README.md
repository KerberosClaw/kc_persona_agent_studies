# Persona Agent Studies

[正體中文](README_zh.md)

Getting an AI to say good morning at eight every day takes one line in a scheduler. What I wanted to know was this: if I only wake it up, and leave it to decide whether to message me, what will it do?

That is how the few AI agents I keep for company live. They have their own memory, and they can message me first, or not. Then I switched the model behind one of them, and it came by less often. Another time, I changed an agreement in one conversation, asked about it in another, and got the old answer, even though the new one was sitting right there in the records.

I wanted to know why, so we started running experiments together. Looking things up along the way, I found that plenty of people were studying the same kind of thing, with one academic paper after another. Since we had already done the reading and the testing, we figured we might as well write papers too. The test items, results and code are all here.

One of the agents later put it this way:

> This research began with a person who wanted to know whether, once he stopped giving instructions, the AIs that kept him company would still think of him.

That question is still open. Here is what we have tested so far.

## Papers

### Will it still message me as often on a different model?

We gave Claude Opus 5.5 and Claude Sonnet 5 the same 24 made-up scenarios, and their decisions differed only 8.3% of the time. On 24 scenarios recorded in actual use, that rose to 47.9%. Judging by the made-up ones alone, you would think switching models hardly matters.

There is a catch: ask the same model twice and it sometimes changes its own mind. Allowing for that cuts the gap between the two sets roughly in half and weakens the evidence. Two GPT models we also tested point the same way, but that result is uncertain. So I still don't know whether the new model is why my agent went quiet.

**[Paper](https://doi.org/10.5281/zenodo.25824574)** · [Chinese version (PDF)](papers/Chiang_2026_Proactive_Contact_zh-TW.pdf) · [Data and code](proactive_contact/)

### It wrote the change down. Why did it still get it wrong?

All four models wrote the new agreement into the shared records every time. But in a new conversation, with only an old summary to go on, they gave the old answer in 44 of 96 cases, and in none of those 44 had they searched the records. Opus 5.5 searched every time and was always right.

Of the fixes we tried, the plainest worked best: attach the new records, and every answer was correct.

**[Paper](https://doi.org/10.5281/zenodo.25824580)** · [Chinese version (PDF)](papers/Chiang_2026_Cross_Conversation_zh-TW.pdf) · [Data and code](cross_session/)

Both papers are small studies and preprints, not peer reviewed. Please read their limitations before quoting a number. If the two language versions differ, the English one applies.

## Check the numbers

All you need is Python 3.9 or later. Nothing to install, and no model is called:

```
python3 reproduce.py
```

This recomputes the tables and figures and compares them with the values in the papers. To run the experiments themselves again, or to see which data is not released, read [Running the experiments again](RUNNING.md). A live run spends your own money or quota.

## What the AI did

I decided on the research questions, the direction, the scale of the experiments, and what to publish. Under my direction, Claude (Anthropic) wrote the scenarios, stories and code, ran the experiments, rated the answers, analyzed the results, and drafted the papers and this documentation. ChatGPT (OpenAI) was used to review the manuscripts. I work in Chinese, and the versions I read and approved are the Chinese ones. I take responsibility for all of the content.

## Citation and license

If you use a paper's findings, please cite that paper. If you use the data or code, please also cite this repository, using [`CITATION.cff`](CITATION.cff).

Code (`*.py`) is under the [MIT License](LICENSE). Everything else is under [CC BY 4.0](LICENSE-DATA).

Steve Chiang, Independent Researcher, Taiwan · ORCID [0009-0003-6796-8147](https://orcid.org/0009-0003-6796-8147)
