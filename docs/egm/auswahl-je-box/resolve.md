# Auswahl je Box: Resolve

EGM-Schritt 4. Grundlage: `design_draft.md` Rev. 1, Reviews `review_goldfisch_box.md` (GB-1 bis GB-22) und
`review_goldfisch_ha.md` (GH-1 bis GH-20).

## Runde 1 (01.12.) — Entscheidungen von Tobias

| Nr. | Frage | Entscheidung Tobias | Löst |
|---|---|---|---|
| R1 | Wie kommt die Auswahl zur Box? | **Eigenes retained MQTT-Thema `tobibox/auswahl` mit eigener Revision**, nicht in `config.json`. Zuordnungen, Konfliktschutz (`erwartet_revision`) und die frühere-Stände-Rotation bleiben unberührt | GB-5, GB-6, GH-1, GH-2, GH-4, GH-6 |
| R2 | Schutz gegen Massenlöschung | **Grenze plus Bestätigung:** Würde ein Sync mehr als 25 % der Medien auf der Box löschen, wartet die Box; HA zeigt „Box will X GB löschen“ mit Knopf „Bestätigen“. Zusätzlich rechnet HA die Auswahl erst nach vollständiger Prüfung der Bibliothek | GB-3, GH-3, GH-10 |
| R3 | Rechte | **Häkchen `alltag`, Altersgrenze `admin`** (wie `lesezeichen_tage`) | GH-9 |
| R4 | Vorrang auf voller Karte | **Verdrängen:** Niedrigerer Vorrang wird gelöscht, wenn Platz für höheren gebraucht wird. Unter den Tobies kommt die **jüngste Zuordnung zuerst** | GB-4, GH-11 |

Dazu die Antworten F1–F6 (Tobias, 01.12.) im `concepts_brief.md`.

## Runde 1 — Festlegungen der Projektleitung (PL)

Umgesetzt in `design_draft.md` Rev. 2 (01.12.). Abschnittsnummern beziehen sich darauf. „E“ = eingearbeitet, „(PL)“ = eigene Festlegung der Projektleitung, „O1“ bis „O7“ = offen für Tobias (Abschnitt 11 des Entwurfs).

| Nr. | Befund | Erledigung |
|---|---|---|
| GB-1 | Reihenfolge der Filterregeln fehlt, Cover und Systemdateien kämen mit | E: 5.3 Schritt 3 (Regelreihenfolge, `--exclude=*` am Ende); Test 8 |
| GB-2 | `--exclude=/*` hält Geschwister-Folgen nicht draußen | E: 5.3 Schritt 3 (letzte Regel `--exclude=*`) |
| GB-3 | Aufräumen ohne Schutz gegen gültige, aber falsche Auswahl | E über R2: 5.4 (Grenze 25 %, Bestätigung). Karenz (b) abgelehnt, weil R2 sie ersetzt; (c) Wechsel `liste_id` durch 5.4 gedeckt (PL) |
| GB-4 | Platzrechnung widerspricht Reihenfolge, Vorrang nicht durchsetzbar | E über R4/F5: 5.2, 5.3 (Verdrängen, Löschen vor Holen nur wenn nötig, Löschreihenfolge) |
| GB-5 | `auswahl` kann 256 KiB reißen | E über R1: 4.5 (eigenes Thema, eigene Grenze, Kürzen am Ende, `gekuerzt`); Test |
| GB-6 | Fehler in `auswahl` darf Konfiguration nicht ablehnen; Prüfregeln fehlen | E: 4.5 (getrennte Prüfung), 5.1 (`parse_auswahl`, Prüfregeln für `ordner`) |
| GB-7 | Sonderzeichen: Maskieren und Gleichheit | E: 5.1 (`_maskiere`, unveränderter Vergleich), 4.5 (nicht darstellbare Namen weglassen); Tests |
| GB-8 | Quelle der Größen, Abweichung, `f_bavail` | E: 5.2 Punkte 1 und 3 (Größen aus `--list-only`, `max(0, …)`, `f_bavail`), 5.3 Schritt 2 (Trockenlauf als Sicherheitsnetz) |
| GB-9 | Ordner fehlt auf dem NAS: keine Meldung, alte Kopie gelöscht | E: 5.2 Punkt 2 (`nicht_gefunden`) |
| GB-10 | Aufräum-Löschungen erreichen die Bibliothek nicht | E: 5.3 Schritt 5 (`SyncFertig.geloescht` inkl. Aufräumen, `weggelassen`) |
| GB-11 | Mehrere Einträge je Ordner; Definition „Folge“ beim Löschen | E: 5.1 (Zusammenfassen je Ordner), 5.3 Schritt 4 (nur Audio und Unterordner mit Audio) |
| GB-12 | Strenge Reihenfolge widerspricht S3; Dauerauslöser | E für den Auslöser: 5.5 (Weggelassenes zählt nicht, Sperre je Revision). **Offen O1** für das Überspringen in `immer`/`tobie` |
| GB-13 | Verdrahtung auf der Box nicht beschrieben | E: 5.5 (`ev.AuswahlNeu`, Haken, `app.py`, Literale, Status), 7 |
| GB-14 | Status `auswahl`: Haltbarkeit und Größe | E: 5.6 (`var/auswahl.json`, begrenzte Beispiele), 7 (`data-model.md` 1.6/1.7) |
| GB-15 | Aufräumen: Abbruch, Netzverlust, spielende Serie, MPD | E: 5.3 Schritte 0 und 4 (Umbenennen in `.loeschen-<n>`, `currentsong` und `playlistinfo` vor jedem Ordner, `netz_weg` ignoriert) |
| GB-16 | Reste in `.rsync-partial` und `.rsync-tmp` belegen Platz | E: 5.3 Schritt 0, 5.2 Punkt 3 |
| GB-17 | Befehlszeile mit bis zu 4 000 Regeln | E: 5.3 Schritt 3 (`--include-from`, `var/auswahl.filter`, 600, atomar) |
| GB-18 | Nenner des 20-%-Schutzes; Sperre blockiert S3 | E: 5.3 Schritt 3 (Nenner = Dateien in eingeschlossenen Ordnern; Warten auf Bestätigung statt Dauerblock), 5.4 |
| GB-19 | Log-Lärm durch Folgen-Ziele | E: 5.6 (zusammenfassende Zeile) |
| GB-20 | P7: fehlendes Feld kippt in „alles spiegeln“ | E: P7 neu gefasst (hat die Box schon einmal eine Auswahl umgesetzt, behält sie ihren Stand), 5.1 |
| GB-21 | Faktenprüfung, Widersprüche, Fundstellen | E: Fundstellen korrigiert (`mqtt-v1.md` 3.1/3.3/3.7/6.2/7, `core-interface.md` 3.6/4, `app.py:558-568`, `data-model.md` 3 als Beleg für Zeiger); Widersprüche aufgelöst, `fehlt_mb` definiert (5.2 Punkt 6) |
| GB-22 | Testlücken | E: Abschnitt 8 erweitert |
| GH-1 | `stand` erzeugt bei jeder Rechnung eine Revision | E über R1: 4.3, 4.5 (kein Zeitstempel, `auswahl_id`, 1-%-Regel gegen den zuletzt veröffentlichten Wert) |
| GH-2 | 2 000 Einträge sprengen die Grenze, `konfig_zu_gross` sperrt Änderungen | E über R1: 4.5 (eigenes Budget 256 KiB, Kürzen am Ende, Warnung) |
| GH-3 | Unvollständige Prüfung führt zu Auswahl, die die Box löscht | E: 4.3 (Punkte 1 bis 4, P9) und über R2. Punkt 4 (HA hält alte Auswahl bei großem Verlust) abgelehnt, weil die Box mit 25 % und Bestätigung schützt (5.4) |
| GH-4 | Auswahl verbraucht frühere Stände und Export | E über R1: eigenes Thema (Variante b) |
| GH-5 | `aus_export` und `neu_ausrollen` verlieren die Auswahl; P7 spiegelt alles | E: 4.5 (nie aus Export, im selben Schritt neu rechnen, `liste_id`), P7. **Offen O6** (Rückweg zum Spiegeln) |
| GH-6 | Mehr automatische Revisionen, mehr `stand_veraltet` | E über R1: Konfigurations-Revision ändert sich nicht (4.6); kein Konfliktschutz für die Altersgrenze nötig |
| GH-7 | Rechnung nicht atomar, Auslöserliste unvollständig | E: 4.3 (ein Aufruf `hub.auswahl_neu_berechnen()`, vollständige Auslöser, sofort bei Konfigurationsänderung, Bündelung 5 s, Zustände `leer_neu`/`export_neuer`); gemeinsame Revision durch R1 nicht mehr nötig (PL) |
| GH-8 | `auswahl_alter` hat keinen Speicherort | E: 4.6 (eigene Datei `auswahl.json` in HA, Wertebereich 0 bis 18) (PL). Bestätigung **O7** |
| GH-9 | Rechte: `alltag` trennt nichts | E über R3: 4.6 (Befehl 67 `alltag` mit Mengenschutz, `auswahl_alter` `admin`). Befehl 68 `admin` (PL), **Offen O4** |
| GH-10 | Keine Vorschau, was eine Änderung löscht | E: 6 (`nur_pruefen`, `entfaellt`, Hinweis ab 10 %) (PL) und 5.4 über R2 |
| GH-11 | Reihenfolge in den Stufen nicht stabil | E: 4.1 Tabelle (`auf_boxen_am`, `angelegt_am`, Zuordnung ohne Zeit zuletzt), `tobie` jüngste zuerst über R4. **Offen O2** (Richtung bei `haekchen` und `alter`) |
| GH-12 | Folgen-Ziele: Mehrfachziele, Doppelte, Gemischtes | E: 4.1 (Schlüssel Serie, Liste `folgen`, gemischter Fall zerfällt), 4.5, 5.1, 5.6 |
| GH-13 | `eingang_am`: Setzstellen, Altdaten, Start der 30 Tage | E: 4.4 (Setzstellen, ungültig = fehlt, Verschieben/Zusammenführen/Papierkorb). **Offen O3** (Altdaten, Verteilung prüfen, Stichtag) |
| GH-14 | `auf_boxen`: Datenmodell und Befehl 67 unvollständig | E: 4.6 (Feld, Prüfung, Zusammenführen „oder“, Papierkorb, Überraschungs-Serie, Befehl 67) |
| GH-15 | Größen verfügbar, aber mit Einschränkungen | E: 4.2 (`tracks × 4 KiB`, `vorhanden = false` zählt 0, 4 KiB für `serie.json`) |
| GH-16 | HA-Seite: Datenquellen und Ausgaben nicht festgelegt | E: 6 (Tabelle der Ausgaben; Weggelassen = Vereinigung (PL); Plakette „Auf Box: neu“ (PL); `auswahl_umfang`) |
| GH-17 | `weggelassen` ohne Obergrenze | E: 5.6 (`weggelassen_anzahl`, höchstens 20 Beispiele) |
| GH-18 | Vertragsliste unvollständig | E: Abschnitt 7 erweitert (Altersfilter-Nachtrag, `ha-websocket-v1.md`-Stellen, `data-model.md`, `box-software.md`, `ha-oberflaeche.md`, `mqtt-v1.md`) |
| GH-19 | Kleine Ungenauigkeiten in 4.1 | E: 4.1 und P4 (gesperrte Tobies, Aktionen, `mehrere` Überraschungs-Serien) |
| GH-20 | Testlücken HA | E: Abschnitt 8 erweitert |

**Zählung:** 42 Befunde: 39 eingearbeitet (darunter zwei mit abgelehntem Teil: GB-3 Karenz, GH-3 Punkt 4), 3 mit offenem Rest für Tobias (GB-12, GH-11, GH-13), keiner ganz abgelehnt. Dazu die neuen offenen Punkte O4 (Recht für Bestätigung), O5 (Verhalten beim Warten), O6 (Rückweg zum Spiegeln) und O7 (Speicherort Altersgrenze).


## Runde 2 (01.12.) — Entscheidungen von Tobias zu O1–O7

Alle sieben wie vorgeschlagen: O1 überspringen innerhalb `immer`/`tobie`; O2 ältere zuerst bei `haekchen`/`alter`;
O3 Stichtag = Tag der Freigabe; O4 Bestätigen nur `admin`; O5 beim Warten nichts tun; O6 kein „Alles spiegeln“;
O7 Altersgrenze in eigener HA-Datei. Eingetragen in `design_draft.md` Abschnitt 11. Damit ist nichts mehr offen.

## Runde 3 (01.12.) — Goldfisch-Review Rev. 2 (G2-1 bis G2-14)

Bericht: `review_goldfisch_rev2.md`. Belege für G2-2 (`sync.py:397`), G2-7 (`app.py:555`) und G2-8 vom PL nachgeprüft.
Entscheidung von Tobias: **O5 neu**. Alles andere hat der PL festgelegt (PL).

| Befund | Entscheidung |
|---|---|
| G2-1 | Die Revision der Auswahl ist die **Unix-Zeit in Sekunden** der Veröffentlichung, mindestens letzte Revision + 1 (HA). Sie überlebt den Verlust von `auswahl.json`. Neues Box-Ereignis `auswahl_abgelehnt` (Gründe `revision_zu_niedrig`, `liste_id_fremd`), steht auch im Status. Bei fremder `liste_id` bleibt der alte Stand, und der Status zeigt „Auswahl wartet auf passende Konfiguration“. (PL) |
| G2-2 | Im Auswahl-Modus entfällt die alte Platzprüfung des Trockenlaufs. Neue Prüfung: `frei + geplantes Löschen ≥ Trockenlauf-Bytes + Reserve`. Abbruch mit `kein_platz` nur, wenn der Trockenlauf mehr braucht als die Rechnung plus max(2 %, 200 MB). Kleinere Abweichungen kommen nur ins Log. Nach dem Löschen `frei` neu lesen und vor dem Holen noch einmal prüfen. (PL) |
| G2-3 | Kapazität zählt nur **wirklich löschbare** Ordner, also nicht die spielende Serie, keine Ordner der Warteschlange und keine `nicht_gefunden`-Ordner. Reicht `frei` nach dem Vorab-Löschen nicht, endet der Lauf mit `kein_platz` vor dem Holen. Das Vorab-Löschen nutzt denselben Schutz (`currentsong`, `playlistinfo`) wie das Aufräumen. (PL) |
| G2-4 | (a) Eine ungültige Nachricht überschreibt nie den gespeicherten Stand. Die Box arbeitet mit dem alten Stand weiter und meldet `auswahl_ungueltig` zusätzlich. (b) Übersprungene ungültige Einträge schützen ihren lokalen Ordner wie `nicht_gefunden`. Sind mehr als 1 % der Einträge ungültig, gilt die ganze Nachricht als ungültig. (PL) |
| G2-5 | Bei `gekuerzt: true` gelten lokale Ordner, die nicht in der Liste stehen, als **Weggelassenes** und werden nur bei Platzbedarf gelöscht, nicht als Abgewähltes. HA setzt `gekuerzt` auch, wenn es Namen weglässt (UTF-8). (PL) |
| G2-6 | Die Bestätigung speichert `bytes` als **Obergrenze** (+ 2 %) und die Menge der zu löschenden Ordnernamen. Geht ein späterer Plan darüber hinaus, wartet die Box erneut. `anzahl` = Zahl der Ordner bzw. Folgen-Ziele. `ttl_s` = 120. Der Befehl wird nur angenommen, wenn gerade ein `wartet` besteht. (PL) **O5 neu (Tobias):** Während die Box wartet, holt sie trotzdem Ziele der Stufen `immer` und `tobie`, die **ohne Löschen** passen. Gelöscht wird erst nach der Bestätigung. |
| G2-7 | Nach **jedem** Lauf, der etwas gelöscht hat, auch nach einem Abbruch, werden Bibliothek und MPD neu eingelesen (`SyncAbgebrochen.geloescht`). (PL) |
| G2-8 | O1 und O3 werden in den Text eingearbeitet. Die Positionsregel entfällt. Der Status meldet dafür `weggelassen_ab` (ab dieser Position ist alles weggelassen, streng nach F3) und `uebersprungen` (Positionen, die in `immer`/`tobie` übersprungen wurden, kurze Liste). O3: Das Feld `neu_ab` in `auswahl.json` wird bei der ersten Berechnung gesetzt (= Freigabe). Tests laufen mit der Uhr als Parameter. (PL) |
| G2-9 | Alle Regeln (1) bis (5) stehen in dieser Reihenfolge in `var/auswahl.filter`. `befehl()` hängt im Auswahl-Modus keine eigenen `--exclude` an. Die Datei wird vor **jedem** rsync neu geschrieben. Der Quellen-Lauf `--list-only -r` läuft ohne Auswahl-Regeln (nur `AUSSCHLUESSE`). (PL) |
| G2-10 | „Fast leer“ heißt: Medien-Bytes unter 1 GB, dann gibt es keine Grenze. Zusätzlich zur Grenze je Lauf gilt höchstens 25 % je 24 Stunden (nur bei `zeit_ok`, sonst nur je Lauf). Beide Schutzgrenzen werden im Text getrennt benannt, jede mit ihrem Nenner: Auswahl in Bytes, rsync-`--delete` in Dateien. (PL) |
| G2-11 | Spielende Serie und Ordner der Warteschlange fallen aus Kapazität **und** Summe heraus. Ihre lokale Größe wird von `frei` abgezogen. Test: Mit und ohne spielende Serie kommt derselbe Plan heraus. (PL) |
| G2-12 | Schritt 0 gleicht nach Dateinamen gegen die Vereinigung aller genommenen Dateinamen ab. Bei gleichen Namen darf die Wiederaufnahme verloren gehen. (PL) |
| G2-13 | Teildateien werden nach Alter nur bei `zeit_ok` gelöscht, sonst gar nicht. HA zeigt bei `wartet` ohne `zeit_ok` „Uhr der Box unsicher“. Ein Test mit falscher Box-Uhr kommt dazu. (PL) |
| G2-14 | Größenformat von `--list-only`: Parser mit Tests am Probebaum (Tausendertrennzeichen, Leerzeichen, Escapes, Unterordner). Im Zustand `wartet` sind `genommen`/`weggelassen` leer. Die Sperre setzen Bestätigung oder eine neue Revision zurück. `loeschen_bestaetigt` umgeht `sync_erlaubt` nicht. Kommt eine neue Revision während eines Laufs, wird der Lauf normal beendet und danach neu gerechnet. Ein Tap auf einen Ordner, der gerade umbenannt wird, läuft den normalen `ziel_fehlt`-Weg. Lesezeichen laufen nach `lesezeichen_tage` (14) auch für Abgewähltes aus; das kommt als bekannte Folge von S7 in die Eltern-Anleitung. (PL) |

**Zählung:** 14 Befunde, alle angenommen. G2-1 nimmt die Variante „Zeit als Revision“. G2-10 übernimmt die 24-Stunden-Grenze. Bei G2-6 ändert sich O5.

### Runde 3, Nachklärung beim Einarbeiten (PL, 01.12.)

Der Agent, der Rev. 3 schreibt, hat 11 Unklarheiten gemeldet. Der PL hat sie so entschieden:

1. **Spielende Serie und Warteschlange (G2-11):** Sie fallen aus Kapazität und Summe heraus. Ihr Platz ist in `frei` schon nicht enthalten, also wird nichts abgezogen. „Von `frei` abziehen“ in der Tabelle war falsch.
2. **Prüfung vor dem Löschen (G2-2):** Der Lauf bricht mit `kein_platz` ab und löscht nichts, wenn gilt: Trockenlauf-Bytes > frei + geplantes Löschen − Reserve + Toleranz. Die Toleranz ist max(2 % der berechneten Bytes, 200 MB). Nach dem Löschen gilt streng: `frei ≥ Trockenlauf-Bytes + Reserve`.
3. **Status beim Warten:** Im Zustand `wartet` zeigt der Status den vollen berechneten Plan und dazu `wartet`. Damit ist G2-14 „leer“ ersetzt.
4. **`uebersprungen`:** vollständig, Positionen zählen ab 0.
5. **`abgelehnt`:** Die Form ist `{revision, grund}`.
6. **Ungültige Nachricht (P8):** Hat die Box noch keinen Stand gespeichert, holt und löscht sie nichts. Sonst arbeitet sie mit dem alten Stand weiter. Die ganze Nachricht ist ungültig, wenn mehr als 1 % **und** mindestens 3 Einträge ungültig sind.
7. **24-h-Grenze:** Der Nenner sind die Medien-Bytes zum Zeitpunkt der Rechnung. Eine Bestätigung hebt beide Auswahl-Grenzen für den bestätigten Plan auf, bis zu dessen Obergrenze.
8. **Ohne `zeit_ok`:** Nur das Löschen nach Alter entfällt. Das Löschen nach Dateiname bleibt.
9. **Neuer Fehlercode:** `nichts_wartet` (Vertragsänderung).
10. **`ziel_fehlt`:** Für Ziele außerhalb der gültigen Auswahl wird es weiter nicht ausgelöst. Grund: Abgelehnt wird in der Praxis nur bei falscher HA-Uhr oder kurz nach „Liste neu ausrollen“. Der Status zeigt dann `abgelehnt`, und HA warnt.
11. **`auswahl.json` verloren:** `neu_ab` wird neu auf heute gesetzt. Was in den letzten 30 Tagen neu war, gilt dann als alt. Das ist ein bekanntes Risiko und steht in Abschnitt 12.

## Runde 4 (01.12.): Code-Reviews AW2/AW3

Berichte: `review_code_ha.md` (CH-1 bis CH-10) und `review_code_box.md` (CB-1 bis CB-10). Entschieden hat der PL.

| Befund | Entscheidung |
|---|---|
| CH-1 | `auswahl.json` in HA bekommt `.bak` und wird atomar geschrieben. Ist die Datei kaputt, liest HA die `.bak`. Fehlen beide, obwohl schon einmal eine Auswahl veröffentlicht wurde (erkennbar an einer zurückgehaltenen Nachricht auf `tobibox/auswahl` oder an einem Box-Status mit Revision > 0), dann ist die Auswahl **gesperrt**: HA rechnet und veröffentlicht nicht, protokolliert einen ERROR, und die Box behält ihren Stand. Aufheben kann die Sperre nur ein Admin, indem er die Altersgrenze neu setzt (`einstellungen/set`). Dabei wird `neu_ab` = jetzt − 30 Tage. Design 4.6 und 12 werden korrigiert. |
| CH-2 | `nur_pruefen`, wenn HA nicht rechnen kann: Fehler `konfig_nicht_bereit` statt `entfaellt {0,0}`. |
| CH-3 | Namen, die die Box ablehnen würde, setzen **nicht** `gekuerzt`, sondern erzeugen nur eine WARNING mit der Serien-ID. Die Box löscht solche Ordner ohnehin nie (AW3-Annahme 14). |
| CH-4 | Abgelehnt: Gegen starkes Schrumpfen schützt die Grenze auf der Box (R2). |
| CH-5 | Die Zwei-Prüfungen-Regel gilt auch für einzelne Folgen eines Folgen-Ziels. |
| CH-6 | `neu_ab` wird verwendet als min(`neu_ab`, jetzt). |
| CH-7 | Ein unlesbarer Ordner hält nur die Einträge der betroffenen Serie. |
| CH-8 | Gemeinsames `einstellungen/set` ergibt eine Rechnung und eine Revision. |
| CH-9 | Sperre vor dem Warten auf PUBACK freigeben, wenn ohne Risiko möglich. |
| CH-10 | Vertragstext 3.16: Nr. 68 antwortet nach dem PUBACK, wie `box/sync` (Vertragsklärung, Zustimmung Tobias). |
| CB-1 | Ohne MPD-Auskunft läuft der Holen-Lauf **ohne** `--delete`. |
| CB-2 | `gekuerzt` im gemischten Fall: Die übrigen Folgen gelten als Weggelassenes. |
| CB-3 | Vor jedem Ordner, der vorab oder beim Aufräumen gelöscht wird, wird die Revision geprüft. Ist sie neu, wird nichts mehr gelöscht, der Lauf beendet sich und rechnet neu. |
| CB-4 | 5.5 wird richtig gebaut: Kein `ziel_fehlt`-Lauf für ein Ziel außerhalb der gültigen Auswahl. Die Sperre gilt je Ziel, nicht für alle Tobies. Wenn nötig, bekommt `SyncBedarf` ein optionales Feld `ziel` (Vertragsklärung, Zustimmung Tobias). |
| CB-5, CB-6, CB-7 | Die Zeitfenster schließen. |
| CB-8 | Mit `[mqtt]` wartet der erste Sync nach dem Start auf die zurückgehaltene Auswahl, höchstens 60 s. Erst danach gilt „nie gesehen“ (P7). |
| CB-9 | MPD-Aufrufe im Sync bekommen eine Zeitgrenze von 10 s. Läuft sie ab, gilt „keine Auskunft“, und es wird nichts gelöscht. |
| CB-10 | Das 24-Stunden-Protokoll wird nach jedem Löschschritt in `var/auswahl.json` geschrieben. |
| CB-Annahme | Zusatzfelder in `var/auswahl.json` (`stand.revision`, `stand.auswahl_id`, `stand.ignoriert`, `stand.wartet_ordner`, `bestaetigung_rsync` usw.) werden in `data-model.md` nachgetragen (Vertragsklärung, Zustimmung Tobias). |

### Vertragsklärungen aus Runde 4: freigegeben (Tobias, 02.12., „Ja“)

Tobias stimmt diesen vier Vertragsänderungen zu:

1. `docs/data-model.md`: alle Felder von `var/auswahl.json` so, wie die Box sie schreibt (`stand.revision`,
   `stand.auswahl_id`, `stand.ignoriert`, `stand.wartet_ordner`, `bestaetigung_rsync`, `loeschprotokoll`, `sperre`
   usw.). Dazu das Schreibbudget, weil das 24-Stunden-Protokoll nach jedem Löschschritt geschrieben wird (CB-10).
2. `docs/protocol/ha-websocket-v1.md` 3.16: Nr. 68 antwortet erst nach dem PUBACK, wie `box/sync` (CH-10).
3. `docs/protocol/core-interface.md`: `SyncBedarf` bekommt das optionale Feld `ziel` (CB-4, schon gebaut).
4. Neues Feld `auswahl.gesperrt` (bool) in `einstellungen/get` und im Thema `auswahl` (`snapshot`/`geaendert`).
   Es zeigt den gesperrten Zustand aus CH-1, damit die Seite ihn anzeigen kann. Wird in HA nachgebaut.

Dazu korrigiert der PL Design 4.6 und 12 (CH-1: Verlust der Datei betrifft auch die Altersgrenze).

## Runde 5 (02.12.): Code-Review AW4 (Seite)

Bericht: `review_code_seite.md` (AS-1 bis AS-5). Entschieden hat der PL.

| Befund | Entscheidung |
|---|---|
| AS-1 | Kein eigener Knopf „Sperre aufheben“. Der Admin wählt die Altersgrenze bewusst im Feld (auch „Aus“). Die Rückfrage nennt den gewählten Wert: „Altersgrenze: 6 Jahre. Damit hebst du die Sperre auf.“ |
| AS-2 | Nach erfolgreichem „Bestätigen“ bleibt der Knopf für diese Box und diese `wartet.revision` gesperrt und zeigt „Bestätigt, die Box löscht gleich“. Frei wird er erst, wenn der Status kein `wartet` mehr meldet oder eine andere Revision. |
| AS-3 | Der Hinweis bei `revision_zu_niedrig` bleibt (das deutet auf eine falsch gehende HA-Uhr, Design 5.4). Er nennt die Box und sagt, was zu tun ist: „Uhr von Home Assistant prüfen“. |
| AS-4 | Bleibt so. Plaketten und Grund werden beim nächsten Öffnen frisch; kein Neuladen der Listen während des Scrollens. |
| AS-5 | Tests nachtragen: AS-1, AS-2 (Doppeltipp nach Erfolg, Hinweis verschwindet nach `boxen.geaendert` ohne `wartet`), `konfig_nicht_bereit` bei Altersgrenze und Bestätigen, `box_offline` und `unauthorized` bei Nr. 68. |
| Hinweis | Die Summenzeile „Auswahl: …“ bekommt einen Stil. Die 10-%-Schwelle rechnet in Einträgen (so bleibt es). |

## Runde 6 (02.12.): Nachpaket aus der Abnahme AW5 (B3, B4, B6, B7)

Bericht: `review_code_nachpaket.md` (NP-1 bis NP-8). Entschieden hat der PL; neue Texte nur aus vorhandenen oder nach dem Muster der von Tobias abgenommenen Texte (B7).

| Befund | Entscheidung |
|---|---|
| NP-1 | Hat die Box die Auswahl abgelehnt (`abgelehnt`), zeigt die Zeile nicht „übernimmt …“, sondern den vorhandenen Text „Auswahl wartet auf passende Konfiguration“ bzw. bei `revision_zu_niedrig` „hat die Auswahl abgelehnt“ (Kurzform des Hinweises aus AS-3). |
| NP-2 | Hat HA Einträge in der Auswahl, die Box aber noch keinen Plan gerechnet (z. B. `genommen` = 0 bei angenommener Revision), zeigt die Zeile „übernimmt die neue Auswahl“, nie „alles auf der Box“. Keine Vertragsänderung; Regel aus den vorhandenen Feldern. |
| NP-3 | „alles auf der Box“ nur bei letztem Sync-Ergebnis `ok`. Wartet die Box auf Bestätigung: „{box}: wartet auf Bestätigung“. Abgebrochen oder Fehler: „{box}: letzter Sync abgebrochen“. (PL, nach dem Muster von B7; Tobias kann die Texte ändern.) |
| NP-4 | Ist die Box offline, zeigt die Zeile den vorhandenen Offline-Text statt „Sync läuft“. |
| NP-5 | Veraltete Kommentare berichtigen. |
| NP-6 | Prüfserver und Ablauf `auswahl` bekommen einen laufenden Sync und eine ältere Box-Revision und prüfen die Zeilen `[data-auswahl-box]`. |
| NP-7, NP-8 | Tests nachtragen. |
| Hinweis | „Karten einer Zeile ungleich hoch“ bei 900/1024 px gibt es schon vorher (auch bei HEAD); nicht Teil dieses Pakets. |
