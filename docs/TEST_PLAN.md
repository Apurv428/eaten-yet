# Test plan, fixed before the test documents were shown to any model

**Question.** Several startups sell software that reads deal documents and works out who owns or gets what. How much of that promise can a small free model already keep, when ordinary code does the arithmetic? And how fast has that changed?

**Documents.** 32: four kinds of deal (priced round, company sale, fund distribution, down-round price protection) by four traps (clean, amended, decoy, missing term), two of each. The terms are drawn first, so the right answer is known exactly. SHA-256 of all 32 texts: `7e238f22dc05340a4f543ff27ac51a62489b956500bcf9fcf11ef59d13d4982b`

**Models.** Four from one maker (Qwen), 3 to 4 billion parameters, 4-bit, released February 2024, September 2024, April 2025 and March 2026. Same laptop-class CPU, same prompt, temperature 0. Only the release changes.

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
