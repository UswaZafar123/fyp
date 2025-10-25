"""
stories_to_tasks_llm.py
---------------------------------
Converts user stories (stored in MongoDB) into structured tasks/subtasks
using an LLM API (Groq primary, Hugging Face fallback).

Features:
- Auto-resume (skips already processed stories)
- Clean logging
- Progress summary
"""

import os
import json
import time
import requests
from dotenv import load_dotenv
from pymongo import MongoClient

# ------------------ LOAD CONFIG ------------------
load_dotenv()

MONGO_URI = os.getenv("MONGO_URI")
MONGO_DB = os.getenv("MONGO_DB")
STORIES_COL = os.getenv("MONGO_STORIES_COL")
TASKS_COL = os.getenv("MONGO_TASKS_COL")

GROQ_API_KEY = os.getenv("GROQ_API_KEY")
GROQ_MODEL = os.getenv("GROQ_MODEL", "llama-3.1-8b-instant")

HF_TOKEN = os.getenv("HF_TOKEN")
HF_MODEL = os.getenv("HF_MODEL", "google/flan-t5-base")

# ------------------ DB CONNECTION ------------------
client = MongoClient(MONGO_URI)
db = client[MONGO_DB]
stories_col = db[STORIES_COL]
tasks_col = db[TASKS_COL]

# ------------------ HELPERS ------------------
def call_groq(prompt: str):
    """Call Groq API (primary)."""
    try:
        headers = {"Authorization": f"Bearer {GROQ_API_KEY}"}
        payload = {
            "model": GROQ_MODEL,
            "messages": [
                {
                    "role": "user",
                    "content": (
                        "Break the following Agile user story into 3–6 clear, "
                        "actionable subtasks. Write each as a concise bullet point.\n\n"
                        f"User Story: {prompt}"
                    ),
                }
            ],
        }
        res = requests.post(
            "https://api.groq.com/openai/v1/chat/completions",
            headers=headers,
            json=payload,
            timeout=60,
        )
        if res.status_code == 200:
            data = res.json()
            return data["choices"][0]["message"]["content"].strip()
        else:
            print(f"Groq error {res.status_code}: {res.text[:200]}")
            return None
    except Exception as e:
        print("Groq request failed:", e)
        return None


def call_huggingface(prompt: str):
    """Call Hugging Face API (fallback)."""
    try:
        headers = {"Authorization": f"Bearer {HF_TOKEN}"}
        payload = {
            "inputs": (
                f"Break this Agile user story into 3-6 subtasks:\n{prompt}\n"
                "Return bullet points only."
            )
        }
        res = requests.post(
            f"https://api-inference.huggingface.co/models/{HF_MODEL}",
            headers=headers,
            json=payload,
            timeout=60,
        )
        if res.status_code == 200:
            data = res.json()
            if isinstance(data, list) and "generated_text" in data[0]:
                return data[0]["generated_text"].strip()
            return str(data)
        else:
            print(f"Hugging Face error {res.status_code}: {res.text[:200]}")
            return None
    except Exception as e:
        print("Hugging Face request failed:", e)
        return None


def convert_story(story_text: str):
    """Try Groq first, then fallback to Hugging Face."""
    tasks = call_groq(story_text)
    if not tasks:
        print("Falling back to Hugging Face...")
        tasks = call_huggingface(story_text)
    return tasks


# ------------------ MAIN PIPELINE ------------------
def main():
    stories = list(stories_col.find())
    total = len(stories)
    print(f"Found {total} user stories in MongoDB.")

    processed, skipped, failed = 0, 0, 0

    for i, story in enumerate(stories, start=1):
        story_text = story.get("story_text", "").strip()
        if not story_text:
            continue

        # Skip if already processed
        if tasks_col.find_one({"story_id": story["_id"]}):
            print(f"Skipping story {i}/{total} (already processed).")
            skipped += 1
            continue

        print(f"\nProcessing story {i}/{total} - ID: {story['_id']}")
        print(f"Story: {story_text[:120]}...")

        tasks = convert_story(story_text)
        if tasks:
            record = {
                "story_id": story["_id"],
                "story_text": story_text,
                "tasks": tasks,
                "source": "groq" if "•" in tasks or "1." in tasks else "huggingface",
                "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
            }
            tasks_col.insert_one(record)
            processed += 1
            print("Saved subtasks successfully.")
        else:
            failed += 1
            print("Could not generate tasks for this story.")

        time.sleep(1)  # avoid rate limiting

    # ------------------ SUMMARY ------------------
    print("\nAll stories processed.")
    print(f"Processed: {processed}")
    print(f"Skipped:   {skipped}")
    print(f"Failed:    {failed}")
    print(f"Total records in DB: {tasks_col.count_documents({})}")


if __name__ == "__main__":
    main()
