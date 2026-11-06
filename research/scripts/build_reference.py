"""Build data/reference/people.csv and yougov.csv.

Candidates are (enwiki title, field, country, yougov slug or None).
QIDs are resolved from the enwiki title via the Wikidata API (never typed by hand).
YouGov fame/popularity are parsed from the server-rendered YouGov Ratings page.
Raw extracted score blobs are kept in data/reference/yougov_raw.jsonl for audit.
"""
import csv, json, re, sys, time, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor

UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120 Safari/537.36"
WD_UA = "popularity-index-research/0.1 (reference-universe build)"
RETRIEVED = "2026-11-05"
C = []
def add(field, country, *titles):
    for t in titles:
        C.append((t, field, country))

# ---- music
add("music","US","Taylor Swift","Beyoncé","Billie Eilish","Bruce Springsteen","Dolly Parton","Kanye West","Snoop Dogg","Bad Bunny")
add("music","CA","Drake (musician)","Justin Bieber","The Weeknd","Celine Dion","Shania Twain")
add("music","GB","Adele","Ed Sheeran","Dua Lipa","Harry Styles","Elton John","Paul McCartney","Mick Jagger")
add("music","CO","Shakira","Karol G","J Balvin")
add("music","BB","Rihanna"); add("music","IS","Björk"); add("music","IE","Bono","Enya")
add("music","IT","Andrea Bocelli","Luciano Pavarotti"); add("music","NG","Burna Boy","Wizkid")
add("music","AU","Kylie Minogue"); add("music","NZ","Lorde"); add("music","ES","Rosalía","Julio Iglesias")
add("music","KR","Psy","Jung Kook"); add("music","IN","A. R. Rahman"); add("music","BE","Stromae"); add("music","SE","Avicii")
add("music","TH","Lisa (rapper)")
# ---- film/TV
add("film_tv","US","Tom Hanks","Meryl Streep","Leonardo DiCaprio","Oprah Winfrey","Ellen DeGeneres","Jimmy Fallon","Zendaya")
add("film_tv","HK","Jackie Chan"); add("film_tv","CN","Jet Li")
add("film_tv","IN","Priyanka Chopra","Shah Rukh Khan","Amitabh Bachchan")
add("film_tv","AU","Hugh Jackman","Nicole Kidman","Cate Blanchett")
add("film_tv","ES","Penélope Cruz","Antonio Banderas","Javier Bardem")
add("film_tv","MX","Salma Hayek","Guillermo del Toro","Gael García Bernal")
add("film_tv","FR","Gérard Depardieu","Marion Cotillard","Omar Sy","Juliette Binoche")
add("film_tv","IT","Sophia Loren","Roberto Benigni"); add("film_tv","DK","Mads Mikkelsen"); add("film_tv","SE","Alicia Vikander")
add("film_tv","GB","Daniel Craig","Emma Watson","Idris Elba","Benedict Cumberbatch","Gordon Ramsay","David Attenborough","Chiwetel Ejiofor")
add("film_tv","CA","Ryan Reynolds","Keanu Reeves"); add("film_tv","MY","Michelle Yeoh")
add("film_tv","KR","Bong Joon Ho"); add("film_tv","JP","Hayao Miyazaki","Ken Watanabe")
add("film_tv","KE","Lupita Nyong'o"); add("film_tv","ZA","Charlize Theron","Trevor Noah")
add("film_tv","NZ","Taika Waititi","Russell Crowe"); add("film_tv","CL","Pedro Pascal")
# ---- sport
add("sport","AR","Lionel Messi"); add("sport","PT","Cristiano Ronaldo"); add("sport","BR","Neymar","Pelé")
add("sport","FR","Kylian Mbappé","Zinedine Zidane"); add("sport","EG","Mohamed Salah"); add("sport","NO","Erling Haaland")
add("sport","CH","Roger Federer"); add("sport","ES","Rafael Nadal"); add("sport","RS","Novak Djokovic")
add("sport","US","Serena Williams","LeBron James","Michael Jordan","Tom Brady","Tiger Woods","Simone Biles","Caitlin Clark")
add("sport","JP","Naomi Osaka","Shohei Ohtani","Ichiro Suzuki"); add("sport","JM","Usain Bolt")
add("sport","GB","Lewis Hamilton","David Beckham","Mo Farah"); add("sport","NL","Max Verstappen"); add("sport","DE","Michael Schumacher","Dirk Nowitzki")
add("sport","IN","Virat Kohli","Sachin Tendulkar"); add("sport","PH","Manny Pacquiao"); add("sport","IE","Conor McGregor")
add("sport","CA","Wayne Gretzky"); add("sport","CN","Yao Ming"); add("sport","GR","Giannis Antetokounmpo")
add("sport","SI","Luka Dončić"); add("sport","KE","Eliud Kipchoge")
# ---- politics / royalty / activism
add("politics","US","Barack Obama","Donald Trump","Joe Biden","Kamala Harris")
add("politics","FR","Emmanuel Macron"); add("politics","DE","Angela Merkel"); add("politics","RU","Vladimir Putin")
add("politics","UA","Volodymyr Zelenskyy"); add("politics","CN","Xi Jinping"); add("politics","IN","Narendra Modi")
add("politics","CA","Justin Trudeau"); add("politics","GB","Boris Johnson","Keir Starmer","Charles III","Prince Harry, Duke of Sussex")
add("politics","ZA","Nelson Mandela"); add("politics","NZ","Jacinda Ardern"); add("politics","IL","Benjamin Netanyahu")
add("politics","KP","Kim Jong Un"); add("politics","AR","Javier Milei"); add("politics","BR","Luiz Inácio Lula da Silva")
add("politics","TR","Recep Tayyip Erdoğan"); add("politics","IT","Giorgia Meloni"); add("politics","MX","Claudia Sheinbaum")
add("politics","PK","Malala Yousafzai"); add("politics","SE","Greta Thunberg"); add("politics","JP","Shinzo Abe")
# ---- business / tech
add("business","US","Elon Musk","Jeff Bezos","Warren Buffett","Steve Jobs","Tim Cook")
add("business","CN","Jack Ma"); add("business","GB","Richard Branson"); add("business","FR","Bernard Arnault")
add("business","IN","Mukesh Ambani"); add("business","JP","Masayoshi Son"); add("business","NG","Aliko Dangote")
add("tech","US","Bill Gates","Mark Zuckerberg","Sam Altman","Jensen Huang","Sundar Pichai","Satya Nadella","Steve Wozniak")
add("tech","GB","Tim Berners-Lee"); add("tech","FI","Linus Torvalds")
# ---- religion
add("religion","AR","Pope Francis"); add("religion","US","Pope Leo XIV","Billy Graham","Joel Osteen")
add("religion","CN","14th Dalai Lama"); add("religion","ZA","Desmond Tutu"); add("religion","IN","Mother Teresa")
# ---- literature
add("literature","GB","J. K. Rowling","Neil Gaiman"); add("literature","US","Stephen King","Dan Brown","Maya Angelou","Toni Morrison")
add("literature","BR","Paulo Coelho"); add("literature","JP","Haruki Murakami"); add("literature","CO","Gabriel García Márquez")
add("literature","NG","Chimamanda Ngozi Adichie"); add("literature","CA","Margaret Atwood"); add("literature","IN","Salman Rushdie")
add("literature","CL","Isabel Allende")
# ---- internet creators
add("internet","US","MrBeast","Charli D'Amelio","Logan Paul","Jake Paul","Ninja (gamer)","Markiplier","Addison Rae","Kai Cenat","IShowSpeed","Zach King","Emma Chamberlain","Casey Neistat")
add("internet","SE","PewDiePie"); add("internet","IT","Khaby Lame"); add("internet","GB","KSI"); add("internet","CA","Lilly Singh"); add("internet","PH","Bella Poarch")

def get(url, ua, tries=6):
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": ua})
            with urllib.request.urlopen(req, timeout=30) as r:
                return r.status, r.geturl(), r.read().decode("utf-8", "replace")
        except urllib.error.HTTPError as e:
            if e.code == 404: return 404, url, ""
            time.sleep(5*(i+1))
        except Exception:
            time.sleep(2)
    return None, url, ""

def wikidata(titles):
    out = {}
    for i in range(0, len(titles), 50):
        chunk = titles[i:i+50]
        q = urllib.parse.urlencode({"action":"wbgetentities","sites":"enwiki","titles":"|".join(chunk),
             "props":"sitelinks|labels","sitefilter":"enwiki","languages":"en","format":"json"})
        _, _, body = get("https://www.wikidata.org/w/api.php?"+q, WD_UA)
        d = json.loads(body)
        norm = {n["from"]: n["to"] for n in d.get("normalized", [])}
        bytitle = {}
        for qid, e in d["entities"].items():
            if qid.startswith("-"): continue
            bytitle[e["sitelinks"]["enwiki"]["title"]] = (qid, e["sitelinks"]["enwiki"]["title"], e.get("labels",{}).get("en",{}).get("value"))
        for t in chunk:
            out[t] = bytitle.get(norm.get(t, t))
    return out

SLUG = {"14th Dalai Lama": "Dalai_Lama", "Charles III": "King_Charles_III", "Prince Harry, Duke of Sussex": "Prince_Harry"}

def slug_candidates(title, label):
    base = re.sub(r"\s*\(.*\)$", "", title)
    import unicodedata
    fold = lambda x: unicodedata.normalize("NFKD", x).encode("ascii", "ignore").decode()
    c = [title.replace(" ", "_"), base.replace(" ", "_"), (label or base).replace(" ", "_")]
    c += [fold(x) for x in c] + [fold(x).replace(".", "").replace("'", "") for x in c] + [fold(x).replace("._", ".") for x in c]
    if title in SLUG: c.insert(0, SLUG[title])
    seen = []; [seen.append(x) for x in c if x not in seen]
    return seen

def yougov(slug):
    url = "https://today.yougov.com/topics/entertainment/explore/public_figure/" + urllib.parse.quote(slug)
    st, final, h = get(url, UA)
    if st != 200: return None
    m = re.search(r'"entity-[^"]*":\{"basicDetails":\{"name":"([^"]*)".*?"hasScore":(true|false)', h)
    s = re.search(r'/rating_data/scores/":(\{[^}]*\})', h)
    if not m or not s: return None
    score = json.loads(s.group(1))
    if "fame" not in score: return None
    return {"slug": slug, "yougov_name": json.loads('"%s"' % m.group(1)), "source_url": final, "score": score}

def main():
    titles = [c[0] for c in C]
    assert len(titles) == len(set(titles))
    wd = wikidata(titles)
    people, missing = [], []
    for t, f, co in C:
        if not wd.get(t): missing.append(t); continue
        qid, title, label = wd[t]
        people.append(dict(person_id=qid, name=label or title, enwiki_title=title, field=f, country=co,
                           wikidata_url="https://www.wikidata.org/wiki/"+qid))
    print("wikidata unresolved:", missing, file=sys.stderr)
    def look(p):
        for s in slug_candidates(p["enwiki_title"], p["name"]):
            r = yougov(s)
            if r: return p, r
        return p, None
    with ThreadPoolExecutor(4) as ex:
        res = list(ex.map(look, people))
    with open("data/reference/people.csv","w",newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(people[0])); w.writeheader(); w.writerows(people)
    rows, raw, nf = [], [], []
    for p, r in res:
        if not r: nf.append(p["name"]); continue
        r["retrieved"] = RETRIEVED; r["person_id"] = p["person_id"]; raw.append(r)
        rows.append(dict(person_id=p["person_id"], name=p["name"], fame_pct=r["score"]["fame"],
                         popularity_pct=r["score"].get("popularity",""),
                         period="latest YouGov Ratings quarter as displayed on %s (US, n=%s interviews; quarter label not in page HTML)" % (RETRIEVED, r["score"].get("interviews","?")),
                         source_url=r["source_url"], retrieved=RETRIEVED))
    with open("data/reference/yougov.csv","w",newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    with open("data/reference/yougov_raw.jsonl","w") as f:
        for r in raw: f.write(json.dumps(r, ensure_ascii=False)+"\n")
    print("people", len(people), "yougov", len(rows), file=sys.stderr)
    print("not found on YouGov:", nf, file=sys.stderr)

if __name__ == "__main__":
    main()
