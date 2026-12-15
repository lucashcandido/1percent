# Cortana (früher 1Percent)

Einnahmen und Ausgaben tracken – als einzelne HTML-Datei (`index.html`), ohne Server und ohne Build-Schritt.

- Übersicht pro **Tag, Monat oder Jahr** (Auswahl neben dem Kontofilter), Kategorien, automatische Zuordnung per Stichwort-Regeln
- **Overview** (wie „Resumen“ in Castcomercial): Diagramme für die Tage des Monats, die letzten 12 Monate oder ein Kalenderjahr (mit < > zum Blättern) – Einnahmen ↑ / Ausgaben ↓ als Säulen, Saldo als Linie, Ausgaben nach Kategorie gestapelt; Antippen zeigt die Zahlen, alles auch als Tabelle
- **Fixkosten-Checkliste** unter jeder Monats-/Tagesansicht: Fixkosten selbst eintragen (Betrag, Fälligkeitstag, Kategorie, Konto) und jeden Monat abhaken; passende Buchungen haken automatisch ab (Stichwort + Betrag ±10 %), offene nach dem Fälligkeitstag sind als „überfällig“ markiert
- **Forderungen** (Schuldner, Betrag, Fälligkeit, Leistungsdatum) und **offene Verbindlichkeiten** (du → Gläubiger, Betrag, Fälligkeit) als fortlaufende Listen darunter: nach Fälligkeit sortiert, Überfälliges markiert, abhaken = bezahlt; passende Zahlungen in deinen Buchungen werden zum Abhaken vorgeschlagen
- Import von Kontoauszügen (**CSV**, **PDF**) und **Screenshots** – mit **Claude**: liest die Dateien und ordnet jede Buchung deinen Kategorien zu (ohne Claude: Texterkennung im Browser)
- **Konto pro Buchung** (Standard: Commerzbank, N26; in den Einstellungen änderbar) – beim Import automatisch erkannt (Claude am Dokument, CSV am Exportformat), Filter „Alle Konten“ / einzelnes Konto in Monats- und Jahresansicht
- **Umbuchungen** zwischen deinen eigenen Konten (z. B. Commerzbank → N26) bekommen die Kategorie „Umbuchung“ und zählen nicht in Einnahmen, Ausgaben, Saldo und Sparquote. Beim Import werden Gegenbuchungen automatisch erkannt (gleicher Betrag, umgekehrtes Vorzeichen, anderes Konto, max. 4 Tage auseinander) und an deinem Namen: Ist in den Einstellungen der **Kontoinhaber** eingetragen, wird jede Überweisung von oder an diesen Namen zur Umbuchung (geprüft wird die Gegenpartei, nicht der Verwendungszweck)
- **Gemeinsame Spaces** (z. B. N26-Space „food“ mit der Freundin, unter *Einstellungen → Konten*): Gezählt wird nur deine Einzahlung („An food“) als Ausgabe der gewählten Kategorie. Zahlungen, die dir aus dem Space erstattet werden („Von food (Penny Niendorf)“ +11,60 zu „Penny Niendorf“ −11,60, bis 4 Tage auseinander), zählen samt Erstattung nicht und sind in der Liste markiert.
- **Sparkonten** (z. B. N26-Space „Immobilie“, unter *Einstellungen → Konten*): Überweisungen dorthin bleiben Umbuchungen, aber was im Monat netto aufs Sparkonto geht, erscheint als **Ersparnis** (Monat, Tag, Jahr und Jahrestabelle). Spaces werden aus den Buchungstexten erkannt und vorgeschlagen.
- **Geldfluss** im Monat (und Jahr): pro Konto Einnahmen, Ausgaben, Umbuchungen und was übrig bleibt, z. B. Commerzbank (Einnahmen, Fixkosten) → N26 (Alltag) → Immobilie (Ersparnis). Fehlt der Auszug eines Kontos, weist die App darauf hin.
- **Keine Doppelbuchungen:** Beim Import gilt eine Buchung als doppelt, wenn sie mit gleichem Betrag, gleichem Konto, ähnlichem Text und höchstens 2 Tage Abstand schon gebucht ist – oder in einer anderen Datei derselben Auswahl steht (z. B. PDF + Screenshot desselben Zeitraums). Die Zuordnung ist 1:1, echte Wiederholungen (3× Aufrundung am selben Tag) bleiben erhalten. Doppelte werden abgewählt, ans Ende gestellt und mit Grund angezeigt. Für bereits vorhandene Doppelungen: *Einstellungen → Doppelte Buchungen suchen* (mit Vorschau und Rückgängig).
- **Vorläufiger und endgültiger Auszug:** Lädst du mitten im Monat einen vorläufigen Auszug und am Monatsende den vollständigen hoch, werden die schon vorhandenen Buchungen nicht doppelt übernommen. Vorgemerkte Umsätze merkt sich die App als „vorgemerkt“. Im endgültigen Auszug ersetzt sie sie durch die gebuchte Fassung, auch bei leicht anderem Betrag oder Datum (z. B. Wechselkurs oder Trinkgeld, bis 15 % bzw. 7 Tage). Deine Kategorie bleibt dabei erhalten. Vorgemerkte, die im neuen Auszug fehlen (z. B. eine aufgehobene Tankstellen-Reservierung), schlägt sie zum Löschen vor.
- Vorschau zum Korrigieren vor dem Übernehmen
- **ToDos** (Kreis-mit-Haken-Symbol oben): tägliche Liste mit < > durch die Tage, abhaken, bearbeiten; Unerledigtes von früheren Tagen erscheint unter „Heute“ und lässt sich mit einem Tipp übernehmen. Sync über `data/todos.json`
- **Important Dates** unter den ToDos: wichtige Termine (Geburtstage, Fristen, Prüfungen), einmalig oder jährlich, optional mit Uhrzeit, sortiert nach dem nächsten Termin mit Countdown; Termine in den nächsten 7 Tagen sind rot, bei jährlichen Geburtstagen steht das Alter dabei. Sync über `data/todos.json`.
- **Dunkel / Hell / System** unter *Einstellungen → Darstellung* (pro Gerät)
- **Geräteübergreifender Sync** über ein *privates* GitHub-Repo (eine JSON-Datei pro Monat)
- **Workout-Tracker** (Hantel-Symbol oben, zurück zu den Finanzen mit dem $ daneben): Körperkarte vorne/hinten mit 14 Muskelgruppen

## Schreibtisch-Widget (macOS)

Im Ordner [`widget/`](widget/1percent.widget) liegt ein Widget für [Übersicht](https://tracesof.net/uebersicht/): Monat (Einnahmen, Ausgaben, Saldo, Ersparnis, offene Fixkosten), ToDos von heute, Important Dates, letztes Training. Einrichtung siehe README im Widget-Ordner (eigener Token mit *Contents: Read-only*).

## Google Kalender → ToDos

Im Daten-Repo läuft alle 2 Stunden die Action `Google Kalender -> ToDos` (`.github/workflows/gcal.yml`, Skript `scripts/gcal_sync.py`). Sie liest die geheimen iCal-Adressen aus dem Repo-Secret `GCAL_ICS` (eine Adresse pro Zeile) und trägt die Termine der nächsten 14 Tage als ToDos ein – mit Uhrzeit und Kalendername. Geänderte Termine werden angepasst, abgesagte verschwinden (wenn noch nicht abgehakt), in 1P gelöschte kommen nicht wieder. Vergangene Termine landen nicht in „Offen von früheren Tagen“.

## Sprache → ToDos & Termine (iPhone, Scriptable)

`scriptable/1P Sprache.js` nimmt einen diktierten Satz, lässt Claude (Haiku) ToDos und Termine darin erkennen und trägt sie ein: ToDos direkt in `data/todos.json` im Daten-Repo, Termine in den iPhone-Kalender (der zu Google synchronisiert und so auch in 1P landet). Start per Siri über einen Kurzbefehl „Text diktieren → Skript ausführen → Ergebnis anzeigen“. GitHub-Token und Anthropic-Schlüssel fragt das Skript beim ersten Start in Scriptable ab und legt sie im Schlüsselbund des iPhones ab.

## Bankverbindung (Enable Banking)

Unter *Einstellungen → Bankverbindung* verbindest du Commerzbank und N26. Die Freigabe läuft über die Bank (PSD2, nur lesend) mit [Enable Banking](https://enablebanking.com) im kostenlosen Modus für eigene Konten. Die Action `Bank -> 1Percent` im Daten-Repo (`scripts/bank_sync.py`) legt den Freigabe-Link an, holt nach der Rückkehr die Sitzung und danach täglich um ca. 12 und 23 Uhr die neuen und vorgemerkten Umsätze. Bereits vorhandene Buchungen (z. B. aus Kontoauszügen) werden erkannt (gleiches Konto, gleicher Betrag, ±3 Tage) und nicht doppelt angelegt. Kategorien kommen aus Kontoinhaber-Regel, gemeinsamen Spaces, gelernten Zuordnungen und Regeln.

Benötigt: Secret `EB_KEY` (privater Schlüssel der Enable-Banking-App) und `bank/config.json` mit `{"app_id": "…"}` im Daten-Repo. Die Freigabe muss je nach Bank alle 90–180 Tage erneuert werden; 1P erinnert 10 Tage vorher.

## Second Brain: Gedächtnis, Inbox, Erinnerungen

**Gedächtnis** (Menüpunkt): Notizen mit Stichworten, Suche und Anheften. Sag „Cortana, merk dir …“ – Cortana nimmt angeheftete und zur Frage passende Notizen automatisch in den Kontext. Darunter steht das **Gesprächsgedächtnis**: die letzten Fragen und Antworten (`data/chat.json`, geräteübergreifend, 14 Tage als Kontext, „Verlauf löschen“ im Gedächtnis).

**Inbox / Teilen-Menü „An Cortana“** (iPhone, Scriptable): `scriptable/An Cortana.js` in Scriptable anlegen → Skript-Einstellungen (ⓘ) → *Share Sheet Inputs*: Text, URLs, Bilder, Dateien aktivieren. Danach in jeder App *Teilen → Scriptable → An Cortana*. Text, Links, Screenshots und PDFs landen im Daten-Repo (`inbox/`), Cortana sortiert sie beim Öffnen und alle 5 Minuten mit Claude ein (ToDo, Termin, Uni-/Projektkarte, Buchung oder Notiz). Der GitHub-Token wird beim ersten Start abgefragt und im iPhone-Schlüsselbund abgelegt.

**Push-Erinnerungen:** Die Action `Erinnerungen` (`.github/workflows/notify.yml`, `tools/notify.py`) läuft alle 15 Minuten im öffentlichen App-Repo und liest das private Daten-Repo über das Secret **`DATA_TOKEN`** (Fine-grained-Token, nur `1percent-data`, *Contents: Read and write*). Beim ersten Lauf legt sie die VAPID-Schlüssel in `push/vapid.json` an. Gesendet werden: Termine ca. 30 Min vorher, ToDos mit Uhrzeit, Morgen-Überblick, abends was morgen fällig ist, Budget-Warnungen (80 %/100 %) und sonntags ab 19 Uhr der Wochenrückblick. Pro Gerät unter *Einstellungen → Benachrichtigungen* aktivieren – auf dem iPhone nur in der App vom Home-Bildschirm. Die Logs enthalten keine persönlichen Daten.

**Budgets:** monatliches Limit pro Ausgaben-Kategorie (Monatsansicht → *Budgets bearbeiten*), Fortschrittsbalken in der Monatsansicht und Hinweis in der Overview. **Wochenrückblick:** eigene Ansicht (`?v=review`, „Cortana, Wochenrückblick“).

## Google Kalender & Gmail

Ein Google-Apps-Script unter deinem Konto (`tools/cortana-kalender.gs`, Code inkl. Schlüssel über *Einstellungen → Google Kalender & Gmail* kopieren) nimmt Anfragen mit deinem persönlichen Schlüssel an. Kalender: Termine lesen, anlegen, verschieben, löschen. Gmail: suchen, lesen, Entwürfe, senden, archivieren. **Senden und Löschen nur nach deinem Ja**; nach dem Lesen von Mails oder einer Web-Suche braucht jede ändernde Aktion ein Ja, damit Anweisungen in fremden Texten nichts auslösen.

Aktualisieren (z. B. für Gmail): neuen Code ins Skript einfügen → Funktion `setup` einmal ausführen und erlauben → *Bereitstellungen verwalten* → Stift → *Neue Version*. Die URL bleibt gleich.

## Outlook (privates Microsoft-Konto)

Cortana liest und beantwortet Outlook-Mails über Microsoft Graph (hat Vorrang vor Gmail). Weil Microsoft reinen Web-Apps nur 24 h gibt, hält eine GitHub Action die Anmeldung als vertraulicher Client (90 Tage, verlängert sich bei Nutzung):

- Einmalige Anmeldung in Cortana → Code landet in `outlook/request.json` → Workflow `Outlook` im Daten-Repo löst ihn mit dem Client-Geheimnis ein (`tools/outlook.py`).
- `outlook/token.json` enthält den kurzlebigen Zugang (≈1 h) und den Refresh-Token **verschlüsselt** (Schlüssel: Secret `MS_KEY`).
- Die Erinnerungs-Action im App-Repo erneuert den Zugang alle 15 Min; ist er doch abgelaufen, stößt Cortana den Workflow selbst an.
- Secrets `MS_SECRET` (Client-Geheimnis, max. 24 Monate gültig) und `MS_KEY` in **beiden** Repos.

## Sprache & Sicherheit

- **Streaming:** Cortana beginnt zu sprechen, sobald der erste Satz der Antwort da ist (ElevenLabs, Satz für Satz vorab angefragt).
- **App-Sperre:** *Einstellungen → App-Sperre* richtet Touch ID / Face ID pro Gerät ein (WebAuthn, Plattform-Authentifikator, Prüfung des UV-Flags). Gesperrt hört Cortana nicht aufs Wake-Word. Die Sperre schützt die Oberfläche, verschlüsselt aber nicht die Daten im Browser.

## Aufbau

| Repo | Sichtbarkeit | Inhalt |
|---|---|---|
| `1percent` (dieses Repo) | öffentlich | nur die App – **keine** Finanzdaten, **keine** Zugangsdaten |
| Daten-Repo (jede Person ein eigenes, z. B. `1percent-data`) | **privat** | `data/YYYY-MM.json`, `data/settings.json`, `data/workouts.json`, `data/todos.json`, `data/chat.json`, `inbox/`, `push/` |

## Einrichtung (pro Person, einmalig)

1. **App hosten (nur der Betreiber):** In diesem Repo *Settings → Pages → Deploy from a branch → `main` / `(root)`*.
   Die App ist dann unter `https://<user>.github.io/1percent/` erreichbar (auf dem Handy: „Zum Home-Bildschirm“).
2. **Eigenes privates Daten-Repo anlegen** (Name z. B. `1percent-data`, Sichtbarkeit *Private*).
3. **Token erstellen:** GitHub → Settings → Developer settings → Personal access tokens → *Fine-grained tokens*
   - Repository access: *Only select repositories* → nur das eigene Daten-Repo
   - Permissions → *Contents: Read and write*
4. In der App auf **„Sync einrichten“** → Repo (`owner/name`) und Token eintragen. Die App verweigert den Sync, wenn das Repo öffentlich ist.

Die Links zum Anlegen von Repo und Token stehen auch direkt im Sync-Dialog.

### Weitere Geräte per Code (wie Castcomercial)

Unter *Sync & Daten → Weitere Geräte* auf **„Zugang für weitere Geräte erzeugen“**. Die App zeigt einen 12-stelligen Code (z. B. `KRWX-58B2-7EMQ`).

- Auf dem neuen Gerät 1Percent öffnen und den **Code eingeben** – fertig. Oder den **QR-Code** scannen.
- Geht auch, wenn das Gerät schon „Nur lokal“ genutzt wurde: *Sync & Daten → Mit Code verbinden*.
- **Einmalig nötig:** Der Token braucht zusätzlich Zugriff auf das App-Repo (`1percent`, *Contents: Read and write*), weil dort der verschlüsselte Zugang abgelegt wird. Fehlt das Recht, sagt die App es dir und bietet bis dahin einen QR-Code/Link an, der den Zugang direkt enthält.
- **„Neuer Code“** macht den alten Code ungültig; schon verbundene Geräte bleiben verbunden.

## Mehrere Personen

Jede Person nutzt dieselbe App-Adresse, aber ihr **eigenes** Daten-Repo mit **eigenem** Token. Es gibt keinen gemeinsamen Server und keine gemeinsamen Zugangsdaten: Wer die App betreibt, sieht keine Daten der anderen. Einen Token teilt man nie zwischen Personen – er öffnet das gesamte Daten-Repo.

## Wie der Gerätezugang funktioniert

- Das erste Gerät verschlüsselt `{Repo, Token}` mit dem Code (PBKDF2, 600 000 Runden → AES-GCM) und legt das Ergebnis als `access/<id>.json` ins öffentliche App-Repo. Auch `<id>` wird langsam (PBKDF2) aus dem Code abgeleitet, der Code lässt sich also nicht über den Dateinamen erraten. Die Datei enthält weder Token noch Repo-Namen im Klartext.
- Ein neues Gerät leitet aus dem Code `<id>` ab, lädt die Datei und entschlüsselt sie – ohne Code ist sie nutzlos.
- Der Code liegt in den synchronisierten Einstellungen deines privaten Daten-Repos, damit jedes verbundene Gerät ihn anzeigen kann. Nach einem Token-Wechsel aktualisiert die App die Datei automatisch.
- **Wer den Code hat, hat vollen Zugriff auf deine Daten.** Ganz zurückziehen kannst du einen Zugang nur, indem du den Token auf GitHub löschst und einen neuen einträgst.

## Wie der Sync funktioniert

- Jede Buchung hat eine ID und einen Änderungs-Zeitstempel; gelöschte Buchungen werden als „Tombstone“ gespeichert.
- Abgeglichen wird ca. 1 Sekunde nach jeder Änderung, beim Zurückkehren in den Tab und **alle 5 Sekunden, solange der Tab sichtbar ist**. Änderungen von einem anderen Gerät erscheinen so nach wenigen Sekunden. Pro Buchung gewinnt die neuere Version, Änderungen von mehreren Geräten gehen nicht verloren.
- Die Abfrage nutzt GitHubs ETag („If-None-Match“): Sind die Daten unverändert, antwortet GitHub mit 304 – das kostet kein API-Kontingent. Bei Fehlern (offline, Rate-Limit) pausiert die App kurz und versucht es danach wieder.
- Offline funktioniert die App weiter (localStorage); synchronisiert wird nachgeholt.
- Jede Änderung ist ein Commit im Daten-Repo – du hast also automatisch eine Versionshistorie.

## Claude: Auswertung und Kategorien

Unter *Sync & Daten → Claude* trägst du einen eigenen [Anthropic-API-Schlüssel](https://console.anthropic.com/settings/keys) ein. Danach gilt beim Import:

- **Screenshots und PDFs** gehen direkt aus dem Browser an Claude. Claude liest alle Buchungen (Datum, Beschreibung, Betrag mit Vorzeichen) und ordnet jede einer deiner Kategorien zu – Ausgaben nur Ausgaben-, Einnahmen nur Einnahmen-Kategorien.
- **CSV** wird lokal gelesen; die Stichwort-Regeln gelten zuerst, nur was übrig bleibt, ordnet Claude zu.
- Claude bekommt dafür deine Kategorien, deine Regeln und als Beispiele, wie du bisher zugeordnet hast. Passt keine Kategorie eindeutig, bleibt die Buchung „Ohne Kategorie“ (in der Vorschau gelb markiert).
- **Lange Dokumente (z. B. Jahresumsätze):** werden automatisch in Teile geschnitten – Text-PDFs und Textdateien nach Zeilen (mit Überlappung, damit an den Schnittstellen nichts fehlt oder doppelt kommt), gescannte PDFs in Gruppen von 4 Seiten, viele Screenshots in Gruppen von 5. Jeder Teil ist eine eigene kleine Anfrage; wird einer trotzdem zu lang, halbiert die App ihn selbst. Im Protokoll steht „Teil 3 von 10“.
- **Hochladen wie bei Castcomercial:** Dateien auswählen, hineinziehen oder einfügen (auch mehrere, z. B. PDF + Screenshots) – sie werden erst gesammelt. Darunter steht ein Feld für **Extra-Anweisungen** (z. B. „Nur Oktober übernehmen“, „Alles bei Amazon ist Freizeit & Vergnügen“, „Schreib ‚Urlaub Lissabon‘ in die Notiz“). Mit „Mit Claude auswerten“ gehen Dateien und Anweisungen zusammen an Claude.
- **Die App lernt mit:** Ordnest du in der Vorschau (oder später beim Bearbeiten) eine Buchung selbst zu, merkt sie sich Händler → Kategorie (z. B. „kiosk eck → Nahrung & Pflege“, „paypal spotify → Abo“). Beim nächsten Import wird das sofort angewendet – ohne Claude, also ohne Kosten – und Claude bekommt die Liste als feste Vorgabe. Ältere Buchungen ohne Kategorie vom selben Händler werden gleich mit zugeordnet. Ansehen und vergessen unter *Einstellungen → Gelernte Zuordnungen*.
- Alles landet zuerst in der Vorschau – dort korrigieren, dann übernehmen. Pro Import lässt sich Claude abschalten.
- Kosten laufen über dein Anthropic-Konto. Die App ist auf **möglichst wenig Verbrauch** eingestellt:
  - Standard ist **Claude Haiku** (ca. 20× günstiger als Sonnet); unter *Sync & Daten → Claude → Modell* lässt sich „Genauer – Claude Sonnet“ wählen.
  - Text-PDFs (normale Kontoauszüge) werden im Browser in Text umgewandelt und nur als Text geschickt; nur gescannte PDFs gehen als Dokument.
  - Bilder werden auf max. 1100 px verkleinert, lange Screenshots in Teile geschnitten.
  - Der Assistent schickt nur die letzten Fragen mit, lädt höchstens 25 Buchungen pro Suche und nutzt Prompt-Caching.
  - Nach jeder Auswertung stehen die geschätzten Kosten im Protokoll, die Monatssumme (pro Gerät) im Claude-Bereich.
  - Grobe Werte mit Haiku: Kontoauszug-PDF 0,1–0,5 US-Cent, Screenshot ca. 0,1–0,2 US-Cent, Frage an den Assistenten ca. 0,1–0,5 US-Cent.

## Claude-Assistent

Unten rechts öffnet **✦ Assistent** einen Chat, in dem du deine Buchungen nachträglich verwalten kannst – z. B. „Setz alle Lidl-Buchungen auf Nahrung & Pflege“, „Lösch die doppelte Netflix-Buchung“, „Ordne alle Buchungen ohne Kategorie zu“ oder „Was habe ich im September für Tank ausgegeben?“.

- Claude sucht, ändert, löscht und legt Buchungen über Werkzeuge an, die im Browser ausgeführt werden; außerdem kann er Summen auswerten und Stichwort-Regeln anlegen.
- Kategorien und Konten werden geprüft (z. B. keine Ausgaben-Kategorie für Einnahmen).
- Nach jeder Antwort mit Änderungen gibt es **„Änderungen rückgängig machen“** (für die letzte Runde).
- Braucht denselben Claude-API-Schlüssel wie der Import.

## Training

Über das **Hantel-Symbol** in der Kopfzeile öffnest du den Workout-Tracker. Die Körperkarte färbt jede Muskelgruppe nach der Zeit seit ihrem letzten Training:

| seit dem Training | Farbe |
|---|---|
| unter 24 h | rot |
| 24–36 h | orange |
| 36–48 h | grün |
| ab 48 h | farblos (erholt) |

- **Tage:** Mit `<` `>` blätterst du durch die Tage. Du siehst die Trainings des Tages, und die Karte zeigt den Erholungsstand an diesem Tag zur aktuellen Uhrzeit (z. B. gestern 18:18 – Training vorgestern 11:30 → orange) und trägst per Sprache oder manuell für genau diesen Tag ein – ohne Uhrzeit gilt 18:00. Antippen des Titels springt zurück zu heute.
- **Tageswerte** (für den gewählten Tag): **Wasser** mit Schnelltasten (+250/330/500/750 ml, ↶ rückgängig), **Kalorien** – Mahlzeit beschreiben und/oder **fotografieren**, Claude erkennt die Lebensmittel und schätzt kcal, Eiweiß, Kohlenhydrate und Fett (Werte vor dem Speichern änderbar; Nährwerttabellen auf Verpackungen werden genutzt), **Gewicht** mit Verlauf und Veränderung über 7 Tage, **Schlaf** (eingeschlafen/aufgewacht, auch über Mitternacht) mit 7-Tage-Balken und Durchschnitt. Tagesziele für Kalorien und Wasser einstellbar. Fotos werden nur zur Auswertung an Claude geschickt, nicht gespeichert.
- **Körperfett (3-Punkt-Methode nach Jackson & Pollock):** „+ Messung“ → drei Hautfalten in mm (Männer: Brust, Bauch, Oberschenkel; Frauen: Trizeps, Hüfte, Oberschenkel), Geburtsjahr und optional Gewicht. Berechnet wird die Körperdichte D = 1,10938 − 0,0008267·S + 0,0000016·S² − 0,0002574·Alter (Frauen: 1,0994921 − 0,0009929·S + 0,0000023·S² − 0,0001392·Alter) und daraus der KFA nach Siri: 495 / D − 450. Angezeigt werden der aktuelle Wert, die Veränderung seit der letzten Messung, Fett- und Magermasse und der Verlauf. Synchronisiert über `data/workouts.json`.
- **Per Sprache eintragen:** Mikrofon antippen, Training einsprechen (z. B. „Heute Bankdrücken 4 mal 8 mit 70 Kilo und 20 Minuten Laufen“), nochmal antippen. Claude erkennt Übungen, Sätze, Wiederholungen, Gewicht, Zeitpunkt („gestern Abend“) und die beanspruchten Muskelgruppen. In der Vorschau kannst du die Muskelgruppen noch an- und abwählen, dann speichern.
- Wo der Browser keine Spracherkennung hat (z. B. Firefox), sprichst du über das Mikrofon der Handy-Tastatur ins Textfeld.
- **Manuell eintragen:** „Manuell eintragen“ oder „+“ in der Kopfzeile. Übungen schreibst du eine pro Zeile („Curls 3x12 15 kg“).
- Antippen eines Trainings in der Liste: bearbeiten oder löschen. Antippen einer Muskelgruppe auf der Karte: wann sie zuletzt trainiert wurde.
- Synchronisiert über `data/workouts.json` (gleiche Logik wie bei den Buchungen); braucht für die Auswertung denselben Claude-Schlüssel.

## Datenschutz

- Der Token liegt nur im `localStorage` des jeweiligen Browsers und ist durch die Fine-grained-Berechtigung auf das Daten-Repo beschränkt.
- Mit Claude: Screenshots, PDFs, die zu kategorisierenden Buchungstexte und – beim Assistenten – die Buchungen, die er für deine Anfrage sucht, werden an die Anthropic-API geschickt (direkt aus deinem Browser, mit deinem Schlüssel).
- Gmail-Inhalte, die Cortana für dich liest, gehen an Claude; das Google-Skript läuft unter deinem Konto und nimmt nur Anfragen mit deinem Schlüssel an.
- Push: Die GitHub Action schickt nur Titel und kurze Texte über die Push-Dienste von Apple/Google, verschlüsselt (Web Push).
- Beim Training geht der gesprochene bzw. getippte Text an Claude. Die Spracherkennung selbst übernimmt der Browser (bei Chrome/Safari über den Dienst des Browser-Herstellers).
- Ohne Claude: Für PDF-/Screenshot-Import werden bei Bedarf `pdf.js` und `tesseract.js` von einem CDN nachgeladen (die Dateien selbst bleiben lokal).
