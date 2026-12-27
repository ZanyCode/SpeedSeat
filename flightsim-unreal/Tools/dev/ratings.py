"""Table of the blind ratings. ratings.py add <round> <report.txt>... reads reports in the form of REVIEWER.md, splits them into
Saved/Overhaul/reviews/<round>/<area>.md and appends the scores to Saved/Overhaul/reviews/scores.csv; ratings.py prints the table."""
import collections
import csv
import os
import re
import sys

D = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "Saved", "Overhaul", "reviews")
CSV = os.path.join(D, "scores.csv")
if len(sys.argv) > 3 and sys.argv[1] == "add":
    rnd = sys.argv[2]
    os.makedirs(os.path.join(D, rnd), exist_ok=True)
    for f in sys.argv[3:]:
        text = open(f, encoding="utf-8").read()
        for m in re.finditer(r"^\s*AREA (\w+): *([\d.]+)(.*?)(?=^\s*AREA |\Z)", text, re.M | re.S):
            open(os.path.join(D, rnd, m[1] + ".md"), "w", encoding="utf-8").write(m[0])
            with open(CSV, "a", newline="") as c:
                csv.writer(c).writerow([rnd, m[1], m[2]])
rows, rounds = collections.defaultdict(dict), []
for r, a, s in csv.reader(open(CSV)):
    rows[a][r] = s
    if r not in rounds:
        rounds.append(r)
print("area".ljust(18) + "".join(r.rjust(7) for r in rounds))
for a in sorted(rows):
    print(a.ljust(18) + "".join(rows[a].get(r, "").rjust(7) for r in rounds))
