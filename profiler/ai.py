"""Ask an AI model to match fields, without ever showing it a row.

This writes the question and checks the answer. It doesn't call a model itself, so
you can use whichever one you like: paste the question in, save the answer, score it.
"""

from __future__ import annotations

import json
import re

from .safe import safe

INSTRUCTIONS = """You are matching the fields of two tables that come from different systems. The tables describe the same kind of thing, but each system chose its own field names, units and codes.

For every field in the FIRST table, decide which field in the SECOND table means the same thing, if any.

Rules:
- Use each field of the second table at most once.
- If nothing in the second table means the same thing, answer null. A wrong match is worse than no match.
- Names can mislead. A name can promise one thing while the field holds another.
- If you found the right partner but combining the two as they are would give wrong results, such as different units or values that one side leaves out, still give the partner and explain the problem in "caution". Only do this for a real difference in what the fields hold. Ordinary differences between two groups of records, such as different averages or a few missing values, are not a reason for caution. Otherwise "caution" is null.

Give every field of the first table, in the order listed, as JSON:
{"field": "...", "meaning": "what this field holds, in plain English, one short sentence", "partner": "..." or null, "confidence": 0 to 100, "reason": "one short sentence", "caution": "one short sentence" or null}
"""


def describe(profile: dict, use_profile: bool) -> str:
    if use_profile:
        s = safe(profile)
        lines = [f"{s['table']} ({s['rows']:,} rows)"]
        lines += [json.dumps(f, ensure_ascii=False) for f in s["fields"]]
        if s["patterns"]:
            lines += ["Patterns:"] + [f"- {p}" for p in s["patterns"]]
        return "\n".join(lines)
    return "\n".join([profile["table"]] + [f"- {c['name']}" for c in profile["columns"]])


def question(left: dict, right: dict, use_profile: bool) -> str:
    """The exact text to give a model. The two versions differ only in what they say about each field."""
    given = (
        "You get each field's name and a summary of its values. You don't get any rows."
        if use_profile else "You get each field's name and nothing else."
    )
    return (
        f"{INSTRUCTIONS}\n{given}\n\nFIRST TABLE: {describe(left, use_profile)}\n\nSECOND TABLE: {describe(right, use_profile)}\n\n"
        'Reply with only this JSON: {"matches": [ ... ]}\n'
    )


def question_for_many(left: dict, rights: list[dict], use_profile: bool) -> str:
    """The same question about several second tables at once. Each one is separate."""
    given = (
        "You get each field's name and a summary of its values. You don't get any rows."
        if use_profile else "You get each field's name and nothing else."
    )
    tables = "\n\n".join(f"SECOND TABLE: {describe(r, use_profile)}" for r in rights)
    names = ", ".join(f'"{r["table"]}": [ ... ]' for r in rights[:2])
    return (
        f"{INSTRUCTIONS}\n{given}\n\nThere are {len(rights)} second tables from {len(rights)} different companies. "
        f"Match the first table to each one separately. What's true of one company may not be true of the next.\n\n"
        f"FIRST TABLE: {describe(left, use_profile)}\n\n{tables}\n\n"
        f"Reply with only this JSON, with one list per company: {{{names}, ...}}\n"
    )


def read_answer(text: str, left: dict, right: dict) -> list[dict]:
    """Turn a model's reply into matches, and refuse anything that breaks the rules."""
    found = re.search(r"\{.*\}", text, re.S)
    if not found:
        raise ValueError("There's no JSON in the answer.")
    try:
        return check(json.loads(found.group())["matches"], left, right)
    except (KeyError, TypeError) as error:
        raise ValueError(f"Part of the answer is missing or in the wrong form: {error}") from None


def check(answer: list[dict], left: dict, right: dict) -> list[dict]:
    names, partners = [c["name"] for c in left["columns"]], {c["name"] for c in right["columns"]}
    if [a.get("field") for a in answer] != names:
        raise ValueError(f"The answer must list these fields in order: {', '.join(names)}")
    used: set[str] = set()
    out = []
    for a in answer:
        partner = a.get("partner")
        if partner is not None:
            if partner not in partners:
                raise ValueError(f"{partner} isn't a field in {right['table']}.")
            if partner in used:
                raise ValueError(f"{partner} was used twice.")
            used.add(partner)
        out.append({
            "field": a["field"], "partner": partner, "score": round(a["confidence"] / 100, 2),
            "meaning": a["meaning"], "reason": a["reason"], "warning": a["caution"] if partner else None,
        })
    return out
