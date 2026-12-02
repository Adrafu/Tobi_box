# Goldfisch-Review: Ladeschutz für den Akku (Entwurf Rev. 1)

Geprüft: `design_draft.md` gegen `concepts_brief.md`, `research_pisugar.md`, den Code in `box/src/tobibox/` und
`homeassistant/custom_components/tobibox/` und die Verträge in `docs/protocol/`. Nichts geändert außer diesem Bericht.

## Zusammenfassung

Der Entwurf ist im Kern stimmig: Ladeschutz in der Box setzen, Ist bei jeder Messung prüfen, Soll je Box aus HA, eigenes
dauerhaftes Thema nach dem Muster von `tobibox/auswahl`. Die Annahmen über `Power.pruefe`, `PiSugarStrom.lader()` und den
Statusversand stimmen. Die größten Lücken sind: (1) der neue Aufruf in `Power.pruefe` darf die Tiefstand-Prüfung nie
ausbremsen, (2) der Entwurf sagt nicht, wo das Soll auf der Box liegt und wie `power` die Uhr und `zeit_ok` bekommt, (3) das
Ereignis `boxen.geaendert` löst bei einer reinen Soll-Änderung nach dem heutigen Vertrag gar nicht aus, (4) die Rollenfolge
Mosquitto-Rechte, Box, Integration fehlt, (5) die Anzeige „am Strom“ nur mit Ladeschutz ist unnötig kompliziert: „lädt“ stimmt
heute schon nicht, wenn der Akku voll ist. Einfacher und ohne Verstoß gegen L1 bis L6 geht es in zwei Stufen (Box zuerst).
Vor der Freigabe der Vertragsänderung sind G1 bis G6 zu klären.

## Befunde

### G1 · hoch · Neuer Aufruf darf den Tiefstand-Pfad nicht stören
Fundstelle: `box/src/tobibox/power.py:281-300` (`pruefe`), `:341-350` (`lauf`), Entwurf 4.2.
Problem: `pruefe` bricht bei einem `PiSugarFehler` aus `lader()`/`akku()` sofort ab (Zeile 287-289). Fügt man `get
battery_input_protect_enabled` und `set_battery_input_protect` vorn oder in denselben `try`-Block ein, kann ein Fehler dort
(ältere Server-Version mit unbekanntem Befehl, Fehlerzeile, Zeitüberschreitung 3 s je Verbindung) `AkkuStand`, `LaderGeaendert`,
Warnung und **Tiefstand** (Schutz vor leerem Akku, Zeile 296-299) überspringen. Der Akku-Schutz hängt an dieser Funktion.
Vorschlag: Ladeschutz-Prüfung als eigene Methode (`_ladeschutz_pruefen`) **nach** den bisherigen Meldungen, in eigenem
`try/except Exception` (Muster `lauf`, Zeile 347-349), mit eigener Warnung „einmal je Ausfall“. Test: Ladeschutz-Abfrage wirft
→ `AkkuTiefstand` kommt trotzdem. Ebenso `start()` (Zeile 276: `neu.extend(await self.pruefe())`).

### G2 · hoch · Wo liegt das Soll auf der Box, und woher kommt die Uhr?
Fundstelle: Entwurf 4.1, 4.2, 5 (P5), `power.py:205-248` (`__init__`, `aus_konfig`), `box/src/tobibox/ha.py:402-452`.
Problem: `power` kennt weder das Modul `ha` noch eine Wanduhr. Der Entwurf sagt nur „`power` bekommt das Soll vom Modul `ha`“.
Offen: wer erzeugt und lädt `var/einstellungen.json` (Start **vor** MQTT, P5)? Wie kommt `jetzt` und `zeit_ok` in die
Auswertung von `aus_bis`? `Power` hat nur `Zeitquelle` (`net.py:195-235`, Feld `vertrauenswuerdig`), die Wanduhr müsste
`time.time()` mit Einspeisung für Tests sein. Ohne `[mqtt]` gibt es kein Modul `ha`, der Schutz soll aber trotzdem laufen (P6).
Vorschlag: ein kleines reines Modul `ladeschutz.py` (Soll-Datensatz, Auswertung `schutz_an(soll, bis, jetzt, zeit_ok)`, Speicher
`var/einstellungen.json` nach dem Muster `AuswahlSpeicher`), in `app.py` erzeugt und an **beide** gegeben: `Power` (liest Soll,
schreibt Ist) und `ha` (nimmt Nachricht an, schreibt Soll, liest Ist für `_zusatz`). Dann braucht es kein Kern-Ereignis, und die
Statuszeile kommt aus demselben Objekt. In `data-model.md` 1.6 (Wer schreibt welche Datei) und 1.7 (Schreibbudget) eintragen:
**nur schreiben, wenn sich Soll oder `bis` ändern** (die retained Nachricht kommt bei jedem Verbinden erneut).

### G3 · hoch · `boxen.geaendert` löst bei Soll-Änderung nicht aus
Fundstelle: `docs/protocol/ha-websocket-v1.md:1940` (4.1 „…wenn sich `online`, `status` oder `konfig_stand` änderte“),
`homeassistant/custom_components/tobibox/hub.py:462-479` (`box_objekt`), Entwurf 5.
Problem: `ladeschutz_soll` kommt nicht aus `status`, sondern aus dem HA-Speicher. Ändert Tobias den Schalter, ändert sich weder
`online` noch `status` noch `konfig_stand` (die Box meldet erst später). Das Ereignis aus Entwurf 5 passt also nicht zur
Auslösebedingung; ein zweites geöffnetes Fenster zeigt den alten Stand. Vorschlag: 4.1 um „oder `ladeschutz_soll`“ erweitern
(in der Vertragsliste Abschnitt 7 ergänzen) und im Hub nach `ladeschutz_setzen`, nach dem Ablauf der 24 Stunden und nach dem
Neuplanen das Ereignis auslösen.

### G4 · hoch · Reihenfolge der Einführung: Mosquitto-Recht zuerst
Fundstelle: Entwurf 7 (letzter Absatz) und 12, `docs/protocol/mqtt-v1.md:942-1010`, `box/src/tobibox/ha.py:111-112, 281-286`.
Problem: Der Entwurf sagt „zuerst die Box, dann die Integration“. Die Box abonniert das Thema aber sofort; ohne das Leserecht
gibt es bei jedem Verbinden eine abgelehnte Abonnierung (ERROR im Protokoll `ha/abonnieren/abgelehnt`, Zeile 284), und die
Integration veröffentlicht ins Leere. Außerdem steht in der Vertragsliste nur die Zeile `pattern read tobibox/%u/einstellungen`;
die echten Konten laufen in der Form mit `user` je Box (`topic read tobibox/box1/einstellungen`, mqtt-v1 Zeile 965ff.).
Vorschlag: Reihenfolge ACL (Datei `accesscontrollist` + Add-on-Neustart, nur nach Tobias' Ja) → Box → Integration → Seite; beide
Formen (`topic` je Konto und `pattern`) in die Vertragsänderung, dazu `accesscontrollist.example` und `docs/betrieb/mqtt-konten.md`.
Der Neustart des Mosquitto-Add-ons unterbricht kurz alle Verbindungen (Boxen verbinden mit 1/2/5/10/30 s neu); das gehört in die
Abnahmeanleitung.

### G5 · mittel · Thema `tobibox/<box>/einstellungen`: richtig, aber Regeln vollständig nachziehen
Fundstelle: `mqtt-v1.md:57-103` (Grundsätze, Themenbaum), `:828-846` (5.4), `:1013-1034` (8), Entwurf 3 (P3), 7.
Bewertung: Ein eigenes retained Thema je Box ist hier richtig. `tobibox/config` ist für alle gleich, trägt eine Revision „ein
Mensch hat etwas geändert“ (Rollout, „veraltet“-Anzeige, 256 KiB, Export) und würde bei jedem Schalter alle Boxen als „veraltet“
zeigen. `…/cmd` ist nicht retained und hat Ablaufzeit, `zeit_unsicher` lehnt dort ab (mqtt-v1 3.7); eine Box, die beim Klick offline
ist, bekäme nie etwas. `…/ui/…` geht in die falsche Richtung. Unbekannte Boxen-Themen ohne Version sind nach Abschnitt 8 ohne
Erhöhung von `v` erlaubt (Zeile 1025, „ein neues Thema, das alte Boxen nicht abonnieren“).
Lücken in der Vertragsliste (Entwurf 7):
- Abschnitt 2: der Satz „Es gibt keine weiteren Themen“ und die Zeile „Die Box schreibt nie auf …“ (Zeile 103) nennen das neue Thema
  nicht; Abschnitt 1 (Größe: 64 KiB reicht, so festhalten).
- Abschnitt 4.4 (Verbinden, Abonnieren-Liste, Zeile 727) und 8 (Zeile 1025) nennen `tobibox/auswahl` als Beispiel; Thema ergänzen.
- Revisionsregel: eigener Absatz „5.5“ analog 5.4 (gleich = still, kleiner = nicht angenommen), sonst weiß niemand, ob es ein
  `auswahl_abgelehnt`-Gegenstück gibt. Vorschlag: bei zu niedriger Revision **nur** Protokollzeile, kein neues Ereignis.
- 6.2 Discovery: gar kein Sensor nötig (F3 „nein“), das in der Liste ausdrücklich sagen.
- Name: `einstellungen` ist leicht zu verwechseln mit dem HA-Befehl `tobibox/einstellungen/set` und der Seite „Einstellungen“
  (beides **globale** Einstellungen in `tobibox/config`). Besser z. B. `tobibox/<box>/box_einstellungen` oder `…/ladeschutz`;
  für künftige Einstellungen je Box ist der allgemeine Name sinnvoll, dann aber den Unterschied im Vertrag benennen.

### G6 · mittel · Revisionsregel: ein Ausreißer sperrt die Box
Fundstelle: Entwurf 7 (Zeile `mqtt-v1.md 2, 3`), `mqtt-v1.md:828-846`, `homeassistant/custom_components/tobibox/auswahl.py:324` (`naechste_revision`).
Problem: „Box nimmt nur höhere Revision an“ plus `revision = Unix-Zeit` heißt: Hat HA einmal bei falscher (zu später) Uhr
veröffentlicht, lehnt die Box alle späteren Nachrichten still ab, auch „Ladeschutz aus für die Reise“. Das trifft ausgerechnet die
Einstellung, die man vor der Reise schnell braucht. Bei der Auswahl ist das tragbar (es gibt `liste_id`, Abnahme, Anzeige
`abgelehnt`), hier nicht. Die Nachricht ist ein reiner Zustand (letzter gewinnt, QoS 1 über eine dauerhafte Sitzung kommt in
Reihenfolge).
Vorschlag (einfacher): **keine Revision**; Box nimmt jede gültige Nachricht an, speichert nur bei Änderung. Doppelte Zustellung ist
harmlos (idempotent). Wenn Revision bleiben soll: Status meldet `ladeschutz.revision` (Echo), und HA zeigt „nicht übernommen“
nach dem Echo statt nach „1 min“ (siehe G10), dazu ein dokumentierter Ausweg.

### G7 · mittel · Verhalten bei Soll ≠ Ist: Protokoll und Befehle begrenzen
Fundstelle: Entwurf 4.2, 4.3, 12; `power.py:129-145` (jeder Befehl öffnet eine eigene Verbindung).
Problem: Verliert der PiSugar den Schutz regelmäßig oder gibt `set` `done`, ohne dass `get` es bestätigt (z. B. Schreibschutz-Register
0x0B bei Firmware v1.3.4, siehe `research_pisugar.md` Schritt 1), setzt die Box alle 10 s neu und schreibt jedes Mal eine
Protokollzeile (`gesetzt`) → Protokoll und SD-Karte füllen sich. Das Ereignis `ladeschutz_nicht_gesetzt` meldet nur einmal.
Vorschlag: „Wiederholen“ mit Rückzug: nach `set` im nächsten Durchgang prüfen; nach 3 vergeblichen Versuchen ein `fehler`,
dann nur noch alle 5 Minuten versuchen; Protokollzeile nur beim ersten Setzen je Grund und bei jedem Wechsel `gesetzt → verloren`.
Zähler `ladeschutz.versuche` im Status (nur zur Diagnose) wäre billig. Test dafür ergänzen (Abschnitt 8).

### G8 · mittel · `aus_bis` und Uhr: Fälle, die nicht ausgeschrieben sind
Fundstelle: Entwurf 3 (P4), 4.1.
- Unsichere Uhr nach Neustart ohne plausible RTC: Der Schutz bleibt dann **unbegrenzt aus**, auch wenn `bis` Tage zurückliegt
  (Reise vorbei, Box im Schrank, Akku auf 100 % bis jemand HA öffnet). Das ist die gewollte „sichere Seite“ (voll statt leer),
  aber unbefristet; wenigstens im Status und in der Seite sichtbar machen („Uhr unsicher, Ladeschutz bleibt aus“) und mit
  `[strom]`-Sicherung begrenzen (z. B. nach 7 Tagen seit dem letzten Nachrichtenstand auch ohne sichere Uhr an, gemessen mit
  `time.monotonic` seit Start? nur sinnvoll, wenn der Stand `geaendert_am` in der Datei steht).
- `soll` im Status bleibt `aus_bis`, auch wenn `bis` abgelaufen und `an=true` ist (4.1 sagt es, 4.3 nicht klar). Besser:
  Feld `abgelaufen` oder `soll` bleibt, HA/Seite werten `an` aus. Seite: „Aus bis …“ nur zeigen, wenn `an=false`.
- Ablauf nach dem Neustart einer Box mit Soll aus der Datei und `bis` in der Zukunft, aber Uhr sicher erst nach NTP-Sprung: die
  Auswertung muss bei jeder Messung neu laufen (Entwurf 4.2 sagt „alle `intervall_s`“, ok), und beim Wechsel der Uhr von
  „unsicher“ auf „sicher“ kein Zwischenzustand „an“ (Uhr springt zurück/vor). Test: Zeitquelle `unbekannt` → `rtc` mit `bis`
  in der Zukunft/Vergangenheit.
- Kaputte `bis`-Werte (negativ, Gleitkommazahl, Text, `bool`, über 2^53): wie `ist_ganz` bei `auswahl.py` prüfen; ungültig →
  Nachricht verwerfen, Stand bleibt, `fehler` mit Code (neu, z. B. `einstellungen_ungueltig`; bei `auswahl_ungueltig` gibt es das
  Vorbild, `ha.py:896-898`). Fehlt in 4.3/7.
- `aus_bis` ohne `bis`, `aus` mit `bis`, unbekannter `soll`: Regel festlegen (verwerfen).
- Nachricht mit größerem `v` (`ha.py:_lies_json` meldet `v_unbekannt`): der bisherige Stand bleibt; so nennen.

### G9 · mittel · HA-Teil: Speicherort, Zeitpunkt, Reload
Fundstelle: Entwurf 5; `homeassistant/custom_components/tobibox/store.py:50-51, 421`, `hub.py:252-258, 273`, `hoerstelle.py:80`, `mqtt.py:163-166`.
- „im Speicher der Integration (neuer Schlüssel in der vorhandenen Datei der Einstellungen)“ ist missverständlich: Die
  „Einstellungen“ (`store.py`, `einstellungen_aus`, Zeile 268) sind **Teil der Konfiguration** (`tobibox/config`, mit Revision,
  Export, Sicherung). Dort dürfen sie nicht hinein (siehe G5). Nötig ist ein eigener Store (`Store(hass, …, "tobibox.boxen")`,
  Muster `tobibox.favoriten`, `data-model.md` 12.2) mit Version, Schreibbudget und Aufnahme in `data-model.md`.
- Zeitpunkt: `async_track_point_in_time` und Abmelden über `hub._abmelden` (wie die Timer in `hub.py:252-258`), Neuplanen nach
  Reload der Integration; jede neue Wahl (`an`, `aus`, `aus_24h`) **bricht den alten Zeitpunkt ab** (nicht erwähnt).
- Veröffentlichen beim Start „für jede bekannte Box“: Boxen kennt HA erst aus `mqtt.boxen`; eine Box, die HA noch nie gesehen hat,
  bekommt nichts (bleibt bei Vorgabe `an`) — so sagen. Unbekannte Box im Befehl: `box_unbekannt`.
- Veröffentlichen nur nach PUBACK (wie `veroeffentliche_auswahl`) und Zurückmeldung `mqtt_nicht_verbunden`, dazu Verhalten, wenn
  HA nicht verbunden ist (Soll wird gespeichert und beim Verbinden nachgeholt, Seite zeigt „wird übernommen“).
- Rechte: `alltag` ist vertretbar (nur Akkulaufzeit, nichts geht verloren). Gegenvorschlag: „24 Stunden aus“ für alle,
  „dauerhaft aus“ nur Administratoren, damit eine Fehlbedienung nicht Monate unbemerkt bleibt. Entscheidung F2 so aufteilen.
- Vertragsliste Abschnitt 7 ergänzen um: `ha-websocket-v1.md` Übersichtstabelle (Zeile 332ff.), 2.1, 2.3 (Zusammenhang MQTT,
  Zeile 296: „veröffentlicht …“), 4.1 (G3), Fehlertabelle (`modus_ungueltig`, `box_unbekannt`, `mqtt_nicht_verbunden`), 14.1
  (Fähigkeit, in `const.py:200` `FAEHIGKEITEN` und im Frontend prüfen), Box-Objekt 3.7 (Feld `ladeschutz_soll`); außerdem
  `mqtt-v1.md` Beispieltext in 3.3 (Status-Beispiel Zeile ~248) und die Tabelle der Statusfelder.
- Zusätzlich: Box-Objekt liefert `ladeschutz_soll` für Nicht-Administratoren genauso (nur Anzeige); `boxen/list` hat Recht `lesen`.

### G10 · mittel · Seite: Hinweis „noch nicht übernommen“ besser über ein Echo
Fundstelle: Entwurf 6.
Problem: „`an` ≠ `ist`, länger als 1 min“ vergleicht nur Box-intern. Fall: HA hat gerade „aus“ gesetzt, die Box ist online, aber
hat die neue Nachricht noch nicht (Status kommt frühestens nach `STATUS_MIN_ABSTAND_S`, `ha.py:623-627`): Das Soll der Box ist
noch das alte, `an` = `ist`, kein Hinweis, obwohl die Einstellung nicht gilt. Vorschlag: die Box meldet in `status.ladeschutz`
Soll und `bis` (tut sie) und HA vergleicht `(soll, bis)` der Box mit dem eigenen Soll; abweichend und online → „wird übernommen“,
abweichend länger als 2 Minuten → „noch nicht übernommen“. Kein Zeitvergleich im Browser nötig, HA liefert `ladeschutz_abweichung`
oder die Seite rechnet aus `ladeschutz_soll` und `status.ladeschutz`. `ist === null` (Server nicht erreichbar, Mac) sollte einen
eigenen Text bekommen („Der Ladeschutz lässt sich gerade nicht lesen.“).

### G11 · mittel · „am Strom“ statt „lädt“: einfacher und überall gleich
Fundstelle: `frontend/texte.js:229` (`akku_laedt`), `:700-760` (`statusSatz`, drei Stellen mit `laedt`), `:889`
(`akku_laedt` Detailseite), `frontend/seiten/box.js:47`, `frontend/seiten/geraete.js:212, 221`, Design `ha-oberflaeche.md` 5.1.1
(Tabelle, Zeile 349) und 5.1.2 (Zeile 363), `mqtt-v1.md:183, 886` (Sensor „Lader“ mit `device_class battery_charging`).
Problem: „lädt“ hängt heute schon an `lader` = **Strom am Eingang** (Ein/Aus, 10.11.), nicht an „lädt wirklich“. Ein voller Akku
am Netzteil zeigt also heute schon fälschlich „lädt“. Der Entwurf macht daraus zwei Fälle (mit/ohne Ladeschutz, Entwurf 6), und
die Startseiten- und Geräte-Karten (`statusSatz`) blieben „lädt“, nur die Detailseite wäre anders. Das widerspricht P7 selbst
(„in HA nur noch ohne Ladeschutz“). Der Entwurf nennt die Stellen nicht.
Vorschlag: **überall** „am Strom“ statt „lädt“ (zwei Texte in `texte.js`, Tests und Prototyp nachziehen), keine Abhängigkeit vom
Ladeschutz-Status, keine Unterscheidung nötig. Der Satz „Akku ≤ 20 % ohne Laden“ (`texte.js:751`) bleibt unverändert, weil er auf
`lader` prüft. Der Sensor „Lader“ in der Discovery behält seine Bedeutung („Strom am Eingang“); die Geräteklasse
`battery_charging` zeigt in HA „Lädt/Lädt nicht“ und wird künftig mit Ladeschutz täuschen: in 6.2 entweder auf `plug` ändern
(Entscheidung Tobias, vorhandene Dashboards und Automationen prüfen, `home-assistant-dashboards`) oder bewusst lassen und
notieren. Wer die Zweiteilung trotzdem will: dann `statusSatz` und die Detailseite beide an `status.ladeschutz.ist === true` hängen.

### G12 · mittel · Risiko: Akku fällt am Netzteil, ohne dass die Box es merkt (M2 als Tor)
Fundstelle: Entwurf 4.4, 10 (M2); `power.py:321-339` (`_tiefstand_pruefen`: nur bei `am_lader is False`), `:302-319`.
Problem: Läuft der Pi mit aktivem Schutz nicht aus dem Netzteil (der Akku speist ihn, solange das Laden steht), sinkt der Akku **bei
`lader = true`**; Warnung, Tiefstand und kontrolliertes Herunterfahren greifen dann nicht (beide nur ohne Strom). Der PiSugar lädt
nach dem Absinken zwar wieder an (Hysterese), aber die Grenzen sind unbekannt. M2 steht im Entwurf nur als „Nutzen sinkt“; es ist
aber ein **Sicherheitskriterium**. Vorschlag: M1 bis M3 vor LS1 als Tor („kein Einsatz auf der zweiten Box vor …“), M2 mit
Messwerten über mehrere Stunden (`akku-log.csv` läuft); bei „Akku sinkt am Netzteil auf unter 50 %“ Abbruch des Verfahrens. Dazu eine
Schutzregel in `power`: fällt der Akku mit aktivem Schutz und Strom am Eingang unter einen Wert (z. B. 30 %), Schutz sofort aus
(`grund = "akku_faellt"`), Fehlermeldung. Das ist billig und deckt den Fall ab.

### G13 · gering · Annahmen zum Code: Treffer und kleine Abweichungen
- `Power.pruefe` alle `intervall_s`: stimmt (`power.py:341-350`, Vorgabe 10 s, `config.py:389`).
- `PiSugarStrom.lader()` mit Rückfall auf `battery_charging`: stimmt (`power.py:156-162`). Der Rückfall greift nur bei
  `PiSugarFehler` aus `battery_power_plugged`, nicht bei einem Wert `None`. P8 gilt; M4 prüfen, aber der Rückfall ist ohnehin
  selten. Kein Handlungsbedarf, nur „Messung M4 bestätigt“ nicht als Voraussetzung eintragen.
- „Statusversand nur bei Änderung“: stimmt (`ha.py:614-628`, mit Mindestabstand und Herzschlag `STATUS_ALLE_S`). Ein flackerndes
  `ist` löst Status im Takt `STATUS_MIN_ABSTAND_S` aus: harmlos, aber G7.
- Abonnieren: `ThemenSatz.abonnements()` (`ha.py:111-112`), Verarbeitung `verarbeite` (`ha.py:~771-790`, Auswahl in Zeile 796). Neues
  Thema braucht dort einen Zweig und einen Eintrag in `abonnements()`; die Prüfung `_lies_json` (Größe, JSON, `v`) lässt sich
  wiederverwenden (`ha.py:~815-835`).
- Antwortformat des Servers für `get battery_input_protect_enabled` und `set_…`: `parse_antwort` prüft den Namen im Präfix
  (`power.py:102-107`). Der Alias `get input_protect` meldet vermutlich einen anderen Namen; nur der Name aus der Messung
  (Schritt 2) verwenden und die Setter-Antwort `done` mit der Präfixform am Pi bestätigen (Entwurf sagt nichts, `research_pisugar.md`
  nennt „am Pi zu prüfen“).
- `[strom] ladeschutz`: `_STROM_SCHLUESSEL` und `_pruefe_strom` (`config.py:261-266, 355-392`) kennen den Schlüssel nicht; sonst
  wirft ein `ladeschutz = false` in der `tobibox.toml` einen Konfigurationsfehler (Schlüssel unbekannt). `core-interface.md` Abschnitt 9
  und die Beispieldatei `box/config/tobibox.example.toml` (falls vorhanden) mitnehmen; Datentyp prüfen (nur `true`/`false`, wie
  `taste_pisugar`, `config.py:379`).
- `SimStrom` hat bisher nur `setze(akku, lader, rtc)` (`power.py:72-79`); `tobibox sim power --ladeschutz` ist neuer CLI-Teil in
  `cli.py`/`app.py:443-452` (nicht im Entwurf aufgeführt).

### G14 · gering · Statusfeld und Fehlercode: eine Ebene weniger
Fundstelle: Entwurf 4.3, 7 (`mqtt-v1.md 3.3, 3.4`).
Vorschlag: Der Fehlercode `ladeschutz_nicht_gesetzt` (mqtt-v1 3.4) ist verzichtbar; HA kann aus `ladeschutz.an != ladeschutz.ist` selbst
die Meldung ableiten (G10), die Box schreibt eine Protokollzeile (G7). Das spart eine Vertragszeile und einen Fall in der Technik-Ansicht.
Ausnahme: wenn Tobias die Meldung in „Technik › Meldungen“ will, dann behalten und `baustein = "power"` nennen. Felder `bis` und `soll`
nur bei Bedarf (`soll`, `bis`, `an`, `ist` genügen; `geaendert_am`, `geaendert_von` im HA-Speicher sind nützlich, aber nicht nötig).

### G15 · gering · Reihenfolge der Auswertung bei Start ohne MQTT und ohne `var/`
Fundstelle: Entwurf 4.1, P5, P6.
Fälle ergänzen: `var/einstellungen.json` fehlt (Vorgabe `an`), ist leer, kaputt oder von neuerer Version (`v` größer): Vorgabe `an`, ein
Protokollhinweis, **die kaputte Datei nicht überschreiben**, bis eine gültige Nachricht kommt (wie `.bak`-Regel in `data-model.md` 1.3).
Der Mac (`quelle = sim`) hat keinen Schutz (`ist = null`): Status `ladeschutz.ist = null`, die Seite zeigt keine Verwunderung.
Leere Nutzlast auf dem Thema (HA löscht die retained Nachricht, z. B. Add-on neu eingerichtet): Soll bleibt wie gespeichert (Muster
`_auswahl`, `ha.py:879-885` „Eine leere Nachricht ändert nichts“) — im Entwurf festschreiben, sonst fällt ein Reisender auf `an`.

### G16 · gering · Ablauf der Abnahme (Abschnitt 8)
Der Test „Zeitpunkt im Speicher von Hand vorziehen“ ist in HA ein Eingriff in `.storage` (nicht ohne Neustart wirksam, und gegen
die Regel „nichts nebenher im echten HA“). Besser ein Testschalter in der Box-Auswertung (`jetzt` verschoben per `tobibox sim`) und in
HA einen Unit-Test; am Pi nur: „24 Stunden aus“ klicken, `status` prüfen, nicht auf den Ablauf warten. Den Ablauf der Box testen
mit einer von Hand veröffentlichten Nachricht `aus_bis = jetzt + 120` (nur mit Tobias' Ja, aus dem Terminal des Mosquitto-Add-ons).

## Antworten auf die sieben Prüfpunkte (Kurzfassung)

1. **Box-Verhalten:** im Kern vollständig, aber ohne die Fälle aus G1, G2, G7, G8, G15 nicht widerspruchsfrei. Notbremse
   `[strom] ladeschutz = false` ist gut, braucht aber den Konfigurationsschlüssel (G13) und sollte im Status als
   `ist = null`/`an = null` sichtbar sein.
2. **Thema:** ein eigenes retained Thema ist richtig (G5), mit nachgezogenen Abschnitten 1, 2, 4.4, 7, 8 und mit besserem Namen;
   Revision besser weglassen (G6).
3. **Annahmen zum Code:** stimmen bis auf G1, G2, G13.
4. **HA-Teil:** Lücken in G3, G9, G10.
5. **Seite:** „am Strom“ überall statt „lädt“ (G11).
6. **Risiken:** Tiefstand-Pfad (G1), Protokoll (G7), unbefristetes „aus“ bei unsicherer Uhr (G8), Akku fällt am Netzteil (G12). „Akku lädt
   nie wieder“ ist nach Hersteller-Doku wenig wahrscheinlich (Schalter fällt beim Ausschalten wieder auf „an“), aber nur M1 bis M3
   belegen es.
7. **Umfang:** zwei Stufen (unten), ohne L1 bis L6 zu verletzen.

## Vorschlag für einen kleineren ersten Schritt

- **Stufe 1 (Box allein, kein Vertrag, kein HA-Eingriff, sofort messbar):** `power.py` setzt und prüft den Schutz (G1, G7), `[strom]
  ladeschutz` (Vorgabe `an`) mit Notbremse, Ist und Soll `an` im Status (neues optionales Feld, Mindestvertrag: nur 3.3). Das erfüllt L1,
  L2 (je Box in `tobibox.toml`), L5, L6 und Tobias' Hauptwunsch („nicht dauernd 100 %“) und liefert die Daten M1 bis M4 an beiden Boxen. Die
  Vertragsänderung für das Statusfeld ist klein (nur additiv, `v` bleibt 1).
- **Stufe 2 (HA, L3 und L4):** Thema, Befehl, Seite wie im Entwurf, aber mit den Ergänzungen G2 bis G6, G9 bis G11. Erst nach M1/M2 und
  Tobias' Ja zur Vertragsänderung und zum Add-on-Neustart.
- Was entfallen kann: Revision (G6), Fehlercode (G14), Unterscheidung „am Strom/lädt“ (G11), F3-Entität. Was nicht entfallen darf: Mosquitto-Recht
  vor der Box (G4), eigener Speicher in HA (G9), Ereignis bei Soll-Änderung (G3).
