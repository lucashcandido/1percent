"""Cortana · Random · Pakettracker.

Liest random/parcels.json (deine Sendungen, von Cortana gepflegt) und random/parcels-config.json (17TRACK-Schlüssel, privat),
fragt den Status bei 17TRACK ab und schreibt random/parcels-status.json. Statuswechsel (z. B. „in Zustellung“, „zugestellt“)
gehen als Push über push/queue.json. Ohne Schlüssel passiert nichts – Cortana zeigt dann nur die Links zu den Paketdiensten.

Läuft stündlich im App-Repo und sofort im Daten-Repo, wenn du ein Paket hinzufügst.
Logs enthalten nur Zahlen, keine Sendungsnummern oder Inhalte.
"""
import base64, json, os, sys, time
import requests

REPO = os.environ.get("DATA_REPO", "lucashcandido/1percent-data")
TOKEN = os.environ.get("DATA_TOKEN", "")
H = {"Authorization": "Bearer " + TOKEN, "Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28"}
API = f"https://api.github.com/repos/{REPO}/contents/"
T17 = "https://api.17track.net/track/v2.2/"

STATUS_DE = {"NotFound": "Noch keine Daten", "InfoReceived": "Angekündigt", "InTransit": "Unterwegs", "Expired": "Keine Updates mehr",
             "AvailableForPickup": "Abholbereit", "OutForDelivery": "In Zustellung", "DeliveryFailure": "Zustellung fehlgeschlagen",
             "Delivered": "Zugestellt", "Exception": "Problem"}
PUSH_ON = {"OutForDelivery": "🚚 Kommt heute", "AvailableForPickup": "📮 Abholbereit", "Delivered": "✅ Zugestellt",
           "DeliveryFailure": "⚠️ Zustellung fehlgeschlagen", "Exception": "⚠️ Problem mit Sendung"}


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


def t17(key, endpoint, items):
    r = requests.post(T17 + endpoint, headers={"17token": key, "Content-Type": "application/json"}, data=json.dumps(items), timeout=40)
    j = r.json() if r.headers.get("content-type", "").startswith("application/json") else {}
    if r.status_code == 401 or j.get("code") in (-18010002, -18010001): raise RuntimeError("17TRACK-Schlüssel ungültig")
    if not r.ok: raise RuntimeError(f"17TRACK {r.status_code}")
    return j.get("data") or {}


def parse_info(acc):
    ti = acc.get("track_info") or {}
    ls = ti.get("latest_status") or {}
    ev = []
    for p in ((ti.get("tracking") or {}).get("providers") or []):
        for e in (p.get("events") or []):
            ev.append({"t": e.get("time_iso") or e.get("time_utc") or "", "d": (e.get("description") or "").strip()[:200], "l": (e.get("location") or "").strip()[:80]})
    ev.sort(key=lambda e: e["t"], reverse=True)
    prov = (((ti.get("tracking") or {}).get("providers") or [{}])[0].get("provider") or {}).get("name", "")
    eta = ((ti.get("time_metrics") or {}).get("estimated_delivery_date") or {})
    return {"status": ls.get("status") or "NotFound", "sub": ls.get("sub_status") or "", "events": ev[:30], "provider": prov,
            "eta": (eta.get("from") or "")[:10], "eta_to": (eta.get("to") or "")[:10]}


def main():
    if not TOKEN:
        print("Secret DATA_TOKEN fehlt – Pakettracker läuft noch nicht automatisch."); return
    cfg, _ = get("random/parcels-config.json")
    key = (cfg or {}).get("key17", "")
    lst, _ = get("random/parcels.json")
    items = [x for x in ((lst or {}).get("items") or []) if x.get("nr") and not x.get("archived")]
    st, sha = get("random/parcels-status.json"); st = st or {"items": {}}
    S = st.setdefault("items", {})
    if not key:
        print("kein 17TRACK-Schlüssel – nur Links"); return
    now = int(time.time() * 1000); changes = []
    active = [x for x in items if (S.get(x["id"]) or {}).get("status") != "Delivered" or now - (S.get(x["id"]) or {}).get("t", 0) < 86400000]
    # neue Nummern bei 17TRACK anmelden (kostet je 1 Kontingent)
    new = [x for x in active if not (S.get(x["id"]) or {}).get("reg")]
    for i in range(0, len(new), 40):
        batch = new[i:i + 40]
        try:
            d = t17(key, "register", [{"number": x["nr"], **({"carrier": int(x["c17"])} if x.get("c17") else {})} for x in batch])
            ok = {a.get("number") for a in d.get("accepted") or []}
            for rj in d.get("rejected") or []:
                if (rj.get("error") or {}).get("code") == -18019901: ok.add(rj.get("number"))   # war schon angemeldet
                else: S.setdefault(next((x["id"] for x in batch if x["nr"] == rj.get("number")), "?"), {})["err"] = ((rj.get("error") or {}).get("message") or "abgelehnt")[:120]
            for x in batch:
                if x["nr"] in ok: S.setdefault(x["id"], {})["reg"] = 1
        except RuntimeError as e:
            st["err"] = str(e); put("random/parcels-status.json", st, sha, "Cortana: Pakettracker-Fehler"); print("Fehler beim Anmelden"); return
    # Status holen
    reg = [x for x in active if (S.get(x["id"]) or {}).get("reg")]
    for i in range(0, len(reg), 40):
        batch = reg[i:i + 40]
        d = t17(key, "gettrackinfo", [{"number": x["nr"]} for x in batch])
        for acc in d.get("accepted") or []:
            x = next((y for y in batch if y["nr"] == acc.get("number")), None)
            if not x: continue
            info = parse_info(acc); old = S.get(x["id"]) or {}
            if old.get("status") and info["status"] != old.get("status") and info["status"] in PUSH_ON: changes.append((x, info))
            S[x["id"]] = {**old, **info, "t": now, "err": ""}
    st["t"] = now; st["err"] = ""
    known = {x["id"] for x in ((lst or {}).get("items") or [])}
    st["items"] = {k: v for k, v in S.items() if k in known}
    put("random/parcels-status.json", st, sha, f"Cortana: Paketstatus ({len(reg)} Sendungen)")
    print(f"{len(reg)} Sendungen abgefragt, {len(changes)} Statuswechsel")
    if changes:
        q, qsha = get("push/queue.json"); q = q or []
        for x, info in changes:
            ev = (info["events"] or [{}])[0]
            q.append({"id": f"parcel:{x['id']}:{info['status']}", "kind": "parcel", "title": f"{PUSH_ON[info['status']]}: {x.get('label') or 'Paket'}",
                      "body": (ev.get("d") or STATUS_DE.get(info["status"], ""))[:140], "url": "?v=parcels"})
        put("push/queue.json", q, qsha, "Cortana: Paket-Benachrichtigung")


if __name__ == "__main__":
    try: main()
    except requests.HTTPError as e:
        print("GitHub-Fehler", e.response.status_code); sys.exit(1)
    except RuntimeError as e:
        print("Fehler:", str(e)[:80]); sys.exit(0)
