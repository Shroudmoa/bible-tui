#!/usr/bin/env python3
"""Convert turbo-bible translation DBs (.db) into bible-tui SQLite format.

Source: turbo-bible (https://github.com/mathiasror/turbo-bible) ships
per-translation SQLite DBs built from scrollmapper/bible_databases.
This script remaps that schema to the schema bible-tui expects.

Usage:
  python3 scripts/import_turbo_bible.py path/to/en-ylt.db [more.db ...]
  python3 scripts/import_turbo_bible.py --all dist/build/   # convert all *.db in dir

Output: bible_tui/bibles/bible_<code>.sqlite (by default) or --out-dir.

Credits (kept in metadata): turbo-bible + scrollmapper/bible_databases.
"""
from __future__ import annotations

import argparse
import sqlite3
from pathlib import Path

# Reference 66-book table matching bible-tui's KJV DB (id == sort_order == OSIS ord).
# (osis, id, sort_order, canonical_name, common_name_en, slug, testament_old_new)
BOOKS = [
    ("GEN", 1, 1, "Genesis", "Genesis", "genesis", "old"),
    ("EXO", 2, 2, "Exodus", "Exodus", "exodus", "old"),
    ("LEV", 3, 3, "Leviticus", "Leviticus", "leviticus", "old"),
    ("NUM", 4, 4, "Numbers", "Numbers", "numbers", "old"),
    ("DEU", 5, 5, "Deuteronomy", "Deuteronomy", "deuteronomy", "old"),
    ("JOS", 6, 6, "Joshua", "Joshua", "joshua", "old"),
    ("JDG", 7, 7, "Judges", "Judges", "judges", "old"),
    ("RUT", 8, 8, "Ruth", "Ruth", "ruth", "old"),
    ("1SA", 9, 9, "I Samuel", "1 Samuel", "1-samuel", "old"),
    ("2SA", 10, 10, "II Samuel", "2 Samuel", "2-samuel", "old"),
    ("1KI", 11, 11, "I Kings", "1 Kings", "1-kings", "old"),
    ("2KI", 12, 12, "II Kings", "2 Kings", "2-kings", "old"),
    ("1CH", 13, 13, "I Chronicles", "1 Chronicles", "1-chronicles", "old"),
    ("2CH", 14, 14, "II Chronicles", "2 Chronicles", "2-chronicles", "old"),
    ("EZR", 15, 15, "Ezra", "Ezra", "ezra", "old"),
    ("NEH", 16, 16, "Nehemiah", "Nehemiah", "nehemiah", "old"),
    ("EST", 17, 17, "Esther", "Esther", "esther", "old"),
    ("JOB", 18, 18, "Job", "Job", "job", "old"),
    ("PSA", 19, 19, "Psalms", "Psalms", "psalms", "old"),
    ("PRO", 20, 20, "Proverbs", "Proverbs", "proverbs", "old"),
    ("ECC", 21, 21, "Ecclesiastes", "Ecclesiastes", "ecclesiastes", "old"),
    ("SNG", 22, 22, "Song of Solomon", "Song of Solomon", "song-of-solomon", "old"),
    ("ISA", 23, 23, "Isaiah", "Isaiah", "isaiah", "old"),
    ("JER", 24, 24, "Jeremiah", "Jeremiah", "jeremiah", "old"),
    ("LAM", 25, 25, "Lamentations", "Lamentations", "lamentations", "old"),
    ("EZK", 26, 26, "Ezekiel", "Ezekiel", "ezekiel", "old"),
    ("DAN", 27, 27, "Daniel", "Daniel", "daniel", "old"),
    ("HOS", 28, 28, "Hosea", "Hosea", "hosea", "old"),
    ("JOL", 29, 29, "Joel", "Joel", "joel", "old"),
    ("AMO", 30, 30, "Amos", "Amos", "amos", "old"),
    ("OBA", 31, 31, "Obadiah", "Obadiah", "obadiah", "old"),
    ("JON", 32, 32, "Jonah", "Jonah", "jonah", "old"),
    ("MIC", 33, 33, "Micah", "Micah", "micah", "old"),
    ("NAM", 34, 34, "Nahum", "Nahum", "nahum", "old"),
    ("HAB", 35, 35, "Habakkuk", "Habakkuk", "habakkuk", "old"),
    ("ZEP", 36, 36, "Zephaniah", "Zephaniah", "zephaniah", "old"),
    ("HAG", 37, 37, "Haggai", "Haggai", "haggai", "old"),
    ("ZEC", 38, 38, "Zechariah", "Zechariah", "zechariah", "old"),
    ("MAL", 39, 39, "Malachi", "Malachi", "malachi", "old"),
    ("MAT", 40, 40, "Matthew", "Matthew", "matthew", "new"),
    ("MRK", 41, 41, "Mark", "Mark", "mark", "new"),
    ("LUK", 42, 42, "Luke", "Luke", "luke", "new"),
    ("JHN", 43, 43, "John", "John", "john", "new"),
    ("ACT", 44, 44, "Acts", "Acts", "acts", "new"),
    ("ROM", 45, 45, "Romans", "Romans", "romans", "new"),
    ("1CO", 46, 46, "I Corinthians", "1 Corinthians", "1-corinthians", "new"),
    ("2CO", 47, 47, "II Corinthians", "2 Corinthians", "2-corinthians", "new"),
    ("GAL", 48, 48, "Galatians", "Galatians", "galatians", "new"),
    ("EPH", 49, 49, "Ephesians", "Ephesians", "ephesians", "new"),
    ("PHP", 50, 50, "Philippians", "Philippians", "philippians", "new"),
    ("COL", 51, 51, "Colossians", "Colossians", "colossians", "new"),
    ("1TH", 52, 52, "I Thessalonians", "1 Thessalonians", "1-thessalonians", "new"),
    ("2TH", 53, 53, "II Thessalonians", "2 Thessalonians", "2-thessalonians", "new"),
    ("1TI", 54, 54, "I Timothy", "1 Timothy", "1-timothy", "new"),
    ("2TI", 55, 55, "II Timothy", "2 Timothy", "2-timothy", "new"),
    ("TIT", 56, 56, "Titus", "Titus", "titus", "new"),
    ("PHM", 57, 57, "Philemon", "Philemon", "philemon", "new"),
    ("HEB", 58, 58, "Hebrews", "Hebrews", "hebrews", "new"),
    ("JAS", 59, 59, "James", "James", "james", "new"),
    ("1PE", 60, 60, "I Peter", "1 Peter", "1-peter", "new"),
    ("2PE", 61, 61, "II Peter", "2 Peter", "2-peter", "new"),
    ("1JN", 62, 62, "I John", "1 John", "1-john", "new"),
    ("2JN", 63, 63, "II John", "2 John", "2-john", "new"),
    ("3JN", 64, 64, "III John", "3 John", "3-john", "new"),
    ("JUD", 65, 65, "Jude", "Jude", "jude", "new"),
    ("REV", 66, 66, "Revelation of John", "Revelation", "revelation", "new"),
]
OSIS_TO_BOOK = {b[0]: b for b in BOOKS}

SCHEMA = """
PRAGMA journal_mode = DELETE;
PRAGMA foreign_keys = ON;
CREATE TABLE metadata (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
CREATE TABLE books (
    id INTEGER PRIMARY KEY,
    sort_order INTEGER NOT NULL UNIQUE,
    canonical_name TEXT NOT NULL UNIQUE,
    common_name TEXT NOT NULL,
    slug TEXT NOT NULL UNIQUE,
    testament TEXT NOT NULL CHECK (testament IN ('old', 'new'))
);
CREATE TABLE chapters (
    id INTEGER PRIMARY KEY,
    book_id INTEGER NOT NULL REFERENCES books(id) ON DELETE CASCADE,
    chapter_number INTEGER NOT NULL,
    UNIQUE (book_id, chapter_number)
);
CREATE TABLE verses (
    id INTEGER PRIMARY KEY,
    book_id INTEGER NOT NULL REFERENCES books(id) ON DELETE CASCADE,
    chapter_id INTEGER NOT NULL REFERENCES chapters(id) ON DELETE CASCADE,
    chapter_number INTEGER NOT NULL,
    verse_number INTEGER NOT NULL,
    text TEXT NOT NULL,
    UNIQUE (book_id, chapter_number, verse_number)
);
CREATE INDEX idx_chapters_book_id ON chapters(book_id);
CREATE INDEX idx_verses_book_chapter ON verses(book_id, chapter_number);
CREATE INDEX idx_verses_chapter_id ON verses(chapter_id);
"""


def convert_one(src: Path, out_dir: Path) -> Path:
    src_con = sqlite3.connect(f"{src.resolve().as_uri()}?mode=ro", uri=True)
    src_con.row_factory = sqlite3.Row

    row = src_con.execute("SELECT * FROM meta LIMIT 1").fetchone()
    meta = dict(row) if row else {}
    code = meta.get("code") or src.stem
    name = meta.get("name") or code
    # bible-tui expects abbreviation in metadata['version'] and display name in version_name.
    # Keep it short but stable: en-ylt -> YLT, nb-1930 -> NB-1930.
    if code.startswith("en-"):
        abbr = code[3:].upper()
    else:
        abbr = code.upper()

    # book labels (localized names) from source
    labels = {}
    try:
        for row in src_con.execute("SELECT book, name, abbreviation, full_name FROM book_label"):
            labels[row["book"]] = dict(row)
    except sqlite3.Error:
        pass

    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"bible_{code.replace('-', '_')}.sqlite"
    if out_path.exists():
        out_path.unlink()
    dst = sqlite3.connect(out_path)
    dst.executescript(SCHEMA)

    # metadata
    md = [
        ("version", abbr),
        ("version_name", name),
        ("language", meta.get("language", "")),
        ("license", meta.get("license", "")),
        ("attribution", meta.get("attribution", "")),
        ("source", f"turbo-bible ({meta.get('source_commit', '')[:12]}) / scrollmapper/bible_databases"),
        ("source_commit", meta.get("source_commit", "")),
        ("built_at", meta.get("built_at", "")),
        ("turbo_bible_code", code),
    ]
    dst.executemany("INSERT INTO metadata(key, value) VALUES(?, ?)", [(k, str(v)) for k, v in md if str(v)])

    # books
    for osis, bid, sort_order, canonical, common_en, slug, testament in BOOKS:
        label = labels.get(osis, {})
        common = label.get("name") or label.get("full_name") or common_en
        dst.execute(
            "INSERT INTO books(id, sort_order, canonical_name, common_name, slug, testament) VALUES(?,?,?,?,?,?)",
            (bid, sort_order, canonical, common, slug, testament),
        )

    # chapters (from distinct book/chapter in verses, in order)
    chapter_id_map = {}  # (book_id, chapter_number) -> chapter_id
    next_chapter_id = 1
    rows = src_con.execute(
        "SELECT DISTINCT book, chapter FROM verse ORDER BY rowid"
    ).fetchall()
    # ensure stable ordering by canonical order then chapter
    # build ordered list using book ord
    seen = set()
    ordered = []
    for row in rows:
        key = (row["book"], int(row["chapter"]))
        if key in seen:
            continue
        seen.add(key)
        ordered.append(key)
    # sort by book sort_order then chapter
    osis_ord = {b[0]: b[2] for b in BOOKS}
    ordered.sort(key=lambda x: (osis_ord.get(x[0], 999), x[1]))
    for osis, chap in ordered:
        b = OSIS_TO_BOOK.get(osis)
        if not b:
            continue
        bid = b[1]
        dst.execute("INSERT INTO chapters(id, book_id, chapter_number) VALUES(?,?,?)", (next_chapter_id, bid, chap))
        chapter_id_map[(bid, chap)] = next_chapter_id
        next_chapter_id += 1

    # verses
    verse_rows = src_con.execute(
        "SELECT book, chapter, verse, text FROM verse ORDER BY book, chapter, verse"
    ).fetchall()
    out_verses = []
    next_verse_id = 1
    for row in verse_rows:
        osis = row["book"]
        b = OSIS_TO_BOOK.get(osis)
        if not b:
            continue
        bid = b[1]
        chap = int(row["chapter"])
        vnum = int(row["verse"])
        cid = chapter_id_map.get((bid, chap))
        if cid is None:
            # should not happen, but be safe
            cid = next_chapter_id
            dst.execute("INSERT INTO chapters(id, book_id, chapter_number) VALUES(?,?,?)", (cid, bid, chap))
            chapter_id_map[(bid, chap)] = cid
            next_chapter_id += 1
        out_verses.append((next_verse_id, bid, cid, chap, vnum, row["text"]))
        next_verse_id += 1
    dst.executemany(
        "INSERT INTO verses(id, book_id, chapter_id, chapter_number, verse_number, text) VALUES(?,?,?,?,?,?)",
        out_verses,
    )

    # counts in metadata (bible-tui style)
    book_count = dst.execute("SELECT COUNT(*) FROM books").fetchone()[0]
    chapter_count = dst.execute("SELECT COUNT(*) FROM chapters").fetchone()[0]
    verse_count = dst.execute("SELECT COUNT(*) FROM verses").fetchone()[0]
    for k, v in [("book_count", book_count), ("chapter_count", chapter_count), ("verse_count", verse_count)]:
        dst.execute("INSERT OR REPLACE INTO metadata(key, value) VALUES(?,?)", (k, str(v)))

    dst.commit()
    # quick integrity check
    fk = dst.execute("PRAGMA foreign_key_check").fetchall()
    if fk:
        raise SystemExit(f"foreign key check failed for {out_path}: {fk[:3]}")
    dst.close()
    src_con.close()
    print(f"ok  {code:12s} -> {out_path.name}  ({verse_count} verses, {chapter_count} chapters)")
    return out_path


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("inputs", nargs="+", help=".db files or directories")
    ap.add_argument("--out-dir", default="bible_tui/bibles", help="output directory (default: bible_tui/bibles)")
    ap.add_argument("--skip-existing", action="store_true")
    args = ap.parse_args()

    out_dir = Path(args.out_dir)
    inputs = []
    for raw in args.inputs:
        p = Path(raw)
        if p.is_dir():
            inputs.extend(sorted(p.glob("*.db")))
        else:
            inputs.append(p)
    if not inputs:
        raise SystemExit("no .db inputs found")

    for src in inputs:
        if not src.name.endswith('.db'):
            continue
        code = src.stem
        out_path = out_dir / f"bible_{code.replace('-', '_')}.sqlite"
        if args.skip_existing and out_path.exists():
            print(f"skip {code} (exists)")
            continue
        convert_one(src, out_dir)


if __name__ == "__main__":
    main()
