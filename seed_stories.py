import os, hashlib, pandas as pd
from datetime import datetime
from dotenv import load_dotenv
from pymongo import MongoClient, ASCENDING
import certifi
load_dotenv()
MONGO_URI = os.getenv("MONGO_URI")
DB = os.getenv("MONGO_DB", "scrumai")
COL_STORIES = os.getenv("MONGO_STORIES_COL", "stories")
client = MongoClient(
    MONGO_URI,
    tls=True,
    tlsCAFile=certifi.where(),
    serverSelectionTimeoutMS=30000
)
db = client[DB]
stories = db[COL_STORIES]

# create unique index on hash
stories.create_index([("hash", ASCENDING)], unique=True)

df = pd.read_csv("out/stories.csv")  # contains story_text column
inserted, skipped = 0, 0

for _, row in df.iterrows():
    text = (row["story_text"] or "").strip()
    if not text:
        continue
    h = hashlib.sha256(text.encode("utf-8")).hexdigest()
    doc = {
        "story_text": text,
        "status": "pending",
        "provider_used": None,
        "created_at": datetime.utcnow(),
        "updated_at": datetime.utcnow(),
        "hash": h
    }
    try:
        stories.insert_one(doc)
        inserted += 1
    except Exception:
        skipped += 1

print(f" Seeding complete. Inserted: {inserted}, Skipped (duplicates): {skipped}")
