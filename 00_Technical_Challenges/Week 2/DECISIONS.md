# Decisions

One row, one decision. Week 1 was retrieval; this week is the agent and its boundary. By
Week 5 this file explains the decisions you made across the whole bootcamp.

## Agentic search, week 2

**What I changed**

I added a respond node that uses structured output (answer, in_guide, used_chunk_ids). When in_guide is false, the code swaps in a fixed decline, and sources keeps only the chunks the answer used.

**Why**

The model was retrieving the right chunks, and some admitted those did not cover the questions, however it was still providing its own answer. This happend in 4 questions then 0.

**What would change my mind**

The in_guide field in the structured output, is left to the model to decide. In question 3 for example, changed the in_guide from false to true, between the two runs. If this happen on more runs and more questions, I will replace it with a check that doesn't depend on the model.

---

## Structured I/O: dataclass vs. Pydantic (answer this one too)

**The call:** the API contract in `schemas.py` is Pydantic, not a `@dataclass` like Week 1's `Hit`.

> In one or two lines: what does Pydantic give a FastAPI app that a dataclass does not, and
> where (if anywhere) would a plain dataclass still have been the right tool here?
Pydantic helps with Data Coercion and validation. E.g. a bad request like k=999 gets rejected.
As I understand, the DataClass is the right tool for data that stays in the code, but doesn't cross the http boundary. The 'Hit' class in Week 1 it's an example, where it was used only inside the code.
