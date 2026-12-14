"""Turns a claude -p --output-format stream-json transcript into one event per tool call."""

import json

# what each tool's event shows as its input, so graders can match one string
KINDS = {
    "Skill": ("skill", "skill"),
    "Bash": ("command", "command"),
    "WebFetch": ("fetch", "url"),
    "Read": ("read", "file_path"),
    "Write": ("write", "file_path"),
    "Edit": ("edit", "file_path"),
    "Agent": ("agent", "prompt"),
}
OUTPUT_LIMIT = 2000


def text_of(content):
    if isinstance(content, str):
        return content
    return "\n".join(part.get("text", "") for part in content or [] if isinstance(part, dict))


def parse(lines):
    """Returns init, events, final_text, and result; result is None when the session didn't finish."""
    run = {"init": {}, "events": [], "final_text": "", "result": None}
    calls, denied = {}, set()
    for line in lines:
        try:
            message = json.loads(line)
        except ValueError:
            # a session cut off mid-line
            continue
        kind, subtype = message.get("type"), message.get("subtype")
        if kind == "system" and subtype == "init":
            run["init"] = message
        elif kind == "system" and subtype == "permission_denied":
            denied.add(message.get("tool_use_id"))
        elif kind == "result":
            run["result"] = message
        elif kind in ("assistant", "user"):
            content = message.get("message", {}).get("content")
            subagent = message.get("parent_tool_use_id") is not None
            for part in content if isinstance(content, list) else []:
                if part.get("type") == "tool_use":
                    name = part.get("name", "")
                    event_kind, field = KINDS.get(name, ("mcp" if name.startswith("mcp__") else "tool", None))
                    if field is None and "command" in part.get("input", {}):
                        # background and monitor tools run shell commands too
                        event_kind, field = "command", "command"
                    value = part.get("input", {}).get(field, "") if field else json.dumps(part.get("input", {}))
                    event = {"i": len(run["events"]), "kind": event_kind, "name": name, "input": value,
                             "ok": None, "denied": False, "output": "", "subagent": subagent}
                    calls[part.get("id")] = event
                    run["events"].append(event)
                elif part.get("type") == "tool_result" and part.get("tool_use_id") in calls:
                    event = calls[part["tool_use_id"]]
                    event["ok"] = not part.get("is_error", False)
                    event["output"] = text_of(part.get("content"))[:OUTPUT_LIMIT]
                elif part.get("type") == "text" and kind == "assistant" and not subagent:
                    run["final_text"] = part.get("text", "")
    for call_id, event in calls.items():
        event["denied"] = call_id in denied
    # the result holds the session's last message even when the last assistant turn was only tool calls
    if run["result"] and str(run["result"].get("result") or "").strip():
        run["final_text"] = run["result"]["result"]
    return run
