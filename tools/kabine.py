"""Cortana · Random · Kabinenbuchung (Bibliothek MIN-Forum, Uni Hamburg).

Gleiche Logik wie die Kabinen-App: Verfügbarkeit über tt.uni-hamburg.de lesen und Slots mit deinen Daten buchen –
genau so, wie es das Formular im Browser tut. Läuft nur, wenn du in Cortana etwas anfragst (kein Dauer-Abfragen).

Eingabe:  random/kabine-request.json  {id, t, action: "week"|"book", date, book: [{cal, slot, date, start, end}]}
Daten:    random/kabine-config.json   {firstname, lastname, email, library}   (privat)
Ausgabe:  random/kabine.json          {t, weeks: {montag: {cal: [slots]}}, last: {id, results}, bookings: [...]}
Logs enthalten nur Zahlen.
"""
import base64, datetime as dt, json, os, re, sys, time
import requests

REPO = os.environ.get("DATA_REPO", "lucashcandido/1percent-data")
TOKEN = os.environ.get("DATA_TOKEN", "")
H = {"Authorization": "Bearer " + TOKEN, "Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28"}
API = f"https://api.github.com/repos/{REPO}/contents/"
BASE = "https://tt.uni-hamburg.de/de/reservations"
UH = {"User-Agent": "Mozilla/5.0 (Macintosh) Cortana-Kabinenbuchung", "X-Requested-With": "XMLHttpRequest",
      "Accept": "text/javascript, application/javascript, */*; q=0.01", "Referer": "https://www.min.uni-hamburg.de/"}

CABINS = {537: "06-142", 538: "06-144.1", 539: "06-144.2", 540: "06-146", 541: "06-148.1", 542: "06-148.2", 543: "06-156", 544: "06-158.1",
          545: "06-158.2", 546: "06-160.1", 547: "06-160.2", 548: "06-162.1", 549: "06-162.2", 550: "06-164.1", 551: "06-164.2", 552: "06-166"}
GROUPS = {522: "01-127", 119: "02-154", 527: "02-156", 528: "02-158", 118: "03-154", 529: "03-158.2", 145: "04-154", 530: "05-154", 531: "06-154"}


def get(path):
    r = requests.get(API + path, headers=H, timeout=20)
    if r.status_code == 404: return None, None
    r.raise_for_status(); j = r.json()
    return json.loads(base64.b64decode(j["content"])), j["sha"]


def put(path, obj, sha, msg):
    body = {"message": msg, "content": base64.b64encode((json.dumps(obj, ensure_ascii=False, separators=(",", ":")) + "\n").encode()).decode()}
    if sha: body["sha"] = sha
    r = requests.put(API + path, headers=H, json=body, timeout=30)
    if r.status_code in (409, 422):
        _, sha2 = get(path); body["sha"] = sha2; r = requests.put(API + path, headers=H, json=body, timeout=30)
    r.raise_for_status()


def unwrap(js):
    m = re.search(r'innerHTML\s*=\s*"', js)
    if not m: return js
    end = js.find('";\n', m.end())
    raw = js[m.end(): end if end >= 0 else None]
    return re.sub(r"\\(.)", lambda x: "\n" if x.group(1) == "n" else x.group(1), raw)


def uni(sess, path, params):
    r = sess.get(BASE + path, params=params, headers=UH, timeout=25)
    r.raise_for_status()
    return unwrap(r.text)


def slots(html):
    out = []
    for tag in re.findall(r'<button[^>]*name="slot_id"[^>]*>', html):
        sid = re.search(r'value="(\d+)"', tag); l = re.search(r"(\d\d)\.(\d\d)\.(\d{4}) (\d\d:\d\d) bis (\d\d:\d\d)", tag)
        if sid and l: out.append({"id": sid.group(1), "date": f"{l.group(3)}-{l.group(2)}-{l.group(1)}", "start": l.group(4), "end": l.group(5), "free": not re.search(r"\sdisabled", tag)})
    return out


def calendar(sess, cal, monday):
    return slots(uni(sess, "/", {"calendar_group_id": 71, "fixated_calendar_group": cal, "calendar_id": cal, "date": monday}))


def week(sess, monday, cals):
    w = {}
    for i, c in enumerate(cals):
        if i: time.sleep(0.4)   # behutsam: nacheinander, kurze Pause
        try: w[str(c)] = calendar(sess, c, monday)
        except requests.RequestException: pass
    return w


def book(sess, cfg, cal, slot):
    form = uni(sess, "/new", {"tenant_id": "", "slot_id": slot["slot"], "calendar_id": cal, "calendar_group_id": 71, "fixated_calendar_group": cal,
                               "style": "select_date", "last_action": "new_reservation", "box_id": "", "date": slot["date"]})
    cm = re.search(r'<input value="([^"]+)"[^>]*name="reservation\[checksum\]"', form)
    if not cm: raise RuntimeError("Slot ist nicht mehr buchbar.")
    # das Formular der Bibliothek dekodiert die Prüfsumme im Browser zweimal aus Base64 – genau das passiert hier auch
    checksum = base64.b64decode(base64.b64decode(re.sub(r"\s", "", cm.group(1)))).decode()
    resp = uni(sess, "/create", {"last_action": "create_reservation", "style": "select_date", "box_id": "", "reservation[checksum]": checksum,
                                 "reservation[firstname]": cfg["firstname"], "reservation[lastname]": cfg["lastname"], "reservation[email]": cfg["email"],
                                 "reservation[library_card_number]": cfg["library"], "reservation[agree_to_gdpr]": "1", "reservation[agree_to_emails]": "true",
                                 "reservation[slot_id]": slot["slot"], "commit": "reservieren"})
    if 'id="uhht_reservation_form"' in resp:
        errs = [e.strip() for e in re.findall(r'class="uhht_form_error"[^>]*>([^<]+)<', resp) if e.strip()]
        raise RuntimeError(" ".join(errs) or "Das Buchungssystem hat die Anfrage abgelehnt.")
    mon = monday_of(slot["date"])
    now = next((s for s in calendar(sess, cal, mon) if s["id"] == str(slot["slot"])), None)
    if now and now["free"]: raise RuntimeError("Buchung nicht bestätigt – der Slot ist weiterhin frei.")
    return True


def monday_of(d):
    x = dt.date.fromisoformat(d); return (x - dt.timedelta(days=x.weekday())).isoformat()


def main():
    if not TOKEN: print("DATA_TOKEN fehlt"); return
    req, rsha = get("random/kabine-request.json")
    if not req or req.get("done"): print("keine offene Anfrage"); return
    data, dsha = get("random/kabine.json"); data = data or {"weeks": {}, "bookings": []}
    sess = requests.Session(); today = dt.date.today().isoformat(); this_mon = monday_of(today)
    results = []
    if req.get("action") == "book":
        cfg, _ = get("random/kabine-config.json")
        if not cfg or not all(cfg.get(k) for k in ("firstname", "lastname", "email", "library")):
            results.append({"ok": 0, "err": "Deine Daten fehlen – in Cortana unter Kabinen → ⚙ eintragen."})
        else:
            for i, b in enumerate((req.get("book") or [])[:12]):
                if i: time.sleep(1)
                cal = int(b["cal"]); room = CABINS.get(cal) or ("Gruppenraum " + GROUPS.get(cal, str(cal)))
                try:
                    book(sess, cfg, cal, b)
                    results.append({"ok": 1, **b, "room": room})
                    data.setdefault("bookings", []).append({"date": b["date"], "start": b["start"], "end": b["end"], "room": room, "cal": cal, "slot": str(b["slot"]), "t": int(time.time() * 1000)})
                except (RuntimeError, requests.RequestException) as e:
                    results.append({"ok": 0, **b, "room": room, "err": str(e)[:200]})
        mons = sorted({monday_of(b["date"]) for b in (req.get("book") or [])})
    else:
        mons = [monday_of(req.get("date") or today)]
    for mon in mons:   # Verfügbarkeit der betroffenen Woche neu laden
        data.setdefault("weeks", {})[mon] = {"t": int(time.time() * 1000), "cals": week(sess, mon, list(CABINS) + list(GROUPS))}
    data["weeks"] = {k: v for k, v in data.get("weeks", {}).items() if k >= this_mon}
    data["bookings"] = [b for b in data.get("bookings", []) if b["date"] >= (dt.date.today() - dt.timedelta(days=14)).isoformat()]
    data["last"] = {"id": req.get("id"), "action": req.get("action"), "results": results, "t": int(time.time() * 1000)}
    data["t"] = int(time.time() * 1000)
    put("random/kabine.json", data, dsha, "Cortana: Kabinen " + ("gebucht" if req.get("action") == "book" else "aktualisiert"))
    put("random/kabine-request.json", {"id": req.get("id"), "done": int(time.time() * 1000)}, rsha, "Cortana: Kabinen-Anfrage erledigt")
    print(f"{req.get('action')}: {sum(r['ok'] for r in results)}/{len(results)} gebucht, {len(mons)} Woche(n) geladen")


if __name__ == "__main__":
    try: main()
    except requests.HTTPError as e:
        print("Fehler", e.response.status_code); sys.exit(1)
