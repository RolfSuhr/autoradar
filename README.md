# Autoradar Gran Canaria

**Webseite: https://rolfsuhr.github.io/autoradar/**

Sammelt alle 6 Stunden die Auto-Inserate auf Gran Canaria und zeigt, welche zu den Kriterien passen und welche gute Deals sind.

## Was die Seite kann

- **Angebote:** alle Inserate von AutoScout24 (Händler) und wallapop (viele Privatangebote) bis 20.000 €, ab Baujahr 2018, bis 120.000 km. Filter für Preis, Baujahr, km, PS, Getriebe, Antrieb, Quelle, Händler/Privat, CarPlay.
- **Kriterien „passt“:** Barpreis bis 20.000 €, ab 2018, höchstens 100.000 km, mind. 100 PS, Turbo/Hybrid/Diesel (keine schwachen Saugmotoren), gängige Marke, keine Kastenwagen/Kombis/über ca. 4,50 m. Einstellbar in `autoradar/config.py` (`CRIT`, `MAKES`, `BAD_MODELS`).
- **Bester Deal:** je Modell ein erwarteter Preis nach Baujahr und km (aus allen Inseraten, auch verkauften) → „12 % unter Markt“. Über 35 % darunter = verdächtig.
- **Barpreis:** steht „precio al contado“ im Inserat, wird er gezeigt. Preise, die nur mit Finanzierung gelten, sind markiert.
- **Neu und Preissenkungen:** jedes Inserat mit erstem Auftauchen und Preisverlauf.
- **Motor-Hinweise:** 1.2 PureTech (Zahnriemen in Öl), 1.5 BlueHDi (Steuerkette, Sonderkulanz), 1.2 TCe (Ölverbrauch), trockenes DSG7, Plug-in-Hybride, Privatkauf (+5,5 % ITP).
- **Merken/Ausblenden:** im eigenen Browser gespeichert.
- **Marktübersicht** je Modell und **Verkauft** (verschwundene Inserate der letzten 60 Tage).

## Wie es funktioniert

- Läuft alle 6 Stunden per GitHub Actions (`.github/workflows/radar.yml`), kostenlos.
- **AutoScout24:** Ergebnisseiten im Umkreis 50 km um Las Palmas, nur Postleitzahlen 350xx–354xx (Gran Canaria). Preisbereiche werden geteilt, bis jeder unter 400 Treffern liegt. Detailseiten (Barpreis, Farbe, Ausstattung) für neue und geänderte Inserate, höchstens 300 je Lauf (`autoradar/autoscout.py`).
- **wallapop:** Such-Schnittstelle der Webseite, Umkreis um die Inselmitte, nur Koordinaten auf Gran Canaria (`autoradar/wallapop.py`).
- **Daten:** Branch `data`, `state/listings.json.gz` (alle Inserate mit Preisverlauf), `state/status.json` (Zustand der Quellen).
- Fällt eine Quelle aus oder liefert sie plötzlich viel weniger, wird nichts als verkauft markiert, und die Seite zeigt oben einen roten Punkt.

## Bedienung

- **Sofort aktualisieren:** Reiter *Actions* → *Autoradar* → *Run workflow*.
- **Kriterien ändern:** `autoradar/config.py`.
- **Test:** `pip install -r requirements.txt pytest && python -m pytest -q tests`.

## Grenzen

coches.net und milanuncios sperren automatische Abrufe von Servern. Dafür bräuchte es später einen Sammler an einem Heimanschluss (z. B. Raspberry Pi mit echtem Browser), der seine Funde in dieses Repo schickt. Die Portale haben keine offiziellen Schnittstellen – ändern sie ihr Format, muss der Sammler angepasst werden.
