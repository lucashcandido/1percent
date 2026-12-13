"""Cortana – Push-Erinnerungen. Läuft alle 15 Minuten als GitHub Action im (öffentlichen) App-Repo und liest
die Daten aus dem privaten Daten-Repo (Secret DATA_TOKEN). Logs enthalten bewusst keine persönlichen Inhalte."""
import base64, json, os, sys, datetime as dt
from zoneinfo import ZoneInfo
import requests

REPO = os.environ.get("DATA_REPO", "lucashcandido/1percent-data")
TOKEN = os.environ.get("DATA_TOKEN", "")
APP = "https://lucashcandido.github.io/1percent/"
TZ = ZoneInfo("Europe/Berlin")
H = {"Authorization": "Bearer " + TOKEN, "Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28"}
API = f"https://api.github.com/repos/{REPO}/contents/"

def get(path):
    r = requests.get(API + path, headers=H, timeout=20)
    if r.status_code == 404: return None, None
    r.raise_for_status(); j = r.json()
    raw = base64.b64decode(j["content"]) if j.get("content") else requests.get(j["download_url"], headers=H, timeout=20).content
    return json.loads(raw), j["sha"]

def put(path, obj, sha, msg):
    body = {"message": msg, "content": base64.b64encode((json.dumps(obj, ensure_ascii=False, indent=1) + "\n").encode()).decode()}
    if sha: body["sha"] = sha
    r = requests.put(API + path, headers=H, json=body, timeout=20); r.raise_for_status()

def vapid():
    v, _ = get("push/vapid.json")
    if v: return v
    from cryptography.hazmat.primitives.asymmetric import ec
    from cryptography.hazmat.primitives import serialization
    k = ec.generate_private_key(ec.SECP256R1())
    pem = k.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()).decode()
    pub = k.public_key().public_bytes(serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint)
    v = {"public": base64.urlsafe_b64encode(pub).decode().rstrip("="), "private_pem": pem}
    put("push/vapid.json", v, None, "Cortana: Push-Schlüssel erzeugt")
    print("VAPID-Schlüssel erzeugt"); return v

def main():
    v = vapid()
    subs, subs_sha = get("push/subs.json"); subs = subs or []
    if not subs: print("keine Geräte angemeldet"); return
    now = dt.datetime.now(TZ); today = now.date().isoformat(); hm = now.strftime("%H:%M")
    st, st_sha = get("push/state.json"); st = st or {"sent": {}}
    sent = st.setdefault("sent", {})
    settings, _ = get("data/settings.json"); settings = settings or {}
    pref = {"events": 1, "todos": 1, "due": 1, "morning": "07:30", "review": 1, "budget": 1, **(settings.get("push") or {})}
    td, _ = get("data/todos.json"); items = (td or {}).get("todo", [])
    out = []
    def add(key, title, body, url="", tag=None):
        if key in sent: return
        sent[key] = int(now.timestamp()); out.append({"title": title, "body": body, "url": APP + url, "tag": tag or key})
    def mins(date, time):
        t = dt.datetime.fromisoformat(f"{date}T{time}").replace(tzinfo=TZ); return (t - now).total_seconds() / 60
    # Termine kurz vorher
    if pref.get("events"):
        for x in items:
            if x.get("src") == "gcal" and x.get("date") == today and x.get("time") and not x.get("done"):
                m = mins(today, x["time"])
                if 0 < m <= 40: add(f"ev:{x['id']}:{today}", "📅 " + x["text"], f"in {round(m)} Min · {x['time']} Uhr" + (f" · {x['cal']}" if x.get("cal") else ""), "?v=todo")
    # ToDos mit Uhrzeit
    if pref.get("todos"):
        for x in items:
            if not x.get("kind") and x.get("src") != "gcal" and x.get("time") and not x.get("done") and x.get("date") == today:
                m = mins(today, x["time"])
                if -25 <= m <= 5: add(f"td:{x['id']}:{today}", "⏰ " + x["text"], f"{x['time']} Uhr", "?v=todo")
    open_cards = [x for x in items if x.get("kind") in ("uni", "pcard") and x.get("col") != "fertig" and x.get("due")]
    tomorrow = (now.date() + dt.timedelta(days=1)).isoformat()
    # Morgen-Überblick
    mt = pref.get("morning") or ""
    if mt and hm >= mt and hm < f"{min(23, int(mt[:2]) + 3):02d}{mt[2:]}":
        ev = sorted([x for x in items if x.get("src") == "gcal" and x.get("date") == today and not x.get("done")], key=lambda x: x.get("time") or "")
        tds = [x for x in items if not x.get("kind") and x.get("src") != "gcal" and not x.get("done") and x.get("date") == today]
        late = [x for x in items if not x.get("kind") and x.get("src") != "gcal" and not x.get("done") and x.get("date", "9") < today]
        due = [x for x in open_cards if x["due"] <= tomorrow]
        parts = []
        parts.append(f"{len(ev)} Termin{'e' if len(ev) != 1 else ''}" + (f" (erster {ev[0].get('time') or 'ganztags'}: {ev[0]['text']})" if ev else ""))
        parts.append(f"{len(tds)} ToDo{'s' if len(tds) != 1 else ''}" + (f", {len(late)} älter" if late else ""))
        if due: parts.append(f"{len(due)} fällig bis morgen")
        add(f"m:{today}", "☀️ Dein Tag", " · ".join(parts), "?v=brief")
    # Fälligkeiten am Abend
    if pref.get("due") and hm >= "18:00":
        due = [x for x in open_cards if x["due"] == tomorrow]; late = [x for x in open_cards if x["due"] < today]
        if due or late:
            body = ("Morgen: " + ", ".join(x["text"] for x in due[:3]) + (" …" if len(due) > 3 else "")) if due else ""
            if late: body += (" · " if body else "") + f"{len(late)} überfällig"
            add(f"d:{today}", "📚 Fällig", body, "?v=uni")
    # Wochenrückblick sonntags
    if pref.get("review") and now.weekday() == 6 and hm >= "19:00":
        add(f"r:{today}", "🗓 Dein Wochenrückblick", "Was du geschafft hast und was nächste Woche ansteht", "?v=review")
    # Warteschlange aus der App (z. B. Budget-Warnungen)
    q, q_sha = get("push/queue.json")
    if q:
        for x in q:
            if x.get("kind") == "budget" and not pref.get("budget"): continue
            add("q:" + x["id"], x.get("title", "Cortana"), x.get("body", ""), x.get("url", ""))
        put("push/queue.json", [], q_sha, "Cortana: Push-Warteschlange geleert")
    if not out: print("nichts zu senden"); return
    from pywebpush import webpush, WebPushException
    from py_vapid import Vapid02
    key = Vapid02.from_pem(v["private_pem"].encode())
    dead = set(); ok = 0
    for sub in subs:
        for n in out:
            try:
                webpush(subscription_info={"endpoint": sub["endpoint"], "keys": sub["keys"]}, data=json.dumps(n, ensure_ascii=False),
                        vapid_private_key=key, vapid_claims={"sub": "mailto:cortana@example.com"}, ttl=3600)
                ok += 1
            except WebPushException as e:
                code = e.response.status_code if e.response is not None else 0
                if code in (404, 410): dead.add(sub["endpoint"])
                print("Push-Fehler", code)
    print(f"{len(out)} Nachricht(en), {ok} zugestellt")
    cutoff = now.timestamp() - 14 * 86400
    st["sent"] = {k: t for k, t in sent.items() if t > cutoff}
    put("push/state.json", st, st_sha, "Cortana: Push gesendet")
    if dead:
        subs2, sha2 = get("push/subs.json")
        put("push/subs.json", [s for s in (subs2 or []) if s["endpoint"] not in dead], sha2, "Cortana: abgemeldete Geräte entfernt")

if __name__ == "__main__":
    if not TOKEN: print("Secret DATA_TOKEN fehlt – Erinnerungen sind noch nicht eingerichtet."); sys.exit(0)
    try: main()
    except requests.HTTPError as e: print("GitHub-Fehler", e.response.status_code); sys.exit(1)
