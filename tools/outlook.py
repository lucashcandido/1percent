"""Cortana – Outlook-Anmeldung über GitHub halten.

Microsoft gibt reinen Web-Apps nur Anmeldungen für 24 h. Diese Action ist ein „vertraulicher Client“ (mit Client-Geheimnis):
ihre Anmeldung gilt 90 Tage und verlängert sich bei jeder Nutzung.

- Der langlebige Refresh-Token liegt nur verschlüsselt (Schlüssel = Secret MS_KEY) in outlook/token.json im privaten Daten-Repo.
- Daneben steht ein kurzlebiger Zugang (ca. 1 h), mit dem Cortana im Browser direkt Microsoft Graph aufruft.

Aufrufe:
  python outlook.py request   – bearbeitet outlook/request.json (Anmeldung einlösen oder sofort erneuern); Workflow im Daten-Repo
  python outlook.py refresh   – erneuert, wenn der Zugang bald abläuft; alle 15 Min aus der Erinnerungs-Action im App-Repo

Logs enthalten bewusst keine Tokens, Adressen oder Inhalte.
"""
import base64, hashlib, json, os, sys, time
import requests
from cryptography.fernet import Fernet, InvalidToken

REPO = os.environ.get("DATA_REPO", "lucashcandido/1percent-data")
TOKEN = os.environ.get("DATA_TOKEN", "")
SECRET = os.environ.get("MS_SECRET", "")
KEY = os.environ.get("MS_KEY", "")
AUTH = "https://login.microsoftonline.com/consumers/oauth2/v2.0/token"
SCOPES = "offline_access User.Read Mail.ReadWrite Mail.Send"
REDIRECT = "https://lucashcandido.github.io/1percent/"
H = {"Authorization": "Bearer " + TOKEN, "Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28"}
API = f"https://api.github.com/repos/{REPO}/contents/"
REFRESH_BEFORE = 40 * 60 * 1000  # ms: erneuern, wenn der Zugang in weniger als 40 Min abläuft


def get(path):
    r = requests.get(API + path, headers=H, timeout=20)
    if r.status_code == 404: return None, None
    r.raise_for_status(); j = r.json()
    return json.loads(base64.b64decode(j["content"])), j["sha"]


def put(path, obj, sha, msg):
    body = {"message": msg, "content": base64.b64encode((json.dumps(obj, ensure_ascii=False, indent=1) + "\n").encode()).decode()}
    if sha: body["sha"] = sha
    r = requests.put(API + path, headers=H, json=body, timeout=20)
    if r.status_code in (409, 422):  # zwischenzeitlich geändert: aktuelle Version holen und nochmal
        _, sha2 = get(path); body["sha"] = sha2; r = requests.put(API + path, headers=H, json=body, timeout=20)
    r.raise_for_status()


def fernet():
    return Fernet(base64.urlsafe_b64encode(hashlib.sha256(KEY.encode()).digest()))


def now_ms():
    return int(time.time() * 1000)


def client_id():
    s, _ = get("data/settings.json")
    cid = (((s or {}).get("ai") or {}).get("ms") or {}).get("id", "")
    if not cid: raise SystemExit("Keine Anwendungs-ID in den Einstellungen – erst in Cortana eintragen.")
    return cid


def token_call(cid, **kw):
    r = requests.post(AUTH, data={"client_id": cid, "client_secret": SECRET, "scope": SCOPES, **kw}, timeout=30)
    j = r.json() if r.headers.get("content-type", "").startswith("application/json") else {}
    if not r.ok:
        code = j.get("error", str(r.status_code)); desc = (j.get("error_description") or "").split("\r\n")[0]
        if code == "invalid_client": msg = "Das Client-Geheimnis stimmt nicht oder ist abgelaufen – bei Microsoft ein neues anlegen und das Secret MS_SECRET ersetzen."
        elif code == "invalid_grant": msg = "Die Outlook-Anmeldung ist abgelaufen oder wurde widerrufen – in Cortana neu anmelden."
        else: msg = f"Microsoft: {code}" + (f" ({desc[:160]})" if desc else "")
        raise RuntimeError(code + "|" + msg)
    return j


def store(tok, old, cid, user=None):
    out = {"v": 1, "at": tok["access_token"], "exp": now_ms() + int(tok.get("expires_in", 3600)) * 1000 - 60000,
           "rt": fernet().encrypt(tok.get("refresh_token", "").encode()).decode() if tok.get("refresh_token") else (old or {}).get("rt", ""),
           "rtAt": now_ms() if tok.get("refresh_token") else (old or {}).get("rtAt", 0),
           "user": user or (old or {}).get("user", ""), "cid": cid, "err": "", "t": now_ms()}
    return out


def fail(old, sha, e):
    code, _, msg = str(e).partition("|")
    o = dict(old or {}); o.update({"err": msg or str(e), "errCode": code, "errAt": now_ms(), "t": now_ms()})
    if code == "invalid_grant": o["rt"] = ""; o["at"] = ""; o["exp"] = 0
    put("outlook/token.json", o, sha, "Cortana: Outlook-Fehler vermerkt")
    print("Fehler:", code)


def refresh(old, sha, cid, force=False):
    if not old or not old.get("rt"):
        print("noch nicht angemeldet"); return
    if not force and old.get("exp", 0) - now_ms() > REFRESH_BEFORE:
        print("Zugang noch gültig"); return
    try:
        rt = fernet().decrypt(old["rt"].encode()).decode()
    except InvalidToken:
        fail(old, sha, RuntimeError("bad_key|Der Schlüssel MS_KEY passt nicht zur gespeicherten Anmeldung – in Cortana neu anmelden.")); return
    try:
        tok = token_call(cid, grant_type="refresh_token", refresh_token=rt)
    except RuntimeError as e:
        fail(old, sha, e); return
    put("outlook/token.json", store(tok, old, cid), sha, "Cortana: Outlook-Zugang erneuert")
    print("Zugang erneuert")


def handle_request():
    req, rsha = get("outlook/request.json")
    old, sha = get("outlook/token.json")
    if not req or req.get("done"):
        print("keine offene Anfrage"); return
    cid = client_id()
    if req.get("kind") == "code":
        try:
            tok = token_call(cid, grant_type="authorization_code", code=req["code"], redirect_uri=req.get("redirect") or REDIRECT, code_verifier=req["verifier"])
            me = requests.get("https://graph.microsoft.com/v1.0/me?$select=mail,userPrincipalName,displayName",
                              headers={"Authorization": "Bearer " + tok["access_token"]}, timeout=20).json()
            user = me.get("mail") or me.get("userPrincipalName") or me.get("displayName") or ""
            put("outlook/token.json", store(tok, old, cid, user), sha, "Cortana: Outlook verbunden")
            print("Anmeldung eingelöst")
        except RuntimeError as e:
            fail(old, sha, e)
    else:
        refresh(old, sha, cid, force=True)
    put("outlook/request.json", {"id": req.get("id"), "done": now_ms()}, rsha, "Cortana: Outlook-Anfrage erledigt")


def main():
    if not (TOKEN and SECRET and KEY):
        print("Secrets fehlen (DATA_TOKEN, MS_SECRET, MS_KEY) – Outlook über GitHub ist noch nicht eingerichtet."); return
    mode = sys.argv[1] if len(sys.argv) > 1 else "refresh"
    if mode == "request": handle_request()
    else:
        old, sha = get("outlook/token.json")
        if old and old.get("rt"): refresh(old, sha, old.get("cid") or client_id())
        else: print("noch nicht angemeldet")


if __name__ == "__main__":
    try: main()
    except requests.HTTPError as e:
        print("GitHub-Fehler", e.response.status_code); sys.exit(1)
