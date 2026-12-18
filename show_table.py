"""Print out/jobs.csv as a readable table: python3 show_table.py out/jobs.csv"""
import csv
import sys

path = sys.argv[1] if len(sys.argv) > 1 else "out/jobs.csv"
rows = list(csv.DictReader(open(path, encoding="utf-8")))


def pay(r):
    if not r["pay_min"]:
        return "-"
    lo, hi = float(r["pay_min"]), float(r["pay_max"] or r["pay_min"])
    return f"{r['currency']} {lo:,.0f}-{hi:,.0f}/{r['pay_period'] or '?'}"


print(f"{'company':16} {'title':30} {'remote':7} {'pay':28} skills")
for r in rows:
    print(f"{r['company'][:16]:16} {r['title'][:30]:30} {r['remote']:7} {pay(r):28} {r['skills'][:26]}")
