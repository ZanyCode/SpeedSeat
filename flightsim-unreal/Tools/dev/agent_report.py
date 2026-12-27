"""Copies the blind reviewers' reports out of the agents' transcripts: agent_report.py <folder with *.jsonl> <out folder> <id>..."""
import json
import os
import sys


def strings(o):
    if isinstance(o, str):
        yield o
    elif isinstance(o, dict):
        for v in o.values():
            yield from strings(v)
    elif isinstance(o, list):
        for v in o:
            yield from strings(v)


for a in sys.argv[3:]:
    best = ""
    for line in open(os.path.join(sys.argv[1], f"agent-{a}.jsonl"), encoding="utf-8"):
        for s in strings(json.loads(line)):
            if "BIGGEST CHANGE" in s and "KEEP:" in s and "Don't be kind" not in s and len(s) > len(best):
                best = s
    f = os.path.join(sys.argv[2], f"raw_{a}.txt")
    open(f, "w", encoding="utf-8").write(best)
    print(f, len(best))
