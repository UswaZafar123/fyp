# merge_stories_to_csv.py
import os, re, csv
from pathlib import Path

RAW_DIR = Path("data_raw")
OUT_DIR = Path("out")
OUT_DIR.mkdir(parents=True, exist_ok=True)
OUT_CSV = OUT_DIR / "stories.csv"

def clean(line: str) -> str:
    """Normalize spacing and remove stray characters."""
    line = line.strip()
    line = re.sub(r"\s{2,}", " ", line)
    return line.rstrip(".")

def read_stories_from_txt(txt_path: Path):
    """Read non-empty lines from a text file."""
    with txt_path.open("r", encoding="utf-8", errors="ignore") as f:
        for raw in f:
            raw = raw.strip()
            if not raw:
                continue
            line = clean(raw)
            # skip divider/comment lines
            if line.startswith("//") or line.startswith("#"):
                continue
            yield line

def main():
    stories = []
    for f in sorted(RAW_DIR.glob("*.txt")):
        for line in read_stories_from_txt(f):
            stories.append(line)

    # Remove duplicates (case-insensitive)
    unique_stories = sorted(set([s.strip() for s in stories if s.strip()]), key=str.lower)

    try:
        with OUT_CSV.open("w", newline="", encoding="utf-8") as out:
            writer = csv.writer(out)
            writer.writerow(["story_text"])
            for story in unique_stories:
                writer.writerow([story])
        print(f"Wrote {len(unique_stories)} unique stories to {OUT_CSV}")
    except PermissionError:
        print(f"⚠️ Unable to write to {OUT_CSV}. Please close the file if it is open and try again.")

if __name__ == "__main__":
    main()
