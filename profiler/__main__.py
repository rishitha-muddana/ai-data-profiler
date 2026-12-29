"""Command line: python -m profiler [profile | match | ask | answer | score] ..."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import duckdb

from .ai import question, read_answer
from .match import THRESHOLD, match
from .profile import profile
from .safe import moment
from .score import score


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def write(path, data):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps(data, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"\nSaved {path}")


def number(x):
    return f"{x:.2g}" if 0 < abs(x) < 0.01 else f"{x:,.2f}"


def show_profile(p):
    print(f"{p['table']}: {p['rows']:,} rows, {len(p['columns'])} columns\n")
    print(f"{'column':<24}{'kind':<8}{'missing':>9}{'different':>12}  usual range")
    for c in p["columns"]:
        q = c.get("quantiles")
        if c["missing"] == p["rows"]:
            usual = "-"
        elif c["kind"] == "number":
            usual = f"{number(q[1])} to {number(q[5])}"
        elif c["kind"] == "time":
            usual = " to ".join(f"{moment(q[i]):%Y-%m-%d}" for i in (1, 5))
        else:
            usual = c["shapes"][0]["shape"] if c.get("shapes") else "-"
        print(f"{c['name']:<24}{c['kind']:<8}{c['missing'] / (p['rows'] or 1):>9.1%}{c['distinct']:>12,}  {usual!s}")
    print(f"\nWorth a look ({len(p['findings'])}):")
    for f in p["findings"]:
        print(f"  {(f['column'] or 'whole table') + ':':<26}{f['text']}")


def show_matches(title, matches):
    print(f"\n{title}")
    for m in matches:
        partner = m["partner"] or ("no match (taken)" if m["taken"] else "no match")
        print(f"  {m['field']:<24}{partner:<24}{m['score']:.2f}{'  check: ' + m['warning'] if m['warning'] else ''}")


def show_score(title, s):
    print(f"\n{title}")
    print(f"  Right:           {s['right']} of {s['fields']} fields")
    print(f"  Partners found:  {s['partners_found']} of {s['partners_in_key']}")
    print(f"  Missed:          {s['missed']}")
    print(f"  Wrong partner:   {s['wrong_match']}")
    print(f"  Made-up match:   {s['false_match']}")
    print(f"  Traps warned:    {s['traps_warned']} of {s['traps_in_key']}")
    print(f"  False warnings:  {len(s['false_warnings'])} {s['false_warnings'] or ''}")


def main():
    parser = argparse.ArgumentParser(prog="profiler", description="Describe tables and match their fields.")
    commands = parser.add_subparsers(dest="command", required=True)
    c = commands.add_parser("profile", help="describe one CSV or Parquet file")
    c.add_argument("file")
    c.add_argument("--name", help="a readable name for the table")
    c.add_argument("--save", help="where to save the profile")
    c = commands.add_parser("match", help="match the fields of two saved profiles")
    c.add_argument("left")
    c.add_argument("right")
    c.add_argument("--save")
    c = commands.add_parser("ask", help="write the question to give an AI model, with no rows in it")
    c.add_argument("left")
    c.add_argument("right")
    c.add_argument("--names-only", action="store_true", help="leave the profile out")
    c = commands.add_parser("answer", help="check an AI model's answer and show its matches")
    c.add_argument("left")
    c.add_argument("right")
    c.add_argument("answer", help="a file holding the model's reply")
    c.add_argument("--save")
    c = commands.add_parser("score", help="mark saved matches against an answer key")
    c.add_argument("left")
    c.add_argument("right")
    c.add_argument("key")
    c.add_argument("--save")
    args = parser.parse_args()

    if args.command == "profile":
        p = profile(args.file, args.name)
        show_profile(p)
        if args.save:
            write(args.save, p)
        return

    left, right = read(args.left), read(args.right)
    if args.command == "ask":
        print(question(left, right, not args.names_only))
        return
    if args.command == "answer":
        matches = read_answer(Path(args.answer).read_text(encoding="utf-8"), left, right)
        for m in matches:
            print(f"\n{m['field']} -> {m['partner'] or 'no match'}  ({m['score']:.0%} sure)\n  {m['meaning']}\n  Why: {m['reason']}")
            if m["warning"]:
                print(f"  Careful: {m['warning']}")
        if args.save:
            write(args.save, {"left": left["table"], "right": right["table"], "matches": matches})
        return

    found = {"names": match(left, right, False), "profile": match(left, right, True)}
    if args.command == "match":
        show_matches("Rules using names only", found["names"])
        show_matches("Rules using names and the profile", found["profile"])
        if args.save:
            write(args.save, {"left": left["table"], "right": right["table"], "threshold": THRESHOLD, **found})
        return

    key = read(args.key)
    scores = {way: score(m, key) for way, m in found.items()}
    show_score("Rules using names only", scores["names"])
    show_score("Rules using names and the profile", scores["profile"])
    sweep = []
    for step in range(20, 91, 5):
        t = step / 100
        sweep.append({"threshold": t, **{
            way: score(match(left, right, way == "profile", t), key)["right"] for way in found
        }})
    print(f"\nFields right at other thresholds (used: {THRESHOLD})")
    for s in sweep:
        print(f"  {s['threshold']:.2f}  names {s['names']:>2}   profile {s['profile']:>2}")
    later = {way: score(match(left, right, way == "profile", improved=True), key) for way in found}
    print("\nImproved after seeing that score: knows plurals, checks for different units")
    for way, s in later.items():
        print(f"  {way:<8} right {s['right']} of {s['fields']}, partners {s['partners_found']} of {s['partners_in_key']}, "
              f"traps warned {s['traps_warned']} of {s['traps_in_key']}, false matches {s['false_match']}, false warnings {len(s['false_warnings'])}")
    if args.save:
        write(args.save, {"threshold": THRESHOLD, **scores, "sweep": sweep, "improved_later": later})


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, duckdb.Error) as error:
        sys.exit(f"profiler: {error}")
