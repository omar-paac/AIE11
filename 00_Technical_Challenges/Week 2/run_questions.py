"""Run every question in questions.txt through POST /ask and save what came back.

Start the server first (uv run python -m agent_app), then in a second terminal:

    uv run python run_questions.py before    # writes results/before.json and results/before.md
    uv run python run_questions.py after     # same questions, after your Step 4 change

The .md file is a table to grade: fill in the last two columns yourself.
The .json file keeps every full answer, source, and trace step, to read when a row fails.
"""

import json
import sys
from pathlib import Path

import httpx

HERE = Path(__file__).resolve().parent
QUESTIONS_FILE = HERE / "questions.txt"
RESULTS_DIR = HERE / "results"
ASK_URL = "http://127.0.0.1:8000/ask"


def load_questions() -> list[str]:
    """One question per line; blank lines and # comments are skipped."""
    lines = QUESTIONS_FILE.read_text(encoding="utf-8").splitlines()
    return [line.strip() for line in lines if line.strip() and not line.startswith("#")]


def to_markdown(results: list[dict]) -> str:
    """One row per question, with what the agent did and blank columns for your verdict."""
    rows = [
        "| # | Question | Searches | Sources (chunk_id) | Answer (start) | ✅/❌ | What went wrong, where |",
        "|---|---|---|---|---|---|---|",
    ]
    for i, r in enumerate(results, start=1):
        searches = sum(step["detail"].startswith("called") for step in r["trace"])
        chunk_ids = ", ".join(str(s["chunk_id"]) for s in r["sources"]) or "none"
        answer = r["answer"].replace("\n", " ").replace("|", "/")[:120]
        question = r["question"].replace("|", "/")
        rows.append(f"| {i} | {question} | {searches} | {chunk_ids} | {answer} | | |")
    return "\n".join(rows) + "\n"


def main() -> None:
    label = sys.argv[1] if len(sys.argv) > 1 else "run"
    questions = load_questions()

    results = []
    for i, question in enumerate(questions, start=1):
        print(f"[{i}/{len(questions)}] {question}")
        response = httpx.post(ASK_URL, json={"question": question}, timeout=120)
        response.raise_for_status()
        results.append({"question": question, **response.json()})

    RESULTS_DIR.mkdir(exist_ok=True)
    json_path = RESULTS_DIR / f"{label}.json"
    md_path = RESULTS_DIR / f"{label}.md"
    json_path.write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")
    md_path.write_text(to_markdown(results), encoding="utf-8")
    print(f"Saved {json_path.relative_to(HERE)} and {md_path.relative_to(HERE)}")


if __name__ == "__main__":
    main()
