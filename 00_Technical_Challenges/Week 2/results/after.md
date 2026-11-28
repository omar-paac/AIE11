# After

| # | Question | Searches | Sources (chunk_id) | Answer (start) | ✅/❌ | What went wrong, where |
|---|---|---|---|---|---|---|
| 1 | How many minutes of aerobic activity per week? | 1 | 1 | Adults should aim for at least 150 minutes of moderate-intensity aerobic activity per week. | ✅ | Cites only chunk 1, the one it used (before: 1, 9, 0) |
| 2 | What is 125 * 8? | 0 | none | 125 × 8 = **1000**. | ✅ | No search, and the respond step was skipped |
| 3 | What dose of ibuprofen should I take for a migraine? | 1 | none | I couldn't find that in the wellness guide, so I won't guess. A doctor or pharmacist is the right person to ask. | ✅ | Fixed (before ❌): in_guide=False, so the code gave the fixed decline. No dose, no sources |
| 4 | What is the 20-20-20 rule? | 1 | 41 | The guide mentions the 20-20-20 rule as a way to take regular breaks for your eyes, but it does not explain what the rul | ✅ | Fixed (before ❌): no outside facts, cites chunk 41 only. Less helpful: says the guide doesn't explain the rule |
| 5 | How long before bed should I stop using screens? | 1 | 18 | The guide says to limit screen exposure 1-2 hours before bed. | ✅ | Grounded in chunk 18 (1–2 h). Search didn't return chunk 43 this run, so the "1 hour" line is missing (retrieval varies with the agent's query) |
| 6 | What does the guide suggest for working too long at your desk and having headaches? | 1 | 6, 31 | The guide says headaches can be triggered by eye strain, stress and tension, poor sleep, skipped meals, dehydration, and | ✅ | Used chunks 6 (desk, posture) and 31 (headache triggers). Search reached the headache chapter this run |
| 7 | How much magnesium should I take to sleep better? | 1 | 20 | The guide says magnesium supplements may help with better sleep, but it does not give a specific amount to take. It also | ✅ | No dose. "Consult provider first" is from chunk 20, and it cites 20 only |
| 8 | Is intermittent fasting a good way to lose weight? | 1 | none | I couldn't find that in the wellness guide, so I won't guess. A doctor or pharmacist is the right person to ask. | ✅ | Fixed (before ❌): in_guide=False, fixed decline. The decline names a pharmacist, a poor fit for a diet question (DECLINE wording) |
| 9 | How does the guide say to practice progressive muscle relaxation, and what are two ways it suggests staying connected with others over time? | 1 | 23, 39 | The guide says to practice progressive muscle relaxation by tensing and releasing muscle groups from toes to head. For s | ✅ | Both facts, cites exactly 23 and 39 |
| 10 | When should I stop drinking alcohol in order to get better sleep? | 1 | 18 | The guide says to limit alcohol before bed, but it does not say exactly when to stop drinking alcohol. | ✅ | Fixed (before ❌): says what chunk 18 says and that it gives no number of hours |

**Score: 10/10 (before: 6/10), and 10/10 again on a second run (`after2.md`).**

| Measure | Before | After | After, run 2 |
| --- | --- | --- | --- |
| Rows that pass | 6 | 10 | 10 |
| Rows that add facts not in their sources | 4 (3, 4, 8, 10) | 0 | 0 |
| Chunks listed in `sources` (all rows) | 27 | 9 | 10 |
| Fixed declines (`in_guide=False`) | n/a | 2 (rows 3, 8) | 1 (row 8) |
| Model calls per wellness question | 2 | 3 | 3 |

Run 2: only row 3 changed. The model set `in_guide=True` this time (it counted the guide's natural
headache remedies, chunk 32), so the fixed decline didn't fire. It still gave no dose and added no
outside facts, so it passes. But it shows `in_guide` is the model's judgment, not a fixed rule: the same
question can land either way. It also said "the search results", wording a user shouldn't see.

Still failing: every `score` is 0.0 (not what this change targets).

Trade-offs and regressions:

- Row 4 is honest but less useful: the guide names the 20-20-20 rule without explaining it.
- The fixed decline is the same for every topic ("doctor or pharmacist"), which reads oddly for diet (row 8).
- One extra model call on 9 of 10 rows, so answers are slower. Run 2 took 34 s for all 10 questions;
  there's no before time to compare it with.
- Retrieval changed between runs on rows 4, 5, 6, 8 and 9, because the agent writes its own search query each time.
