"""Write data/reference/events.csv from the selected portal items (build_events.py --write).
source_url = first cited link of the item that was fetched on 2026-11-05 (HTTP 200) and whose
published date is within 1 day of the event date; otherwise the Wikipedia Current Events day page.
type/subject_role are labels assigned after selection (they do not affect which rows are kept).
Usage: python3 -I research/scripts/finalize_events.py RAW_DIR
"""
import csv, json, re, sys, os, datetime
RAW = sys.argv[1]
s = json.load(open(os.path.join(RAW, "selected.json")))
st = {}
for f in ("status.txt", "status2.txt"):
    for l in open(os.path.join(RAW, f)):
        k, v = l.split(); st[k] = v
names = {p["person_id"]: p["name"] for p in csv.DictReader(open("data/reference/people.csv"))}
# label: (type, subject_role)  subject_role = primary if the person is the main actor/subject of the item
LAB = {"Q6383803": ("diplomatic_visit", "primary"), "Q6279": ("policy_news", "secondary"),
 "Q22686": ("inauguration_pardons", "primary"), "Q317521": ("scandal", "primary"),
 "Q450675": ("announcement", "primary"), "Q3099714": ("announcement", "primary"),
 "Q36153": ("award", "primary"), "Q3874799": ("interview", "primary"), "Q3052772": ("speech", "primary"),
 "Q44306": ("trial_verdict", "secondary"), "Q213854": ("sports_record", "primary"),
 "Q43274": ("diplomatic_letter", "secondary"), "Q29564107": ("award", "secondary"),
 "Q7747": ("statement", "primary"), "Q39259": ("political_arrest", "secondary"),
 "Q209518": ("record_tied", "secondary"), "Q15031": ("state_visit", "primary"),
 "Q47213": ("retirement_announcement", "primary"), "Q1058": ("trade_deal", "primary"),
 "Q6109517": ("election_papal", "primary"), "Q26876": ("announcement", "primary"),
 "Q37181": ("statement", "primary"), "Q56434717": ("activism", "primary"), "Q52395487": ("award", "primary"),
 "Q56226": ("military_announcement", "primary"), "Q17293": ("announcement", "primary"),
 "Q5162259": ("court_ruling", "primary"), "Q2239218": ("sports_record", "primary"),
 "Q9673": ("record_broken", "secondary"), "Q44333953": ("announcement", "primary"),
 "Q5812": ("sports_upset", "secondary"), "Q132345": ("trial_opens", "secondary"),
 "Q5771800": ("assault_incident", "primary"), "Q24451685": ("auction_record", "primary"),
 "Q451791": ("protests", "secondary"), "Q34424": ("concerts_postponed", "primary"),
 "Q142794": ("court_ruling", "primary"), "Q15935": ("travel_ban", "primary"),
 "Q7407093": ("attack_on_home", "primary"), "Q43723": ("ceasefire", "secondary"),
 "Q265852": ("ceo_departure", "primary")}
out = []
for i, (pid, date, cat, text, urls, n, tot) in enumerate(s):
    ev = datetime.date.fromisoformat(date); src = None
    for j, u in enumerate(urls):
        k = str(i) if j == 0 else f"{i}_{j}"
        try: h = open(os.path.join(RAW, "src", k + ".html"), errors="ignore").read()
        except OSError: continue
        ds = re.findall(r'(?:published_time|datePublished|"publishDate"|dateCreated|pubdate|article:published)[^0-9]{0,40}(20\d\d-\d\d-\d\d)', h)
        if st.get(k) == "200" and ds and abs((datetime.date.fromisoformat(ds[0]) - ev).days) <= 1:
            src = (u, f"fetched 2026-11-05; published {ds[0]}"); break
    portal = f"https://en.wikipedia.org/wiki/Portal:Current_events/{ev.year}_{ev.strftime('%B')}_{ev.day}"
    if not src:
        src = (portal, "news links blocked automated fetch; Wikipedia Current Events day page (states date, cites original)")
    t, role = LAB[pid]
    out.append({"person_id": pid, "name": names[pid], "date": date, "type": t, "description": text,
                "source_url": src[0], "subject_role": role, "portal_category": cat.strip(),
                "portal_url": portal, "items_that_day": n, "items_in_window": tot, "verification": src[1]})
with open("data/reference/events.csv", "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(out[0])); w.writeheader(); w.writerows(out)
print(len(out), sum(o["source_url"] != o["portal_url"] for o in out), "news-verified")
