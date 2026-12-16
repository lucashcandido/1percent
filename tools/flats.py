"""Cortana · Random · Wohnungssuche.

Läuft stündlich als GitHub Action im (öffentlichen) App-Repo, liest das Suchprofil aus dem privaten Daten-Repo
(random/flats-profile.json), fragt mehrere Portale ab und schreibt die Treffer nach random/flats.json.
Neue Treffer, die zum gespeicherten Filter passen, gehen als Push über push/queue.json.

Fair bleiben: nur die ersten Ergebnisseiten, ein normaler Browser-Abruf pro Seite, kurze Pausen.
Portale mit Bot-Schutz (z. B. ImmobilienScout24) werden NICHT umgangen, sondern übersprungen.
Logs enthalten nur Zahlen – keine Adressen, Titel oder Suchkriterien.
"""
import base64, json, os, re, sys, time, random
from urllib.parse import urljoin
import requests
from bs4 import BeautifulSoup

REPO = os.environ.get("DATA_REPO", "lucashcandido/1percent-data")
TOKEN = os.environ.get("DATA_TOKEN", "")
H = {"Authorization": "Bearer " + TOKEN, "Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28"}
API = f"https://api.github.com/repos/{REPO}/contents/"
UA = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.0 Safari/605.1.15",
      "Accept-Language": "de-DE,de;q=0.9", "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8"}
KEEP_DAYS = 21

DEFAULT_PROFILE = {
    "city": "Hamburg",
    "portals": {
        "immowelt": {"on": 1, "url": "https://www.immowelt.de/suche/mieten/wohnung/hamburg/hamburg-20095/ad08de1113"},
        "kleinanzeigen": {"on": 1, "url": "https://www.kleinanzeigen.de/s-wohnung-mieten/hamburg/c203l9409"},
        "wggesucht": {"on": 1, "url": "https://www.wg-gesucht.de/wohnungen-in-Hamburg.55.2.1.0.html"},
        "ohnemakler": {"on": 1, "url": "https://www.ohne-makler.net/immobilien/wohnung-mieten/hamburg/hamburg/"},
    },
    "pages": 2,
    "filter": {},
    "push": 1,
}


# ---------- GitHub ----------
def get(path):
    r = requests.get(API + path, headers=H, timeout=20)
    if r.status_code == 404: return None, None
    r.raise_for_status(); j = r.json()
    raw = base64.b64decode(j["content"]) if j.get("content") else requests.get(j["download_url"], headers=H, timeout=30).content
    return json.loads(raw), j["sha"]


def put(path, obj, sha, msg):
    body = {"message": msg, "content": base64.b64encode((json.dumps(obj, ensure_ascii=False, separators=(",", ":")) + "\n").encode()).decode()}
    if sha: body["sha"] = sha
    r = requests.put(API + path, headers=H, json=body, timeout=30)
    if r.status_code in (409, 422):
        _, sha2 = get(path); body["sha"] = sha2; r = requests.put(API + path, headers=H, json=body, timeout=30)
    r.raise_for_status()


# ---------- Hilfen ----------
def num(s):
    """'1.234,5' → 1234.5 ; '2.199' → 2199"""
    if s is None: return None
    s = str(s).strip().replace(" ", "").replace(" ", "")
    m = re.search(r"\d[\d.]*(?:,\d+)?", s)
    if not m: return None
    t = m.group(0)
    if "," in t: t = t.replace(".", "").replace(",", ".")
    elif re.fullmatch(r"\d{1,3}(\.\d{3})+", t): t = t.replace(".", "")
    try: return float(t)
    except ValueError: return None


def clean(s):
    return re.sub(r"\s+", " ", s or "").strip()


def page_url(url, n, portal):
    if n == 1: return url
    if portal == "immowelt": return None  # Immowelt blättert nur im Browser (und sortiert nicht nach Datum) – nur Seite 1
    if portal == "kleinanzeigen":
        return re.sub(r"/(c\d+l\d+)", rf"/seite:{n}/\1", url, count=1) if "/seite:" not in url else re.sub(r"/seite:\d+/", f"/seite:{n}/", url)
    if portal == "wggesucht":
        return re.sub(r"\.(\d+)\.html", lambda m: f".{n - 1}.html", url, count=1)
    if portal == "ohnemakler": return url + ("&" if "?" in url else "?") + f"page={n}"
    return None


class Blocked(Exception): pass


def fetch(url):
    for i in range(2):  # ein zweiter Versuch bei Verbindungsfehlern
        try:
            r = requests.get(url, headers=UA, timeout=(10, 30)); break
        except (requests.ConnectionError, requests.Timeout):
            if i: raise
            time.sleep(5)
    title = (re.search(r"<title[^>]*>(.*?)</title>", r.text[:20000], re.S | re.I) or [None, ""])[1].lower()
    if r.status_code in (401, 403, 429) or any(w in title for w in ("roboter", "bot check", "captcha", "access denied", "zugriff verweigert", "just a moment")):
        raise Blocked(str(r.status_code))
    r.raise_for_status()
    return r.text


# ---------- Portale ----------
def p_immowelt(html, base):
    s = BeautifulSoup(html, "lxml"); out = []
    for c in s.select('[data-testid="serp-core-classified-card-testid"]'):
        a = c.select_one('a[data-testid="card-mfe-covering-link-testid"]')
        if not a: continue
        strs = [clean(x) for x in c.stripped_strings if clean(x)]
        cid = (c.get("id") or "").replace("classified-card-", "") or a["href"].rstrip("/").split("/")[-1]
        price = ptype = None
        for i, x in enumerate(strs):
            if re.fullmatch(r"[\d.]+(,\d+)? ?€", x):
                price = num(x); nx = strs[i + 1].lower() if i + 1 < len(strs) else ""
                ptype = "kalt" if "kalt" in nx else "warm" if "warm" in nx or "gesamt" in nx else "?"; break
        facts = next((x for x in strs if "Zimmer" in x or "m²" in x), "")
        rooms = num((re.search(r"([\d,]+)\s*Zimmer", facts) or [None, None])[1])
        size = num((re.search(r"([\d.,]+)\s*m²", facts) or [None, None])[1])
        addr = next((x for x in strs if re.search(r"\(\d{5}\)\s*$", x)), "")
        plz = (re.search(r"\((\d{5})\)", addr) or [None, ""])[1]
        parts = [p.strip() for p in re.sub(r"\s*\(\d{5}\)\s*$", "", addr).split(",")]
        district = parts[-2] if len(parts) >= 2 else ""
        street = parts[0] if len(parts) >= 3 else ""
        desc = max((x for x in strs if len(x) > 60), key=len, default="")
        img = c.find("img", src=re.compile(r"^https://")); avail = (re.search(r"frei ab ([^,]+)", a.get("title", "")) or [None, ""])[1]
        title = f"{('%g' % rooms).replace('.', ',') + ' Zi., ' if rooms else ''}{('%g' % size).replace('.', ',') + ' m²' if size else 'Wohnung'}{' · ' + district if district else ''}"
        out.append(dict(id="iw:" + cid, src="immowelt", url=a["href"], title=title, desc=desc[:300], price=price, ptype=ptype,
                        rooms=rooms, size=size, district=district, plz=plz, street=street, img=img["src"] if img else "", avail=avail.strip()))
    return out


def p_kleinanzeigen(html, base):
    s = BeautifulSoup(html, "lxml"); out = []
    for a in s.select("article[data-adid]"):
        strs = [clean(x) for x in a.stripped_strings if clean(x) and not x.strip().startswith("{")]
        h = a.find(["h2", "h3"]); title = clean(h.get_text(" ")) if h else ""
        loc = next((x for x in strs if re.match(r"^\d{5} ", x)), "")
        plz = loc[:5]; district = clean(re.sub(r"^\d{5}\s*", "", loc)); district = clean(re.sub(r"^Hamburg[\s-]*", "", district)) or district
        facts = next((x for x in strs if "m²" in x or "Zi." in x), "")
        price_s = next((x for x in strs if re.fullmatch(r"([\d.]+ €)( VB)?|VB", x)), "")
        img = a.find("img")
        desc = next((x for x in strs if len(x) > 60 and x != title), "")
        out.append(dict(id="ka:" + a["data-adid"], src="kleinanzeigen", url=urljoin("https://www.kleinanzeigen.de", a.get("data-href") or ""),
                        title=title, desc=desc[:300], price=num(price_s) if "€" in price_s else None, ptype="?",
                        rooms=num((re.search(r"([\d,]+)\s*Zi\.", facts) or [None, None])[1]),
                        size=num((re.search(r"([\d.,]+)\s*m²", facts) or [None, None])[1]),
                        district=district, plz=plz, street="", img=(img.get("src") or img.get("data-src") or "") if img else "",
                        top=1 if "TOP" in strs[:3] else 0, private=1 if "Von Privat" in strs else 0))
    return out


def p_wggesucht(html, base):
    s = BeautifulSoup(html, "lxml"); out = []
    for c in s.select(".offer_list_item[data-id]"):
        did = c["data-id"]
        m = re.search(r'href="([^"]*\.' + re.escape(did) + r'\.html)"', html)
        if not m: continue
        strs = [clean(x) for x in c.stripped_strings if clean(x)]
        img = c.find("img", title=True)
        title = clean(re.sub(r"^Anzeige ansehen:\s*", "", img["title"])) if img else ""
        price = num(next((x for x in strs if re.fullmatch(r"\d+ €", x)), None))
        size = num(next((x for x in strs if re.fullmatch(r"\d+ m²", x)), None))
        rooms = num((re.search(r"([\d,]+)-Zimmer", " ".join(strs)) or [None, None])[1])
        try: i = strs.index("map"); district = strs[i + 2] if i + 2 < len(strs) and strs[i + 2] != "location_on" else ""
        except ValueError: district = ""
        try: j = strs.index("location_on"); street = strs[j + 1]
        except ValueError: street = ""
        dates = re.findall(r"\d{2}\.\d{2}\.\d{4}", " ".join(strs))
        im = c.find("img", attrs={"data-src": True})
        out.append(dict(id="wg:" + did, src="wggesucht", url=urljoin("https://www.wg-gesucht.de/", m.group(1)), title=title, desc="",
                        price=price, ptype="warm", rooms=rooms, size=size, district=district, plz="", street=street,
                        img=im["data-src"] if im else "", avail=dates[0] if dates else "", until=dates[1] if len(dates) > 1 else "",
                        private=1 if "Privat" in strs else 0))
    return out


def p_ohnemakler(html, base):
    s = BeautifulSoup(html, "lxml"); out = []; seen = set()
    for a in s.select('a[href*="/immobilie/"]'):
        href = a["href"]
        m = re.match(r"^/immobilie/([a-z0-9]+)/?$", href)
        if not m or m.group(1) in seen: continue
        seen.add(m.group(1))
        h = a.find(["h3", "h4"]); title = clean(h.get_text(" ")) if h else ""
        strs = [clean(x) for x in a.stripped_strings if clean(x)]
        price = num(next((x for x in strs if re.fullmatch(r"[\d.]+(,\d+)? ?€", x)), None))
        loc = next((x for x in strs if re.match(r"^\d{5} ", x)), "")
        district = (re.search(r"\(([^)]+)\)", loc) or [None, ""])[1]
        size = num(next((x for x in strs if re.fullmatch(r"[\d.,]+ ?m²", x)), None))
        rooms = None
        if loc in strs:
            k = strs.index(loc)
            if k + 1 < len(strs) and re.fullmatch(r"\d+(,\d)?", strs[k + 1]): rooms = num(strs[k + 1])
        img = a.find("img")
        out.append(dict(id="om:" + m.group(1), src="ohnemakler", url=urljoin("https://www.ohne-makler.net", href), title=title, desc="",
                        price=price, ptype="?", rooms=rooms, size=size, district=district, plz=loc[:5], street="",
                        img=(img.get("src") or img.get("data-src") or "") if img else "", private=1))
    return out


# ---------- ImmoScout über die Suchauftrags-Mails (eigenes Lese-Skript im Google-Konto, das die Mails bekommt) ----------
def p_immoscout_mail(html, date_ms):
    """Inserate aus einer ImmoScout-Suchauftragsmail. Erkennung über Links zu /expose/<id> (auch in Weiterleitungs-Links)."""
    from urllib.parse import unquote
    s = BeautifulSoup(html, "lxml"); groups = {}
    for a in s.find_all("a", href=True):
        m = re.search(r"expose(?:/|%2F)(\d{6,})", unquote(unquote(a["href"])))
        if m: groups.setdefault(m.group(1), []).append(a)
    out = []
    for eid, links in groups.items():
        # kleinsten Block finden, der nur dieses Inserat enthält
        box = links[0]
        while box.parent is not None and box.parent.name not in ("body", "html", "[document]"):
            other = [x for x in box.parent.find_all("a", href=True) if (re.search(r"expose(?:/|%2F)(\d{6,})", unquote(unquote(x["href"]))) or [None, eid])[1] != eid]
            if other: break
            box = box.parent
        strs = [clean(x) for x in box.stripped_strings if clean(x)]
        texts = [clean(a.get_text(" ")) for a in links]
        loc = next((t for t in texts if re.fullmatch(r"[^,]{2,60}, [^,]{2,40}", t)), "") or next((x for x in strs if re.fullmatch(r"[^,€]{2,60}, [^,€]{2,40}", x)), "")
        cand = [t for t in texts if t and t != loc and "einschätzen" not in t.lower() and len(t) > 3]
        title = max(cand, key=len, default="") or next((x for x in strs if len(x) > 25 and "€" not in x), "")
        # ImmoScout nennt in den Mails eine Spanne (±5 % um die Miete) – Mitte = tatsächliche Miete
        rng = next((re.search(r"(\d[\d.]*)\s*[–-]\s*(\d[\d.]*)\s*€", x) for x in strs if re.search(r"(\d[\d.]*)\s*[–-]\s*(\d[\d.]*)\s*€", x)), None)
        if rng:
            lo, hi = num(rng.group(1)), num(rng.group(2)); price = round((lo + hi) / 2) if lo and hi else (lo or hi); prange = f"{rng.group(1)}–{rng.group(2)} €"
        else:
            ps = next((x for x in strs if re.search(r"\d[\d.]*(,\d+)?\s*€", x)), ""); price = num(re.search(r"\d[\d.]*(,\d+)?\s*€", ps).group(0)) if ps else None; prange = ""
        size_s = next((x for x in strs if re.fullmatch(r"\d[\d.,]*\s*m²", x)), "") or next((x for x in strs if re.search(r"\d[\d.,]*\s*m²", x) and len(x) < 40), "")
        rooms_s = next((x for x in strs if re.fullmatch(r"\d+(,\d)?\s*(Zi\.|Zimmer)", x)), "")
        parts = [p.strip() for p in loc.split(",")]
        district = parts[0] if len(parts) >= 2 else ""
        plz = (re.search(r"\b(\d{5})\b", loc) or [None, ""])[1]
        img = box.find("img", src=re.compile(r"^https://")) if hasattr(box, "find") else None
        out.append(dict(id="is:" + eid, src="immoscout", url=f"https://www.immobilienscout24.de/expose/{eid}", title=(title or "Wohnung")[:160],
                        desc="", price=price, prange=prange, ptype="warm" if "warm" in html.lower() else "?",
                        rooms=num((re.search(r"(\d+(?:,\d)?)\s*(?:Zi\.|Zimmer)", rooms_s) or [None, None])[1]),
                        size=num((re.search(r"(\d[\d.,]*)\s*m²", size_s) or [None, None])[1]),
                        district=re.sub(r"\s*\(?Hamburg\)?$", "", district).strip(), plz=plz, street="",
                        img=img["src"] if img and not re.search(r"pixel|logo|placeholder", img["src"], re.I) else "", mail=date_ms))
    return out


def immoscout_mails(cfg):
    r = requests.post(cfg["url"], data=json.dumps({"action": "immoscout", "key": cfg["key"], "days": 2}), timeout=60,
                      headers={"Content-Type": "text/plain;charset=utf-8"})
    try: j = r.json()
    except ValueError: raise RuntimeError("Skript antwortet nicht als Web-App")
    if j.get("error"): raise RuntimeError(j["error"])
    return j.get("mails", [])


PARSERS = {"immowelt": p_immowelt, "kleinanzeigen": p_kleinanzeigen, "wggesucht": p_wggesucht, "ohnemakler": p_ohnemakler}
LABEL = {"immoscout": "ImmoScout (Mail)", "immowelt": "Immowelt", "kleinanzeigen": "Kleinanzeigen", "wggesucht": "WG-Gesucht", "ohnemakler": "ohne-makler"}


# ---------- Filter (gleiche Logik wie in der App) ----------
def matches(x, f):
    if not f: return True
    def n(v):
        try: v = float(str(v).replace(",", ".")); return v if v > 0 else None
        except (TypeError, ValueError): return None
    pm, rm, sm = n(f.get("priceMax")), n(f.get("roomsMin")), n(f.get("sizeMin"))
    if pm and x.get("price") and x["price"] > pm: return False
    if rm and x.get("rooms") and x["rooms"] < rm: return False
    if sm and x.get("size") and x["size"] < sm: return False
    if f.get("districts"):
        d = (x.get("district") or "").lower()
        if not any(k.lower() in d or (x.get("plz") or "") == k for k in f["districts"]): return False
    text = ((x.get("title") or "") + " " + (x.get("desc") or "")).lower()
    for w in f.get("exclude") or []:
        if w and w.lower() in text: return False
    if f.get("noTop") and x.get("top"): return False
    if f.get("portals") and x["src"] not in f["portals"]: return False
    return True


def main():
    if not TOKEN:
        print("Secret DATA_TOKEN fehlt – Wohnungssuche ist noch nicht eingerichtet."); return
    prof, _ = get("random/flats-profile.json")
    if prof is None:
        print("kein Suchprofil – Wohnungssuche ist in Cortana noch nicht aktiviert"); return
    if prof.get("paused"):
        print("pausiert"); return
    portals = {**DEFAULT_PROFILE["portals"], **(prof.get("portals") or {})}
    pages = max(1, min(int(prof.get("pages") or 2), 3))
    data, sha = get("random/flats.json"); data = data or {"items": [], "runs": []}
    old = {x["id"]: x for x in data.get("items", [])}
    now = int(time.time() * 1000); status = {}; new = []
    for key, cfg in portals.items():
        if not cfg.get("on") or key not in PARSERS or not cfg.get("url"): continue
        found = 0
        try:
            for n in range(1, pages + 1):
                u = page_url(cfg["url"], n, key)
                if not u: break
                items = PARSERS[key](fetch(u), u)
                for it in items:
                    found += 1
                    prev = old.get(it["id"])
                    if prev:
                        it["first"] = prev.get("first", now)
                        if prev.get("price") and it.get("price") and prev["price"] != it["price"]: it["was"] = prev["price"]
                    else:
                        it["first"] = now; new.append(it)
                    it["last"] = now
                    old[it["id"]] = {**(prev or {}), **{k: v for k, v in it.items() if v not in (None, "")}}
                if not items: break
                time.sleep(2 + random.random() * 2)
            status[key] = {"ok": 1, "n": found}
        except Blocked as e:
            status[key] = {"ok": 0, "err": f"blockiert ({e}) – Bot-Schutz, wird nicht umgangen"}
        except Exception as e:
            status[key] = {"ok": 0, "err": type(e).__name__ + ": " + str(e)[:120]}
        print(f"{LABEL.get(key, key)}: {status[key].get('n', 0)} Treffer" + ("" if status[key]["ok"] else " – Fehler"))
    ims = prof.get("immoscout") or {}
    if ims.get("on") and ims.get("url") and ims.get("key"):
        found = 0
        try:
            mails = immoscout_mails(ims)
            sample, _ = get("random/immoscout-sample.json")
            if mails and not sample:   # eine Beispiel-Mail (privat) ablegen, damit das Auslesen bei Bedarf angepasst werden kann
                put("random/immoscout-sample.json", {"subject": mails[0].get("subject"), "html": mails[0].get("html", "")[:200000]}, None, "Cortana: ImmoScout-Beispielmail")
            for m in mails:
                for it in p_immoscout_mail(m.get("html", ""), m.get("date") or now):
                    found += 1; prev = old.get(it["id"])
                    if prev: it["first"] = prev.get("first", now)
                    else: it["first"] = min(now, it.get("mail") or now); new.append(it)
                    it["last"] = now
                    old[it["id"]] = {**(prev or {}), **{k: v for k, v in it.items() if v not in (None, "")}}
            status["immoscout"] = {"ok": 1, "n": found, "mails": len(mails)}
        except Exception as e:
            status["immoscout"] = {"ok": 0, "err": type(e).__name__ + ": " + str(e)[:120]}
        print(f"ImmoScout (Mail): {found} Treffer" + ("" if status["immoscout"]["ok"] else " – Fehler"))
    cutoff = now - KEEP_DAYS * 86400000
    items = sorted((x for x in old.values() if x.get("last", 0) >= cutoff), key=lambda x: -x.get("first", 0))
    runs = ([{"t": now, "status": status, "new": len(new)}] + (data.get("runs") or []))[:48]
    first_run = not data.get("items")
    put("random/flats.json", {"v": 1, "t": now, "items": items, "runs": runs}, sha, f"Cortana: Wohnungssuche ({len(new)} neu)")
    print(f"gesamt {len(items)}, neu {len(new)}")
    # Push für neue passende Treffer (nicht beim allerersten Lauf – sonst kämen alle auf einmal)
    flt, _ = get("random/flats-filter.json")
    hits = [x for x in new if matches(x, flt or {})]
    if hits and prof.get("push", 1) and not first_run:
        q, qsha = get("push/queue.json"); q = q or []
        x = hits[0]
        def fmt(v): return ("%g" % v).replace(".", ",")
        body = (f"{fmt(x['price'])} € · " if x.get("price") else "") + (f"{fmt(x['rooms'])} Zi. · " if x.get("rooms") else "") + (f"{fmt(x['size'])} m² · " if x.get("size") else "") + (x.get("district") or "")
        q.append({"id": f"flat:{now}", "kind": "flat", "title": f"🏠 {len(hits)} neue Wohnung{'en' if len(hits) > 1 else ''}" if len(hits) > 1 else "🏠 " + (x.get("title") or "Neue Wohnung")[:60],
                  "body": body.strip(" ·") + (f" · und {len(hits) - 1} weitere" if len(hits) > 1 else ""), "url": "?v=flats"})
        put("push/queue.json", q, qsha, "Cortana: Wohnungs-Benachrichtigung")
        print(f"Push: {len(hits)} passende")


if __name__ == "__main__":
    try: main()
    except requests.HTTPError as e:
        print("GitHub-Fehler", e.response.status_code); sys.exit(1)
