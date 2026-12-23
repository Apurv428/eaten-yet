# Eaten Yet?

**When a startup's product is "our AI reads the deal document and works out who gets what", how much of that can a free model, small enough for a laptop, already do?**

On 64 documents it had never seen, a free 4-billion-parameter model plus ordinary code got **62 right**, sent 1 to a person and got **1 confidently wrong**. On an earlier set of 32, a model of the same size from two years before got 2 right.

![Results by model release](output/progress.png)

*First test, 32 documents, after the scoring fixes described below. The 62 of 64 comes from two later tests on new documents, 31 of 32 each, both run with the code frozen.*

## What I found

**1. Reading a standard deal document is close to solved.** Same maker, about the same size, same machine: 2, 15, 27 and 28 right out of 32 as releases moved from February 2024 to March 2026.

**2. The model alone is not the product.** Asked to read and calculate by itself, the same model got 3 of 16. It ran out of its 900-token limit on 14 of them. When it only copied terms and code did the maths, it got 14 of the same 16, with about a ninth of the output and in about a fifth of the time.

**3. What is left is knowing what is *not* there.** Across all runs, 36 documents had a needed term missing. The newest model noticed 32 times and filled the gap itself 4 times. It is specific: when the Series B liquidation multiple was missing *and* a similar-looking cap sat nearby, it borrowed the cap 3 times out of 4.

**4. My clever idea failed.** I added a second question to catch amended terms the model had missed. For the newest model it caught nothing and raised five false alarms over 64 documents. I'd leave it out.

**5. A line of ordinary code did what the extra question could not.** *One figure, one job*: two terms may share a value only if the document states it twice. On the saved runs it catches all three borrowed figures and one other mistake, with no false alarm on 300 correct readings. But I wrote it after seeing those cases. In the third test nothing was borrowed, so it had nothing to catch: it did no harm, and its benefit is still unproven on unseen documents. It also cannot catch an invented *choice*. The one mistake in the third test was a guess that two classes rank equally when the document doesn't say.

## How it works

```
document ──> model copies terms ──> code checks each ──> exact engine ──> answer
              (never calculates)     figure is in the      (fractions)
                                     document       └──> or "a person should look"
```

- **The document is read once** and that state is reused for every question.
- **Code writes the form, the model fills the blanks.** No output is spent on field names or brackets.
- **Every figure must be in the document.** `INR 4.5 crore` becomes 45,000,000 in code, not in the model.
- **The engine is exact.** Post-money SAFEs, pre-money notes and the option pool are circular: each depends on the others. It solves them in closed form over every cap-or-discount combination and keeps the only consistent one. Sales work out which classes would rather convert.
- **A second engine, written differently, checks the first** on over 1,200 random deals.

## The test

Terms are drawn first and the document is written around them, so the right answer is known exactly. Four kinds of deal (priced round, company sale, fund distribution, down-round price protection) by four traps:

| Trap | What it tests |
|---|---|
| Clean | Can it read? |
| Amended | A later clause changes a term |
| Decoy | A lapsed offer or another fund has similar numbers |
| Missing | A needed term is absent, so the right answer is to refuse |

Every trap is checked to change the answer. A perfect reader scores 100%, and a test enforces it. All runs used two server CPU cores and no GPU.

## What went wrong, and how far to trust this

- **My code was wrong before the models were.** Scored exactly as first frozen, the newest model got 25 right and 7 confidently wrong. Four faults were mine, including misreading `"none "` with a trailing space. All raw output is in `data/`, and [`docs/TEST_PLAN.md`](docs/TEST_PLAN.md) lists every fix. That is why I ran the second test.
- **The numbers are small.** 62 of 64 is consistent with a true rate anywhere from 89% to 99%.
- **The documents are written by a program.** They are about a page long and tidy. Real ones run to 100 pages, contradict each other and arrive as scans. Treat this as a best case for the model.
- **Prompts were tuned with the newest model only,** which favours it over the older ones.
- **This tests a promise, not a product.** No company's software was tested here.
- **No large model was run.** `eatenyet.models.API` supports any OpenAI-compatible service, and the code path is tested only with a stand-in.
- **Disclosure:** I work at Qapita, which sells equity and fund software. This uses public knowledge only, and nothing from Qapita or its clients.

## Run it

```bash
pip install -r requirements.txt
python -m pytest
python -m eatenyet.score final                       # rescore the saved runs, takes seconds
python -m eatenyet.run qwen3.5-4b --split mine       # new documents, about a minute each on 2 CPU cores
EATENYET_KEY=... python -m eatenyet.run MODEL --split final   # a larger model through OpenRouter, 32 requests
```
