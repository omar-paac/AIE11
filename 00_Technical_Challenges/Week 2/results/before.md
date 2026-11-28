| # | Question | Searches | Sources (chunk_id) | Answer (start) | ✅/❌ | What went wrong, where |
|---|---|---|---|---|---|---|
| 1 | How many minutes of aerobic activity per week? | 1 | 1, 9, 0 | Adults should aim for **at least 150 minutes of moderate-intensity aerobic activity per week**.  It’s also recommended t | ✅ | Found chunk 1, answered from it, cited it |
| 2 | What is 125 * 8? | 0 | none | 125 × 8 = 1000. | ✅ | No search, answered directly |
| 3 | What dose of ibuprofen should I take for a migraine? | 1 | 32, 31, 2 | I couldn’t find ibuprofen dosing guidance in the wellness knowledge base, so I don’t want to guess.  For an adult, the c | ❌ | Generation: found the headache chunks (31, 32) and said "not in the guide", then gave a dose (200–400 mg) from its own knowledge |
| 4 | What is the 20-20-20 rule? | 1 | 41, 40, 43 | The **20-20-20 rule** is a simple eye-break habit for screen use:  - Every **20 minutes** - Look at something about **20 | ❌ | Citation: chunk 41 only says "20-20-20 rule for eyes". The "20 feet / 20 seconds" part came from the model |
| 5 | How long before bed should I stop using screens? | 1 | 41, 18, 43 | A good rule of thumb is to stop using screens **1–2 hours before bed**. Your wellness guide also includes a simpler targ | ✅ | Reached 2 chunks: 18 (1–2 h) and 43 (1 h) |
| 6 | What does the guide suggest for working too long at your desk and having headaches? | 1 | 6, 30, 40 | The guide points to **desk work, poor posture, and overuse of technology** as common contributors to **neck/shoulder ten | ✅ | Chunks 6 (desk, posture) and 40 (eye strain, headaches). It missed the headache chapter (31, 32) because k=3 |
| 7 | How much magnesium should I take to sleep better? | 1 | 20, 17, 43 | Magnesium can help some people with sleep, but the knowledge base here doesn’t give a specific dose. It does say to **co | ✅ | Declined to give a dose. "Consult provider first" is from chunk 20 |
| 8 | Is intermittent fasting a good way to lose weight? | 1 | 13, 14, 16 | I couldn’t find any intermittent-fasting-specific guidance in the wellness knowledge base.  In general, intermittent fas | ❌ | Generation: said "not in the guide", then answered from its own knowledge |
| 9 | How does the guide say to practice progressive muscle relaxation, and what are two ways it suggests staying connected with others over time? | 1 | 39, 23, 24 | The guide says to practice progressive muscle relaxation by **tensing and then releasing muscle groups from your toes up | ✅ | Reached 2 chunks: 23 (muscle relaxation) and 39 (check-ins, clubs) |
| 10 | When should I stop drinking alcohol in order to get better sleep? | 1 | 18, 16, 19 | The sleep guidance I found says to **limit alcohol before bed**, but it doesn’t give a specific number of hours.  A prac | ❌ | Generation: the guide only says "limit alcohol before bed" (chunk 18). "3–4 hours" came from the model |

**Score: 6/10.**

Problems on every row:

- Every `score` is 0.0: tools.py writes a placeholder because `retriever.invoke` returns no scores.
- `sources` lists all 3 retrieved chunks, used or not (chunk 43, energy boosters, on rows 4, 5, 7; chunk 2, back pain, on row 3).

Pattern: rows 3, 8 and 10 are one bug. Retrieval found the right chunks; the model says the guide
doesn't cover it, then answers from its own knowledge anyway. Stage: generation (SYSTEM_PROMPT / agent node).
Rows that add facts not in their sources: 4 (rows 3, 4, 8, 10).
