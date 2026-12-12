import json, os, re, sqlite3, time, urllib.error, urllib.request
from datetime import datetime

COL = "blue|red|black|white|grey|gray|green|silver|yellow"
MODELS = {"ford f150": "truck", "toyota camry": "sedan", "honda civic": "sedan"}
NOUN = "truck|suv|car|van|sedan|motorcycle|person|man|woman|people|dog"
RESTRICTED = {"Storage Area", "Server Room"}

STATUS = {"error": None}   # last Gemini problem, shown in the dashboard
_CACHE = {}                # successful Gemini parses, so reloads do not re-call the API

def api_key():
    for name in ("GEMINI_API_KEY", "GOOGLE_API_KEY"):
        v = (os.getenv(name) or "").strip().strip("\"'").strip()
        if v: return v
    return None

def _call(prompt, as_json, key, model):
    body = {"contents": [{"parts": [{"text": prompt}]}]}
    if as_json: body["generationConfig"] = {"responseMimeType": "application/json"}
    req = urllib.request.Request(f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
        json.dumps(body).encode(), {"Content-Type": "application/json", "x-goog-api-key": key})
    r = json.load(urllib.request.urlopen(req, timeout=25))
    text = r["candidates"][0]["content"]["parts"][0]["text"]
    return json.loads(text) if as_json else text

def llm(prompt, as_json=False):
    key = api_key()
    if not key:
        STATUS["error"] = "No Gemini key found. Add GEMINI_API_KEY to the app secrets."
        return None
    models = [os.getenv("GEMINI_MODEL", "gemini-flash-latest"), "gemini-2.5-flash", "gemini-2.0-flash"]
    for model in dict.fromkeys(models):
        for attempt in range(3):
            try:
                out = _call(prompt, as_json, key, model)
                STATUS["error"] = None
                return out
            except urllib.error.HTTPError as e:
                detail = e.read().decode("utf-8", "ignore")[:300].replace("\n", " ")
                STATUS["error"] = f"HTTP {e.code} from Gemini ({model}): {detail}"
                if e.code in (429, 500, 503) and attempt < 2:
                    time.sleep(2 + 3 * attempt); continue
                if e.code == 404: break   # model name not available, try the next one
                return None
            except Exception as e:
                STATUS["error"] = f"{type(e).__name__}: {e}"
                return None
    return None

def test_connection():
    """One tiny call; returns (ok, message) for the dashboard."""
    out = llm("Reply with the single word OK.")
    return (True, "Gemini responded: " + str(out).strip()[:40]) if out else (False, STATUS["error"] or "No response from Gemini.")

def keyword_parse(text):
    t = text.lower().replace("f-150", "f150")
    act = next((a for a, p in [("entering", r"enter|arriv"), ("leaving", r"leav|exit"), ("climbing", "climb"),
        ("parked", "park(s|ed)"), ("standing", "stand|loiter|wait|linger"), ("walking", "walk")] if re.search(p, t)), "seen")
    plate = re.search(r"plate ([a-z0-9-]+)", t)
    objs = []
    for m in re.finditer(rf"(?:({COL}) )?(?:({'|'.join(MODELS)})|\b({NOUN})\b)", t):
        color, model, noun = m.groups()
        kind = MODELS.get(model) or ("person" if noun in ("man", "woman", "people") else noun)
        cat = "person" if kind == "person" else "animal" if kind == "dog" else "vehicle"
        worn = re.search(rf"in (?:a )?({COL})", t) if cat == "person" else None
        objs.append(dict(category=cat, kind=kind, color=color or (worn and worn[1]), model=model,
                         plate=plate[1] if plate and cat == "vehicle" else None, activity=act))
    return {"objects": objs, "emergency": bool(re.search(r"\b(fire|smoke|flames)\b", t))}

def parse(text):
    if text in _CACHE: return _CACHE[text], "llm"
    out = llm('Extract only what is visibly present (respect negations). Return JSON {"objects":[{"category":"person|vehicle|animal",'
        '"kind":"truck|suv|car|van|sedan|motorcycle|person|dog","color":null,"model":null,"plate":null,'
        '"activity":"entering|leaving|parked|standing|walking|climbing|seen"}],"emergency":false}. emergency means fire, smoke or injury. '
        f"Frame: {text!r}", True)
    try:
        if isinstance(out, list): out = out[0]
        objs = [{k: (str(o[k]).lower() if o.get(k) else None) for k in ("category","kind","color","model","plate","activity")} for o in out["objects"]]
        res = {"objects": objs, "emergency": bool(out.get("emergency"))}
        _CACHE[text] = res
        return res, "llm"
    except Exception:
        if out is not None: STATUS["error"] = f"Gemini replied in an unexpected format: {str(out)[:200]}"
        return keyword_parse(text), "keyword"

class Monitor:
    def __init__(self):
        self.db = sqlite3.connect(":memory:", check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.db.executescript("""
        CREATE TABLE frames(id INTEGER PRIMARY KEY, ts TEXT, zone TEXT, altitude REAL, description TEXT, engine TEXT);
        CREATE TABLE objects(frame_id INT, category TEXT, kind TEXT, color TEXT, model TEXT, plate TEXT, activity TEXT, identity TEXT);
        CREATE TABLE alerts(frame_id INT, ts TEXT, zone TEXT, severity TEXT, rule TEXT, reason TEXT, action TEXT);
        CREATE INDEX i1 ON frames(ts); CREATE INDEX i2 ON objects(kind);""")
        self.seen, self.raised = {}, set()

    def rows(self, sql, args=()):
        return [dict(r) for r in self.db.execute(sql, args)]

    def alert(self, f, key, severity, rule, reason, action):
        if key in self.raised: return
        self.raised.add(key)
        self.db.execute("INSERT INTO alerts VALUES(?,?,?,?,?,?,?)", (f[0], f[1], f[2], severity, rule, reason, action))

    def add(self, ts, zone, altitude, description):
        data, engine = parse(description)
        cur = self.db.execute("INSERT INTO frames(ts,zone,altitude,description,engine) VALUES(?,?,?,?,?)", (ts, zone, altitude, description, engine))
        f, now = (cur.lastrowid, ts, zone), datetime.fromisoformat(ts)
        if altitude < 10: self.alert(f, ("alt", ts), "WARNING", "Low altitude", f"Drone at {altitude} m (limit 10 m)", "Climb or return to dock")
        if data["emergency"]: self.alert(f, ("fire", zone), "CRITICAL", "Fire or emergency", description, "Call emergency services and verify live")
        for o in data["objects"]:
            ident = None
            if o["category"] == "vehicle":
                if o["plate"]: ident = "plate " + o["plate"]
                elif o["color"] and o["model"]: ident = f"{o['color']} {o['model']} (probable)"
            self.db.execute("INSERT INTO objects VALUES(?,?,?,?,?,?,?,?)", (f[0], *(o[k] for k in ("category","kind","color","model","plate","activity")), ident))
            if ident and o["activity"] == "entering":
                n = self.rows("SELECT COUNT(*) n FROM objects WHERE identity=? AND activity='entering'", (ident,))[0]["n"]
                if n > 1: self.alert(f, (ident, n), "INFO", "Repeat entry", f"{ident}: entry number {n}", "Check it against expected visitors")
            if o["category"] == "person":
                if zone in RESTRICTED: self.alert(f, ("zone", zone), "HIGH", "Restricted area", f"Person in {zone}", "Verify authorisation")
                key = (o["color"], zone)
                start, last = self.seen.get(key, (now, now))
                if (now - last).total_seconds() > 300: start = now
                self.seen[key] = (start, now)
                secs = (now - start).total_seconds()
                if (now.hour >= 22 or now.hour < 5) and secs >= 120:
                    self.alert(f, ("loiter", key, start), "HIGH", "Night loitering", f"Person at {zone} for {secs/60:.0f} min", "Turn on lights and notify guard")
        self.db.commit()

    def search(self, kind=None, color=None, zone=None, start=None, end=None):
        sql, args = "SELECT f.id frame,f.ts,f.zone,o.kind,o.color,o.activity,o.identity,f.description FROM frames f LEFT JOIN objects o ON o.frame_id=f.id WHERE 1=1", []
        for clause, v in [("(o.kind=? OR o.category=?)", kind), ("o.color=?", color), ("lower(f.zone)=lower(?)", zone), ("f.ts>=?", start), ("f.ts<=?", end)]:
            if v:
                sql += " AND " + clause
                args += [v] * clause.count("?")
        return self.rows(sql + " ORDER BY f.ts", args)

    def alerts(self):
        return self.rows("SELECT * FROM alerts ORDER BY ts")

    def summary(self):
        c = self.rows("SELECT category, COUNT(*) n FROM objects GROUP BY category")
        facts = (", ".join(f"{r['n']} {r['category']} sightings" for r in c) or "no objects") + f" and {len(self.alerts())} alerts"
        return llm(f"Summarise in one sentence using only this. Counts: {facts}. Alerts: {self.alerts()}") or f"The session recorded {facts}."

    def ask(self, q):
        """LLM picks a tool, code runs it on the database, LLM words the answer."""
        plan = llm(f'Pick a tool for: {q!r}. Return JSON {{"tool":"search|alerts","args":{{}}}}. search args (all optional): kind '
                   '(truck,suv,sedan,car,van,person,vehicle), color, zone, start, end ("YYYY-MM-DD HH:MM"). Data covers 2026-12-11 09:00 to 2026-12-12 00:15.', True)
        try:
            tool, args = plan["tool"], {k: v for k, v in plan.get("args", {}).items() if k in ("kind","color","zone","start","end")}
        except Exception:
            t = q.lower()
            tool = "alerts" if re.search("alert|suspicious|why", t) else "search"
            kind = re.search("truck|suv|sedan|person|people|vehicle", t)
            color = re.search(rf"\b({COL})\b", t)
            args = {"kind": kind and kind[0].replace("people", "person"), "color": color and color[0]}
        records = self.alerts() if tool == "alerts" else self.search(**args)
        entries = sum(r.get("activity") == "entering" for r in records)
        answer = llm(f"Answer only from these records, citing times. Question: {q}\nEntry count: {entries}\nRecords: {records}")
        return answer or f"{len(records)} matching records, {entries} of them entries.", tool, args, records
