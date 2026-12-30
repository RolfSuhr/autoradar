# Autoradar Kanaren

**Webseite: https://rolfsuhr.github.io/autoradar/**

Sammelt einmal täglich die Auto-Inserate der Kanaren (Provinz 35 und 38) und zeigt, welche zu den Kriterien passen und welche gute Deals sind.

## Was die Seite kann

- **Angebote:** Inserate bis 20.000 €, höchstens 9 Jahre alt, von AutoScout24, coches.com, motor.es, wallapop und direkt von den Händlerseiten Orvecame, Domingo Alonso, OcasionPlus, Flexicar, Autos Roso, GTCars und AboutCars. Insel-Filter; dasselbe Auto auf mehreren Seiten steht nur einmal da („Auch auf“).
- **Kriterien** (Reiter *Kriterien*): Muss = Barpreis bis 20.000 €, unter 10 Jahre, mind. 5 Sitze, max. ca. 4,50 m (Bulli erlaubt), keine Kastenwagen/Kombis, Turbo oder kräftiger Hybrid, gängige Marke. Wunsch = CarPlay, helle Farbe, Stoffsitze, Berganfahrhilfe. Einstellbar in `autoradar/config.py`.
- **Quellen** (Reiter *Quellen*): alle Webseiten mit Status (abgefragt / erreichbar / gesperrt), Zeit der letzten Abfrage und Anzahl Inserate.
- **Bester Deal:** je Modell ein erwarteter Preis nach Baujahr und km (aus allen Inseraten, auch verkauften) → „12 % unter Markt“. Über 35 % darunter = verdächtig.
- **Barpreis:** aus den Preisfeldern der Händlerseiten, von coches.com und motor.es oder dem Text („precio al contado“, „sin financiar“ …), auch vom selben Auto auf einem anderen Portal. Preise, die nur mit Finanzierung gelten, sind markiert.
- **Neu und Preissenkungen:** jedes Inserat mit erstem Auftauchen und Preisverlauf.
- **Ex-Mietwagen:** „Ex-Mietwagen“ = steht im Inserat oder Verkäufer ist Cicar; „vermutlich Ex-Mietwagen“ = mindestens 4 gleiche Autos (Modell, Motor, Zulassungsmonat) auf dem Markt oder 5 gleiche (Ausführung, Baujahr) beim selben Händler, und passender km-Stand (`build.fleets`, Schwellen `FLEET_MIN` und `FLEET_SAME` in `config.py`). Eigener Filter. Ohne Markierung heißt nicht „kein Mietwagen“.
- **Warnungen:** Unfall, Motortausch, ohne ITV, Defekt, Embargo, Import, Taxi/VTC sowie auffällige km/Baujahr-Kombinationen.
- **Motor-Hinweise:** 1.2 PureTech (Zahnriemen in Öl), 1.5 BlueHDi (Steuerkette, Sonderkulanz), 1.2 TCe (Ölverbrauch), trockenes DSG7, Plug-in-Hybride, Privatkauf (+5,5 % ITP).
- **Merken/Ausblenden:** im eigenen Browser gespeichert; gemerkte Autos bleiben als „nicht mehr online“ sichtbar.
- **Eigene Kriterien:** Preis, Baujahr, Sitze, Marken und Ausschlüsse im Reiter *Kriterien* einstellbar; Filter und Kriterien stehen im Link (teilbar).
- **Marktübersicht** je Modell und **Verkauft** (verschwundene Inserate der letzten 60 Tage).

## Benachrichtigung

- **RSS-Feed:** https://rolfsuhr.github.io/autoradar/feed.xml – neue passende Autos und Preissenkungen der letzten 7 Tage (Standard-Kriterien).
- **Telegram (optional):** Bot bei @BotFather anlegen, Token und eigene Chat-ID als Repo-Secrets `TELEGRAM_TOKEN` und `TELEGRAM_CHAT_ID` speichern (Settings → Secrets and variables → Actions). Dann kommt nach jedem täglichen Lauf eine Nachricht.

## Datenqualität

- **Dubletten** (`build.bundle`): gleiche Marke, gleiches Baujahr, gleicher km-Stand (±2) und Preis ±10 %; bei runden km-Ständen nur gleiches Modell, Preis ±3 % und kein anderer Händler; beim selben Händler auf verschiedenen Seiten km ±150. Haupteintrag ist die Händlerseite, Lücken (Farbe, Sitze, Barpreis …) füllen die anderen Inserate.
- **Insel:** Händler inserieren ein Auto oft in allen Filialen – dann gelten alle genannten Inseln, außer die Händlerseite nennt den Standort.
- **Orvecame:** nennt keinen Kilometerstand → Hinweis statt Deal-Bewertung; Autos von Cicar sind als Ex-Mietwagen markiert.
- **Verschwunden/verkauft:** erst nach 3 verpassten Läufen; wieder eingestellte Inserate (neue ID, gleicher km-Stand beim gleichen Händler) übernehmen Erstfund und Preisverlauf des alten Eintrags (`collect.relink`).
- **Sitze:** 2–3 Sitze aus Händler-Feeds gelten als Datenfehler (Domingo Alonso meldet 2 für normale Fünfsitzer).
- **Getriebe:** DSG/EDC/CVT/EAT im Namen und Vollhybride → Automatik.
- **Namen:** Marken und Modelle vereinheitlicht (Citroën/CITROEN, i20/I20, „CITROEN BERLINGO“ → Citroën Berlingo).
- **Deal-Wert:** auf den Barpreis (bekannt oder geschätzt: Werbepreis + üblicher Aufschlag des Händlers). Marktwert = Modell-Niveau + Wertverlustkurve nach Alter und km (gemeinsam geschätzt, große Modelle mit eigener Kurve). Autos mit Warnung stehen in der Deal-Sortierung hinten.

## Wie es funktioniert

- Läuft einmal täglich per GitHub Actions (`.github/workflows/radar.yml`), kostenlos.
- **Eine Datei je Quelle** in `autoradar/`, eingetragen in `collect.SOURCES`:

| Datei | Quelle | Weg |
|---|---|---|
| `autoscout.py` | AutoScout24 | Umkreissuchen, dann streng PLZ 35xxx/38xxx; Inseratsseiten für Barpreis und Ausstattung (höchstens 1500 je Lauf) |
| `cochescom.py` | coches.com | Liste je Provinz |
| `motores.py` | motor.es | Liste je Provinz, u. a. der Bestand von Miguel León |
| `wallapop.py` | wallapop | Suche der Webseite, 3 Umkreise |
| `orvecame.py` | Orvecame | Listen Gebraucht, Km 0, Vorführ- und Neuwagen + Inseratsseiten |
| `domingoalonso.py` | Domingo Alonso | Sitemap + höchstens 350 Inseratsseiten je Lauf (jede Seite alle 7 bzw. 30 Tage) |
| `ocasionplus.py` | OcasionPlus | Liste je Provinz |
| `flexicar.py` | Flexicar | Provinz-, Marken- und Modellseiten + Inseratsseiten |
| `autosroso.py` · `gtcars.py` | Autos Roso · GTCars | Liste |
| `aboutcars.py` | AboutCars | Sitemap + Inseratsseiten |

- **robots.txt:** `net.get` prüft vor jedem Abruf, ob die Seite ihn erlaubt; sonst wird sie nicht abgefragt. Miguel León und Hyundai Canarias verbieten Programmen ihre Bestandsseiten – deshalb kein eigener Sammler.
- **Seiten ohne Sammler** (coches.net, milanuncios, autocasion …): täglich ein Prüfabruf, ob sie erreichbar oder gesperrt sind (`probe.py`).
- **Daten:** Branch `data`, `state/listings.json.gz` (alle Inserate mit Preisverlauf), `state/status.json` (Zustand der Quellen), `state/cache.json` (wann welche Seite gelesen wurde).
- Fällt eine Quelle aus oder liefert sie plötzlich viel weniger, wird nichts als verkauft markiert, und die Seite zeigt oben einen roten Punkt.

## Bedienung

- **Sofort aktualisieren:** Reiter *Actions* → *Autoradar* → *Run workflow*.
- **Kriterien ändern:** `autoradar/config.py`. Nach einer Änderung am Code wird nur die Seite neu gebaut, gesammelt wird einmal täglich oder von Hand.
- **Test:** `pip install -r requirements.txt pytest && python -m pytest -q tests`.

## Grenzen

coches.net und milanuncios sperren Abrufe von GitHub-Servern und verbieten Programmen in der robots.txt das Filtern bzw. Blättern – auch von zu Hause aus. Die milanuncios-App bietet dafür Such-Alarme, coches.net am besten direkt ansehen. buscocoches ist entfernt: Die Seite zeigt für Las Palmas nur Inserate von Dezember 2025 bis Februar 2026. Die Seiten haben keine offiziellen Schnittstellen – ändern sie ihr Format, zeigt die Quelle einen roten Punkt und der Sammler muss angepasst werden.
