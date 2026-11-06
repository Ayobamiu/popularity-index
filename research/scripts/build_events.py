"""Build data/reference/events.csv by a fixed, mechanical selection rule.
See logbook/2026-11-05-research-events.md for the rule statement.

Source: English Wikipedia 'Portal:Current events/<YYYY>_<Month>_<D>' daily pages,
2025-01-15..2026-10-15 (raw wikitext, fetched 2026-11-05).
Candidate = a news item line (a line carrying at least one [http...] source link) whose own text
wikilinks the exact enwiki_title of a person in data/reference/people.csv.
Selection = for each person, the single day with the most candidate items naming them
(tie -> earliest day); within that day, the first item. source_url = that item's first cited link.
Usage: python3 -I research/scripts/build_events.py RAW_CE_DIR [--write]
"""
import csv, re, sys, datetime, os, collections
RAW = sys.argv[1]
people = list(csv.DictReader(open("data/reference/people.csv")))
by_title = {p["enwiki_title"].replace("_", " "): p for p in people}
by_title_ci = {t[0].upper() + t[1:]: p for t, p in by_title.items()}
cands = collections.defaultdict(list)  # pid -> [(date, category, text, url)]
d = datetime.date(2025, 1, 15)
while d <= datetime.date(2026, 10, 15):
    fn = os.path.join(RAW, f"{d.year}_{d.strftime('%B')}_{d.day}.wiki")
    cat = ""
    for line in open(fn, encoding="utf-8").read().split("\n"):
        m = re.match(r"^'''(.+?)'''\s*$", line.strip())
        if m:
            cat = m.group(1); continue
        urls = re.findall(r"\[(https?://\S+)", line)
        if not line.startswith("*") or not urls:
            continue
        seen = set()
        for l in re.findall(r"\[\[([^\]]+)\]\]", line):
            t = l.split("|")[0].strip().replace("_", " ")
            t = t[:1].upper() + t[1:]
            p = by_title_ci.get(t)
            if p and p["person_id"] not in seen:
                seen.add(p["person_id"])
                text = re.sub(r"\[https?://\S+ \(([^)]*)\)\]", "", line)
                text = re.sub(r"\[\[(?:[^\]|]*\|)?([^\]]+)\]\]", r"\1", text).lstrip("* ").strip()
                text = re.sub(r"'''?|<[^>]+>", "", text)
                cands[p["person_id"]].append((d, cat, text, urls))
    d += datetime.timedelta(1)
sel = []
for pid, cs in cands.items():
    cnt = collections.Counter(c[0] for c in cs)
    best = min(cnt, key=lambda x: (-cnt[x], x))
    sel.append((pid, [c for c in cs if c[0] == best][0], cnt[best], len(cs)))
sel.sort(key=lambda s: s[1][0])
print(len(sel), "people with candidates;", sum(len(c) for c in cands.values()), "candidate items")
for pid, (dt, cat, text, url), n, tot in sel:
    print(f"{dt} {by_title_ci and [p['name'] for p in people if p['person_id']==pid][0]} [{cat}] n={n}/{tot} | {text[:140]} | {url[0][:90]}")
if "--write" in sys.argv:
    import json; json.dump([[pid, str(c[0]), c[1], c[2], c[3], n, tot] for pid, c, n, tot in sel], open("/tmp/pi_raw/selected.json", "w"))
