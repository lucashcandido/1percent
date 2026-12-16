"""Cortana · Random · Pakettracker.

Liest random/parcels.json (deine Sendungen, von Cortana gepflegt) und random/parcels-config.json (Schlüssel, privat),
fragt den Status über die offizielle DHL-Schnittstelle „Shipment Tracking – Unified“ ab (DHL, Deutsche Post, DHL Express;
kostenlos, 250 Abfragen/Tag, höchstens 1 Abfrage alle 5 Sekunden) und schreibt random/parcels-status.json.
Andere Paketdienste (Hermes, DPD, GLS, UPS) haben keine offene Schnittstelle – dort bleibt es beim Link. Statuswechsel (z. B. „in Zustellung“, „zugestellt“)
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

STATUS_DE = {"NotFound": "Noch keine Daten", "InfoReceived": "Angekündigt", "InTransit": "Unterwegs", "Expired": "Keine Updates mehr",
             "AvailableForPickup": "Abholbereit", "OutForDelivery": "In Zustellung", "DeliveryFailure": "Zustellung fehlgeschlagen",
             "Delivered": "Zugestellt", "Exception": "Problem"}
PUSH_ON = {"OutForDelivery": "🚚 Kommt heute", "AvailableForPickup": "📮 Abholbereit", "Delivered": "✅ Zugestellt",
           "DeliveryFailure": "⚠️ Zustellung fehlgeschlagen", "Exception": "⚠️ Problem mit Sendung"}


DHL = "https://api-eu.dhl.com/track/shipments"
DHL_STATUS = {"pre-transit": "InfoReceived", "transit": "InTransit", "delivered": "Delivered", "failure": "DeliveryFailure", "unknown": "NotFound"}


def dhl_info(key, nr):
    r = requests.get(DHL, params={"trackingNumber": nr, "language": "de"}, headers={"DHL-API-Key": key, "Accept": "application/json"}, timeout=30)
    if r.status_code in (401, 403): raise RuntimeError("DHL-Schlüssel ungültig oder (noch) nicht freigeschaltet")
    if r.status_code == 404: return {"status": "NotFound", "events": [], "provider": "DHL"}
    if r.status_code == 429: raise RuntimeError("DHL-Tageskontingent aufgebraucht")
    r.raise_for_status()
    sh = (r.json().get("shipments") or [{}])[0]
    def ev(e):
        loc = ((e.get("location") or {}).get("address") or {}).get("addressLocality", "")
        return {"t": e.get("timestamp", ""), "d": (e.get("description") or e.get("status") or "").strip()[:200], "l": (loc or "").strip()[:80], "c": e.get("statusCode", "")}
    events = [ev(e) for e in (sh.get("events") or [])]
    st = sh.get("status") or {}
    status = DHL_STATUS.get(st.get("statusCode", ""), "InTransit" if events else "NotFound")
    text = " ".join([st.get("status") or "", st.get("description") or ""]).lower()
    if status == "InTransit" and ("zustellfahrzeug" in text or "zustellung" in text and "heute" in text or "out for delivery" in text): status = "OutForDelivery"
    if status in ("InTransit", "DeliveryFailure") and any(w in text for w in ("abholbereit", "packstation", "filiale", "postfiliale", "ready for pickup", "zur abholung")): status = "AvailableForPickup"
    if not events and st.get("timestamp"): events = [ev(st)]
    eta = sh.get("estimatedTimeOfDelivery") or (sh.get("estimatedDeliveryTimeFrame") or {}).get("estimatedFrom") or ""
    return {"status": status, "sub": st.get("statusCode", ""), "events": sorted(events, key=lambda e: e["t"], reverse=True)[:30],
            "provider": "DHL " + (sh.get("service") or "").replace("parcel-de", "Paket").replace("post-de", "Brief").replace("express", "Express"), "eta": eta[:10]}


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


def main():
    if not TOKEN:
        print("Secret DATA_TOKEN fehlt – Pakettracker läuft noch nicht automatisch."); return
    cfg, _ = get("random/parcels-config.json")
    key = (cfg or {}).get("dhl", "")
    lst, _ = get("random/parcels.json")
    items = [x for x in ((lst or {}).get("items") or []) if x.get("nr") and not x.get("archived")]
    st, sha = get("random/parcels-status.json"); st = st or {"items": {}}
    S = st.setdefault("items", {})
    if not key:
        print("kein DHL-Schlüssel – nur Links"); return
    now = int(time.time() * 1000); changes = []; n = 0
    # nur DHL/Post bzw. Nummern ohne erkannten Dienst; zugestellte noch 24 h nachführen
    todo = [x for x in items if x.get("carrier") in ("dhl", "post", "", None)
            and not ((S.get(x["id"]) or {}).get("status") == "Delivered" and now - (S.get(x["id"]) or {}).get("t", 0) > 86400000)]
    st["err"] = ""
    for x in todo[:40]:
        if n: time.sleep(5.5)   # DHL erlaubt höchstens 1 Abfrage alle 5 Sekunden
        n += 1
        try:
            info = dhl_info(key, x["nr"])
        except RuntimeError as e:
            st["err"] = str(e); break
        except requests.RequestException as e:
            S.setdefault(x["id"], {})["err"] = "DHL nicht erreichbar"; continue
        old = S.get(x["id"]) or {}
        if old.get("status") and info["status"] != old.get("status") and info["status"] in PUSH_ON: changes.append((x, info))
        if not old.get("status") and info["status"] in ("OutForDelivery", "AvailableForPickup"): changes.append((x, info))
        S[x["id"]] = {**old, **info, "t": now, "err": ""}
    st["t"] = now
    # DHL-Bedingungen: Inhalte nur vorübergehend speichern → Statusdaten von erledigten Paketen sofort,
    # von zugestellten nach 7 Tagen wieder löschen
    live = {x["id"] for x in ((lst or {}).get("items") or []) if not x.get("archived")}
    st["items"] = {k: v for k, v in S.items() if k in live and not (v.get("status") == "Delivered" and now - v.get("t", now) > 7 * 86400000)}
    put("random/parcels-status.json", st, sha, f"Cortana: Paketstatus ({n} Sendungen)")
    print(f"{n} Sendungen abgefragt, {len(changes)} Statuswechsel" + (" – Fehler" if st["err"] else ""))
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
