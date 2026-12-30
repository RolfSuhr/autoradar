# Autoradar Gran Canaria

**Webseite: https://rolfsuhr.github.io/autoradar/**

Sammelt einmal täglich die Auto-Inserate der Kanaren (Provinz 35 und 38) und zeigt, welche zu den Kriterien passen und welche gute Deals sind.

## Was die Seite kann

- **Angebote:** alle Inserate von AutoScout24, coches.net, coches.com, buscocoches und wallapop bis 20.000 €, höchstens 9 Jahre alt, Insel-Filter. Doppelte Inserate über mehrere Portale werden zusammengefasst („Auch auf“).
- **Kriterien** (Reiter *Kriterien*): Muss = Barpreis bis 20.000 €, unter 10 Jahre, mind. 5 Sitze, max. ca. 4,50 m (Bulli erlaubt), keine Kastenwagen/Kombis, Turbo oder kräftiger Hybrid, gängige Marke. Wunsch = CarPlay, helle Farbe, Stoffsitze, Berganfahrhilfe. Einstellbar in `autoradar/config.py`.
- **Quellen** (Reiter *Quellen*): alle Webseiten mit Status (abgefragt / erreichbar / gesperrt), Zeit der letzten Abfrage und Anzahl Inserate.
- **Bester Deal:** je Modell ein erwarteter Preis nach Baujahr und km (aus allen Inseraten, auch verkauften) → „12 % unter Markt“. Über 35 % darunter = verdächtig.
- **Barpreis:** aus den Feldern von coches.com/buscocoches oder dem Text („precio al contado“, „sin financiar“ …), auch vom selben Auto auf einem anderen Portal. Preise, die nur mit Finanzierung gelten, sind markiert.
- **Neu und Preissenkungen:** jedes Inserat mit erstem Auftauchen und Preisverlauf.
- **Warnungen:** Ex-Mietwagen („procedente de alquiler“, „rent a car“), Unfall, Motortausch, ohne ITV, Defekt, Embargo, Import, Taxi/VTC sowie auffällige km/Baujahr-Kombinationen.
- **Motor-Hinweise:** 1.2 PureTech (Zahnriemen in Öl), 1.5 BlueHDi (Steuerkette, Sonderkulanz), 1.2 TCe (Ölverbrauch), trockenes DSG7, Plug-in-Hybride, Privatkauf (+5,5 % ITP).
- **Merken/Ausblenden:** im eigenen Browser gespeichert; gemerkte Autos bleiben als „nicht mehr online“ sichtbar.
- **Eigene Kriterien:** Preis, Baujahr, Sitze, Marken und Ausschlüsse im Reiter *Kriterien* einstellbar; Filter und Kriterien stehen im Link (teilbar).
- **Marktübersicht** je Modell und **Verkauft** (verschwundene Inserate der letzten 60 Tage).

## Benachrichtigung

- **RSS-Feed:** https://rolfsuhr.github.io/autoradar/feed.xml – neue passende Autos und Preissenkungen der letzten 7 Tage (Standard-Kriterien).
- **Telegram (optional):** Bot bei @BotFather anlegen, Token und eigene Chat-ID als Repo-Secrets `TELEGRAM_TOKEN` und `TELEGRAM_CHAT_ID` speichern (Settings → Secrets and variables → Actions). Dann kommt nach jedem täglichen Lauf eine Nachricht.

## Datenqualität

- **Dubletten:** portalübergreifend (km ±500, Preis ±8 %) und im selben Portal (Filialen eines Händlers: km ±100, Preis ±2 %, gleicher Händler) gebündelt.
- **Verschwunden/verkauft:** erst nach 3 verpassten Läufen; wieder eingestellte Inserate (neue ID, gleiches Auto beim gleichen Händler) übernehmen Erstfund und Preisverlauf des alten Eintrags (`collect.relink`).
- **Sitze:** 2–3 Sitze aus Händler-Feeds gelten als Datenfehler (Domingo Alonso meldet 2 für normale Fünfsitzer).
- **Getriebe:** DSG/EDC/CVT/EAT im Namen und Vollhybride → Automatik.
- **Namen:** Marken und Modelle vereinheitlicht (Citroën/CITROEN, i20/I20, „CITROEN BERLINGO“ → Citroën Berlingo).
- **Deal-Wert:** auf den Barpreis (bekannt oder geschätzt: Werbepreis + üblicher Aufschlag des Händlers). Marktwert = Modell-Niveau + Wertverlustkurve nach Alter und km (gemeinsam geschätzt, große Modelle mit eigener Kurve). Autos mit Warnung stehen in der Deal-Sortierung hinten.

## Wie es funktioniert

- Läuft einmal täglich per GitHub Actions (`.github/workflows/radar.yml`), kostenlos.
- **AutoScout24:** Umkreissuchen (200 km um Santa Cruz de Tenerife und Arrecife), dann streng nur Postleitzahlen 35xxx/38xxx.
- **coches.net / coches.com / buscocoches:** Ergebnislisten je Provinz 35/38 (`cochesnet.py`, `cochescom.py`, `buscocoches.py`). Preisbereiche werden geteilt, bis jeder unter 400 Treffern liegt. Detailseiten (Barpreis, Farbe, Ausstattung) für neue und geänderte Inserate, höchstens 1500 je Lauf (`autoradar/autoscout.py`).
- **wallapop:** Such-Schnittstelle der Webseite, Umkreis um die Inselmitte, nur Koordinaten auf Gran Canaria (`autoradar/wallapop.py`).
- **Andere Webseiten** (coches.net, milanuncios, autocasion, coches.com, motor.es, Händlerseiten): täglich ein Prüfabruf, ob sie erreichbar oder gesperrt sind (`autoradar/probe.py`).
- **Daten:** Branch `data`, `state/listings.json.gz` (alle Inserate mit Preisverlauf), `state/status.json` (Zustand der Quellen).
- Fällt eine Quelle aus oder liefert sie plötzlich viel weniger, wird nichts als verkauft markiert, und die Seite zeigt oben einen roten Punkt.

## Bedienung

- **Sofort aktualisieren:** Reiter *Actions* → *Autoradar* → *Run workflow*.
- **Kriterien ändern:** `autoradar/config.py`.
- **Test:** `pip install -r requirements.txt pytest && python -m pytest -q tests`.

## Grenzen

coches.net und milanuncios sperren automatische Abrufe von Servern. Dafür bräuchte es später einen Sammler an einem Heimanschluss (z. B. Raspberry Pi mit echtem Browser), der seine Funde in dieses Repo schickt. Die Portale haben keine offiziellen Schnittstellen – ändern sie ihr Format, muss der Sammler angepasst werden.
