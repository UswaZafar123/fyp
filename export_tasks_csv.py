import os
import pandas as pd
from pymongo import MongoClient
from dotenv import load_dotenv
from pathlib import Path

# ------------------ LOAD CONFIG ------------------
load_dotenv()

MONGO_URI = os.getenv("MONGO_URI")
MONGO_DB = os.getenv("MONGO_DB")
TASKS_COL = os.getenv("MONGO_TASKS_COL", "story_tasks")

OUT_DIR = Path("out")
OUT_DIR.mkdir(exist_ok=True)
OUT_PATH = OUT_DIR / "story_tasks_clean.csv"


# ------------------ HELPERS ------------------
def parse_tasks(task_text):
    """Split the LLM response into clean, numbered subtasks."""
    if not task_text:
        return []

    lines = [t.strip() for t in task_text.split("\n") if t.strip()]
    subtasks = []

    for line in lines:
        # Remove bullets or numbering like 1., •, -, etc.
        line = line.lstrip("•*-1234567890. ").strip()
        if line:
            subtasks.append(line)

    return subtasks


# ------------------ MAIN ------------------
def main():
    client = MongoClient(MONGO_URI)
    db = client[MONGO_DB]
    col = db[TASKS_COL]

    print("Fetching fresh data from MongoDB...")
    data = list(col.find())

    if not data:
        print("No records found in the story_tasks collection. Run stories_to_tasks_llm.py first.")
        return

    rows = []
    for i, d in enumerate(data, start=1):
        story_id = str(d.get("story_id", ""))
        story_text = d.get("story_text", "").strip()
        subtasks = parse_tasks(d.get("tasks", ""))

        for j, subtask in enumerate(subtasks, start=1):
            rows.append({
                "use_case_id": i,
                "task_number": f"{i}.{j}",
                "story_id": story_id,
                "story_text": story_text,
                "subtask_description": subtask
            })

    df = pd.DataFrame(rows)

    if df.empty:
        print("No valid subtasks found to export.")
        return

    try:
        df.to_csv(OUT_PATH, index=False, encoding="utf-8-sig")
        print(f"✅ Exported {len(df)} structured subtasks to {OUT_PATH}")
    except PermissionError:
        print(f"⚠️ Unable to write to {OUT_PATH}. Please close the file if it is open and try again.")

    print("\nPreview:")
    print(df.head(5).to_string(index=False))


if __name__ == "__main__":
    main()
