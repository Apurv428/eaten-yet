# Test plan, fixed before the test documents were shown to any model

**Question.** Several startups sell software that reads deal documents and works out who owns or gets what. How much of that promise can a small free model already keep, when ordinary code does the arithmetic? And how fast has that changed?

**Documents.** 32: four kinds of deal (priced round, company sale, fund distribution, down-round price protection) by four traps (clean, amended, decoy, missing term), two of each. The terms are drawn first, so the right answer is known exactly. SHA-256 of all 32 texts: `7e238f22dc05340a4f543ff27ac51a62489b956500bcf9fcf11ef59d13d4982b`

**Models.** Four from one maker (Qwen), 3 to 4 billion parameters, 4-bit, released February 2024, September 2024, April 2025 and March 2026. Same small CPU machine, same prompt, temperature 0. Only the release changes.

**Ways of working.**
1. *Model alone* (newest model only, first document of each cell, 16 in all, because it is slow): read, think step by step, give the numbers. Up to 900 tokens.
2. *Model reads, code calculates*: the model copies terms, code checks each figure is in the document and does the arithmetic.
3. *The same plus one targeted question*: did a later clause replace a figure? If the answer conflicts with the terms, the case goes to a person.

**Scoring.** Right: every figure within 0.5%, or a refusal when a needed term is missing. Flagged: sent to a person. Wrong: a confident wrong number. Wrong is the one that matters.

**Tuning.** Prompts and checks were tuned only on practice documents (splits `dev0` and `dev1`), and only with the newest model. That favours the newest model.

**Predictions.**
- The newest model with code gets at least 75% right. The oldest gets under 40%.
- The model alone does worse than the same model with code.
- The targeted question cuts confident wrong answers at least in half for the newest model.

---

# Second test, written after seeing the first

Reading the first results exposed four faults in **my** code, not the models. All raw model output is kept, so anyone can rescore it.

1. A multiple-choice answer with a trailing space (`"none "`) was accepted and then misread, which produced confident wrong numbers.
2. `9000000` was refused where the document says `9,000,000`. That was unfair to the older models.
3. `full (without limit)`, the label used in my own question, was refused as an answer.
4. A refusal earned credit even when it was for the wrong reason. That flattered the oldest model.

The fixes apply to every model equally. But they were made after seeing results, so the first test is no longer a clean one for the headline number.

**Second test.** 32 new documents (split `fresh`), the newest model only, code frozen at the commit that adds this section. SHA-256: `057fce9db5efb7cd8f0584b0d7eb0df75ed78c2a339ead6f26cdbf51c44eec78`. **This is the headline number**, whatever it is.

**Prediction.** At least 80% right, at most 2 confident wrong answers.

---

# Third test, written after fixing the invented-term problem

The newest model's most common mistake was filling a missing term with a figure that belongs to another term. The new rule, **one figure, one job**, is plain code: two terms may share a value only if the document states that value twice. It costs no AI at all. On the saved runs it catches those cases, but it was written with them in view, so it needs unseen documents.

**Third test.** Newest model, code frozen at the commit that adds this section.
- `final`: 32 new documents, same mix as before. SHA-256 `d96b9c22cb4aee24e7cdbdf55621cad01a4a75b8fa4c86a468decafdd2b65e11`
- `gaps`: 12 documents that each have a term missing. SHA-256 `61be7bd3afc7a4e794cfe5dd5fd24d22394c91262c947a4b828e0f406b445611`

**Predictions.** `final`: at least 29 of 32 right, at most 1 confidently wrong. `gaps`: at most 1 invented term of 12.
