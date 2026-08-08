import json
from functools import lru_cache
from typing import Any, Dict, List

from app.config import CURRICULUM_PATH


@lru_cache(maxsize=1)
def load_curriculum() -> Dict[str, Any]:
    with open(CURRICULUM_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


@lru_cache(maxsize=1)
def day_lookup() -> Dict[int, Dict[str, Any]]:
    """day number -> day record (title, type, tools, objectives)"""
    curriculum = load_curriculum()
    return {d["day"]: d for d in curriculum["days"]}


@lru_cache(maxsize=1)
def module_for_day_map() -> Dict[int, str]:
    """day number -> module title, for spreading questions across modules"""
    curriculum = load_curriculum()
    mapping = {}
    for m in curriculum["modules"]:
        lo, hi = m["days"]
        for d in range(lo, hi + 1):
            mapping[d] = m["title"]
    return mapping


def build_focus_plan(candidate: Dict[str, Any], target_days: int = 6) -> Dict[str, Any]:
    """
    Turns raw candidate signals into an ordered interview plan.
    This is the agent's "editorial judgment": it decides WHAT to probe and WHY,
    prioritizing real learning signals over a generic run through the syllabus.

    Priority order (highest value questions first):
      1. SKIPPED topics       -> test whether the gap is conceptual or just time
      2. FAILED topics        -> probe whether they've since closed the gap
      3. STRUGGLED topics     -> passed but high attempt count; check real depth
      4. MASTERED topics      -> passed first try; push for deeper technical reasoning
    Days are also chosen to span multiple modules, so we don't end up
    interviewing someone on 4 days that are all "Day 21-24 agentic" and nothing else.
    """
    days = day_lookup()
    modules = module_for_day_map()
    missions = candidate.get("missions", [])

    skipped, failed, struggled, mastered = [], [], [], []
    for m in missions:
        day = m.get("day")
        if day not in days:
            continue
        if m.get("skipped"):
            skipped.append((day, "skipped", None))
        elif m.get("passed") is False:
            failed.append((day, "failed", m.get("attempts")))
        elif m.get("passed") is True:
            attempts = m.get("attempts", 1)
            if attempts >= 4:
                struggled.append((day, "struggled", attempts))
            else:
                mastered.append((day, "mastered", attempts))

    ordered_pool = skipped + failed + struggled + mastered

    picked: List[Dict[str, Any]] = []
    seen_modules = set()
    seen_days = set()

    # Pass 1: prioritize signal type AND module diversity
    for day, reason, attempts in ordered_pool:
        mod = modules.get(day, "Unknown")
        if day in seen_days:
            continue
        if mod in seen_modules and len(picked) < target_days - 1:
            continue
        picked.append({"day": day, "reason": reason, "attempts": attempts, "module": mod})
        seen_days.add(day)
        seen_modules.add(mod)
        if len(picked) >= target_days:
            break

    # Pass 2: fill remaining slots ignoring module-diversity constraint
    if len(picked) < target_days:
        for day, reason, attempts in ordered_pool:
            if day in seen_days:
                continue
            mod = modules.get(day, "Unknown")
            picked.append({"day": day, "reason": reason, "attempts": attempts, "module": mod})
            seen_days.add(day)
            if len(picked) >= target_days:
                break

    # Attach curriculum context to each picked day
    for item in picked:
        d = days[item["day"]]
        item["title"] = d["title"]
        item["type"] = d["type"]
        item["tools"] = d["tools"]
        item["objectives"] = d["objectives"]

    return {
        "member": candidate.get("member", {}),
        "signals": candidate.get("signals", {}),
        "plan": picked,
    }
