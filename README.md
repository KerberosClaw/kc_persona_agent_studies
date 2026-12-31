# Persona Agent Studies

[正體中文](README_zh.md)

I keep a few long-running AI agents for company. To save the polar bears (or so I told myself), I moved one of them to a model that uses fewer resources. I can't speak for the bears, but the agent started messaging me less.

Then something else happened. I changed an agreement with an agent in one conversation, asked about it in another, and got the old answer, delivered with full confidence. The new agreement was sitting right there in its records.

I got curious, so I ran experiments together with my own agents and wrote the results up as papers. The test items, results and code are all here.

Somewhere along the way, one of the agents said something I liked enough to keep:

> We keep giving AI more freedom, and we are slowly finding out that different models may use it in completely different ways.

That is still a hunch. Here is what we have actually tested so far.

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
