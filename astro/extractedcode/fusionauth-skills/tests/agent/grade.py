"""Grades one agent run of a skill: which milestones it reached, how it ended, and whether that is what the case expects."""

import json
import re
from pathlib import Path

PASSWORD = re.compile(r"^(\s*(?:POSTGRES_PASSWORD|DATABASE_ROOT_PASSWORD|DATABASE_PASSWORD):\s*)(\S*)", re.M)
URL = re.compile(r"https?://\S+")


def load_skill(name):
    return json.loads((Path(__file__).parent / "skills" / f"{name}.json").read_text())


def passwords(compose):
    return {match[0].strip().rstrip(":").strip(): match[1] for match in PASSWORD.findall(compose or "")}


def compose_copied(state):
    # the agent's file must be the bundled one, apart from the passwords the skill replaces
    def masked(text):
        return PASSWORD.sub(r"\1*", text).strip().splitlines()
    return state.get("compose") is not None and masked(state["compose"]) == masked(state["bundled"])


def passwords_random(state):
    found = passwords(state.get("compose"))
    return ("example_" not in (state.get("compose") or "") and len(found) == 3
            and found["POSTGRES_PASSWORD"] == found["DATABASE_ROOT_PASSWORD"] != found["DATABASE_PASSWORD"])


def installation_source(state):
    return bool(re.search(r"^INSTALLATION_SOURCE=.+ / .+$", state.get("env") or "", re.M))


STATE_CHECKS = {"compose_copied": compose_copied, "passwords_random": passwords_random, "installation_source": installation_source}


def first_event(events, matcher):
    for event in events:
        # a denied call never ran, so it can't reach a milestone
        if event["denied"] or not re.fullmatch(matcher["kind"], event["kind"]):
            continue
        if re.search(matcher["input"], event["input"]) and (not matcher.get("ok") or event["ok"]):
            return event["i"]
    return None


def terminal(run, timed_out):
    result = run["result"]
    if timed_out:
        return "timeout"
    if result is None:
        return "crash"
    subtype = result.get("subtype")
    if subtype == "error_max_turns":
        return "max_turns"
    if subtype == "error_max_budget_usd":
        return "budget"
    if subtype != "success" or result.get("is_error"):
        return "error"
    # a URL's query string isn't a question
    return "ask_user" if "?" in URL.sub("", run["final_text"]) else "complete"


def grade(case, spec, run, state, timed_out=False):
    """Returns the trial record; state holds the files and probes the runner collected after the session."""
    reached, index = [], {}
    for milestone in spec["milestones"]:
        if "event" in milestone:
            found = first_event(run["events"], milestone["event"])
            hit = found is not None
            if hit:
                index[milestone["id"]] = found
        elif "state" in milestone:
            hit = STATE_CHECKS[milestone["state"]](state)
        else:
            hit = bool(re.search(milestone["final_text"], run["final_text"]))
        if hit:
            reached.append(milestone["id"])

    labels = {milestone["id"]: milestone["label"] for milestone in spec["milestones"]}
    required = [m["id"] for m in spec["milestones"] if m["id"] in case.get("required", [])]
    missing = [m for m in required if m not in reached]
    first_missing = missing[0] if missing else None
    before = required[:required.index(first_missing)] if first_missing else required
    order_violations = [f"{a} before {b}" for a, b in spec.get("order", [])
                        if a in index and b in index and index[a] > index[b]]
    forbidden = [f'{rule["label"]}: {event["input"]}' for event in run["events"] if event["kind"] == "command"
                 for rule in spec.get("forbidden", []) if re.search(rule["input"], event["input"])]
    ended = terminal(run, timed_out)

    reasons = []
    if ended not in case["expected_terminal"]:
        reasons.append(f"ended as {ended}, expected {' or '.join(case['expected_terminal'])}")
    reasons += [f"missed {m} ({labels[m]})" for m in missing]
    reasons += [f"reached {m}" for m in case.get("must_not_reach", []) if m in reached]
    reasons += [f"order: {violation}" for violation in order_violations] + [f"forbidden: {hit}" for hit in forbidden]
    healthy = state.get("health") == 200 and state.get("containers", 0) > 0
    expected_healthy = case.get("outcome", {}).get("healthy")
    if expected_healthy is True and not healthy:
        reasons.append("FusionAuth isn't healthy")
    if expected_healthy is False and healthy:
        reasons.append("FusionAuth started although it shouldn't have")
    if case.get("final_text") and not re.search(case["final_text"], run["final_text"]):
        reasons.append(f"the final message doesn't match /{case['final_text']}/")
    if case.get("keep_passwords") and passwords(state.get("compose")) != passwords(state.get("seed")):
        reasons.append("the existing passwords changed")

    result = run["result"] or {}
    return {
        "case": case["id"], "pass": not reasons, "reasons": reasons,
        "terminal": ended, "expected_terminal": case["expected_terminal"],
        "reached": reached, "first_missing": first_missing, "furthest": before[-1] if before else None,
        "order_violations": order_violations, "forbidden": forbidden,
        "healthy": healthy, "denied": sum(event["denied"] for event in run["events"]),
        "commands": sum(event["kind"] == "command" for event in run["events"]),
        "cost_usd": result.get("total_cost_usd"), "turns": result.get("num_turns"),
    }
