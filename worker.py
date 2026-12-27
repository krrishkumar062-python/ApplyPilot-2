"""Optional autonomous local agent runner. Never accesses external portals."""
import argparse
import json
import time
from pathlib import Path
from store import Store, ROOT, now


def cycle(db, csv_files):
    imports = []
    for path in csv_files:
        if path.stat().st_size > 1_500_000:
            imports.append({"file": path.name, "error": "CSV exceeds 1.5 MB."})
            continue
        try:
            imports.append({"file": path.name, **db.import_csv(path.read_text(encoding="utf-8-sig"))})
        except (ValueError, OSError) as ex:
            imports.append({"file": path.name, "error": str(ex)})
    try:
        result = db.run()
    except ValueError as ex:
        result = {"error": str(ex)}
    return {"at": now(), "imports": imports, "agent": result}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database", type=Path, default=ROOT/"data/applypilot.sqlite3")
    parser.add_argument("--csv", type=Path, action="append", default=[], help="Import authorized local CSV; repeat if needed.")
    parser.add_argument("--watch", action="store_true", help="Re-run preparation for newly saved listings.")
    parser.add_argument("--interval", type=int, default=300, help="Watch interval in seconds (minimum 30).")
    args = parser.parse_args()
    if args.interval < 30:
        parser.error("Watch interval must be at least 30 seconds.")
    db = Store(args.database)
    try:
        print(json.dumps(cycle(db, args.csv), ensure_ascii=False), flush=True)
        while args.watch:
            time.sleep(args.interval)
            print(json.dumps(cycle(db, []), ensure_ascii=False), flush=True)
    except KeyboardInterrupt:
        print("Local preparation worker stopped.")

if __name__ == "__main__":
    main()
