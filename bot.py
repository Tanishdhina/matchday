import json, os, re, datetime as dt, urllib.request, urllib.parse

TOKEN, CHAT = os.environ["TG_TOKEN"], os.environ["TG_CHAT"]
fol = json.load(open("follow.json"))          # {"eng.1:359": "Arsenal", "nba:13": "Los Angeles Lakers"}
try:
    st = json.load(open("state.json"))
    first = False
except Exception:
    st, first = {"ev": {}, "news": []}, True   # first run seeds state silently, no spam

def get(p):
    req = urllib.request.Request("https://site.api.espn.com/" + p, headers={"User-Agent": "Mozilla/5.0"})
    return json.load(urllib.request.urlopen(req, timeout=20))

def send(t):
    print(t)
    if first:
        return
    data = urllib.parse.urlencode({"chat_id": CHAT, "text": t, "disable_web_page_preview": "true"}).encode()
    urllib.request.urlopen(f"https://api.telegram.org/bot{TOKEN}/sendMessage", data, timeout=20)

path = lambda lg: "apis/site/v2/sports/" + ("basketball/nba" if lg == "nba" else "soccer/" + lg)
day = lambda o: (dt.date.today() + dt.timedelta(days=o)).strftime("%Y%m%d")
leagues = sorted({k.split(":")[0] for k in fol})
new_ev = {}

for lg in leagues:
    events = None
    for q in (f"?dates={day(-1)}-{day(1)}", ""):
        try:
            events = get(f"{path(lg)}/scoreboard{q}")["events"]
            break
        except Exception as e:
            print("scoreboard fail", lg, q, e)
    if events is None:
        continue
    for e in events:
        c = e["competitions"][0]
        cs = {x["homeAway"]: x for x in c["competitors"]}
        H, A = cs["home"], cs["away"]
        if not ({f"{lg}:{H['team']['id']}", f"{lg}:{A['team']['id']}"} & fol.keys()):
            continue
        s = e["status"]["type"]["state"]
        sc = f"{H['score']}-{A['score']}"
        line = f"{H['team']['displayName']} {sc} {A['team']['displayName']}"
        clock = e["status"]["displayClock"]
        old = st["ev"].get(e["id"])
        if old is None and s == "in":
            send(f"LIVE now: {line} ({clock})")
        elif old and old["s"] == "pre" and s == "in":
            send(f"Kick-off: {line}")
        elif old and s == "in" and old["sc"] != sc and lg != "nba":
            send(f"GOAL: {line} ({clock})")
        elif old and old["s"] != "post" and s == "post":
            send(f"Full time: {line}")
        new_ev[e["id"]] = {"s": s, "sc": sc}

GENERIC = {"united", "city", "real", "club", "sporting", "athletic", "fc", "inter"}
KW = re.compile(r"injur|ruled out|doubt|transfer|sign|loan|bid|fee|agree|sacked|appoint|return", re.I)
names = [n.lower() for n in fol.values()]
names += [n.split()[-1] for n in names if len(n.split()[-1]) > 4 and n.split()[-1] not in GENERIC]
seen = set(st["news"])

for lg in leagues:
    try:
        arts = get(f"{path(lg)}/news?limit=40").get("articles", [])
    except Exception as e:
        print("news fail", lg, e); continue
    for a in arts:
        key = str(a.get("id") or a.get("headline"))
        txt = (a.get("headline", "") + " " + a.get("description", "")).lower()
        if key in seen or not KW.search(txt) or not any(n in txt for n in names):
            continue
        seen.add(key)
        send(f"{a['headline']}\n{a.get('links', {}).get('web', {}).get('href', '')}")

st["ev"] = new_ev
st["news"] = list(seen)[-300:]
json.dump(st, open("state.json", "w"))
