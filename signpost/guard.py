"""Asked by the Antigravity CLI before every call its model makes: may it? Its sandbox holds back commands alone, not its own tools for files.

  python3 -I guard.py <folder of the job> <home of this run>

The call comes on stdin, the answer goes to stdout. Whatever goes wrong here counts as a no: see how agents.py calls it.
"""
import json
import os
import sys

# Any other tool is turned away, and so is one that a later version brings: browsers, helpers, servers, questions nobody is there to answer.
FREE = ("manage_task", "schedule", "command_status", "send_command_input", "wait", "wait_5_seconds", "search_web", "finish")
FILES = ("read_file", "write_file", "edit_file")


def inside(path, rooms):
    """With every link in it followed: one could lead out."""
    real = os.path.realpath(path)
    return os.path.isabs(path) and any(real == room or real.startswith(room + os.sep) for room in map(os.path.realpath, rooms))


def objection(name, given, rooms):
    if name == "run_command":
        return "commands run in the sandbox here, with the network open; leave BypassSandbox out" if given.get("BypassSandbox") not in (None, False, "false") else None
    if name in FILES:
        return None if inside(str(given.get("Path") or ""), rooms) else "only files of this job; read one that belongs to the system or to a tool with a command"
    if name == "read_url_content":
        return None if str(given.get("Url") or "").startswith(("https://", "http://")) else "only pages on the web"
    return None if name in FREE else "there is no such tool here"


if __name__ == "__main__":
    folder, home = sys.argv[1:]
    call = json.load(sys.stdin)["toolCall"]
    # What it writes down for itself, and the end of a long output, it keeps in its own home.
    why = objection(call["name"], call.get("args") or {}, (folder, os.path.join(home, ".gemini", "antigravity-cli", "brain")))
    if why:
        with open(os.path.join(home, "turned-away"), "a", encoding="utf-8") as notes:
            notes.write(json.dumps({"tool": call["name"], "why": why, "given": call.get("args")}, ensure_ascii=False) + "\n")
    print(json.dumps({"decision": "deny", "reason": why} if why else {"decision": "allow"}))
