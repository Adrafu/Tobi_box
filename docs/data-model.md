# Datenmodell und Dateien (`data-model`), Version 1

*   **Status:** Vertrag, Stufe 0 freigegeben (spätestens 06.11.; Beleg: `docs/protocol/review-stufe0.md` und `docs/plan/stueckliste-und-psp.md`, Eintrag 3.9), seither fortgeschrieben (siehe die Änderungen unten)
*   **Änderung 12.12.:** veraltete Stellen bereinigt (B-087, Freigabe Tobias), keine inhaltliche Änderung
*   **Grundlage:** `docs/designs/box-software.md` („Datenmodell und Dateien“,
    „Update“, „Fehlersuche“, Baustein 4 „Speicher und Medien“)
*   **Gilt für:** Box-Dienst (`store`, `library`, `outbox`, `update`, `eventlog`,
    `guard.py`, seit 16.11. der Beobachter `gehoert`) und die HA-Integration (`media.py`, `store.py`, `mqtt.py`, seit 16.11. der Speicher für „Gehört“, seit 18.11. der Speicher der Online-Suche).
*   Ein AP, das ein Schema einführt oder ändert, ergänzt dieses Dokument
    (siehe Umsetzungsplan).
*   **Änderung 11.12. (B-209/B-207, Tobias 11.12.):** Klarstellungen zu `update.json` und den Update-Dateien, alles additiv, `schema_version` bleibt. (1) Abschnitt 7.3: der harte Prüfpunkt `stand` (neu eingetragen, der Code prüft ihn seit 594ab12). (2) Abschnitt 7.1: Hinweis zur Notbremse des Dienstes und dem Fehlercode `wachter_ausgefallen` (nur Meldung an HA, nichts in der Datei). (3) Abschnitt 7.2: `uptime_s` ist die **System**-Uptime (`/proc/uptime`), nicht die des Dienstes. (4) Versionen `X.Y.Z` ohne führende Nullen (Form `0` oder `1`–`9` mit bis zu 3 weiteren Ziffern je Teil; Abschnitte 7.1 und 7.2).
*   **Änderung 11.12. (Box-Update, B-208; von Tobias freigegeben am 11.12.: „Ja, nur Rückfall sperrt“):** In `update.json` (Abschnitt 7) kommt eine Version nur nach einem Rückfall in `fehlgeschlagen`; scheitert ein Update vor dem Umlegen (Netz, Platz, Bau), darf dieselbe Version wieder versucht werden. Gilt gleich für Box (`update.sh`, Wächter, Dienst) und HA.
*   **Änderung 10.12. (Box-Update aus HA, Paket U0; Grundlage `docs/designs/box-update.md` Rev. 3, Abschnitte 2, 4, 5, 8; von Tobias freigegeben am 10.12.: „Ja, Verträge und Bau“):**
    **Ersetzt** sind Abschnitt 6 (`manifest.json` des signierten Pakets, entfällt) und Abschnitt 7 (`update.json` neu: Zustände `laeuft`, `testing`, `zurueck`, `failed`, `ok`; Ort `/var/lib/tobibox-update/`, root-eigen) sowie die Regeln in 1.5 und 1.6 zum Rückfall (**kein Zurückspielen von Zustandsdateien mehr**; es gilt „rückwärts lesbar für einen Stand“). **Neu:** `anfrage.json` und `pruefung.json` (Abschnitt 7), `VERSION` und `SYSTEM_REV` (Abschnitt 6). Alle Verweise in diesem Dokument auf „die Rückfall-Sicherung des Updates (Abschnitt 7)“ sind damit gegenstandslos: Es gibt keine Sicherung, der Rückfall legt nur den Verweis `current` zurück. Dateien im Zustandsverzeichnis `/var/lib/tobibox` ändern sich nicht.
*   **Änderung 09.12. (Start mit Polster, Rev. 2, Abschnitt 8; von Tobias freigegeben am 09.12.; alles additiv, `schema_version` bleibt):** Grundlage `docs/designs/start-polster.md` (Rev. 2, Abschnitte 6.2 bis 6.4 und 8).
    **Box-Kopie:** `stuecke.json` (Abschnitt 5) bleibt `v` 1 und bekommt für Ordner-Folgen `kopie_art` `tracks`, `quelle.tracks` und je Stück `quell_track` und `quell_start_s`. Der Zeiger in `resume.json` steht immer im Original (Abschnitt 3). `var/teilfolgen.json` gilt nur für die Original-Fassung (Abschnitt „Teilfolgen“). Papierkorb (9) und Store (5a) zählen Ordner-Kopien mit.
*   **Änderung 07.12. (Schneller Start bei langen Einzeldateien, Paket S0; von Tobias freigegeben am 07.12.: „Ja, freigeben“; alles additiv, `schema_version` bleibt):** Grundlage `docs/designs/schneller-start.md` (Rev. 3.1, Abschnitte 3, 4.4, 4.5, 5.1 bis 5.6, 7).
    **NAS:** neuer reservierter Name `.box` im Serien-Ordner: `medien/<serie-ordner>/.box/<folge>/` mit den Stücken (`001.mp3` …) und der Beschreibung `stuecke.json` (Box-Kopie, Abschnitt 5; zweiter Schreibbereich von HA in `medien/`, 1.6 und 10).
    **HA:** Feld `boxkopie` im Store `tobibox.medieninfo` (5a); `uebertrage_folge` nimmt es nicht mit, `loesche_folge` und `bereinige` räumen es; der Papierkorb rechnet `.box` in `groesse_bytes` mit (9). **Box:** `kopien` je Eintrag in `var/auswahl.json` (1.6), der Zeitpunkt „nicht in `kopien` seit“ in `var/auswahl.json` (1.6), `var/teilfolgen.json` gilt nur für Ordner-Folgen (1.6), der Übertrag des Zeigers beim Laden einer Folge mit Kopie (3).
    Der Satz „die Box bekommt immer das Original“ (11) gilt nicht mehr für Folgen mit fertiger Box-Kopie. Ein Feld einer bestehenden Datei ändert sich nicht; neue Felder sind optional und werden nur geschrieben, wenn sie einen Wert haben. Alle Stellen sind mit „Schneller Start, 07.12.“ markiert.
*   **Änderung 04.12. (Ohne Überraschung, Ü-0; Grundlage `docs/designs/ohne-ueberraschung.md` Rev. 3.1, Abschnitte 6 und 7; von Tobias freigegeben am 04.12.; additiv, `schema_version` bleibt):** Die Überraschungs-Serie entfällt. `typ="ueberraschung"` in `serie.json` ist Altbestand bis zum Löschen (Ü3) und wird von Box und HA wie `normal` gelesen (P7). Die Box prüft keine Anzahl von Überraschungs-Serien mehr. Regel 14 und 25 (fehlende Serie, Folge): Warten, dann Stillsein. Die Stufe `immer` sendet HA nicht mehr, die Box liest sie wie `tobie`. Das Häkchen „Auf die Boxen“ ist auch für die alte Überraschungs-Serie erlaubt. Alle Stellen sind mit „Ohne Überraschung, 04.12.“ markiert.
*   **Änderung 04.12. (W1 Spielen während des Syncs, Tobias freigegeben, `docs/designs/spielen-waehrend-sync.md`; additiv, `schema_version` der anderen Dateien bleibt):** Abschnitt 10 des Designs.
    **Box:** neue Zustandsdateien `var/teilfolgen.json` (Soll-Tracks der Teilfolgen; 1.6 und 1.7) und `var/ziel.filter` (rsync-Filter des Ziels), Schreibbudget (1.7). Keine Änderung an HA, an `serie.json` oder an anderen Dateien.
*   **Änderung 04.12. (Befund B14 der Abnahme AW5, Dauer-Zwischenspeicher; von Tobias freigegeben am 04.12.: „Ja, mit Speicher“; additiv, `schema_version` der anderen Dateien bleibt):** Grundlage `docs/egm/auswahl-je-box/analyse_b14.md` (Weg A).
    **Box:** neue Zustandsdatei `var/dauern.json` (Dauer je Track, damit der Start nicht jede Datei neu öffnet; 1.6 und 1.7). Keine Änderung an anderen Dateien, an `serie.json` oder an HA.
*   **Änderung 02.12. (Ladeschutz, Paket LS0; Vertragsänderungen von Tobias am 02.12. freigegeben; alles additiv, `schema_version` bleibt):** Grundlage `docs/designs/akku-ladeschutz.md` (Rev. 2.2, Abschnitte 4.2, 4.4, 4.6, 5 und 8).
    **Box:** neue Zustandsdatei `var/vorgaben.json` (das gültige Soll; 1.6 und 1.7). **HA:** neuer Store `tobibox.vorgaben` (12.3). **Ereignisprotokoll:** Zeilen `power`/`ladeschutz` und die Meldung `akku_faellt_am_strom` (8). Keine Änderung an `config.json`, `resume.json`, `serie.json` oder an den anderen Dateien.
*   **Änderung 01.12. (Auswahl je Box, Paket AW1; von Tobias freigegeben am 01.12.; alles additiv, `schema_version` bleibt):** Grundlage `docs/designs/auswahl-je-box.md` (Rev. 3, Abschnitte 4.4 bis 4.6, 5.1 bis 5.6, 7).
    **Box:** neue Zustandsdateien `var/auswahl.json` (Auswahl und Stand ihrer Umsetzung) und `var/auswahl.filter` (rsync-Filter), Schreibregeln und Schreibbudget (1.6, 1.7).
    **HA:** neue Datei `auswahl.json` der Integration (nicht in `config.json`, nicht im Export). **`serie.json`:** neue optionale Felder `auf_boxen`, `auf_boxen_am` und `folgen_info.<folge>.eingang_am`
    (Abschnitt 5); die Box ignoriert sie. **Keine Änderung an `config.json`** (Abschnitt 2): Die Auswahl hat ein eigenes Thema `tobibox/auswahl` (`mqtt-v1.md`, 3.9).
*   **Änderung 23.11. (Altersfilter, Paket AF0; von Tobias freigegeben am 23.11.; additiv, `schema_version` bleibt):** Grundlage `docs/designs/altersfilter.md` (Rev. 2, Abschnitte 3 und 4.4).
    **`serie.json`:** neues optionales Feld `alter_hand` (int 0 bis 18; Abschnitt 5), nur von Menschen gesetzt (Befehl 66, Vertrag W 3.15) und beim Zusammenführen übernommen. Ein ungültiger Wert gilt als fehlend und
    verschwindet beim nächsten Schreiben. Die Box ignoriert das Feld; es zählt nicht zum `stand`. Eine ältere Integration legt es in `extra` und schreibt es unverändert zurück (1.4). Kein anderes Format ändert sich.
*   **Änderung 19.11. (Online-Suche, Entscheidung T9 von Tobias „Vertrag angleichen“, `docs/egm/online-suche/resolve.md` Runde 7; der Code bleibt):** Store `tobibox.online` (5b): `laeufe` hat
    das Feld `grund`. Beim Zusammenführen kopiert HA alle Cover-Dateien der Quelle (5). Der Zwischenspeicher `tonies.json` (13) hat die Schlüssel `version`, `geladen`, `stand`, `etag`, `eintraege`.
*   **Änderung 19.11. (Online-Suche, Entscheidung T8 von Tobias, `docs/egm/online-suche/resolve.md` Runde 7):** Im Store `tobibox.online` (5b) verfällt die Marke
    `fehler` (`serien.<id>.marke`) nach **1 Tag** statt nach 30 Tagen; `keiner` bleibt bei 30 Tagen oder neuer Tonie-Liste. Kein Format ändert sich.
*   **Änderung 18.11. (Online-Suche, Paket OS0; von Tobias freigegeben am 18.11. („Ja, freigeben“); alles additiv bis auf einen neuen Wert, `schema_version` bleibt):**
    Grundlage `docs/designs/online-suche.md` (Rev. 2.4, Abschnitte 7.1 bis 7.4 und 9.1) und `docs/egm/online-suche/resolve.md`. **`serie.json`:** neuer Wert `"online"` für `art_quelle`
    (Abschnitt 5; **Ausnahme:** eine ältere Integration kennt ihn nicht und macht daraus `"manuell"`, siehe dort). **Reservierter Dateiname** `cover-online.jpg` im Serien-Ordner
    (Abschnitte 5 und 1.6), Vorrang `cover-eigen.jpg` vor `cover-online.jpg` vor `cover.jpg`; der Sync nimmt sie schon mit `cover*.jpg` aus, die Box ändert sich nicht.
    **Neuer Store** `tobibox.online` (Abschnitt 5b; Version 1, `minor_version` 1, nur in HA, in der HA-Sicherung, nicht gesynct) und **neue Datei** `<config>/tobibox/tonies.json`
    (Abschnitt 13; Zwischenspeicher, darf fehlen). Kein Feld von `config.json`, `resume.json`, `unknown.json` oder `gehoert.json` ändert sich; `mqtt-v1.md` und die Box bleiben unverändert (Design 9.4).
    Die Befehle dazu: `ha-websocket-v1.md`, 3.15.
*   **Änderung 16.11. (Stufe B „Gehört“, Paket B0; Entwurf, wartet auf die Freigabe durch Tobias; alles additiv, `schema_version` bleibt):**
    Grundlage `docs/egm/stufe-b/design_draft.md` (Rev. 3.1, Abschnitte 3.3 bis 3.7, 4, 11) und `resolve.md`. **Box:** neue Zustandsdatei `gehoert.json`
    (Puffer der gespielten Sitzungen, Abschnitt 1.6, neues `schema_version` 1, `schema_version` der anderen Dateien unberührt); Schreibbudget (1.7); sie gehört
    **nicht** in die Rückfall-Sicherung des Updates (Abschnitt 7); neuer `baustein` `gehoert` im Ereignisprotokoll (Abschnitt 8). **HA:** neue Datei
    `<config>/tobibox/gehoert.sqlite` (Tabellen `sitzungen` und `technik`, neuer Abschnitt 12.1) und neuer Store `tobibox.favoriten` (12.2); beide nur in HA, nie
    auf dem NAS, Teil der HA-Sicherung. Kein Feld einer bestehenden Datei ändert sich. Das Verhalten der Box ändert sich nur durch die neue Datei und den neuen
    Beobachter; die Nachrichten dazu stehen in `mqtt-v1.md` (3.3, 3.4, 3.7, 4.5).
*   **Änderung 05.11. (Entscheidung F, 05.11.):** Tobies zeigen auf eine Serie, eine
    einzelne Folge oder eine Aktion (`ziel`); eine Folge ist eine Datei oder ein
    Ordner mit mehreren Tracks; der Zeiger hat einen Track. `config.json` und
    `resume.json` haben deshalb `schema_version` 2. Im Code heißt ein Tobie aus
    historischen Gründen `figur`.
*   **Änderung 12.11. (HA-Oberfläche, Stufe A, Paket A0; Entwurf, wartet auf die Freigabe durch Tobias; alles additiv, `schema_version` bleibt):**
    `serie.json` bekommt die von **Menschen** gesetzten Felder `art`, `art_quelle` und `einzeln` (Abschnitt 5); alles, was ein Hintergrundlauf
    berechnet (Dauer, Spuren, Kapitel, Codecs, Hörkopie-Zustand, Cover-Marke), liegt **nicht** in `serie.json`, sondern im HA-Store
    `tobibox.medieninfo` (neuer Abschnitt 5a). Reservierte Dateinamen im Serien-Ordner für Cover (`cover.jpg`, `cover-eigen.jpg`), der Sync nimmt
    `cover*.jpg`, `cover*.png` und `folder.jpg` aus (Abschnitt 5, 1.6; **einzige Änderung am Box-Code in Stufe A**, `box/src/tobibox/sync.py`).
    Neuer Ordner `hoerkopien/` neben `medien/` (Abschnitt 11, nie gesynct). Papierkorb-`meta.json` bekommt `geloescht_von` (Abschnitt 9). Die Box ändert
    sich sonst nicht (1.4). Stufe B (Gehört) und Stufe C (Playlists): geplant, siehe `docs/designs/ha-oberflaeche.md`, Abschnitte 12 und 13; nicht Teil dieser Änderung.
*   **Änderung 11.11. (Entscheidung Z, 11.11.):** Neue Tondatei `box/sounds/akku_warnung.wav` (Piepser) und `box/sounds/sprache/akku_warnung.wav`
    (Sprache: „Mein Akku wird leer. Bitte bald laden.“), beide −18 LUFS, Einträge in `box/lautheit.json`. Pegel eines gewöhnlichen Tons; unter „stumm“ spielt `hinweis`.
*   **Änderung 10.11. (Entscheidung R, 10.11.):** Neue Tondatei `box/sounds/gute_nacht.wav` (Piepser) und `box/sounds/sprache/gute_nacht.wav`
    (Sprache: „Gute Nacht! Ich spiele noch ein bisschen.“), beide −18 LUFS, Einträge in `box/lautheit.json`. Der Ton hat den Pegel eines gewöhnlichen
    Tons (`ton_pegel` und `hinweis_pegel` gelten nicht für ihn); unter „leiser“ gilt die Grenze, unter „stumm“ spielt er nicht
    (`core-interface.md`, Regel 6.2.2b). Kein Feld in `config.json`, `resume.json` oder `lauf.json` ändert sich.
*   **Änderung 10.11. (Ein/Aus, 10.11.; Schritt 1; alles additiv, `schema_version` bleibt):** Neue flüchtige Datei `/run/tobibox/fruehton`
    (Marke für den frühen Start-Ton, Abschnitt 1.6; Text, kein JSON, kein `schema_version`). Neue Tondatei
    `box/sounds/lader.wav`; `hinweis_pegel` gilt auch für den Ton `lader`, und der frühe Start-Ton hat den Pegel eines gewöhnlichen
    Tons (Abschnitt 2, Zeile `hinweis_pegel`). Kein Feld in `config.json`, `resume.json` oder `lauf.json` ändert sich.
*   **Änderung 09.11. (Entscheidung J, 09.11.; nachgezogen mit Entscheidung L, 09.11.):** `ton_pegel` hat
    keine Wirkung mehr; `hinweis_pegel` hat die Untergrenze 10 statt 5 (Tabelle in Abschnitt 3,
    Punkt 20 der Festlegungen). Entscheidung L (nie zwei Sachen gleichzeitig) ändert kein Schema. Nach dem Code-Review (09.11.): Die Grenze
    gewinnt immer, auch für den Hinweiston (Zeile `hinweis_pegel`, Abschnitt 3).

*   **Änderung 09.11. (Vertrag W, Entscheidung M, 09.11.; alles additiv, `schema_version` bleibt):**
    Optionales Feld `name` je Zuordnung in `config.json` (Tobie-Name, die Box ignoriert
    es); optionale Felder `pruefen`, `pruefen_gruende` und `folgen_info` in `serie.json`
    (Anzeigenamen, Folgen-Nummer, Erscheinungsdatum, „bitte prüfen“); reservierte
    Ordnernamen in `medien/`; neuer Abschnitt 9 (Papierkorb-Eintrag `meta.json`) und
    Abschnitt 10 (Eingang `eingang/`). Die Box-Software ändert sich dadurch nicht.

*   **Änderung 09.11. (Entscheidung N, 09.11.; alles additiv, `schema_version` bleibt):**
    Lesezeichen je Tobie mit Ablauf. `config.json` bekommt das optionale Feld `lesezeichen_tage`
    (ganze Zahl 0 bis 365, Vorgabe 14, `0` = läuft nie ab); `resume.json` bekommt je Zeiger das
    optionale Feld `benutzt_am` (Zeitstempel der letzten Benutzung). Ein Zeiger ohne `benutzt_am`
    läuft nie ab. Die Regeln stehen in `core-interface.md`, Abschnitt 6.3.

## 1. Allgemeine Regeln

### 1.1 Format

*   JSON, UTF-8, ohne BOM, Zeilenende `\n`, Einrückung 2 Leerzeichen, ein
    abschließender Zeilenumbruch. Schlüsselnamen sind ASCII.
*   Jede Datei hat auf oberster Ebene ein Objekt mit dem Feld
    `schema_version` (ganze Zahl; `config.json` und `resume.json`: `2`, alle anderen
    Dateien: `1` (Entscheidung F, 05.11.)) **als erstes Feld**.
*   Zeitstempel: ISO 8601 in UTC mit `Z`, auf die Sekunde
    (`2026-11-05T09:30:00Z`). Im Ereignisprotokoll mit Millisekunden
    (`2026-11-05T09:30:00.123Z`).
*   Dauern: Sekunden (`_s`), Minuten (`_min`) oder Millisekunden (`_ms`),
    immer im Feldnamen. Positionen in Sekunden als Zahl mit höchstens
    1 Nachkommastelle.
*   Kennungen (`uid`) sind kanonisch (`reader-v1.md`, Abschnitt 4). Serien-IDs
    sind Zeichenfolgen von 1 bis 64 Zeichen ohne `/` und ohne
    Steuerzeichen; erzeugte IDs bestehen aus 12 Zeichen `[0-9a-f]`. Ausnahme:
    Für einen Ordner, der keine `serie.json` hatte, ist die ID der Ordnername
    (Abschnitt 5).
*   Namen von Folgen sind reine Namen (ohne `/`, ohne `\`, nicht `.` oder
    `..`), höchstens 255 Bytes: der Dateiname einer Folge aus einer Datei, der
    Ordnername einer Folge aus mehreren Tracks (Entscheidung F, 05.11.). Dasselbe gilt für die Namen der
    Tracks in einem Folgen-Ordner.

### 1.2 Atomares Schreiben (`store`, `guard.py`)

Jede Zustandsdatei `<name>` im Zustandsverzeichnis wird so geschrieben:

1.  Den neuen Inhalt in `<name>.tmp` schreiben (im selben Verzeichnis, damit
    dasselbe Dateisystem), Datei **`fsync`**en und schließen.
2.  Existiert `<name>` und ist lesbar: einen **harten Verweis** `<name>.bak.tmp`
    auf `<name>` anlegen und mit `os.replace` auf `<name>.bak` umbenennen. Das
    ist die vorige Fassung; `<name>` ist dabei nie weg.
3.  `os.replace("<name>.tmp", "<name>")` (atomar).
4.  Das Verzeichnis **`fsync`**en.

Folgen eines Abbruchs an jeder Stelle: `<name>` ist die alte oder die neue
Fassung, nie eine halbe. Reste (`*.tmp`, `*.bak.tmp`) löscht `store` beim Start.

**`resume.json` nach hartem Stromausfall (08.12., S3-B4).** Die Box schreibt den Zeiger im Hintergrund
und spielt sofort (`core-interface.md` 6.4). Fällt der Strom hart aus, in den Sekunden nach dem Start der
Wiedergabe, kann der zuletzt übergebene Zeiger fehlen. `resume.json` ist dann die vorige Fassung, nie eine
halbe; die Box setzt an der vorigen Stelle fort.

### 1.3 Lesen und Rückfall auf `.bak`

Beim Start (und bei jedem Lesen) in dieser Reihenfolge:

1.  `<name>` lesen. Gültig heißt: lesbares JSON, `schema_version` bekannt
    (siehe 1.5), alle Pflichtfelder vorhanden und gültig.
2.  Sonst: die Datei in `<name>.defekt` umbenennen (eine ältere `.defekt`
    wird überschrieben), `Protokoll(ERROR, "datei_defekt")` und `<name>.bak`
    lesen. Ist sie gültig, wird sie als `<name>` zurückgeschrieben (nach 1.2) und
    benutzt.
3.  Sonst: Standardwerte (leer): `config.json` als Konfiguration ohne
    Zuordnungen (Revision 0, Listen-ID leer), `resume.json` ohne Zeiger,
    `unknown.json` ohne Einträge, `update.json` mit Zustand `ok`, `gehoert.json` ohne Zeilen und ohne offene Sitzung (`verworfen` 0; die noch nicht gesendeten Sitzungen sind
    dann verloren, Protokoll `datei_verloren`; Einzelheiten und Ausnahme für eine einzelne ungültige Zeile in 1.6).
    `Protokoll(ERROR, "datei_verloren")`; der Prüfpunkt „Speicher“ meldet
    einen Fehler.
4.  Fehlt `<name>`, aber es gibt eine gültige `<name>.bak` (Abbruch zwischen
    den Schritten, Datei von Hand gelöscht), gilt `<name>.bak`: sie wird als
    `<name>` zurückgeschrieben, `Protokoll(WARNING, "datei_aus_bak")`. Nur wenn
    **beide** Dateien fehlen, ist es der erste Start (kein Fehler): Standardwerte,
    ohne Meldung. Beim Umbenennen nach `.defekt` wird das Verzeichnis
    `fsync`t, und `<name>.bak` wird vor dem Umbenennen gelesen.

### 1.4 Unbekannte Felder

*   **Beim Lesen werden unbekannte Felder ignoriert** (Vorwärtskompatibilität).
*   Der Schreiber einer Datei behält unbekannte Felder, die er aus der Datei
    gelesen hat, **nur bei `serie.json`** (dort schreibt die HA-Integration, die
    neue Felder kennen kann). Die Box schreibt ihre eigenen Dateien aus ihrem
    Wissen neu; unbekannte Felder gehen dort verloren. Das ist gewollt: Ein
    Update-Rückfall (bis 10.12.) spielte ohnehin die gesicherten Dateien zurück; **seit 10.12. nicht mehr**, dafür gilt die Regel „rückwärts lesbar“ in 1.5. Beispiel (09.11.): Das
    Feld `name` einer Zuordnung liest die Box nicht (Prüfung und Wirkung hängen nur an `ziel`).
    **Ausnahme `config.json` (09.11., Befund AP 3.7):** Beim Umschreiben der Konfiguration
    **erhält** die Box `name`, unbekannte Zusatzfelder je Zuordnung und `lesezeichen_tage`
    (`sim card`, HA-Ersatz, Übernahme aus MQTT). `schreibe_zuordnung` ändert nur `ziel`.
    Der Name bleibt außerdem in HA (Speicher und Export) erhalten.

### 1.5 `schema_version` und Migration

*   Die Version zählt nur **inkompatible** Änderungen (Feld entfernt oder
    umbenannt, Bedeutung oder Einheit geändert, Pflichtfeld neu). Ein neues
    **optionales** Feld erhöht sie nicht.
*   Eine Komponente kennt eine Menge von Versionen je Datei (hier `{1}`, für
    `config.json` und `resume.json` `{1, 2}` (Entscheidung F, 05.11.)).
    Liest sie eine **ältere** bekannte Version, **migriert sie im Speicher**
    (Funktion `migriere_vN_nach_vN+1`, rein, mit eigenem Test) und schreibt beim
    nächsten Speichern die neue Version.
*   Eine **neuere** Version als bekannt wird nicht gelesen: Die Datei gilt als
    ungültig (1.3), `Protokoll(ERROR, "schema_zu_neu")`. Es gibt keine
    automatische Abwärtsmigration.
*   ~~Das Update-Paket nennt in `manifest.json` die Versionen … `guard.py` spielt gesicherte Zustandsdateien zurück.~~ *(Ersetzt am 10.12.: kein Paket, kein `manifest.json`, kein `guard.py`, keine Sicherung.)*
*   **Rückwärts lesbar für einen Stand (10.12., Update, V-11):** Die Zustandsdateien in `/var/lib/tobibox` bleiben für **einen** Stand zurück lesbar: Der alte Stand liest, was der neue schreibt (unbekannte Felder ignorieren, 1.4; eine **neuere** `schema_version`, die der alte Stand nicht kennt, darf der neue Stand deshalb nicht schreiben). Ein Formatwechsel, der das bricht, braucht **zwei** Freigaben: erst lesen können, in der nächsten schreiben. Der Rückfall spielt nichts zurück; die Dateien bleiben, wie der neue Stand sie hinterlassen hat. CI-Test: Daten, die der neue Stand schreibt, mit dem vorigen Stand laden.
*   Schema-Änderungen sind abwärtskompatibel (optionale Felder), damit sie dieser Regel genügen.

### 1.6 Wer schreibt welche Datei

| Datei | Ort | Schreiber (einziger) | Leser | Sync |
|---|---|---|---|---|
| `config.json` | Box, Zustandsverzeichnis | Box: `ha` (über `store`), aus der angenommenen Liste von `tobibox/config`; in Stufe 2 `tobibox sim card` | `app` (lädt beim Start), `ha` | wird von HA verteilt; die Box schreibt nur die übernommene Liste |
| `resume.json` | Box, Zustandsverzeichnis | Box: `store`, auf Befehl `ZeigerSpeichern` | `app` (beim Start) | nie |
| `lauf.json` | Box, Zustandsverzeichnis | Box: `app` (einfaches Schreiben) (Entscheidung G, 06.11.) | `app` (beim Start) | nie |
| `fruehton` | Box, **flüchtig**: `/run/tobibox/fruehton` (tmpfs, bei jedem Einschalten leer) (Ein/Aus, 10.11.) | Frühdienst `tobibox-fruehton.service` (`fruehton.py`) und `app` (Gegenmarke `uebernommen`); `app` löscht die Marke des Frühdienstes | `app` (bei `Bereit`) | nie |
| `unknown.json` | Box, Zustandsverzeichnis | Box: `outbox` | `outbox`, `ha` | wird an HA gemeldet, nach Bestätigung gelöscht |
| `serie.json` | NAS, `medien/<ordner>/` | HA-Integration (`media.py`) | Box: `library` (nur lesen), HA | `rsync` NAS → Box |
| ~~`manifest.json`~~ | *(entfällt am 10.12., Update)* | – | – | – |
| `VERSION`, `UNFERTIG` (10.12., Update) | Box, `/opt/tobibox/releases/<version>/` | `update.sh` (root, beim Bau eines Standes) | `tobibox` (`__version__`), `update-waechter`, `cli` | nie; Abschnitt 6 |
| `SYSTEM_REV` (10.12., Update) | Repo: `deploy/pi/SYSTEM_REV`; Box: `/opt/tobibox/SYSTEM_REV` | Repo: Entwickler (Regel in Abschnitt 6); Box: voller `install.sh` | `update.sh`, CI | nie; Abschnitt 6 |
| `update.json` (neu 10.12.) | Box, `/var/lib/tobibox-update/` (root:root 0755) | Box: **nur root** (`update.sh`, `update-waechter`) | alle (`update` im Dienst, `selftest`, `cli`) | nie; Abschnitt 7 |
| `anfrage.json`, `pruefung.json` (10.12., Update) | Box, `/var/lib/tobibox/update/` (root:tobibox 0730) | Box: `update` (Dienst, `anfrage.json`) und `selftest` (Dienst, `pruefung.json`) | `update.sh` (`anfrage.json`), `update-waechter` (`pruefung.json`) | nie; Abschnitt 7 |
| Ereignisprotokoll | Pi: journald (stdout); Mac: rotierende Datei | `eventlog` | Tobias | nie |
| `export/config.json` | NAS, `tobibox/export/` | HA-Integration, nach jeder Änderung (nach dem Veröffentlichen, im Hintergrund) | Tobias, HA (`konfig/export_lesen`, `konfig/aus_export`) | – |
| `_papierkorb/<id>/meta.json` | NAS, `medien/_papierkorb/` | HA-Integration (`media.py`) | HA-Integration | **nie** (vom Sync ausgenommen) |
| `cover.jpg`, `cover-eigen.jpg` (12.11.) | NAS, `medien/<ordner>/` | HA-Integration (`cover.jpg` automatisch, `cover-eigen.jpg` aus dem Foto-Upload) | HA-Integration | **nie** (vom Sync ausgenommen, Abschnitt 5) |
| `tobibox.medieninfo`, `tobibox.hoerstellen` (12.11.) | HA, `.storage/` (HA-`Store`), nicht auf dem NAS | HA-Integration | HA-Integration | **nie**; bei Verlust neu berechenbar (`medieninfo`) bzw. Hörstellen weg (`hoerstellen`) |
| `hoerkopien/<serie_id>/<kennung>.m4a` (12.11.) | NAS, `hoerkopien/` (neben `medien/`) | HA-Integration | HA-Integration (Audio-Ansicht) | **nie** (außerhalb des Moduls `medien`, Abschnitt 11) |
| Eingang | NAS, `tobibox/eingang/` (neben `medien/`) | Tobias (PC, Dateimanager) und HA (Upload, Einsortieren) | HA-Integration (`eingang.py`) | **nie** (liegt außerhalb des Sync-Moduls und ist ausdrücklich ausgenommen) |
| `gehoert.json` (16.11.) | Box, Zustandsverzeichnis | Box: Beobachter `gehoert` (über `store`, Hintergrund-Schreiber wie `outbox`; synchron bei `herunterfahren` und `dienst_ende`) | Box: `app` (beim Start), `ha` (Senden) | **nie**; **nicht** in der Rückfall-Sicherung des Updates (Abschnitt 7) |
| `gehoert.sqlite` (16.11.) | HA, `<config>/tobibox/` (nicht `.storage/`, nicht auf dem NAS) | HA-Integration | HA-Integration | **nie**; Teil der HA-Sicherung (Abschnitt 12.1) |
| `tobibox.favoriten` (16.11.) | HA, `.storage/` (HA-`Store`), nicht auf dem NAS | HA-Integration | HA-Integration | **nie**; Teil der HA-Sicherung (Abschnitt 12.2) |
| `tobibox.vorgaben` (Ladeschutz, 02.12.) | HA, `.storage/` (HA-`Store`), nicht auf dem NAS | HA-Integration | HA-Integration | **nie**; Teil der HA-Sicherung (Abschnitt 12.3) |
| `cover-online.jpg` (18.11.) | NAS, `medien/<ordner>/` | HA-Integration (Online-Suche; Befehl `online/uebernehmen`, Vertrag W, 3.15) | HA-Integration | **nie** (vom Sync ausgenommen, `cover*.jpg`, Abschnitt 5) |
| `tobibox.online` (18.11.) | HA, `.storage/` (HA-`Store`), nicht auf dem NAS | HA-Integration (Online-Suche) | HA-Integration | **nie**; Teil der HA-Sicherung; nicht neu berechenbar (Abschnitt 5b) |
| `var/auswahl.json` (01.12.) | Box, Zustandsverzeichnis (`var/`) | Box: `sync` (Rechte 600, atomar, Verfahren 1.2 mit `.bak`, 1.3) | Box: `app` (beim Start, auch ohne Netz), `sync`, `ha` (Status) | **nie**; **nicht** in der Rückfall-Sicherung des Updates (Abschnitt 7; lässt sich neu rechnen); Beschreibung unten |
| `var/auswahl.filter` (01.12.) | Box, Zustandsverzeichnis (`var/`) | Box: `sync` (Rechte 600, atomar), vor **jedem** rsync neu | rsync (`--include-from`) | **nie** |
| `var/vorgaben.json` (Ladeschutz, 02.12.) | Box, Zustandsverzeichnis (`var/`) | Box: `ladeschutz` (atomar nach 1.2, nur bei Änderung) | Box: `ladeschutz` (beim Start) | **nie** (auch nicht in der Rückfall-Sicherung des Updates, Abschnitt 7); Beschreibung unten |
| `var/dauern.json` (B14, 04.12.) | Box, Zustandsverzeichnis (`var/`) | Box: `app` nach dem Laden der Bibliothek (atomar nach 1.2, ohne `.bak`, nur bei Änderung) | Box: `library` (über `app`, beim Start und bei jedem Neuladen nach einem Sync) | **nie**; **nicht** in der Rückfall-Sicherung des Updates (Abschnitt 7; lässt sich jederzeit neu rechnen); Beschreibung unten |
| `var/teilfolgen.json` (W1, 04.12.) | Box, Zustandsverzeichnis (`var/`) | Box: `sync` (nach Z0 und nach der Quellen-Liste des Hauptteils; atomar nach 1.2, ohne `.bak`, nur bei Änderung) | Box: `library` (über `app`, nur lesen) | **nie**; Beschreibung unten |
| `var/ziel.filter` (W1, 04.12.) | Box, Zustandsverzeichnis (`var/`) | Box: `sync` (Rechte 600, atomar), vor **jedem** Ziel-Schritt neu | rsync (`--include-from`) | **nie** |
| `.box/<folge>/stuecke.json` und `.box/<folge>/001.mp3` … (Schneller Start, 07.12.) | NAS, `medien/<serie-ordner>/.box/<folge>/` | HA-Integration (Box-Kopie, `stuecke.json` als **letzte** Datei; gebaut im HA-Temp-Verzeichnis, fertig auf das NAS, unter der Serien-Sperre) | Box: `library` (nur lesen, über `stuecke.json`), `sync`; HA | `rsync` NAS → Box, **nur** für Folgen in `kopien` mit gültiger `stuecke.json` (Filter, `schneller-start.md` 5.2); sonst nie. Beschreibung: Abschnitt 5 |
| `auswahl.json` (01.12.) | HA, `<config>/tobibox/` (wie `gehoert.sqlite`) | HA-Integration | HA-Integration | **nie**; nicht im Export (`export/config.json`) und nicht in früheren Ständen; Beschreibung unten |
| `tonies.json` (18.11.) | HA, `<config>/tobibox/` (nicht `.storage/`, nicht auf dem NAS) | HA-Integration (Online-Suche, Abruf der Tonie-Liste) | HA-Integration | **nie**; darf fehlen (Abschnitt 13) |

*   `update.json` schreiben `update.sh` und der Wächter, nie gleichzeitig (`flock` auf `/var/lib/tobibox-update/sperre`, Abschnitt 7); sie benutzen das Verfahren aus 1.2 mit der Standardbibliothek (neue Datei, `fsync`, umbenennen, `fsync` des Ordners). *(Ersetzt am 10.12.: bisher `guard.py` und `update.py`.)*
*   `export/config.json` hat dasselbe Schema wie `config.json` plus das Feld
    `exportiert_am` (Zeitstempel). Die Box liest diese Datei nicht.

**`fruehton` (Ein/Aus, 10.11.):** Eine Textdatei mit **genau einem** Wort und einem `\n`. Wörter des Frühdienstes: `start` (er hat den Ton begonnen), `keiner` (er hat **bewusst** keinen Ton gespielt:
nur der Modus „stumm“, R10), `fertig` (der Ton ist zu Ende), `fehler` (der Ton lief nicht). Wort von `app`: `uebernommen` (Gegenmarke, V1). Sie liegt in `/run/tobibox/` (tmpfs: nach jedem Einschalten leer, kein Eintrag
im Sync, im Schreibbudget oder im Update-Paket). **Wer sie zuerst anlegt, entscheidet**: Sie wird atomar und nur angelegt, wenn es sie noch nicht gibt (eine fertig geschriebene temporäre Datei im selben Verzeichnis,
dann `link`; nie ein halb gelesener Inhalt). Der Frühdienst legt `start` oder `keiner` an, spielt den Ton und ersetzt `start` danach per `rename` durch `fertig` (oder `fehler`), und zwar nur, wenn die Marke noch da ist.
Kann er nicht spielen (Konfiguration, Datei, Abspielprogramm oder Ausgang fehlt, Fehler), legt er **keine** Marke an. `app` liest sie **bei `Bereit`** (nicht beim Dienststart, V1): Gibt es sie nicht, legt `app` die Gegenmarke
`uebernommen` an, und der Frühdienst darf dann nicht mehr spielen; so gibt es nie zwei Töne. War ein Wort des Frühdienstes (`start`, `keiner`, `fertig`) da, ist `Bereit.fruehton` wahr (`core-interface.md`, Abschnitt 3.3 und 6.5g);
`app` löscht die Marke, sobald `fertig` oder `keiner` dasteht oder `FRUEHTON_WARTEN_S` um sind (die Gegenmarke bleibt bis zum Ausschalten). Bei einem Dienst-Neustart ohne Ausschalten (gleiche Boot-Kennung wie in `lauf.json`)
ignoriert `app` die Marke und ersetzt sie durch `uebernommen`; ohne lesbare Boot-Kennung (Datei fehlt oder unlesbar) gilt Einschalten (V17). Eine fehlende, leere, halbe oder unbekannte Marke und `fehler` heißen: kein Frühton,
der Kern spielt `start` wie bisher (unter „stumm“ nichts, V5). Das Verzeichnis `/run/tobibox/` legt systemd an (`RuntimeDirectory=tobibox`, Modus 0755, Besitzer der Benutzer `tobibox`, unter dem Frühdienst und Box-Dienst laufen) und
muss auch bestehen bleiben, wenn der Frühdienst endet (`RuntimeDirectoryPreserve=yes`; Umsetzung: `deploy/pi/tobibox-fruehton.service`).

**`lauf.json` (Entscheidung G, 06.11.):** `{"boot_id": <Kennung des aktuellen Starts des Geräts>, "uid": <Kennung des liegenden Tobies oder null>}`.
`boot_id` ist unter Linux `/proc/sys/kernel/random/boot_id`, am Mac die Systemstartzeit
(`sysctl -n kern.boottime`). Die Box schreibt die Datei bei jedem Wechsel des liegenden Tobies
(Aufgelegt, Abgehoben) und beim Dienst-Ende und löscht sie beim eigenen Herunterfahren. Beim Start
gilt eine Datei mit **gleicher** `boot_id` als Dienst-Neustart ohne Ausschalten (der Tobie `uid`
startet nicht von selbst, `GeraeteEinstellungen.neustart_uid`); fehlende, unlesbare oder fremde
Datei bedeutet Einschalten (CUJ 20). Kein `schema_version`, nicht im Sync, nicht im Schreibbudget
(höchstens eine Schreibung je Tobie-Wechsel).

**`gehoert.json` (Stufe B, 16.11.):** Puffer der gespielten Sitzungen, bis HA sie quittiert hat (`mqtt-v1.md`, 3.4, 3.7, 4.5). Aufbau:

```json
{
  "schema_version": 1,
  "verworfen": 0,
  "offen": null,
  "zeilen": [
    {
      "sitzung": "e3a8b1c4-52d7-4f09-b6a1-0c9d84e7f215",
      "serie": "3f9a1c07b2d4",
      "folge": "folge-02.mp3",
      "folge_dauer_s": 1520,
      "beginn": "2026-11-16T18:10:57Z",
      "zeit_ok": true,
      "boot_id": "7c1f9a52-0d3e-4b86-a1c4-5e92d0b8f317",
      "beginn_boot_s": 50400,
      "ende_boot_s": 51910,
      "gehoert_s": 1500,
      "ende": "ende_der_folge"
    }
  ]
}
```

| Feld | Typ | Pflicht | Bedeutung |
|---|---|---|---|
| `schema_version` | int | ja | `1` (als erstes Feld, 1.1) |
| `verworfen` | int ≥ 0 | ja | Gesamtzahl der Zeilen, die wegen Überlauf (mehr als 500 Zeilen) verworfen wurden; erscheint als `status.gehoert_verworfen` |
| `offen` | object oder `null` | ja | die **offene Sitzung** (die gerade läuft oder bei einem Absturz lief), sonst `null`; höchstens eine |
| `zeilen` | Liste, höchstens 500 | ja | abgeschlossene Sitzungen, die HA noch nicht quittiert hat; älteste zuerst |

*   **Zeilenfelder** sind die Felder einer Sitzung in `gespielt` **ohne** die Felder der Hülle (`boot_id` und `gesendet_boot_s` der Nachricht): `sitzung`, `serie`,
    `folge`, `folge_dauer_s` (optional), `beginn`, `zeit_ok`, `boot_id`, `beginn_boot_s`, `ende_boot_s`, `gehoert_s`, `ende` und `grund` (optional); Typen, Grenzen
    und Pflicht wie in `mqtt-v1.md`, 3.4. In `zeilen` steht nie `teilweise` als `ende` (Zwischenstände gehen nur über MQTT); nur `offen` trägt `teilweise`.
*   **Offene Sitzung:** `offen` hat dieselben Felder, `gehoert_s` und `ende_boot_s` stehen auf dem Stand des letzten Schreibens, `ende` ist `teilweise` (`grund` fehlt).
    Beim Start wird sie zur abgeschlossenen Zeile mit `ende` = `abbruch` (und aus `offen` entfernt). Die Basislinie der Position und der letzte Pausegrund
    sind Zustand im Arbeitsspeicher und stehen nicht in der Datei.
*   **Schreiben (ein Vorgang):** Eine neue Zeile, das Löschen quittierter Zeilen und der Stand der offenen Sitzung gehen in **einem** atomaren Schreibvorgang
    (1.2) in den Hintergrund-Schreiber. Bei `herunterfahren` und `dienst_ende` schreibt die Box **synchron** (mit `fsync`), bevor sie abschaltet bzw. der Dienst
    endet. Die offene Sitzung wird höchstens alle **2 Minuten** während der Wiedergabe und beim Beginn einer Pause geschrieben (Verlust bei Stromausfall höchstens 2 Minuten).
*   **Überlauf:** Mehr als 500 Zeilen: die ältesten fallen weg, `verworfen` zählt sie.
*   **Ungültige Zeile beim Laden:** Ist die Datei lesbar und hat `schema_version` und Rahmen (`verworfen`, `offen`, `zeilen`) in Ordnung, wird eine einzelne ungültige
    Zeile (Pflichtfeld fehlt, falscher Typ, Grenze überschritten) **verworfen** (`Protokoll(WARNING, "gehoert_zeile_ungueltig")`), nicht die ganze Datei. Das ist
    eine **Ausnahme zu 1.3** (dort macht ein ungültiges Pflichtfeld die ganze Datei ungültig). Ist schon der Rahmen ungültig oder die Datei nicht lesbar, gilt 1.3.
    Eine so verworfene Zeile zählt in `verworfen` mit (neben dem Überlauf).
*   **Schlüssel der Zeile** ist `sitzung` (UUID). Die Box vergibt sie bei Beginn der Sitzung; Zwischenstand und Abschluss tragen dieselbe.
*   **Uhr:** `beginn` ist die Wanduhr der Box, `zeit_ok` sagt, ob sie vertrauenswürdig war; alle Fristen und Dauern rechnen auf Monotonzeit (`beginn_boot_s`,
    `ende_boot_s`). Wird die Uhr im selben Gerätestart gut, korrigiert die Box `beginn` **aller** Zeilen dieses Starts (`boot_id`) im Puffer und setzt `zeit_ok`
    (ein Schreibvorgang). Wie HA den Beginn bestimmt: `mqtt-v1.md`, 4.5, Punkt 6.
*   Die Datei steht **nicht** in der Rückfall-Sicherung des Updates (Abschnitt 7): Ein Rückfall spielt nur `config.json`, `resume.json`, `unknown.json` zurück; ein
    alter Stand von `gehoert.json` würde bereits quittierte Zeilen noch einmal senden. Sie wird nie gesynct.

**Ladeschutz (Ladeschutz, 02.12.; `docs/designs/akku-ladeschutz.md`, 4.2):** `var/vorgaben.json` hält das zuletzt gültige Soll des Ladeschutzes, wie HA es je Box in `tobibox/<box>/vorgaben` veröffentlicht hat (`mqtt-v1.md`, 3.10). Die Box liest die Datei beim Start, damit das letzte Soll auch ohne Netz gilt. Aufbau:

```json
{
  "schema_version": 1,
  "ladeschutz": { "soll": "aus_bis", "bis": 1764776400 }
}
```

*   `ladeschutz` ist der Inhalt der Nachricht: `soll` ist `an`, `aus` oder `aus_bis`; `bis` gibt es nur bei `aus_bis` (ganze Zahl, Unix-Sekunden). Das Versionsfeld heißt hier `schema_version` (1.1), in der Nachricht `v`.
*   **Schreibregel:** nur bei Änderung des gültigen Solls, atomar nach 1.2. Kommt eine Nachricht mit gleichem Inhalt, wird nichts geschrieben.
*   **Fehlt die Datei, ist sie kaputt oder hat sie eine neuere `schema_version`** (1.5), gilt Vorgabe `an`. Gelesen wird wie bei den anderen Zustandsdateien nach 1.3 und 1.5 (kaputt: nach `.defekt` umbenennen, `.bak` versuchen); erst ohne gültige Datei und ohne gültige `.bak` gilt `an`. Damit bleibt der kaputte Inhalt zur Fehlersuche erhalten (Festlegung PL 02.12., ersetzt „nicht überschreiben“ aus Design 4.2).
*   **Ablauf:** Der Ablauf von `aus_bis` (Zeitpunkt `bis` erreicht, Uhr sicher) schreibt die Datei nicht. Die Box rechnet ihn beim Lesen aus (Design 4.2).
*   Nicht in der Rückfall-Sicherung des Updates (Abschnitt 7): Das Schema ändert sich mit einem Update nicht, die Datei bleibt beim Rückfall einfach liegen (PL, 02.12.).

**Dauer-Zwischenspeicher (B14, 04.12.; `docs/egm/auswahl-je-box/analyse_b14.md`, Weg A):** `var/dauern.json` merkt sich die Dauer jedes Tracks auf der Box, damit die Bibliothek beim Start und nach jedem Sync nur neue oder geänderte Dateien öffnet (Messung 04.12.: 3438 MP3 brauchen sonst 83 s, fast nur Lesen der SD-Karte). Die Datei ist ein reiner Zwischenspeicher: Ohne sie entsteht dasselbe Ergebnis, nur langsamer.

```json
{
  "schema_version": 1,
  "verfahren": 1,
  "tracks": {
    "serie-a/01.mp3": [9437184, 1764776400123456789, 2712.4],
    "hoerbuch/kaputt.mp3": [1024, 1764776400000000000, null]
  }
}
```

*   `tracks`: Schlüssel ist der Pfad des Tracks **relativ zum Medienordner** (wie in `Serie.tracks`, mit `/`). Wert ist eine Liste aus drei Teilen: Größe in Bytes, Änderungszeit `st_mtime_ns` (ganze Zahl) und Dauer in Sekunden (Zahl) oder `null`, wenn die Dauer unbekannt ist (I5). Auch `null` wird gespeichert, damit eine Datei ohne lesbare Dauer nicht bei jedem Start neu geöffnet wird.
*   **Treffer:** Stimmen Größe und Änderungszeit mit der Datei überein, gilt die gespeicherte Dauer, die Datei wird nicht geöffnet. Sonst liest `audiodauer` die Datei und der Eintrag wird ersetzt. Einträge, deren Datei es nicht mehr gibt, fallen beim nächsten Schreiben weg.
*   `verfahren`: Stand des Rechenwegs in `audiodauer` (ganze Zahl, im Code eine Konstante). Ändert sich der Rechenweg so, dass für dieselbe Datei eine andere Dauer herauskommen kann, wird die Konstante erhöht; eine Datei mit anderem `verfahren` gilt als leer (alles neu lesen).
*   **Lesen:** Fehlt die Datei, ist sie kaputt (kein gültiges JSON, falscher Aufbau) oder hat sie eine neuere `schema_version` (1.5), gilt der Speicher als leer; die Box liest alle Dauern aus den Dateien wie bisher und protokolliert das als INFO. Eine kaputte Datei wird beim nächsten Schreiben einfach ersetzt (kein `.defekt`, kein `.bak`: sie lässt sich neu rechnen). Eine Datei mit **neuerer** `schema_version` wird nicht überschrieben (1.5).
*   **Schreiben:** nach einem Laden der Bibliothek, **nur wenn sich etwas geändert hat** (neuer, geänderter oder weggefallener Eintrag), atomar nach 1.2. Nach einem erkannten Abbruch des Ladens (Beenden während des Starts) wird nicht mehr geschrieben; eine schon begonnene Schreibung bleibt atomar (Präzisierung PL, 04.12., Review B14). Ein Lesefehler der Datei eines Tracks (`OSError`) wird nicht gespeichert, nur „Format unbekannt“ als `null`. Namen, die sich nicht als UTF-8 schreiben lassen, kommen nicht in den Speicher. Ist der neue Stand leer, der alte aber nicht, wird nicht geschrieben; Einträge eines Ordners mit Lesefehler bleiben erhalten. Eine unlesbare Datei (z. B. falsche Rechte) gilt als leer (WARNING) und wird beim nächsten Schreiben ersetzt.
*   Nur die Box liest und schreibt sie. Sie wird nie gesynct und steht nicht in der Rückfall-Sicherung des Updates (Abschnitt 7).

**Teilfolgen (W1, 04.12.; `docs/designs/spielen-waehrend-sync.md`, 5.3):** `var/teilfolgen.json` hält für Ordner-Folgen, die noch nicht ganz auf der Box sind, die Soll-Liste ihrer Tracks. Aufbau:

```json
{
  "schema_version": 1,
  "folgen": {
    "hoerspiel-a/folge-01": ["01.mp3", "02.mp3", "03.mp3"]
  }
}
```

*   `folgen`: Schlüssel ist `<ordner>/<folge>`. Wert ist die Liste der Tracks in natürlicher Sortierung (wie die Bibliothek sortiert).
*   **Schreiben:** Der Baustein `sync` schreibt die Datei nach Z0 (Liste des Ziel-Ordners) und nach der Quellen-Liste des Hauptteils, für alle Ordner-Folgen im Plan mit fehlenden Tracks. Atomar nach 1.2, nur bei Änderung. Jede Liste **ersetzt** die Einträge ihrer Folgen ganz; fehlt ein Track auf dem NAS, verschwindet er aus dem Eintrag. Z0 und Hauptteil benutzen dieselbe Audio-Erkennung, dieselben Ausschlüsse und dieselbe Sortierung wie die Bibliothek (eine gemeinsame Funktion in `library.py`). Abgeglichen wird nur über Namen, nicht über Größen.
*   **Entfallen:** Ein Eintrag fällt weg, sobald alle seine Tracks da sind oder seine Serie nicht mehr auf der Box ist. Das wird am Ende jedes Schritts und jedes Laufs geprüft.
*   **Lesen:** Die Bibliothek liest die Datei nur. Für eine Ordner-Folge mit Eintrag ist `Serie.tracks[folge]` die Soll-Liste; `Serie.fehlende_tracks[folge]` nennt die Tracks, die noch nicht da sind. Ohne Eintrag gilt wie bisher: Tracks ist, was im Ordner liegt.
*   **Fehlt die Datei**, gilt sie als leer (Normalfall, kein Eintrag im Protokoll). **Ist sie kaputt oder hat sie eine neuere `schema_version`** (1.5), gilt sie ebenfalls als leer, mit WARNING im Protokoll; die Bibliothek liest nur und verschiebt nichts, der nächste Schreibvorgang von `sync` ersetzt die Datei. Die Bibliothek sieht Ordner-Folgen dann wie bisher. Kein `.bak` und keine Rückfall-Sicherung beim Update: Die nächste Quellen-Liste (Z0 oder Hauptteil) schreibt die Einträge neu (PL, 04.12.).
*   **Nur die Original-Fassung (Schneller Start, 07.12.; Start mit Polster, 09.12., Abschnitt 6.3):** Die Datei gilt **nur** für die Original-Fassung einer Ordner-Folge. Eine Box-Kopie hat dafür keinen Eintrag; ihre Soll-Liste liest die Bibliothek immer aus `stuecke.json` (Abschnitt 5; Pfade `.box/<folge>/<datei>`; `schneller-start.md` 5.3, P23). Wird das Original gelöscht (Art `r`), fällt der Eintrag mit weg.

**Auswahl je Box (01.12.; `docs/designs/auswahl-je-box.md`, 4.5, 4.6, 5.1, 5.3, 5.4, 5.6):**

*   **`var/auswahl.json` (Box):** Die zuletzt angenommene Auswahl (`tobibox/auswahl`, `mqtt-v1.md`, 3.9) und der Stand ihrer Umsetzung. Schreiber ist der Baustein `sync`; `schema_version` 1 als erstes Feld (1.1); Lesen mit Rückfall auf `.bak` wie die anderen `var/`-Dateien (1.3). Sie steht **nicht** in der Rückfall-Sicherung des Updates (Abschnitt 7), weil sich der Stand neu rechnen lässt. Aufbau:

    ```json
    {
      "schema_version": 1,
      "auswahl": { "revision": 1764547200, "liste_id": "a3f9c1e07b2d4856", "auswahl_id": "9c1f0a7e5d3b4c21", "gekuerzt": false, "eintraege": [] },
      "stand": {
        "revision": 1764547200, "auswahl_id": "9c1f0a7e5d3b4c21",
        "genommen": 120, "weggelassen_anzahl": 4, "weggelassen_ab": 118, "uebersprungen": [3], "weggelassen_beispiele": [],
        "nicht_gefunden_anzahl": 0, "fehlt_mb": 3100, "ignoriert": ["serie-c"],
        "wartet": { "revision": 1764547200, "bytes": 13200000000, "anzahl": 2, "grund": "auswahl" },
        "wartet_ordner": ["serie-a", "serie-b/folge-03.mp3"],
        "abgelehnt": null
      },
      "bestaetigung": { "revision": 1764547200, "bytes_max": 13464000000, "ordner": ["serie-a", "serie-b/folge-03.mp3"], "grund": "auswahl", "anzahl": 2 },
      "bestaetigung_rsync": null,
      "loeschprotokoll": [ { "zeit": "2026-12-01T09:00:00Z", "bytes": 734003200 } ],
      "sperre": { "revision": 1764547200 }
    }
    ```

    **Felder (Stand 02.12., Runde 4; maßgeblich ist, was `box/src/tobibox/auswahl.py`, `AuswahlSpeicher`, und `sync.py` schreiben):**

    | Feld | Bedeutung |
    |---|---|
    | `schema_version` | immer `1`, erstes Feld (1.1) |
    | `auswahl` | die zuletzt angenommene Nachricht von `tobibox/auswahl` unverändert (Felder wie in `mqtt-v1.md`, 3.9); `null`, solange nie eine angenommen wurde |
    | `stand` | der Stand der Umsetzung (unten) |
    | `bestaetigung` | `null` oder die gespeicherte Bestätigung für die Löschgrenze von 25 % (`grund` `auswahl`); gilt als **Obergrenze** (unten) |
    | `bestaetigung_rsync` | wie `bestaetigung`, aber für den Schutz des rsync gegen zu viel Löschen (`grund` `rsync`); die beiden Grenzen werden getrennt bestätigt |
    | `loeschprotokoll` | Liste `{zeit, bytes}` (`zeit` ISO-Zeit UTC): was die Box in den letzten 24 Stunden gelöscht hat, für die Grenze von 25 % je 24 Stunden; geführt nur bei `zeit_ok`, ältere Einträge werden beim Schreiben entfernt |
    | `sperre` | `null` oder `{revision}`: die Revision, für die `ziel_fehlt` und `auswahl_neu` gesperrt sind (gegen endlose Wiederholung); im Zustand `wartet` gilt sie für die ganze Revision |

    `stand`:

    | Feld | Bedeutung |
    |---|---|
    | `revision`, `auswahl_id` | Revision und ID der Auswahl, die der letzte Plan **umgesetzt** hat (nicht unbedingt die zuletzt angenommene). HA liest `weggelassen_ab` und `uebersprungen` als Positionen in der Liste genau dieser Revision. Fehlen sie (vor dem ersten Lauf), meldet `status.auswahl` die angenommene Revision |
    | `genommen` | Zahl der Einträge, die der Plan nimmt |
    | `weggelassen_anzahl` | Zahl der Einträge, die er bewusst weglässt (Platz) |
    | `weggelassen_ab` | Position des ersten weggelassenen Eintrags in der Liste oder `null` |
    | `uebersprungen` | Positionen einzeln übersprungener Einträge (sortiert) |
    | `weggelassen_beispiele` | einige Serien-IDs der weggelassenen Einträge, für die Anzeige |
    | `nicht_gefunden_anzahl` | Zahl der Einträge, die auf dem NAS nicht gefunden wurden (Box löscht dann nichts davon) |
    | `fehlt_mb` | geschätzte MB, die fehlen, damit alles passt |
    | `ignoriert` | Serien-IDs, die der letzte Lauf weggelassen oder nicht gefunden hat; `app` sperrt `ziel_fehlt` je Ziel damit (`core-interface.md`, `SyncBedarf`). **Nicht** im `status.auswahl` |
    | `wartet` | `null` oder `{revision, bytes, anzahl, grund}`: die Box wartet auf die Bestätigung des Löschens; `grund` ist `auswahl` (Grenze 25 %) oder `rsync` (rsync-Schutz) |
    | `wartet_ordner` | nur im Zustand `wartet`: die Namen der Ordner bzw. Folgen der Löschliste (daraus entsteht die Namensmenge der Bestätigung); sonst nicht vorhanden. **Nicht** im `status.auswahl` |
    | `abgelehnt` | beim Schreiben **immer `null`**; die Ablehnung einer Auswahl steht nur im Arbeitsspeicher (`status.auswahl.abgelehnt`) und gilt für die laufende Verbindung |

    Die Felder von `stand` außer `ignoriert` und `wartet_ordner` sind die von `status.auswahl` (`mqtt-v1.md`, 3.3).
    **Schneller Start (07.12.), additiv:**
    *   **`auswahl.eintraege[].kopien`:** wie in der Nachricht (`mqtt-v1.md`, 3.9): optionale Liste der Folgen des Eintrags mit fertiger Box-Kopie. Fehlt das Feld, gibt es keine. Beim Laden gilt dieselbe Prüfung wie beim Annehmen (Dateinamen, keine Muster; bei einem Folgen-Ziel eine Teilmenge von `folgen`); ein Eintrag mit ungültigem `kopien` ist ungültig (wie ein Eintrag mit ungültigem `folgen`). Die Box schreibt `kopien` nur, wenn es in der Nachricht stand.
    *   **`stand.ohne_kopie_seit`** (optional): Objekt `{"<ordner>/<folge>": "<ISO-Zeit UTC>"}`. Zeitpunkt, seit dem eine Folge, deren Kopie auf der Box liegt, **nicht mehr** in `kopien` steht (für die Löschart „Kopie ohne Eintrag“, die erst nach 24 Stunden löscht, `schneller-start.md` 5.4, P21). Geführt nur bei `zeit_ok` (P53: ohne vertrauenswürdige Uhr wird die Frist nicht gestartet); ein Eintrag fällt weg, sobald die Folge wieder in `kopien` steht oder die Kopie weg ist. Fehlt das Feld oder die Datei, beginnt die Frist neu. **Ablageort:** Das Design sagt nur „in `var/`“; hier das Feld in `var/auswahl.json` (kein neuer Dateiname; derselbe einzige Schreiber `sync`, dasselbe Schreibbudget). Nicht im `status.auswahl`.
    `bestaetigung` und `bestaetigung_rsync` haben dieselben Felder: `revision`, `bytes_max` (= bestätigte `bytes` + 2 %, eine **Obergrenze**), `ordner` (die **Menge der Namen** der zu löschenden Ordner bzw. Folgen), `grund` (`auswahl` oder `rsync`) und `anzahl` (Zahl der Namen). Sie entstehen mit dem Befehl `loeschen_bestaetigen`; der nächste Lauf holt sie ab und verbraucht sie. Ein Lauf, der wartet, löscht die Bestätigung seines Grundes (nur die, die nicht gereicht hat).
    Die Feldnamen sind ein Entwurf der Projektleitung (01.12.), am 02.12. (Runde 4) auf den Stand des Codes gebracht.
    Rechte 600. Sie wird **nur bei Annahme einer Auswahl, am Ende eines Syncs, beim Warten auf Bestätigung, bei der Bestätigung und nach jedem gelöschten Ordner** geschrieben (1.7). Beim Start liest die Box die Datei, auch ohne Netz; vor dem
    ersten Lauf nach einem Neustart meldet sie den gespeicherten Stand. Eine ungültige Auswahl-Nachricht überschreibt sie nie. Fehlt die Datei, hat die Box nie eine Auswahl umgesetzt (sie spiegelt wie bisher alles,
    mit Platzprüfung und 20-%-Schutz); hat sie einmal eine umgesetzt, behält sie deren Stand, auch wenn das Thema fehlt oder leer ist.
*   **`var/auswahl.filter` (Box):** **Alle** Filterregeln des rsync in fester Reihenfolge: (1) Ausnahme für die spielende Datei, (2) `AUSSCHLUESSE`, (3) `NIE_AUF_DIE_BOX`, (4) die Includes der Auswahl,
    (5) als letzte Regel `- *`. Rechte 600, atomar geschrieben. Die Box schreibt sie vor **jedem** rsync neu (Trockenlauf und echter Lauf; Zeile (1) kann sich dazwischen ändern); im Auswahl-Modus hängt sie keine eigenen
    `--exclude` mehr an. Beim Warten auf Bestätigung enthält sie nur die Includes der Ziele aus der Stufe `tobie` (die Stufe `immer` sendet HA nicht mehr; die Box liest sie wie `tobie`, P7; Ohne Überraschung, 04.12.), die ohne Löschen passen. Namen darin stehen unverändert und sind maskiert (`*`, `?`, `[`, `\`).
*   **`auswahl.json` (HA):** Eigene Datei der Integration, **nicht** in `config.json`, nicht im Export und nicht in früheren Ständen. Inhalt: `auswahl_alter` (0 bis 18 oder `null` = aus), die letzte veröffentlichte Revision (Untergrenze für
    `max(jetzt_s, letzte + 1)`), der Bezug zur `liste_id`, die zuletzt veröffentlichte Auswahl (für den 1-%-Vergleich der Größe), der Stichtag `neu_ab` (ISO-Zeit, einmal bei der ersten Berechnung gesetzt, danach nie geändert; was davor
    angelegt oder eingegangen ist, gilt nie als „neu“) und die Zähler „fehlt in Prüfung n“. Die nächste Revision bleibt wegen der Uhr höher als die der Box.
    **(Runde 4, Tobias 02.12., CH-1; ersetzt die frühere Aussage, ein Verlust der Datei setze nur `neu_ab` auf heute:)** Die Datei wird atomar mit `.bak` geschrieben (1.2). Ist sie kaputt, liest HA die `.bak`. Fehlen beide, obwohl schon einmal eine Auswahl veröffentlicht wurde
    (erkennbar an einer zurückgehaltenen Nachricht auf `tobibox/auswahl` oder an einem Box-Status mit Revision > 0), ist die Auswahl **gesperrt**: HA rechnet und veröffentlicht nichts, die Boxen behalten ihren Stand.
    Die Sperre steht **nicht** in der Datei, sie ergibt sich beim Laden. Aufheben kann sie nur ein Admin, indem er die Altersgrenze neu setzt (`einstellungen/set`, `auswahl_alter`); dabei wird `neu_ab` = jetzt − 30 Tage.
    Das Feld `auswahl.gesperrt` zeigt den Zustand der Seite (`ha-websocket-v1.md`, Nr. 35 und 4.12). Die Revision bleibt auch nach dem Aufheben über der der Boxen.

### 1.7 Schreibbudget

*   `resume.json` (Entscheidung N, 09.11.): Der Zeitstempel `benutzt_am` verlangt keine zusätzlichen Schreibungen,
    außer bei einem **unveränderten** Zeiger, dessen Zeitstempel fehlt oder mindestens eine Stunde alt ist
    (höchstens eine Schreibung je Zeiger und Stunde, nur bei Benutzung; die Zahl unten bleibt eine Obergrenze).
*   `resume.json`: höchstens eine Schreibung je Pause, Folgen- und
    Track-Wechsel, Tobie-Wechsel, Herunterfahren und alle 30 s während der Wiedergabe, und nur
    bei Änderung (`reader-v1`/`core-interface`). **Neu gerechnet (Entscheidung F,
    05.11.):** bei 2 h Wiedergabe am Tag höchstens 240 periodische Schreibungen
    (7200 s / 30 s) plus je eine für jede Pause, jeden Tobie-Wechsel und jeden
    Track-Wechsel; mit angenommenen 40 Pausen oder Wechseln und 40 Track-Wechseln
    am Tag **höchstens 320 Schreibungen am Tag und Box** (jede Schreibung setzt die
    30-s-Frist zurück, die Zahl ist also eine Obergrenze).
*   `gehoert.json` (16.11.): eine Schreibung je Sitzungsende (neue Zeile; zugleich der Stand der offenen Sitzung), je Beginn einer Pause und je Quittung; während der
    Wiedergabe schreibt der Beobachter die offene Sitzung **höchstens alle 2 Minuten**, also höchstens **30 Schreibungen je Stunde** Wiedergabe. Quittungen werden mit dem
    nächsten Schreibvorgang oder spätestens nach 10 Minuten gesammelt geschrieben (mehrere Quittungen, ein Schreibvorgang). Bei `herunterfahren` und `dienst_ende` kommt
    je eine synchrone Schreibung dazu. Die Obergrenze von 320 Schreibungen am Tag für `resume.json` gilt daneben unverändert und zählt diese Datei nicht mit.
*   `var/auswahl.json` (01.12.; Runde 4, CB-10, 02.12.): eine Schreibung je angenommener Auswahl, je Sync-Ende, je Wechsel in den Zustand „wartet auf Bestätigung“ (nur bei geändertem Zustand, ein Wiederholungslauf im selben Zustand schreibt nicht noch einmal),
    je angenommener Bestätigung und **je gelöschtem Ordner** (das 24-Stunden-Löschprotokoll wird sofort gesichert, damit ein Stromausfall mitten im Löschen die schon gelöschten Bytes nicht vergisst; nur bei `zeit_ok`).
    Obergrenze: je gelöschtem Ordner ein Schreibvorgang einer Datei von wenigen KB (`auswahl` mit Liste, Stand, Protokoll). Löschen ist selten (Abwählen, Altersgrenze, Alterung der Auswahl) und je Lauf durch die Grenze von 25 % und den rsync-Schutz begrenzt;
    ein Lauf, der wartet, löscht nichts und schreibt nur einmal. Eine feste Zahl je Tag gibt es nicht; die Zahl der Schreibungen zählt der Speicher (`schreibungen`) und das Protokoll. `var/auswahl.filter`:
    eine Schreibung je rsync-Lauf, also zwei je Sync (Trockenlauf und echter Lauf).
*   `var/vorgaben.json` (Ladeschutz, 02.12.): eine Schreibung je **Änderung** des gültigen Solls (nach 1.6). HA veröffentlicht nach jeder Änderung, beim Start und beim Wiederverbinden (`mqtt-v1.md` 3.10). Der Ablauf von `aus_bis` und der Start schreiben nichts. Obergrenze: je geänderter gültiger Nachricht eine Schreibung von wenigen Bytes.
*   `var/dauern.json` (B14, 04.12.): höchstens eine Schreibung je Laden der Bibliothek (Start, Neuladen nach einem Sync) und nur, wenn sich Einträge geändert haben. Ein Start ohne neue Dateien und ein Sync ohne Änderung schreiben nichts. Größe etwa 100 Bytes je Track (bei 3500 Tracks rund 350 KB).
*   `var/teilfolgen.json` (W1, 04.12.): je Schritt der Ziel-Phase nur bei Änderung (Z0 und Quellen-Liste des Hauptteils, 1.6). Entfallen Einträge (5.3), gilt dasselbe.
*   `var/ziel.filter` (W1, 04.12.): eine Schreibung je Ziel-Schritt (Filter je Schritt).
*   `var/dauern.json`: unverändert, wie oben.
*   `unknown.json`: eine Schreibung je neuer Meldung und je Bestätigung.
*   `config.json`: eine Schreibung je angenommener Liste.
*   `update.json`: *(bis 10.12.: je Start im Zustand `testing` eine Schreibung, Zähler)* seit 10.12. liegt sie root-eigen in `/var/lib/tobibox-update/` und zählt nicht zum Schreibbudget des Dienstes; die Schreibungen des Update-Ablaufs sind wenige (Übergänge, Abschnitt 7).

## 2. `config.json`

Konfiguration von HA, mit **einer** Revision und **einer** Listen-ID. Dieselbe
Struktur ist die Nachricht auf dem Thema `tobibox/config` (`mqtt-v1.md`).

| Feld | Typ | Pflicht | Bedeutung |
|---|---|---|---|
| `schema_version` | int | ja | `2` (Entscheidung F, 05.11.) (Version 1: ohne `ziel`, Migration unten) |
| `revision` | int ≥ 1 | ja | Versionsnummer der Konfiguration. HA erhöht sie bei jeder Änderung um 1. Eine **neue Liste** (neue `liste_id`) beginnt mit Revision 1. (Eine Box ohne Datei rechnet mit Revision 0.) |
| `liste_id` | string, 16 Zeichen `[0-9a-f]` | ja | Kennung des HA-Speichers. In Stufe 2 ohne HA hat die lokale Liste `0000000000000000`. |
| `erzeugt_am` | string (Zeitstempel) | nein | wann HA diese Fassung erzeugt hat (nur zur Anzeige) |
| `zuordnungen` | object | ja (darf leer sein) | Schlüssel = Kennung (kanonisch), Wert = Zuordnung |
| `zuordnungen.<uid>.ziel` | object | ja | Worauf der Tobie zeigt (Entscheidung F, 05.11.) |
| `zuordnungen.<uid>.name` | string, 1–60 Zeichen | nein | **Tobie-Name** für die HA-Seite (Vorgabe der Projektleitung, 09.11.), z. B. „Rabe aus Holz“. Ohne Steuerzeichen, Leerraum gekürzt. Die Box **ignoriert** das Feld (1.4): Die Prüfung der Liste (`validiere_konfig`) schaut nur auf `ziel`, ein vorhandenes `name` macht eine Liste nie ungültig. Alte Listen ohne `name` bleiben gültig. Ändert HA nur einen Namen, gilt das wie jede Änderung (Revision + 1). Ein Name erhöht die Größe der Liste um höchstens 70 Bytes je Zuordnung (Grenze 256 KiB, `mqtt-v1.md`, Abschnitt 1). |
| `ziel.typ` | `"serie"`, `"folge"` oder `"aktion"` | ja | `serie`: jedes Auflegen setzt die Serie an ihrem Zeiger fort. `folge`: genau eine Folge einer Serie. `aktion`: Aktionskarte. |
| `ziel.serie` | string | wenn `typ="serie"` oder `typ="folge"` | Serien-ID. Verweist die ID auf keine Serie auf der Box (noch nicht synchronisiert), wartet die Box, holt die Serie nach und spielt ab dem ersten Track, sobald sie da ist; geht das Holen nicht, sagt sie „Dieses Hörspiel ist noch nicht auf der Box.“ und bleibt still. Protokolliert wird der Grund (`serie_fehlt`) (Ohne Überraschung, 04.12., Ü2; `core-interface.md`, Abschnitt 6.3). |
| `ziel.folge` | string | wenn `typ="folge"` | Name der Folge in der Serie (Dateiname oder Ordnername, reiner Name nach 1.1). Gibt es die Folge in der Serie auf der Box nicht, gilt dasselbe wie bei fehlender Serie (`folge_fehlt`). |
| `ziel.aktion` | `"status"` oder `"gute_nacht"` | wenn `typ="aktion"` | |
| `leise_zeiten` | object | ja | |
| `leise_zeiten.zeitzone` | string | nein | IANA-Zeitzone für `von` und `bis`. Vorgabe, wenn das Feld fehlt: `Europe/Berlin`. Ein Name, den die Zeitzonendatenbank der Box nicht kennt, macht die ganze Liste ungültig (`schema_ungueltig`). HA stellt sie ein (auf Reisen umstellbar). |
| `leise_zeiten.fenster` | array | ja (darf leer sein) | beliebig viele, höchstens 32 |
| `fenster[].id` | string, 1–32 Zeichen `[a-z0-9_-]` | ja | eindeutig in der Liste |
| `fenster[].tage` | array von int 1–7 | ja | ISO-Wochentage (1 Montag bis 7 Sonntag), nicht leer, ohne Doppelte. Das Fenster gehört zu dem Tag, an dem es **beginnt**. |
| `fenster[].von` | string `HH:MM` | ja | Beginn, Ortszeit, 24 Stunden |
| `fenster[].bis` | string `HH:MM` | ja | Ende (ausschließlich), Ortszeit. `bis` **kleiner als** `von` heißt: das Fenster reicht über Mitternacht in den nächsten Tag. `bis` **gleich** `von` ist ungültig. |
| `fenster[].wirkung` | `"leiser"` oder `"stumm"` | ja | |
| `fenster[].grenze` | int 0–100 | bei `leiser` ja | Lautstärke-Grenze in Prozent. Bei `stumm` fehlt das Feld oder ist `null`. |
| `gute_nacht` | object | ja | |
| `gute_nacht.timer_min` | int 1–240 | ja | Dauer des Timers (Vorschlag 30) |
| `gute_nacht.ausblenden_s` | int 5–600 | ja | Dauer des Ausblendens (Vorschlag 60) |
| `lesezeichen_tage` | int 0–365 | nein | **(09.11., Entscheidung N)** Wurde ein Zeiger (Lesezeichen) länger als so viele Tage nicht benutzt, beginnt beim Fortsetzen die Folge wieder von vorn (Track 0, Position 0); bei einer Serie bleibt die Folge dieselbe. Vorgabe **14**, wenn das Feld fehlt. `0` heißt: läuft nie ab. Gilt nur bei sicherer Uhr und nur für Zeiger mit `benutzt_am` (`core-interface.md`, 6.3). Ein Wert außerhalb von 0 bis 365 oder keine ganze Zahl macht die ganze Liste ungültig (`schema_ungueltig`). Eine Seitenbedienung kommt mit den Einstellungen in Stufe 4; Vertrag W reserviert das Feld (`protocol/ha-websocket-v1.md`, Abschnitt 10). HA legt das Feld mit der Vorgabe 14 an, veröffentlicht und exportiert es und holt es mit `konfig/aus_export` zurück (09.11., Befund AP 3.1). Additiv, `schema_version` bleibt 2. |
| `ton_pegel` | int 0–100 | nein | **Ohne Wirkung** (seit Entscheidung J, 09.11.). Die Box liest das Feld nicht; Töne folgen der aktuellen Lautstärke der Sitzung (`core-interface.md`, Abschnitt 8.1). Das Feld bleibt gültig, alte Dateien laden unverändert. |
| `hinweis_pegel` | int 0–100 | nein | Pegel des leisen Hinweistons unter „stumm“ **und des Tons `lader`** (Ein/Aus, 10.11.; der Ton `lader` spielt nur in normalen Zeiten, mit demselben Pegelweg) in Prozent; Vorgabe 15 (Feld fehlt). **Nicht** für den frühen Start-Ton: Er hat den Pegel eines gewöhnlichen Tons, in „leiser“ mit der Grenze des Fensters, in „stumm“ gar keinen Ton (`core-interface.md`, Abschnitt 8.1). Der Hinweiston ist auch in der Sprachfassung nur ein kurzer, leiser Klang, kein gesprochenes „Hinweis.“ (Entscheidung T, 10.11.). Er spielt mit `min(Grenze, max(10, min(hinweis_pegel, Lautstärke)))`, also nie leiser als die Untergrenze 10 (`HINWEIS_MINDEST`; vor Entscheidung J war sie 5) und sonst nie lauter als die aktuelle Lautstärke. **Die wirksame Grenze gewinnt immer** (Gehörschutz): Liegt sie unter 10 (zum Beispiel Kopfhörer-Grenze 5), spielt der Hinweiston mit der Grenze (`core-interface.md`, Abschnitt 8.1). |

Regeln:

*   **Gültigkeit:** Ist irgendein Teil ungültig (Wertebereich, doppelte `id`,
    Kennung nicht kanonisch, unbekannter `ziel.typ`, `folge` ohne `serie`), wird die **ganze Liste**
    abgelehnt (Grund `schema_ungueltig`). Die Box behält ihre bisherige
    Konfiguration. **Die Prüfung von `ziel` läuft nach der Migration**
    (Entscheidung F, 05.11.): Eine Liste der Version 1 (aus der Datei oder von
    `tobibox/config`) wird zuerst im Speicher nach Version 2 migriert und dann mit
    derselben Funktion geprüft wie jede Liste der Version 2. Diese eine Funktion
    (Migration und Prüfung) liegt in `store.py`; `ha.py` benutzt sie, statt
    eine eigene Prüfung zu schreiben.
*   **Annahme (Revisionsregel):** Die Box nimmt eine Liste an, wenn ihre
    `liste_id` von der gespeicherten abweicht, oder wenn sie gleich ist und die
    `revision` **höher** ist. Gleiche `liste_id` und gleiche `revision`: nichts
    zu tun, keine Meldung. Gleiche `liste_id` und niedrigere `revision`: abgelehnt
    (Grund `revision_zu_niedrig`). Einzelheiten und Meldungen: `mqtt-v1.md`.
*   **Wirkung der Fenster (für `quiet`):** Ein Fenster ist **aktiv** zur Ortszeit
    `t`, wenn es einen Tag `d` gibt, dessen Wochentag in `tage` steht und für den
    `d+von ≤ t < d+bis` gilt (bei Fenstern über Mitternacht endet es am Tag
    nach `d`). Sind mehrere Fenster aktiv: gibt es ein „stumm“-Fenster, gilt
    **stumm**; sonst gilt **leiser** mit dem **kleinsten** `grenze`; sonst ist
    nichts aktiv. `t` ist die Wanduhrzeit in `leise_zeiten.zeitzone`.
*   **Sommerzeit-Umstellung:** `von` und `bis` sind Wanduhrzeiten. Auf Zeitpunkte
    (UTC) abgebildet werden sie so: Eine Ortszeit, die es gibt, ist eindeutig.
    Eine **nicht existierende** Ortszeit (Vorstellen der Uhr, z. B. 02:30 am Tag,
    an dem 02:00 auf 03:00 springt) gilt als die **nächste gültige Minute** (03:00);
    ein Fenster, das dort beginnt, beginnt also um 03:00, eines, das dort endet,
    endet um 03:00. Eine **mehrdeutige** Ortszeit (Zurückstellen, z. B. 02:30 kommt
    zweimal) gilt als ihr **erstes** Auftreten (Sommerzeit). Ein Fenster ist in der
    Umstellungsnacht deshalb in echter Dauer länger oder kürzer (ein Fenster
    „19:30 bis 07:00“ im Herbst eine Stunde länger) und fängt oder hört nie
    doppelt auf.
*   **Nicht vertrauenswürdige Zeit** (`Jetzt.zeit_ok = False`): es gilt die
    kleinste `grenze` aller „leiser“-Fenster der Liste, nie stumm; gibt es kein
    „leiser“-Fenster, gilt die normale Grenze. Außerdem lehnt die Box Lernmodus,
    Sync und Update ab und meldet es an HA (`event` `befehl_abgelehnt`,
    `grund="zeit_unsicher"`); HA zeigt den Grund an (`mqtt-v1.md`).
*   Gesperrte Tobies stehen nicht in `zuordnungen`. (Ohne Überraschung, 04.12.) Die
    Altbestand-Überraschungs-Serie (bis Ü3) ist ein Ziel `serie` wie jedes andere; die Box
    spielt sie nicht mehr als Überraschung. (Entscheidung F, 05.11.)
*   **Migration Version 1 → 2 (Entscheidung F, 05.11.):** Jeder Eintrag `{ "typ": …, … }` in
    `zuordnungen` wird im Speicher zu `{ "ziel": { "typ": …, … } }` (die Felder
    `typ`, `serie`, `aktion` ziehen unverändert in `ziel`). Ein Eintrag mit
    `typ="serie"` bleibt ein Serien-Tobie; Folgen-Tobies entstehen nur in
    Version 2.

Beispiel:

```json
{
  "schema_version": 2,
  "revision": 17,
  "liste_id": "a3f9c1e07b2d4856",
  "erzeugt_am": "2026-11-05T09:30:00Z",
  "zuordnungen": {
    "e0040312345678ab": { "ziel": { "typ": "serie", "serie": "3f9a1c07b2d4" }, "name": "Rabe aus Holz" },
    "04a1b2c3": { "ziel": { "typ": "folge", "serie": "8c21d5e9a0b7", "folge": "folge-03.mp3" } },
    "04ffeedd": { "ziel": { "typ": "aktion", "aktion": "status" } },
    "04112233445566": { "ziel": { "typ": "aktion", "aktion": "gute_nacht" }, "name": "Gute-Nacht-Karte" }
  },
  "leise_zeiten": {
    "zeitzone": "Europe/Berlin",
    "fenster": [
      {
        "id": "abend",
        "tage": [1, 2, 3, 4, 5, 6, 7],
        "von": "19:30",
        "bis": "21:00",
        "wirkung": "leiser",
        "grenze": 25
      },
      {
        "id": "nacht",
        "tage": [1, 2, 3, 4, 5, 6, 7],
        "von": "21:00",
        "bis": "06:30",
        "wirkung": "stumm"
      }
    ]
  },
  "gute_nacht": { "timer_min": 30, "ausblenden_s": 60 },
  "ton_pegel": 40,
  "hinweis_pegel": 15,
  "lesezeichen_tage": 14
}
```

## 3. `resume.json`

Die Zeiger. Nur die Box schreibt und liest sie; sie wird nie synchronisiert.
Ein Zeiger ist (Folge, Track, Position) (Entscheidung F, 05.11.). Es gibt zwei Arten: den **Serien-Zeiger**
(ein Zeiger je Serie, für Serien-Tobies; Ohne Überraschung, 04.12.: die Altbestand-Überraschungs-Serie bis Ü3 ist eine Serie wie jede andere) und den
**Folgen-Zeiger** (ein Zeiger je Serie und Folge, für Folgen-Tobies).

| Feld | Typ | Pflicht | Bedeutung |
|---|---|---|---|
| `schema_version` | int | ja | `2` (Version 1: ohne `track` und `folgen`) |
| `serien` | object | ja (darf leer sein) | Serien-Zeiger. Schlüssel = Serien-ID |
| `serien.<id>.folge` | string | ja | Name der aktuellen Folge (Dateiname oder Ordnername, nur der Name) |
| `serien.<id>.index` | int ≥ 0 | ja | Nummer der Folge in der Reihenfolge der Serie, ab 0; Hinweis für den Fall, dass die Folge fehlt |
| `serien.<id>.track` | int ≥ 0 | ja (Version 1: fehlt, gilt als 0) | Nummer des Tracks **im Original** (Index in der Folge, ab 0; bei einer Folge aus einer Datei immer 0). Auch bei einer Box-Kopie steht der Zeiger im Original (siehe unten) |
| `serien.<id>.position_s` | number ≥ 0 | ja | Position in Sekunden **im Track**, **ohne** den Rücksprung von 3 s (den rechnet die Box beim Abspielen), auf 1 Nachkommastelle **abgerundet**. 0 heißt: der Track beginnt vorn (z. B. nach einem Folgenende). |
| `serien.<id>.zaehler` | int ≥ 1 | ja | Anzahl der Schreibungen dieses Zeigers; wird bei jedem Speichern um 1 erhöht. Dient der Fehlersuche und der Kontrolle des Schreibbudgets. |
| `serien.<id>.benutzt_am` | string (Zeitstempel, UTC, `…Z`, auf die Sekunde) | nein | **(09.11., Entscheidung N)** Wann der Zeiger zuletzt benutzt wurde: zuletzt gespeichert beim Spielen (alle 30 s), Pausieren oder Abheben. Die Box schreibt ihn nur bei sicherer Uhr (`jetzt.zeit_ok`); bei unsicherer Uhr bleibt ein vorhandener Wert stehen. **Fehlt das Feld** (alte Datei, Uhr nie sicher), läuft der Zeiger nie ab; er bekommt den Zeitstempel beim nächsten Speichern mit sicherer Uhr. Ein Wert, der kein Zeitstempel dieser Form ist, macht die Datei ungültig (Rückfall auf `.bak`, 1.3). Additiv, `schema_version` bleibt 2. |
| `folgen` | object | ja (darf leer sein; Version 1: fehlt, gilt als leer) | Folgen-Zeiger. Schlüssel = Serien-ID, Wert = Objekt mit Schlüssel = Name der Folge |
| `folgen.<id>.<folge>.track` | int ≥ 0 | ja | wie `serien.<id>.track` |
| `folgen.<id>.<folge>.position_s` | number ≥ 0 | ja | wie `serien.<id>.position_s` |
| `folgen.<id>.<folge>.zaehler` | int ≥ 1 | ja | wie `serien.<id>.zaehler` |
| `folgen.<id>.<folge>.benutzt_am` | string (Zeitstempel) | nein | wie `serien.<id>.benutzt_am` (Entscheidung N, 09.11.) |

Regeln der Zeiger (Folgenende, fehlende Folge, fehlender Track, Rücksprung,
kleiner Rest gilt als fertig gehört (Entscheidung I, 09.11.), Vor / Zurück): siehe `core-interface.md`, Abschnitt 6.3. Die Namen der
JSON-Felder und die Typen im Kern bilden die Tabelle in `core-interface.md`,
Abschnitt 3.8, aufeinander ab (`folge` ↔ `Zeiger.datei`, `serien` und `folgen`
↔ `tuple[Zeiger]`). Ein Eintrag für eine Serie oder Folge, die es nicht mehr
gibt, bleibt stehen und schadet nicht.

*   **Folgenende bei einem Serien-Zeiger:** Der Eintrag zeigt auf die nächste
    Folge (nach der letzten auf die erste), `track` 0, `position_s` 0.
*   **Folgenende bei einem Folgen-Zeiger:** Der Eintrag springt auf `track` 0,
    `position_s` 0 zurück; das nächste Auflegen spielt die Folge von vorn.
*   **Migration Version 1 → 2 (Entscheidung F, 05.11.):** Jeder Eintrag in `serien` bekommt `track` 0
    (die gespeicherte Position gilt für den ersten Track); `folgen` ist leer.
    Die Migration ist rein und hat einen eigenen Test.
*   **Der Zustand `beendet` steht nicht in `resume.json`** (Entscheidung F,
    05.11.): Nach einem Neustart des Dienstes gibt es keine „eben beendete Folge“;
    die Sitzung beginnt ohne Wiedergabe mit dem gespeicherten Zeiger
    (`core-interface.md`, 9.12).
*   **Zeiger immer im Original (Schneller Start, 07.12.; Start mit Polster, 09.12., Abschnitt 6.4, T3):** `resume.json` ändert sich in der Form nicht (kein neues Feld, `schema_version` bleibt 2). Gespeichert wird **immer** im Original: `track` ist der Track des Originals (bei einer Einzeldatei 0), `position_s` die Position in diesem Track.
    - **Laden (Original zu Box-Kopie):** Die Box rechnet den Zeiger in ein Stück um: Stück k ist das letzte Stück mit `quell_track` = `track` und `quell_start_s` ≤ `position_s`; Position im Stück = `position_s` − `quell_start_s[k]`. Der Rücksprung von 3 s wirkt danach im Stück und ist bei 0 begrenzt.
    - **Speichern (Box-Kopie zu Original):** Die Box rechnet zurück: `track` = `quell_track[k]`, `position_s` = `quell_start_s[k]` + Position im Stück.
    - **Fassungswechsel** während des Wartens am Ende: Der Zeiger wird über das Original in die neue Fassung umgerechnet.
    - **Grenzen:** `track` ist nicht kleiner als die Zahl der Tracks in `quelle.tracks`, oder das Original liegt lokal und sein Name weicht von `quelle.tracks[track].datei` ab: Die Folge beginnt von vorn, Protokollzeile. Liegt die Position hinter dem Ende des Quell-Tracks, gilt das letzte Stück dieses Tracks.
    - **Alte Zeiger:** Zeiger aus der Zeit der Einzeldatei-Kopien stehen in Stück-Koordinaten. Sie bleiben lesbar; die Erkennung in `pointer.py:157` bleibt dafür.

Beispiel:

```json
{
  "schema_version": 2,
  "serien": {
    "3f9a1c07b2d4": {
      "folge": "folge-02.mp3",
      "index": 1,
      "track": 0,
      "position_s": 412.5,
      "zaehler": 37,
      "benutzt_am": "2026-11-09T17:42:10Z"
    },
    "8c21d5e9a0b7": {
      "folge": "CD Die Schatzinsel",
      "index": 0,
      "track": 2,
      "position_s": 95.0,
      "zaehler": 3
    }
  },
  "folgen": {
    "3f9a1c07b2d4": {
      "folge-03.mp3": {
        "track": 0,
        "position_s": 0.0,
        "zaehler": 5
      }
    }
  }
}
```

## 4. `unknown.json`

Der Ereignis-Ausgang der Box (`outbox`): Kennungen, die HA noch nicht bestätigt
hat. Ein Eintrag wird **erst** gelöscht, wenn HA auf dem Thema `…/ack`
bestätigt hat (nicht schon beim PUBACK des Brokers) und die Bestätigung zum
**aktuellen** Eintrag passt: Der `ack` trägt `zuletzt` und `art` der
Veröffentlichung, die er bestätigt, und die Box löscht nur, wenn beide mit dem
Eintrag übereinstimmen. Ein verspäteter `ack` für eine ältere Fassung löscht
nichts (der Eintrag wurde inzwischen überschrieben; `anzahl` und `zuletzt`
ändern sich bei jeder neuen Meldung, `gelernt` ersetzt `unbekannt`).

| Feld | Typ | Pflicht | Bedeutung |
|---|---|---|---|
| `schema_version` | int | ja | `1` |
| `eintraege` | object | ja (darf leer sein) | Schlüssel = Kennung (kanonisch); höchstens ein Eintrag je Kennung |
| `eintraege.<uid>.art` | `"unbekannt"` oder `"gelernt"` | ja | `gelernt`: im Lernmodus aufgelegt. `gelernt` ersetzt `unbekannt`, nie umgekehrt. |
| `eintraege.<uid>.zuerst` | string (Zeitstempel) | ja | erste Meldung |
| `eintraege.<uid>.zuletzt` | string (Zeitstempel) | ja | letzte Meldung, ISO 8601 mit **Millisekunden** (`2026-11-05T09:12:03.412Z`); der `ack` gibt den Wert unverändert zurück (`mqtt-v1.md`) |
| `eintraege.<uid>.anzahl` | int ≥ 1 | ja | wie oft die Kennung gemeldet wurde |
| `eintraege.<uid>.zeit_ok` | bool | ja | war die Uhrzeit bei der **letzten** Meldung vertrauenswürdig? Bei `false` sind `zuerst` und `zuletzt` mit Vorsicht zu lesen. |
| `eintraege.<uid>.befehl_id` | string oder `null` | ja | bei `gelernt` die ID des Lernbefehls aus `tobibox/<box>/cmd`, sonst `null` |

*   Höchstens **200** Einträge. Kommt ein 201. hinzu, wird der mit dem ältesten
    `zuletzt` verworfen und das protokolliert.
*   Die Box löscht auf eine passende Bestätigung zuerst die dauerhafte Nachricht
    auf dem Broker (leere Nutzlast), danach den Eintrag (`mqtt-v1.md`, 4.1). Die
    HA-Integration ignoriert diese leere Nachricht.
*   Beim Start veröffentlicht `ha` alle Einträge erneut, sobald die Verbindung
    steht (der Broker kennt sie als dauerhafte Nachrichten, doppelte schaden nicht).

Beispiel:

```json
{
  "schema_version": 1,
  "eintraege": {
    "04a1b2c3": {
      "art": "unbekannt",
      "zuerst": "2026-11-04T16:02:11Z",
      "zuletzt": "2026-11-05T08:15:40.127Z",
      "anzahl": 3,
      "zeit_ok": true,
      "befehl_id": null
    },
    "e0040312345678ab": {
      "art": "gelernt",
      "zuerst": "2026-11-05T09:12:03Z",
      "zuletzt": "2026-11-05T09:12:03.412Z",
      "anzahl": 1,
      "zeit_ok": true,
      "befehl_id": "6f1c0a7e-3b52-4d1a-9c58-0e2b7a41d9f3"
    }
  }
}
```

## 5. `serie.json`

Liegt in jedem Serien-Ordner auf dem NAS (`medien/<ordner>/serie.json`). Die
HA-Integration legt sie an und pflegt sie; die Boxen lesen sie nur.

| Feld | Typ | Pflicht | Bedeutung |
|---|---|---|---|
| `schema_version` | int | ja | `1` |
| `id` | string | ja | Serien-ID, **unveränderlich**: zufällig erzeugt (12 Zeichen `[0-9a-f]`), oder der Ordnername, wenn HA die Datei für einen Ordner anlegt, der vorher keine hatte (siehe Regeln) |
| `name` | string, 1–100 Zeichen | ja | Anzeigename |
| `typ` | `"normal"` oder `"ueberraschung"` | ja | (Ohne Überraschung, 04.12.) HA schreibt nur `"normal"`. `"ueberraschung"` ist Altbestand bis zum Löschen (Ü3) und wird von Box und HA wie `"normal"` gelesen (P7). Es gibt keinen Sonderstatus mehr. |
| `folgen` | array von string | ja (darf leer sein) | Namen der Folgen in der maßgeblichen Reihenfolge: Dateiname (Folge aus einer Datei) oder Ordnername (Folge aus mehreren Tracks) (Entscheidung F, 05.11.). Die Tracks eines Folgen-Ordners stehen nicht in `serie.json`; die Box liest sie aus dem Ordner. |
| `angelegt_am` | string (Zeitstempel) | ja | Anlegezeit. Bei doppelter `id` entscheidet das spätere `angelegt_am` (jüngere Kopie bekommt eine neue ID). |
| `pruefen` | bool | nein | **(09.11., Entscheidung M)** Die Serie wurde beim Einsortieren aus schwachen Angaben (Interpret, Ordnername) angelegt: „bitte prüfen“. Fehlt = `false`. |
| `pruefen_gruende` | array von string | nein | Codes zu `pruefen` (Vertrag W, 11.9). |
| `art` | `"hoerspiel"`, `"hoerbuch"`, `"musik"`, `"geschichte"` | nein | **(12.11.)** Art des Eintrags; fehlt = `"hoerspiel"`. Nur von Menschen gesetzt (Beschriftung beim Hochladen, „Art ändern“) oder beim Einsortieren aus den Tags vorgeschlagen (Vertrag W, 14.2). |
| `art_quelle` | `"tags"`, `"geraten"`, `"manuell"`, `"online"` | nein | **(12.11.)** woher `art` kommt; `"manuell"` wird nie überschrieben; fehlt = `"geraten"`, wenn `art` fehlt. **(18.11.)** `"online"` = von der Online-Suche übernommen (nur HA setzt es, Vertrag W, 3.15). **Rückfall:** Eine ältere Integration kennt `"online"` nicht und liest es als `"manuell"` (`serie_aus_json`); die Art bleibt, gilt dann aber als von Hand gesetzt. Die Box ignoriert `art_quelle` |
| `einzeln` | bool | nein | **(12.11.)** Einzeltitel: genau eine Folge, steht für sich, keine neuen Folgen; fehlt = `false`. Ein Tobie auf einen Einzeltitel zeigt auf die **Folge** (`ziel.typ="folge"`). |
| `alter_hand` | int 0 bis 18 | nein | **(23.11., Altersfilter)** Alter des Eintrags von Hand („ab X Jahren“); fehlt = keins gesetzt. Nur von Menschen gesetzt (Vertrag W, Nr. 66) und beim Zusammenführen vom Ziel übernommen, wenn es selbst keins hat; **nicht** im `stand`. Ungültig (kein int, bool, außerhalb 0 bis 18) = fehlt und verschwindet beim nächsten Schreiben der Datei. Die Box ignoriert das Feld. Das Shop-Alter je Folge steht nicht hier, sondern im Store `tobibox.online` (5b) |
| `auf_boxen` | bool | nein | **(01.12., Auswahl je Box)** Häkchen „Auf die Boxen“: Der Eintrag gehört in die Auswahl (Grund `haekchen`). Fehlt = `false`. Nur von Menschen gesetzt (Befehl 67, `ha-websocket-v1.md`). Ungültig (kein bool) = fehlt (wie `alter_hand`). Beim Zusammenführen: Hat Quelle oder Ziel ein Häkchen, hat es das Ziel (mit dem älteren `auf_boxen_am`); im Papierkorb geht das Häkchen mit und kommt zurück. Die alte Überraschungs-Serie ist bis zum Löschen (Ü3) eine Serie wie jede andere; das Häkchen ist erlaubt (Ohne Überraschung, 04.12.). Die Box ignoriert das Feld |
| `auf_boxen_am` | string (Zeitstempel) | nein | **(01.12.)** wann das Häkchen gesetzt wurde (ISO); Sortierschlüssel der Stufe `haekchen` (ältere zuerst). Die Box ignoriert das Feld |
| `folgen_info` | object | nein | **(09.11.)** Schlüssel = Name einer Folge aus `folgen`; Wert = Objekt mit den optionalen Feldern `anzeige` (string, 1–200 Zeichen: Anzeigename), `nummer` (int ≥ 0: Folgen-Nummer aus den Tags oder dem Albumnamen), `datum` (string `YYYY-MM-DD`: Erscheinungsdatum), `eingang_am` (string, ISO-Zeit; **01.12.**: wann die Folge in die Bibliothek eingegangen ist, gesetzt beim Einsortieren aus dem Eingang und beim Aufnehmen einer von Hand abgelegten Datei als neue Folge; bestehende Folgen haben keins und gelten als alt; ein Wert, der keine gültige ISO-Zeit ist, gilt als fehlend; wandert beim Verschieben, Zusammenführen und im Papierkorb mit), `pruefen` (bool) und `pruefen_gruende` (array von string). Nur die HA-Integration schreibt es. Einträge für Namen, die nicht in `folgen` stehen, sind bedeutungslos und werden beim nächsten Schreiben entfernt. |

Regeln (aus dem Design, hier zusammengefasst):

*   **Folge auf der Platte (Entscheidung F, 05.11.):** Eine Folge ist entweder **eine Audiodatei**
    im Serien-Ordner oder ein **Unterordner mit mehreren Tracks** (z. B. ein
    CD-Rip). Die **Tracks** eines Folgen-Ordners sind die Dateien direkt im
    Unterordner (keine weitere Verschachtelung), ohne Dotfiles und mit derselben
    Endungsliste wie unten (Dateifilter); ihre Reihenfolge ist die natürliche
    Sortierung (unten). Ein Unterordner ohne Track zählt nicht als Folge
    (`folge_leer`, Protokoll). Ein Name, der zugleich als Datei und als Ordner
    vorkommen könnte, kommt auf dem Dateisystem nicht doppelt vor; es gilt, was
    dort liegt. Ein Hörspiel ohne Serie liegt in einem beliebigen Serien-Ordner
    (z. B. „Einzelfolgen“), ohne Sonderregel.
*   **Reihenfolge:** Die Liste `folgen` ist maßgeblich. Dateien und
    Folgen-Ordner im Ordner, die nicht in der Liste stehen, spielt die Box erst,
    wenn die Integration sie eingetragen hat. Namen in der Liste, die im Ordner
    fehlen, werden von der Box übersprungen. Doppelte Namen in der Liste zählen einmal (erster
    Treffer).
*   **Ordner ohne `serie.json`:** Die Box spielt ihn trotzdem. ID = Ordnername,
    `name` = Ordnername, `typ` = `normal`, Reihenfolge = natürliche Sortierung
    der Dateinamen (unten). Der Ordnername muss als ID gültig sein (1 bis 64
    Zeichen, keine Steuerzeichen); sonst spielt die Box den Ordner nicht und
    protokolliert `ordner_name_ungueltig`.
*   **Dateifilter (Ordner ohne `serie.json`, und für die Tracks eines
    Folgen-Ordners):** Als Folgen bzw. Tracks zählen nur Dateien, deren Name
    **nicht mit `.` beginnt** (versteckte Dateien, `._*` von macOS)
    und deren Endung (ohne Unterscheidung von Groß-/Kleinschreibung) eine von
    `mp3`, `m4a`, `m4b`, `aac`, `flac`, `ogg`, `opus`, `wav` ist. Die
    HA-Integration benutzt dieselbe Liste, wenn sie `folgen` für einen solchen
    Ordner anlegt. Unterordner, deren Name nicht mit `.` beginnt und die
    mindestens einen Track nach diesem Filter enthalten, zählen als Folgen.
*   **HA legt `serie.json` für einen solchen Ordner an:** Die Integration
    übernimmt den **Ordnernamen als `id`** (keine neue Zufalls-ID), damit Zeiger
    (`resume.json`) und Zuordnungen (`config.json`) erhalten bleiben. Die
    Reihenfolge in `folgen` ist die natürliche Sortierung (unten). Eine Serie,
    die HA neu anlegt (neuer Ordner), bekommt eine zufällige ID.
*   **Natürliche Sortierung** (Box und HA-Integration benutzen **dieselbe**
    Regel; gibt es ein gemeinsames Hilfsmodul, dann dieses). Sortiert werden die
    Namen (UTF-8, unverändert, ohne Unicode-Normalisierung): bei den Folgen einer
    Serie ohne `serie.json` die Datei- und Ordnernamen, bei den Tracks eines
    Folgen-Ordners die Dateinamen (Entscheidung F, 05.11.):
    1.  Jeder Name wird in abwechselnde Abschnitte zerlegt: **Ziffernblöcke**
        (maximale Folgen der ASCII-Ziffern `0`–`9`) und **Textblöcke** (alles
        dazwischen).
    2.  Zwei Namen werden Abschnitt für Abschnitt von vorn verglichen. Ein
        Ziffernblock ist **kleiner** als ein Textblock. Zwei Ziffernblöcke
        vergleicht man als ganze Zahlen (führende Nullen zählen nicht, Länge
        beliebig). Zwei Textblöcke vergleicht man **ohne Unterscheidung von Groß-
        und Kleinschreibung** (Unicode-`casefold`) nach Codepunkten.
    3.  Ist ein Name am Ende seiner Abschnitte, aber der andere nicht, ist der
        kürzere kleiner.
    4.  Sind alle Abschnitte gleich, entscheidet der **rohe Byte-String** des
        Namens (UTF-8, Byte für Byte, kleinerer Wert zuerst). Das macht die
        Ordnung total und eindeutig (z. B. `Folge-01.mp3` vor `folge-01.mp3`,
        `1.mp3` nach `01.mp3`).

    Beispiele (aufsteigend): `folge-2.mp3`, `folge-10.mp3`; `a1.mp3`, `a1b.mp3`;
    `01.mp3`, `1.mp3`, `2.mp3`, `10.mp3`; `Folge.mp3`, `folge.mp3`.
*   **Die Box ignoriert `pruefen`, `pruefen_gruende`, `folgen_info` (auch `eingang_am`), `art`, `art_quelle`, `einzeln`, `alter_hand`, `auf_boxen` und `auf_boxen_am`** (1.4); sie
    spielt nach Dateinamen und `folgen`. Das **Umbenennen** einer Serie oder Folge in
    HA ändert nur `name` bzw. `folgen_info.<name>.anzeige`, nie einen Datei- oder
    Ordnernamen; Zeiger und Zuordnungen bleiben gültig. Der **Sortierschlüssel**
    (Nummer, Datum) dient der HA-Integration, wenn sie neue Folgen einfügt (Vertrag W, 11.6).
*   **Reservierte Namen in `medien/` (09.11.):** Ordner, deren Name mit `_` beginnt
    (`_papierkorb`, `_upload`), und der Name `eingang` (ohne Rücksicht auf
    Groß-/Kleinschreibung) sind **keine Serien**. Die HA-Integration legt dafür keine
    `serie.json` an. Sie werden vom Sync der Box ausgenommen und erreichen die Box nie;
    die Box-Software braucht deshalb keine eigene Regel (zu den Systemordnern siehe unten).
    **(11.11.)** Systemdateien und -ordner (`.DS_Store`, `._*`, `Thumbs.db`, `desktop.ini`, `@eaDir`,
    `@Recycle`, `.@__thumb`, `.@__qini`, `#recycle`, `$RECYCLE.BIN`; Groß-/Kleinschreibung egal) nimmt der
    Sync ebenfalls aus, und die Bibliothek der Box liest Ordner mit `.`, `@`, `#` oder `$` am Anfang nie ein. Namensregeln für neue Dateien und
    Ordner: Vertrag W, Abschnitt 12.
*   **Reservierte Dateinamen im Serien-Ordner (12.11., additiv):** `cover.jpg` (automatisches Cover, aus den Tags oder einer mitgelieferten Bilddatei **kopiert**) und `cover-eigen.jpg` (Foto aus der Seite, hat Vorrang vor `cover.jpg`). **(18.11.)** Dazu `cover-online.jpg` (Cover aus der Online-Suche, aus dem Bild des Treffers erzeugt, JPEG): **Vorrang `cover-eigen.jpg` vor `cover-online.jpg` vor `cover.jpg`**; `cover_quelle` (Vertrag W, 14.2) nennt die Quelle der angezeigten Datei (`eigen`, `online`, `auto`). Als **Quelle** gelesen, nie geschrieben: `folder.jpg`, `cover.png`. Es sind keine Folgen (die Endung ist keine Audioendung; die Bibliothek der Box liest nur Audioendungen). Beim **Zusammenführen** übernimmt die Ziel-Serie das Cover der Quelle, wenn sie selbst keines hat (**seit 19.11., T9:** kopiert HA **alle vorhandenen** Cover-Dateien der Quelle, `cover-eigen.jpg`, `cover-online.jpg` und `cover.jpg`, je unter ihrem Namen; angezeigt wird nach dem Vorrang dieselbe Datei wie in der Quelle; die Einträge `hand.cover` und `zurueckgenommen.cover` ziehen im Store mit, GO-17); im **Papierkorb** wandern die Dateien mit dem Ordner (sie sind eine Kopie des Originals und mit dem Eintrag wiederherstellbar); beim **Umbenennen** bleiben Ordnername und ID, also auch die Cover. Ein Cover (auch `cover-online.jpg`) ist höchstens 512 px je Seite (JPEG); die kleine Ansicht (192 px) rechnet die Integration bei Bedarf aus dieser Datei.
*   **Sync (12.11.):** Der Sync der Box (`box/src/tobibox/sync.py`) nimmt zusätzlich zu den Systemdateien und `_upload`, `_papierkorb`, `eingang` auch `cover*.jpg` (damit seit 18.11. auch `cover-online.jpg`), `cover*.png` und `folder.jpg` aus (an jeder Tiefe, Groß-/Kleinschreibung egal; `--exclude` schützt sie auch vor `--delete`). Grund: Die Box hat kein Display; 500 Cover à 150 KiB wären 75 MB SD-Platz und Schreibvorgänge für nichts. Ein späteres Display bräuchte eine neue Entscheidung. Einzeltitel sind 300 kleine Ordner mit je einer Datei und einer `serie.json` (etwa 300 Byte); `rsync` braucht dafür keine Sonderregel. Hörkopien liegen nicht in `medien/` (Abschnitt 11), also gibt es dort nichts auszunehmen.
*   **Auswahl je Box (01.12.):** Ein Eintrag der Auswahl (`mqtt-v1.md`, 3.9) ist eine Serie im Sinne dieser Datei; sein `ordner` und seine `folgen` im Thema sind **Dateinamen, keine Muster**
    (Name des Serien-Ordners bzw. der Folge nach 1.1, nicht die ID). Die Box vergleicht sie unverändert mit den Namen auf dem NAS und der SD-Karte.
*   **Ungültige `serie.json`:** behandelt die Box wie eine fehlende; die Datei
    wird nicht repariert, aber protokolliert. (Die Integration repariert sie.)
*   **Überraschungs-Serie** (Ohne Überraschung, 04.12.): Die Box prüft keine Anzahl
    mehr. Eine Serie mit `typ="ueberraschung"` ist Altbestand bis Ü3 und wird wie
    eine normale Serie gelesen (P7). Die frühere Regel „genau eine, sonst Fehlerton“ entfällt.
*   Die Integration schreibt `serie.json` atomar (Verfahren 1.2 ohne `.bak`:
    auf dem NAS genügen `.tmp`, `fsync`, umbenennen) und behält unbekannte
    Felder (1.4).

**Box-Kopie `.box/` und `stuecke.json` (Schneller Start, 07.12.; `schneller-start.md` 3, 3.1; additiv):**

*   **Reservierter Name:** `.box` im Serien-Ordner (`medien/<serie-ordner>/.box/`) ist **keine Folge** und keine Serie. HA legt dort Box-Kopien ab, **eine je Folge**, im Ordner `.box/<folge>/` mit dem Namen der Folge (Dateiname mit Endung, z. B. `.box/Madagascar.MP3/`). Halbfertige Kopien liegen als `.box/<folge>@<kennung>/` und werden von der Box nie geholt. Wie alle Ordner mit `.` am Anfang liest HA `.box` an keiner Stelle als Folge, zählt und misst ihn nicht (`liste_auf_platte`, `ordner_groesse` und die übrigen Stellen, `schneller-start.md` 3). Die Box-Bibliothek liest `.box/` **nur** über `stuecke.json` einer Folge in `kopien` (**Ausnahme** von der Regel oben, dass Ordner mit `.` nie eingelesen werden); der Dateifilter für Tracks gilt für die Stücke nicht. MPD liest Ordner mit `.` ein (am Pi geprüft, 07.12.).
*   **Folge aus Stücken:** Hat eine Folge eine Kopie und steht sie in `kopien` (`mqtt-v1.md`, 3.9), ist sie für die Box eine **Folge aus mehreren Tracks**: Die Tracks sind die Stücke, in der Reihenfolge von `stuecke.json`. Die Kopie gilt, wenn sie **vollständig** ist (gültige `stuecke.json` und alle Stücke daraus lokal mit der Größe aus `stuecke.json`) oder das Original lokal fehlt; sonst gilt das Original (`schneller-start.md` 5.3). Der Name der Folge in `serie.json`, in Zeigern, Zuordnungen und „Gehört“ bleibt der des Originals.
*   **Sync:** Die Box holt `.box/<folge>/` nur für Folgen in `kopien`, deren `stuecke.json` in der Quellenliste des Laufs steht; sonst nie (`- /<ordner>/.box/***`, `schneller-start.md` 5.2). Andere Ordner mit `.` am Anfang bleiben ausgenommen.
*   **`stuecke.json`** (Schreiber: HA, **letzte** Datei der Kopie; ohne gültige `stuecke.json` gilt die Kopie als nicht vorhanden). Kein `schema_version`, sondern `v`:

    ```json
    {
      "v": 1,
      "kopie_art": "abschnitte",
      "quelle": { "bytes": 179306496, "mtime_ns": 1733400000000000000, "dauer_s": 4501.3 },
      "kbit": 128,
      "stuecke": [
        { "datei": "001.mp3", "start_s": 0.0,   "dauer_s": 118.4, "bytes": 1894400, "titel": null },
        { "datei": "002.mp3", "start_s": 118.4, "dauer_s": 301.7, "bytes": 4827392, "titel": null }
      ]
    }
    ```

    Bei `kopie_art` = `tracks` (Ordner-Folge mit zwei Tracks; Start mit Polster, 6.2) steht je Stück der Quell-Track und die Position darin:

    ```json
    {
      "v": 1,
      "kopie_art": "tracks",
      "quelle": {
        "bytes": 55100000, "mtime_ns": 1733400000000000000, "dauer_s": 1378.7,
        "tracks": [
          { "datei": "01 Teil 1.mp3", "bytes": 52000000, "mtime_ns": 1733400000000000000, "dauer_s": 1301.2 },
          { "datei": "02 Teil 2.mp3", "bytes": 3100000,  "mtime_ns": 1733300000000000000, "dauer_s": 77.5 }
        ]
      },
      "kbit": 128,
      "stuecke": [
        { "datei": "001.mp3", "start_s": 0.0,    "dauer_s": 118.4, "bytes": 1894400, "titel": null, "quell_track": 0, "quell_start_s": 0.0 },
        { "datei": "002.mp3", "start_s": 118.4,  "dauer_s": 301.7, "bytes": 4827392, "titel": null, "quell_track": 0, "quell_start_s": 118.4 },
        { "datei": "006.mp3", "start_s": 1301.2, "dauer_s": 77.5,  "bytes": 1240000, "titel": null, "quell_track": 1, "quell_start_s": 0.0 }
      ]
    }
    ```

    Bei `kopie_art` = `kapitel` tragen die Stücke zusätzlich `kapitel`:

    ```json
    { "datei": "003.mp3", "start_s": 419.0, "dauer_s": 290.2, "bytes": 4643200, "titel": "Der Besuch", "kapitel": 2 }
    ```

    | Feld | Typ | Pflicht | Bedeutung |
    |---|---|---|---|
    | `v` | int | ja | `1` |
    | `kopie_art` | `"kapitel"`, `"abschnitte"` oder `"tracks"` | ja | `kapitel`: an Kapiteln der Datei geschnitten; `abschnitte`: an Pausen; `tracks`: Ordner-Folge, aus allen Tracks des Originals geschnitten, Stücke über die ganze Folge nummeriert (Start mit Polster, 6.2). Eigener Name, weil `art` in `pointer.py` die Zeigerart `serie`/`folge` ist. Die Liste der Arten steht an einer Stelle in HA (`KOPIE_ARTEN`) |
    | `quelle` | object | ja | `bytes` (int), `mtime_ns` (int, Änderungszeit in ns) und `dauer_s` (Zahl) des Originals, aus dem die Kopie gebaut ist. Bei `tracks` sind das die Summe der Größen, die größte `mtime_ns` und die Summe der Dauern. Bei `tracks` zusätzlich `tracks`: je Track des Originals in natürlicher Sortierung `datei`, `bytes` (int), `mtime_ns` (int), `dauer_s` (Zahl). Der Index in dieser Liste ist `quell_track` |
    | `kbit` | int oder `null` | ja | Bitrate der Stücke, wenn alle Stücke mit derselben Bitrate neu kodiert wurden; sonst `null` (nur geschnitten, oder Tracks verschieden behandelt; Start mit Polster 6.2, GH-7) |
    | `stuecke` | array | ja (mindestens ein Eintrag) | in Spielreihenfolge |
    | `stuecke[].datei` | string | ja | `001.mp3`, `002.mp3` … (drei Stellen; hat die Kopie mindestens 1000 Stücke, heißen **alle** vierstellig: `0001.mp3` …) |
    | `stuecke[].start_s` | Zahl | ja | Summe der **gemessenen** Dauern der Stücke davor (nicht die geplante Schnittstelle); über die ganze Kopie, bei `tracks` über alle Tracks zusammen |
    | `stuecke[].dauer_s` | Zahl | ja | gemessen mit `ffprobe` |
    | `stuecke[].bytes` | int | ja | echte Größe der Datei |
    | `stuecke[].titel` | string oder `null` | ja | bei `kapitel` der Kapiteltitel, sonst `null` |
    | `stuecke[].kapitel` | int | nur bei `kopie_art` = `kapitel` | Nummer des Kapitels. Stücke mit gleicher Nummer sind ein Kapitel (weiter geteilte Kapitel); ein zusammengelegtes Stück trägt die Nummer des ersten Kapitels (P26) |
    | `stuecke[].quell_track` | int | bei `tracks` Pflicht; bei einer Einzeldatei fehlt es (gilt 0) | Index des Quell-Tracks in `quelle.tracks` (Track des Originals, ab 0). Steigt nie (Start mit Polster, 6.2) |
    | `stuecke[].quell_start_s` | Zahl | wie `quell_track` (bei einer Einzeldatei gilt `start_s`) | Position im Quell-Track; je Quell-Track bei 0 beginnend und lückenlos fortlaufend |

    **Gültigkeit (P49; Box und HA prüfen gleich, ebenso das Skript `box/tools/testkopie.py`):** gültiges JSON mit `v` = 1; `kopie_art` bekannt; `quelle` mit `bytes`, `mtime_ns` (int) und `dauer_s` (Zahl), bei `tracks` zusätzlich `quelle.tracks` (je Track `datei`, `bytes`, `mtime_ns`, `dauer_s`, natürlich sortiert); `kbit` positive ganze Zahl oder `null`; `stuecke` nicht leer; `datei` fortlaufend in der obigen Namensform; `dauer_s` > 0 und `bytes` > 0; `start_s[0]` = 0 und `start_s[i+1]` = `start_s[i]` + `dauer_s[i]` mit Toleranz **± 0,5 s**; `titel` ein String oder `null` (auch bei `kapitel`: ein Kapitel ohne Titel hat `null`); bei `kapitel` ist `kapitel` eine ganze Zahl ≥ 1, **aufsteigend** (gleiche Nummer = weiter geteiltes Kapitel, Lücken erlaubt wegen Zusammenlegen), bei `abschnitte` und `tracks` fehlt `kapitel`. Fehlen `quell_track` und `quell_start_s` (Einzeldatei), gilt `quell_track` = 0 und `quell_start_s` = `start_s`. Bei `tracks` gilt zusätzlich: `quell_track` fällt nie (bleibt gleich oder steigt; Klärung 10.12., Tobias) und ist höchstens `len(quelle.tracks)` − 1; jeder Quell-Track hat mindestens ein Stück; `quell_start_s` ist je Quell-Track lückenlos; die Summe der Stück-Dauern eines Quell-Tracks weicht höchstens 2 s von dessen `dauer_s` in `quelle.tracks` ab. Unbekannte Felder werden ignoriert (1.4). Ein Fehler macht die Kopie ungültig (es gilt das Original). Platte gilt: `stuecke.json` ist die Wahrheit, der Store in HA (5a) ein Zwischenspeicher.

Beispiel (normale Serie):

```json
{
  "schema_version": 1,
  "id": "3f9a1c07b2d4",
  "name": "Der kleine Rabe",
  "typ": "normal",
  "folgen": ["folge-01.mp3", "folge-02.mp3", "folge-03.mp3"],
  "angelegt_am": "2026-11-05T09:00:00Z"
}
```

Beispiel (Serie mit einer Folge aus mehreren Tracks (Entscheidung F, 05.11.)): Die Folge
`CD Die Schatzinsel` ist ein Unterordner mit z. B. `01.mp3`, `02.mp3`, `03.mp3`;
die Tracks stehen nicht in der Datei.

```json
{
  "schema_version": 1,
  "id": "8c21d5e9a0b7",
  "name": "Die Schatzinsel",
  "typ": "normal",
  "folgen": ["CD Die Schatzinsel", "folge-02.mp3"],
  "angelegt_am": "2026-11-05T09:02:00Z"
}
```

Beispiel (Serie, die HA aus dem Eingang einsortiert hat, mit `folgen_info` (09.11.)):

```json
{
  "schema_version": 1,
  "id": "5d0e7a3c91b8",
  "name": "Der kleine Rabe",
  "typ": "normal",
  "folgen": ["folge-01.mp3", "Der Wald"],
  "angelegt_am": "2026-11-09T18:00:00Z",
  "folgen_info": {
    "folge-01.mp3": { "anzeige": "Der kleine Rabe - Folge 1: Der Anfang", "nummer": 1, "datum": "2019-03-01" },
    "Der Wald": {
      "anzeige": "Der kleine Rabe - Folge 2: Der Wald",
      "nummer": 2,
      "pruefen": true,
      "pruefen_gruende": ["track_teils_leer"]
    }
  }
}
```

## 5a. Store `tobibox.medieninfo` (12.11., Vertrag W, 14.7)

Abgeleitete Werte, die ein Hintergrundlauf berechnet und jederzeit neu berechnen kann. Sie liegen im HA-`Store` `tobibox.medieninfo` (`.storage/`, gespeichert mit `async_delay_save`), **nicht** in `serie.json`: Der Fingerabdruck `stand` einer Serie rechnet nur über `name`, `folgen` und die von Menschen gesetzten Felder von `folgen_info` (`anzeige`, `nummer`, `datum`, `pruefen`); ein Hintergrundlauf darf ihn nie ändern, und er darf keine `serie.json` auf das NAS schreiben, die die Boxen mitsynchronisieren. Schlüssel `serie_id`, dann Folge. Der Store wird nicht gesynct, ist nicht Teil der Konfiguration und der Box unbekannt; bei Verlust wird er neu berechnet (Dauer, Kapitel, Codecs, Cover-Marke) bzw. Hörkopien werden bei Bedarf neu erzeugt.

| Feld | Typ | Bedeutung |
|---|---|---|
| `<serie_id>.folgen.<name>.dauer_s` | Zahl (Sekunden, ganz), höchstens `DAUER_DECKEL_S` | Länge der Folge; fehlt bis zum Nachholen; **über dem Dauerdeckel wird nichts gespeichert** |
| `….spuren_s` | Liste von Zahlen | bei Ordner-Folgen die Länge jedes Tracks, in Folgenreihenfolge |
| `….kapitel` | Liste aus `{"titel": string, "start_s": Zahl, "track": int?}` | Kapitel, aufsteigend nach `start_s`, höchstens `KAPITEL_MAX`, Titel höchstens `KAPITEL_TITEL_MAX` Zeichen; nur wenn mindestens zwei |
| `….codecs` | Liste von Strings, **je Track** | Audiocodec aus `ffprobe` (`mp3`, `aac`, `vorbis`, `opus`, `flac`, `alac`, `pcm_s16le` …); `braucht_hoerkopie(codec)` entscheidet je Track |
| `….hoerkopie` | object `{"zustand", "zeit", "grund"?}` | `zustand`: `"nicht_angelegt"`, `"wartet"`, `"fertig"`, `"fehler"`; fehlt = nicht nötig oder noch nicht geprüft |
| `<serie_id>.cover_suche` | object `{"ergebnis": "tags"\|"datei"\|"keine", "zeit": <Zeitstempel>}` | Marke „schon gesucht“ |
| `<serie_id>.folgen.<name>.boxkopie` (Schneller Start, 07.12.) | object `{"zustand", "quelle", "kopie_art", "stuecke", "bytes", "zeit", "grund"?}` | Box-Kopie der Folge (Abschnitt 5). `zustand`: `"fertig"`, `"fehler"` oder `"wartet_auf_lautheit"` (`"wartet"` in der Schlange steht nur im Arbeitsspeicher); `quelle` wie in `stuecke.json` (bei `tracks` mit `quelle.tracks`); `kopie_art` wie dort (`kapitel`, `abschnitte` oder `tracks`); `stuecke` Zahl der Stücke; `bytes` Summe der Größen; `grund` bei `fehler` und bei `fertig` ohne Lautstärke-Messung (`ohne_lautheit`). Fehlt = keine lange Einzeldatei oder Ordner-Folge mit Kopie oder noch nicht geprüft. Die Platte gilt: eine gültige `stuecke.json` mit passender `quelle` wird beim Start „wiedergefunden“ (`schneller-start.md` 3.1, 4.5) |

Die Hörstellen (`tobibox.hoerstellen`, Vertrag W, 14.6) sind ein zweiter Store mit eigener Form; sie gehören je Benutzer und liegen ebenfalls nur in HA.

## 5b. Store `tobibox.online` (18.11., Online-Suche; Vertrag W, 3.15)

Was die Online-Suche über einen Eintrag weiß: woher Felder stammen, Änderungen mit Vorher-Werten, Vorschläge, Marken „schon gesucht“, Beschreibung und Alter je Folge. HA-`Store` `tobibox.online` (`.storage/`), **Version 1, `minor_version` 1**, mit Migrationsfunktion von Anfang an (Migration nur vorwärts). Der Store ist **nicht neu berechenbar** (Änderungen mit Vorher-Werten, `hand`, `zurueckgenommen`, `verworfen`), liegt nur in HA, ist **nicht gesynct**, nicht auf dem NAS, nicht Teil der Konfiguration und der Box unbekannt. Er gehört zu jeder HA-Sicherung. Bei Verlust fängt die Online-Suche ohne Herkunft an (Design 6.1, „Bestand ohne Schnappschuss“); Beschreibung und Alter holt der nächste Lauf neu.

Schlüssel `serien.<serie_id>.…`, dazu `laeufe`. Für den **Namen** der Serie gibt es keinen Schnappschuss (die Automatik ändert ihn nie, Design 4.6); `serie_name` steht nur in `hand` und `zurueckgenommen`. In `felder` stehen Feldnamen wie im Vertrag W, 3.15: `serie_name`, `art`, `cover` für den Eintrag, `<feld>@<folge>` für `folge_titel`, `nummer`, `beschreibung`, `alter_ab`.

| Schlüssel | Inhalt | Speichern |
|---|---|---|
| `serien.<id>.schnapp` | `{"art"?, "folgen": {<f>: {"anzeige"?, "nummer"?}}}` (**kein** Name, GO-8): der Wert, den Einsortieren oder eine **automatische** Online-Übernahme zuletzt gesetzt hat („unberührt“-Schnappschuss, Design 6.1) | sofort |
| `serien.<id>.hand` | `{"serie_name"?: true, "art"?: true, "cover"?: true, "folgen": {<f>: [<feld>…]}}`: Felder aus einer Übernahme **von Hand**; verfällt nie; nur eine Rücknahme dieser Übernahme oder ein neuer Wert von Hand berührt ihn, die Automatik nie | sofort |
| `serien.<id>.zurueckgenommen` | `{"serie_name"?: true, "art"?: true, "cover"?: true, "folgen": {<f>: [<feld>…]}}`: Felder, deren Online-Änderung ein Administrator zurückgenommen hat (Design 6.4); verfällt nie | sofort |
| `serien.<id>.marke` | `{"ergebnis": "geaendert" \| "vorschlag" \| "keiner" \| "fehler", "zeit", "folgen": [<f>…]}`: „schon gesucht“, mit den gesuchten Folgen; `keiner` verfällt nach 30 Tagen oder bei neuer Tonie-Liste, **`fehler` nach 1 Tag** (19.11.) | verzögert |
| `serien.<id>.marke.claude` | `{"ergebnis": "vorschlag" \| "behalten" \| "fehler" \| "aus", "zeit"}`: Marke des Claude-Schritts (Namensvorschläge), **getrennt** von `marke`, damit ein Eintrag, der vor dem Setzen der Option oder bei einem Ausfall gesucht wurde, später noch an Claude geht; `aus` verfällt, sobald die Option gesetzt ist, `fehler` nach 1 Tag, `vorschlag` und `behalten` nie (GO-2) | verzögert |
| `serien.<id>.folgen.<f>` | `{"beschreibung", "alter_ab", "quelle", "tonie_model"?, "seite"?, "zeit"}`: Beschreibung (höchstens 2 000 Zeichen) und Alter (0 bis 18) der Folge; `quelle` ∈ `tonies_shop`, `itunes`; `seite` = **Pfad** der Shopseite (`/de-de/tonies/<serie-slug>/<folge-slug>/`, nie ein freier Text, nie ein Host); ob eine Beschreibung von Hand gewählt wurde, steht nur in `hand` (GO-15) | verzögert |
| `serien.<id>.aenderungen` | höchstens 20, höchstens 30 Tage: `{"id", "zeit", "wer": "auto" \| <HA-Benutzer-ID>, "lauf_id"?, "quelle", "status" (`offen` \| `fertig` \| `zurueckgenommen`), "felder": {<feld>[@<f>]: {"vorher", "nachher"}}, "pruefen_vorher", "schnapp_vorher", "cover_stand"?}` | sofort |
| `serien.<id>.vorschlaege` | `{"id", "art": "felder" \| "zusammenfuehren", "quelle": "itunes" \| "tonies" \| "claude", "felder"?, "werte"? (`{<feld>[@<f>]: neuer Wert}`; Cover: `{"cover_url": <Adresse des 600-px-Bildes>, "collection_id"}`; Quelle `claude`: `{"serie_name": <Name>}`), "grund"? (nur `claude`, höchstens 160 Zeichen), "name_vorher"? (nur bei `serie_name`: der Name des Eintrags beim Anlegen), "ziel_serie_id"?, "zeit"}`; die Werte stehen im Store, damit „Ansehen“ und „Übernehmen“ auch nach Stunden und nach einem Neustart gehen (das Bild lädt HA neu); beim Lesen auf Gültigkeit geprüft (Ziel und Folge noch da, bei `serie_name` der Name noch gleich `name_vorher`), sonst verworfen | sofort |
| `serien.<id>.verworfen` | höchstens 200: `{"feld", "wert_hash", "quelle"}`; `wert_hash` über (Feld, normalisierter Wert, Quelle), Cover über die Kennung der Quelle (`collectionId`) | sofort |
| `laeufe` | die letzten 5: `{"lauf_id", "beginn", "ende", "zustand", "grund"?, "zahlen"}`; `grund` wie in Nr. 63 (Vertrag W, 3.15), **seit 19.11.** im Vertrag (T9) | sofort |

*   **Speichern:** „sofort“ = `async_save` vor der nächsten Wirkung (eine Änderung steht mit `status` `offen` auf der Platte, **bevor** Dateien geschrieben werden; so klärt HA beim Start offene Änderungen); „verzögert“ = `async_delay_save`.
*   **Änderung:** `status` ∈ `offen`, `fertig`, `zurueckgenommen`. `vorher`/`nachher` sind der Wert des Felds (bei `art` samt `art_quelle`, bei `cover` die Quelle des Covers); `pruefen_vorher` hält `pruefen` und `pruefen_gruende` von Serie und betroffenen Folgen, `schnapp_vorher` nur bei offenen Änderungen den Schnappschuss davor, `cover_stand` den Dateistand des Covers (Fingerabdruck). `wer` ist `auto` für eine Übernahme der Automatik. Nur der Status `fertig` zählt für das Feld `online` der Serie-Kurzform (Vertrag W, 14.2).
*   **Verfall:** Änderungen verfallen nach **30 Tagen** oder über **20** je Eintrag (älteste zuerst); mit ihnen verschwindet die Zeile „Aus der Online-Suche übernommen“. `hand`, `zurueckgenommen`, `schnapp` und `verworfen` (hier nur durch die Obergrenze 200) sind vom Verfall der Änderungen **nicht** betroffen. Marken `keiner`/`fehler`: siehe Tabelle.
*   **Pflegestellen** (über **eine** Klasse mit `folge_umbenannt(sid, alt, ziel_sid, neu)`, `loesche_folge`, `loesche_serie`, `bereinige`; Design 7.3): (1) Folge löschen, Serie löschen; (2) `folge/verschieben` und `serien/zusammenfuehren`: `folgen.<f>`, `schnapp`, `hand`, `zurueckgenommen` und offene Vorschläge ziehen mit, bei neuem Namen im Ziel werden alle Schlüssel und `<feld>@<folge>` umbenannt, Änderungen bleiben bei der Quelle und verfallen mit ihr; (3) Zurückholen in den Eingang („Anders einsortieren“, `neu_einsortieren.py`): aufräumen; (4) beim Start `bereinige` (verwaiste Serien und Folgen); (5) **Papierkorb-Restore stellt den Store nicht wieder her**, der nächste Lauf sucht neu. Umbenennen ändert nichts (ID und Folgenname bleiben).
*   **Box-Kopie in den Pflegestellen (Schneller Start, 07.12.; `schneller-start.md` 4.4, E8, P29):** Eine Kopie wird **nie mitbewegt.** `uebertrage_folge` (Verschieben, Zusammenführen) nimmt `boxkopie` **nicht** mit; beim Zusammenführen wird die Quell-Serie vor dem Papierkorb von `.box/` bereinigt. `loesche_folge` und `loesche_serie` entfernen `boxkopie`; `bereinige` (Start) räumt verwaiste Einträge und Waisen auf der Platte (nur nach gelungener Freigabeprüfung, nie bei fehlendem NAS). Zuerst nimmt HA die Folge aus `kopien` (neue Auswahl sofort), erst 10 s nach dem Veröffentlichen wird `.box/<folge>/` gelöscht. Der Papierkorb-Restore stellt den Store nicht wieder her; die Kopie gilt, wenn `stuecke.json` noch passt (wiedergefunden).

## 6. Stand, `VERSION` und `SYSTEM_REV` (Update, 10.12.)

*(Ersetzt den früheren Abschnitt „`manifest.json` (Update-Paket)“ mit Paket `tobibox-<version>.tar.gz` und Signatur `.minisig` auf dem NAS (`releases/`); beides entfällt. Ein Stand wird auf der Box aus einer Git-Marke gebaut.)*

Aufbau auf der Box (`docs/designs/box-update.md`, 4):

```
/opt/tobibox/
  releases/<version>/{venv,sounds,VERSION}   # ein Stand; Quelle nach dem Bau gelöscht
  releases/<version>/UNFERTIG                # Marke: im Bau, kein gültiger Stand
  current -> releases/<version>              # Verweis; tobiboxd, Frühdienst und Starter laufen daraus
  bin/update.sh, bin/update-waechter         # Systemteil, nur per vollem install.sh
  SYSTEM_REV
  config/                                    # tobibox.toml, nie angefasst
```

Es bleiben höchstens zwei Stände: `current` und `vorher`. `vorher` ist kein eigener Verweis, sondern der Name des Ordners unter `releases/`, den `update.json` im Feld `vorher` nennt. Konfiguration (`tobibox.toml`) und Zustand (`/var/lib/tobibox`) gehören keinem Stand und werden nie zurückgespielt. `[toene] ordner` zeigt auf `/opt/tobibox/current/sounds/sprache`.

**`VERSION`** (JSON, entsteht beim Bau eines Standes, Datei im Ordner des Standes; `tobibox.__version__` liest sie, sonst `0.0.0`):

| Feld | Typ | Pflicht | Bedeutung |
|---|---|---|---|
| `version` | string `X.Y.Z` | ja | Version der Marke `box-vX.Y.Z` (Schema `0.MINOR.PATCH`) |
| `commit` | string, 40 Zeichen `0-9a-f` | ja | Commit der Marke |
| `abstand` | int ≥ 0 | ja | Zahl der Commits seit der Marke (`0` bei einem Stand genau aus der Marke) |
| `geaendert` | bool | ja | `true`, wenn der Arbeitsbaum beim Bau nicht dem Commit entsprach (bei einem Bau aus dem Update immer `false`) |

```json
{ "version": "0.2.1", "commit": "b7827b2c1d4e5f60718293a4b5c6d7e8f9012345", "abstand": 0, "geaendert": false }
```

**`SYSTEM_REV`** (Textdatei, eine ganze Zahl ≥ 1 und `\n`): im Repo `deploy/pi/SYSTEM_REV`, auf der Box `/opt/tobibox/SYSTEM_REV` (schreibt der volle `install.sh`). Hat eine Marke eine andere Zahl als die installierte, lehnt `update.sh` ab (`update.json` `failed`, `grund` „Dieser Stand braucht einmal Handarbeit am Pi.“). Wer etwas außer `box/` ändert, das die Box braucht (Einheiten, sudoers, Werkzeuge in `bin/`, Pakete, `tobibox.toml`), erhöht die Zahl; die CI prüft das (Änderung unter `deploy/pi/` ohne neue `SYSTEM_REV` ist rot).

## 7. Update: `update.json`, `anfrage.json`, `pruefung.json` (10.12.)

*(Ersetzt den früheren Abschnitt „`update.json` (Zustand des Updates)“ mit den Feldern `vorige_version`, `zaehler`, `sicherung`, `gemeldet` und dem Zurückspielen von `config.json`, `resume.json`, `unknown.json`. Das alles entfällt.)*

Grundlage: `docs/designs/box-update.md`, 5. Alle Dateien sind JSON, UTF-8, `\n` am Ende, `schema_version` als erstes Feld. Wer sie liest, ignoriert unbekannte Felder und liest **ohne Symlinks** (`O_NOFOLLOW`), mit Obergrenze (unten), streng; eine kaputte Datei gilt als nicht vorhanden. Jedes Schreiben: neue Datei im selben Ordner, `fsync`, umbenennen, `fsync` des Ordners (1.2).

### 7.1 `update.json`

Ort `/var/lib/tobibox-update/update.json` (Ordner `root:root 0755`: nur root schreibt, alle lesen). Daneben `sperre` (Datei für `flock`; alle Übergänge unter dieser Sperre) und `protokoll` (Textprotokoll von `update.sh`, Anhängen). Fehlt `update.json`, gilt Zustand `ok` ohne Ziel. Höchstens 4 KB.

**Zustände:**

| Zustand | Wer setzt ihn | Was gilt | Wie es weitergeht |
|---|---|---|---|
| `ok` | Wächter | alles normal | Knopf löst aus |
| `laeuft` | `update.sh` | alter Stand läuft; kein neuer Sync | `update.sh` legt um → `testing`; Vorwärts-Frist (9 min) um oder Fehler → `failed` (nichts umgelegt) |
| `testing` | `update.sh` | neuer Stand läuft; kein Sync, keine Wiedergabe | Wächter: bestanden und nachgeprüft → `ok`; Prüf-Frist (6 min ab Umlegen) um, Prüfung durchgefallen oder dritter Start ohne `READY` → `zurueck` |
| `zurueck` | Wächter oder Frühschritt | Verweis auf `vorher`, Dienst neu | → `failed` |
| `failed` | `update.sh` oder Wächter | alter Stand läuft, Grund steht fest | Knopf (andere Version; nach `failed` vor dem Umlegen auch dieselbe, 11.12.) |

| Feld | Typ | Pflicht | Bedeutung |
|---|---|---|---|
| `schema_version` | int | ja | `2` (die frühere Fassung war `1`; eine alte Datei im Zustandsverzeichnis der Box wird nicht mehr gelesen) |
| `zustand` | `"ok"`, `"laeuft"`, `"testing"`, `"zurueck"`, `"failed"` | ja | siehe Tabelle |
| `version` | string `X.Y.Z` | ja | laufende Version (die aus `VERSION` von `current`) |
| `commit` | string (40 Zeichen) oder `null` | ja | laufender Commit |
| `ziel` | string `X.Y.Z` oder `null` | ja | Zielversion in `laeuft`, `testing`, `zurueck`; in `failed` die gescheiterte Version; in `ok` `null` |
| `ziel_commit` | string (40 Zeichen) oder `null` | ja | Commit der Zielversion |
| `vorher` | string oder `null` | ja | Ordnername des Standes unter `releases/`, auf den der Rückfall zurückgeht (ab `testing`); sonst `null` |
| `pruef_id` | string (UUID) oder `null` | ja | gesetzt mit dem Umlegen (`testing`); `pruefung.json` muss sie nennen |
| `nrestarts_start` | int ≥ 0 oder `null` | ja | `NRestarts` von `tobiboxd` beim Umlegen (für die Nachprüfung des Wächters) |
| `starts_ohne_ready` | int ≥ 0 | ja | Starts im Zustand `testing`, die nie `READY` gemeldet haben (Frühschritt zählt; beim dritten greift der Rückfall) |
| `boot_id` | string | ja | `boot_id` des Boots, in dem `gestartet_uptime_s` gilt |
| `gestartet_uptime_s` | number oder `null` | ja | Uptime beim Beginn der Frist (`laeuft`: Beginn; `testing`: Umlegen). Fristen rechnen nach Uptime, **nie** nach der Uhr. Hat sich `boot_id` geändert (Neustart in `testing`), beginnt der Wächter die Prüf-Frist mit seinem Start neu und trägt `boot_id` und `gestartet_uptime_s` nach |
| `gestartet_am` | string (Zeitstempel) oder `null` | ja | Wanduhr des Beginns, nur zur Anzeige und fürs Protokoll |
| `rueckfall` | bool | ja | `true`, wenn `failed` aus einem Rückfall (`zurueck`) kommt; `false` bei `failed` vor dem Umlegen; sonst `false` |
| `grund` | string oder `null` | ja | bei `failed` kurzer deutscher Klartext für HA (Beispiele: „Kein Netz zu PyPI.“, „Zu wenig Platz.“, „Dieser Stand braucht einmal Handarbeit am Pi.“, „Die Prüfung ist durchgefallen: <Punkt>.“, „Die Prüfung kam nicht rechtzeitig.“, „Der neue Stand startete nicht.“); sonst `null` |
| `grund_code` | string oder `null` | ja | maschinenlesbar zum Grund: `kein_netz_pypi`, `kein_platz`, `system_rev`, `commit_abweichend`, `bau_fehlgeschlagen`, `frist_vorwaerts`, `pruefung_durchgefallen`, `frist_pruefung`, `start_ohne_ready`, `nachpruefung`; sonst `null`. Die Notbremse des Dienstes (11.12.: `testing` 15 min, `laeuft` 20 min ohne Änderung von `update.json`) schreibt nichts in die Datei: der Dienst hebt nur seine Sperren auf und meldet an HA `fehler` mit `baustein="update"`, `code="wachter_ausgefallen"` (`mqtt-v1.md`, 3.4) |
| `ergebnis_id` | string (UUID) oder `null` | ja | neu bei jedem Eintritt in `failed`; der Dienst meldet damit jedes Ergebnis einmal an HA (`core-interface.md`, Abschnitt 9, Punkt 17); sonst `null` |
| `fehlgeschlagen` | Liste von string `X.Y.Z` | ja | Versionen, deren Update mit einem **Rückfall** endete (`failed` mit `rueckfall` = `true`; ein `failed` vor dem Umlegen, z. B. kein Netz oder kein Platz, trägt nichts ein (11.12., B-208, Tobias: „Ja, nur Rückfall sperrt“)) (höchstens 20, älteste zuerst verworfen); die Box lehnt sie ab (`mqtt-v1.md`, 3.4) |

Beispiel (Stand 0.2.1 ist umgelegt, die Prüfung steht aus):

```json
{
  "schema_version": 2,
  "zustand": "testing",
  "version": "0.2.1",
  "commit": "b7827b2c1d4e5f60718293a4b5c6d7e8f9012345",
  "ziel": "0.2.1",
  "ziel_commit": "b7827b2c1d4e5f60718293a4b5c6d7e8f9012345",
  "vorher": "0.2.0",
  "pruef_id": "7d6f1b52-8a0e-4c2e-9f4d-3a1c5e7b9d02",
  "nrestarts_start": 0,
  "starts_ohne_ready": 1,
  "boot_id": "c0f2a8e41b7d4e39a5d6f1823b4c9e07",
  "gestartet_uptime_s": 8123.4,
  "gestartet_am": "2026-12-12T10:10:00Z",
  "rueckfall": false,
  "grund": null,
  "grund_code": null,
  "ergebnis_id": null,
  "fehlgeschlagen": []
}
```

### 7.2 `anfrage.json`

Ort `/var/lib/tobibox/update/anfrage.json` (Ordner `root:tobibox 0730`: der Dienst legt nur Dateien an). Schreiber: der Dienst beim Auslösen (`core-interface.md`, 9, Punkt 17). Leser: `update.sh` (löscht sie nach dem Lesen). Höchstens 1 KB.

| Feld | Typ | Pflicht | Bedeutung |
|---|---|---|---|
| `schema_version` | int | ja | `1` |
| `version` | string | ja | Zielversion, streng `^(0\|[1-9][0-9]{0,3})\.(0\|[1-9][0-9]{0,3})\.(0\|[1-9][0-9]{0,3})$` (nur ASCII, ohne Zeilenumbruch, ohne führende Nullen; seit 11.12.) |
| `commit` | string | ja | 40 Zeichen `0-9a-f` (aus der Marke, HA liefert ihn mit; `update.sh` vergleicht ihn nach dem Klon) |
| `befehl_id` | string | ja | `id` des Befehls `update` |
| `boot_id` | string | ja | `boot_id` des Boots, in dem der Dienst die Anfrage anlegte (`/proc/sys/kernel/random/boot_id`) |
| `uptime_s` | number | ja | System-Uptime (`/proc/uptime`) beim Anlegen, nicht die des Dienstes; `update.sh` verwirft die Anfrage, wenn `boot_id` anders ist oder die Uptime mehr als 300 s weiter ist (nie nach der Uhr) |

```json
{ "schema_version": 1, "version": "0.2.1", "commit": "b7827b2c1d4e5f60718293a4b5c6d7e8f9012345", "befehl_id": "f3a8d2c1-0b64-4e8a-a5d7-2c9e1b4f6a08", "boot_id": "c0f2a8e41b7d4e39a5d6f1823b4c9e07", "uptime_s": 8040.2 }
```

### 7.3 `pruefung.json`

Ort `/var/lib/tobibox/update/pruefung.json`. Schreiber: der Dienst nach der Update-Prüfung (`core-interface.md`, 9, Punkt 17). Leser: der Wächter (ohne Symlinks, höchstens 4 KB, streng). Er beachtet die Datei nur, wenn `pruef_id` zu `update.json` passt.

| Feld | Typ | Pflicht | Bedeutung |
|---|---|---|---|
| `schema_version` | int | ja | `1` |
| `pruef_id` | string | ja | die `pruef_id` aus `update.json` |
| `bestanden` | bool | ja | alle harten Punkte bestanden |
| `grund` | string oder `null` | ja | bei `bestanden=false` der erste harte Punkt, der durchfiel (`stand`, `mpd`, `leser`, `zustandsdateien`, `toene`; in dieser Reihenfolge); sonst `null` |
| `hart` | object | ja | je harter Punkt (`stand`, `mpd`, `leser`, `zustandsdateien`, `toene`) `true`, `false` oder `null` (nicht geprüft, z. B. kein Leser angesteckt oder, bei `stand`, `update.json` ohne `ziel`). **`stand` (11.12.):** `true`, wenn der **laufende** Dienst das Ziel aus `update.json` ist: seine `version` (aus der `VERSION` seines eigenen Standes) ist gleich `update.json.ziel` und, wenn `ziel_commit` bekannt ist, sein Commit gleich `ziel_commit`; sonst `false` (es läuft noch der alte Stand, oder die `VERSION` des neuen ist kaputt und meldet `0.0.0`). Der Punkt wird nur einmal versucht |
| `weich` | object | ja | je weicher Punkt (`mqtt`, `netz`, `werkzeuge`) `true` oder `false`; nur Meldung, kein Einfluss auf `bestanden` |
| `version` | string | ja | laufende Version des Dienstes (aus `VERSION`) |

```json
{ "schema_version": 1, "pruef_id": "7d6f1b52-8a0e-4c2e-9f4d-3a1c5e7b9d02", "bestanden": true, "grund": null,
  "hart": { "stand": true, "mpd": true, "leser": true, "zustandsdateien": true, "toene": true },
  "weich": { "mqtt": true, "netz": true, "werkzeuge": true }, "version": "0.2.1" }
```

## 8. Zeile des Ereignisprotokolls

Eine JSON-Zeile je Ereignis, `\n`-terminiert, ohne Einrückung. Pi: nach stdout
(journald); Mac: rotierende Datei. Schreiber ist ausschließlich `eventlog`.
Keine Geheimnisse (kein Passwort, kein MQTT-Zugang, kein Schlüssel) im Protokoll.

| Feld | Typ | Pflicht | Bedeutung |
|---|---|---|---|
| `zeit` | string | ja | Wanduhr, UTC, mit Millisekunden |
| `mono` | number | ja | monotone Uhr in Sekunden mit 3 Nachkommastellen (für Latenzmessungen; unabhängig von Zeitsprüngen) |
| `zeitquelle` | `"system"`, `"rtc"`, `"ntp"` oder `"unbekannt"` | ja | woher `zeit` stammt (so erkennt man falsche Zeiten nach einem Stromausfall) |
| `ebene` | `"DEBUG"`, `"INFO"`, `"WARNING"`, `"ERROR"` | ja | |
| `baustein` | string | ja | Modul: `reader`, `session`, `learn`, `quiet`, `bedtime`, `idle`, `core`, `player`, `store`, `library`, `outbox`, `gehoert`, `ha`, `sync`, `update`, `selftest`, `net`, `power`, `app`, … |
| `ereignis` | string | ja | kurzer Name in `snake_case`, z. B. `aufgelegt`, `entprellt`, `zugeordnet`, `spielt`, `abgehoben`, `zeiger_gespeichert`, `seq_gap` |
| `ergebnis` | string | ja | z. B. `ok`, `fehler`, `ignoriert`, `abgelehnt` |
| `vorgang` | string (8 Zeichen `[0-9a-f]`) | nein | Vorgangs-ID des Auflegens; steht in jeder Zeile dieses Auflegens |
| `sim` | bool | nein | nur vorhanden und `true` bei simulierten Ereignissen |
| `meldung` | string | nein | kurzer Text für Menschen |
| `daten` | object | nein | weitere Felder des Ereignisses (`uid`, `serie`, `seq`, `position_s`, `code`, …); Werte sind Zahlen, Texte, Wahrheitswerte oder `null` |

Die Kette für CUJ 1 (gelesen → entprellt → zugeordnet → spielt) besteht aus
mindestens vier Zeilen mit derselben `vorgang`.

Beispiel (eine Zeile, hier der Lesbarkeit halber umbrochen):

```json
{"zeit":"2026-11-05T09:30:00.123Z","mono":1234.567,"zeitquelle":"ntp","ebene":"INFO","baustein":"session","ereignis":"spielt","ergebnis":"ok","vorgang":"a1b2c3d4","daten":{"uid":"e0040312345678ab","serie":"3f9a1c07b2d4","folge":"folge-02.mp3","position_s":409.5}}
```

Beispiel (simuliertes Ereignis):

```json
{"zeit":"2026-11-05T09:31:10.000Z","mono":1304.444,"zeitquelle":"system","ebene":"INFO","baustein":"learn","ereignis":"lernmodus_beginnt","ergebnis":"ok","sim":true,"daten":{"befehl_id":"6f1c0a7e-3b52-4d1a-9c58-0e2b7a41d9f3"}}
```

Obergrenze des Protokolls: Pi: journald mit begrenztem Platz; Mac: bis zu
5 Dateien zu je 1 MB (Vorschlag aus dem Design, im Pi-Probelauf geprüft).

**Ladeschutz (Ladeschutz, 02.12.; Design 4.3, 4.6):** Zeilen des Ladeschutzes haben `baustein` `power` und `ereignis` `ladeschutz`. Der Wert von `ergebnis` ist:

| `ergebnis` | Wann | `daten` |
|---|---|---|
| `gesetzt` | das Ist wurde gesetzt; nur beim Wechsel | `soll`, `ist_vorher`, `grund`: `start` (Dienststart), `neu` (neue gültige Nachricht) oder `verloren` (der Schutz war nach einem Neustart des PiSugar aus) |
| `gescheitert` | Setzen oder Lesen des Ist ist fehlgeschlagen; einmal je Störung | `soll`, `detail` |
| `wieder_gut` | das Ist stimmt wieder mit dem Soll überein; nur beim Wechsel | `soll` |
| `notregel_an` | die Notregel setzt den Ladeschutz aus (Design 4.6); nur beim Wechsel (PL, 02.12.) | `soll` |
| `notregel_aus` | die Notregel endet (Akku 50 %, Strom getrennt oder Neustart); nur beim Wechsel (PL, 02.12.) | `soll` |

Die Notregel (Design 4.6) gibt die Meldung `fehler` mit `code = "akku_faellt_am_strom"` aus, einmal je Auslösen der Notregel. Die Meldung an HA veröffentlicht `ha` (Design 4.6); das ist kein Protokolleintrag von `ha`. Die Zeile: `baustein` `power`, `ereignis` `fehler`, `ergebnis` `fehler`, `daten.code` = `akku_faellt_am_strom`. Ebene: `INFO` für `gesetzt`, `wieder_gut`, `notregel_an` und `notregel_aus`; `WARNING` für `gescheitert`; `ERROR` für die Notregel (PL, 02.12.).

## 9. Papierkorb-Eintrag (`meta.json`) (09.11., Vertrag W, 3.3)

Jeder Eintrag im Papierkorb ist ein Ordner `medien/_papierkorb/<id>/` mit der Datei
`meta.json` und dem Ordner `inhalt/`, der das Gelöschte **unter seinem bisherigen Namen**
enthält (eine Datei, ein Folgen-Ordner oder ein ganzer Serien-Ordner). `<id>` sind 12
Zeichen `[0-9a-f]` (vom Backend erzeugt), damit zwei gleichnamige Löschungen nie
kollidieren. Das Verschieben ist ein Umbenennen auf derselben Freigabe. Schreiber ist
allein die HA-Integration (`media.py`); die Boxen holen den Papierkorb nie (vom Sync
ausgenommen).

| Feld | Typ | Pflicht | Bedeutung |
|---|---|---|---|
| `schema_version` | int | ja | `1` |
| `id` | string | ja | wie der Ordnername |
| `typ` | `"folge"`, `"serie"` oder `"eingang"` | ja | was es war |
| `grund` | `"manuell"`, `"zusammengefuehrt"`, `"doppelt"` oder `"eingang_rest"` | ja | wie es in den Papierkorb kam |
| `geloescht_am` | string (Zeitstempel) | ja | |
| `geloescht_von` | object oder `null` | nein | **(12.11.)** `{"id": <HA-Benutzerkennung>, "name": <Name aus Home Assistant zum Zeitpunkt des Löschens>}`; fehlt oder `null` bei Einträgen von vor dem 12.11. und bei Löschungen ohne Benutzer. Der Name kommt zur Laufzeit aus HA und steht nie im Repo. |
| `serie_id` | string oder `null` | ja | Serie, aus der es kam (`null` bei `eingang`) |
| `serie_name` | string oder `null` | ja | Anzeigename der Serie zum Zeitpunkt des Löschens |
| `serie_ordner` | string oder `null` | ja | Ordnername der Serie auf der Freigabe (`typ="serie"`: der Ordner, der zurückkommt) |
| `name` | string | ja | ursprünglicher Name der Datei oder des Ordners (= Name in `inhalt/`) |
| `art` | `"datei"` oder `"ordner"` | ja | |
| `dateien` | int | ja | Anzahl Dateien (Tracks) |
| `groesse_bytes` | int | ja | |
| `folge_info` | object oder `null` | ja | bei `typ="folge"` der Eintrag aus `folgen_info` (Anzeigename, Nummer, Datum, `pruefen`), sonst `null` |
| `serie_json` | object oder `null` | ja | bei `typ="serie"` eine Kopie der `serie.json`; sonst `null` |
| `index_pruefsummen` | array von string | nein | SHA-256 der Dateien, die zum Hash-Index des Einsortierens gehörten (Vertrag W, 11.10); sie kommen beim Wiederherstellen zurück in den Index |

Das Schreiben ist atomar (`.tmp`, `fsync`, umbenennen, 1.2 ohne `.bak`). Eine
`meta.json` ohne `inhalt/` (oder umgekehrt) gilt als Rest eines Abbruchs und wird beim
nächsten Prüfen der Freigabe protokolliert (`papierkorb_unvollstaendig`) und nicht
angeboten.

**Größe mit `.box` (Schneller Start, 07.12.; Start mit Polster, 09.12., Abschnitt 8):** `groesse_bytes` und `dateien` rechnen den Ordner `.box/` einer Serie mit (eine Serie im Papierkorb nimmt ihre Box-Kopien mit; sie bleiben gültig, weil sie nur vom Namen der Folge abhängen, `schneller-start.md` 4.4). Ordner-Kopien (`kopie_art` = `tracks`) zählen genauso mit; bei ihnen prüft HA das Wiederfinden über die Signatur der Tracks, nicht über die Ordnerzeit (Start mit Polster, 6.2).

**Aufbewahrung (18.11., BB1):** Ein Eintrag bleibt höchstens 30 Tage (`PAPIERKORB_TAGE`) nach `geloescht_am` im
Papierkorb; danach löscht die Integration ihn einmal am Tag endgültig (`ha-websocket-v1.md`, Nr. 12, „Automatik“).

## 10. Eingang `eingang/` (09.11., Vertrag W, Abschnitt 11)

Der Eingang ist ein Ordner `tobibox/eingang/` auf dem NAS, **neben** `medien/` und `export/`
(dieselbe Freigabe; `releases/` ist seit 10.12. ungenutzt und bleibt nur ein reservierter Name, `audio.py`). Tobias legt dort Ordner und Dateien ab (zum Beispiel einen
Hörbuch-Download), die HA-Integration liest die Tags und sortiert sie in `medien/` ein.
Es gibt **keine** Dateien mit festem Schema im Eingang; der Zustand des Einsortierens
(Protokoll der letzten 100 Einträge, Hash-Index, Upload-Vorgaben) liegt im HA-Speicher,
nicht auf dem NAS.

*   Der Eingang wird **nie gesynct** (außerhalb des Moduls `medien`); `_upload/`,
    `_papierkorb/` und `eingang` werden zusätzlich im Sync ausdrücklich ausgenommen.
*   Dateifilter wie bei den Tracks (Abschnitt 5): kein Dotfile, Endung aus der Liste.
*   Die Box-Software ändert sich dadurch nicht: Was einsortiert ist, hat die Form von
    Abschnitt 5 (Serien-Ordner, `serie.json`, Dateien oder Folgen-Ordner).
*   **Schneller Start, 07.12.:** In `medien/` schreibt HA außer `serie.json`, Cover (5) und dem Papierkorb nun auch `.box/` (Box-Kopien, Abschnitt 5). Das ist der zweite Schreibbereich von HA in `medien/` (1.6). Der Eingang selbst ändert sich nicht.

## 11. Hörkopien `hoerkopien/` (12.11., Vertrag W, 14.8)

Ordner `hoerkopien/` auf der NAS-Freigabe, **neben** `medien/` (wie `export/` und `eingang/`; gleiche Freigabe). Inhalt: `hoerkopien/<serie_id>/<kennung>.m4a`, eine kleine Kopie (AAC in M4A, 96 kbit/s, Stereo) für Formate, die nicht jeder Browser spielt. Schreiber und Leser ist allein die HA-Integration. Der Ordner liegt **außerhalb des rsync-Moduls `medien`**, die Boxen holen ihn nie, und `sync.py` braucht keine weitere Ausnahme; die Box bekommt das Original, **außer** bei einer Folge mit fertiger Box-Kopie (Schneller Start, 07.12.): Diese liegt nicht in `hoerkopien/`, sondern in `medien/<serie-ordner>/.box/` (Abschnitt 5) und ist keine Hörkopie. `kennung` sind die ersten 16 Zeichen von `sha1(folge|track|größe|Änderungszeit)` (ändert sich das Original, entsteht eine neue Kopie). Zwischendateien heißen `*.part` und werden beim Start gelöscht. Kein JSON mit Schema auf dem NAS: der Zustand steht im Store `tobibox.medieninfo` (Abschnitt 5a). Das Kontingent für den Ordner ist eine Konstante (Vertrag W, 14.10, vorläufig).

## 12. HA-Speicher für „Gehört“ (16.11., Stufe B)

Zwei Speicher, beide **nur in HA**: die SQLite-Datei `gehoert.sqlite` für die Hör- und Technik-Zeilen und der Store `tobibox.favoriten`. Beide gehören zur HA-Sicherung
(HA-Sicherungen enthalten also die Hördaten; Hinweis folgt in `docs/betrieb/`). Die Hörstellen zum Weiterhören (`tobibox.hoerstellen`, 5a) sind etwas anderes und
bleiben privat; `gehoert.sqlite` enthält nur, **dass** jemand etwas gehört hat und wie lange, nie eine Stelle zum Weiterhören und nie eine Kennung eines Tobies (Frage 9).
Die Zählregeln (Hörzeit, „Mal“, „fertig“, Zeitraum) stehen in `ha-websocket-v1.md`, 15.1.

### 12.1 `<config>/tobibox/gehoert.sqlite`

*   **Betrieb:** Eine Verbindung im Executor mit `threading.Lock`, `journal_mode=TRUNCATE`, `synchronous=FULL`. Schema-Version in `PRAGMA user_version` (Version 1), Migration
    nur vorwärts. `PRAGMA integrity_check` beim Start, das Ergebnis geht ins Protokoll. Ist die Datei nicht zu öffnen (oder zu neu), startet die Integration **ohne** die
    Fähigkeit `gehoert` (`ha-websocket-v1.md`, 14.1) und beantwortet den Handshake der Boxen nicht (`mqtt-v1.md`, 4.5). Die Datei wächst um einige 10 MB im Jahr; es gibt keine
    Aufräumregel (Daten unbegrenzt).
*   **Zeitzone:** `tag` und `stunde` werden beim Einfügen in der **Zeitzone von HA** gerechnet und gespeichert. Wechselt die Zeitzone von HA, bleibt das Raster alter Zeilen
    (so dokumentiert).

**Tabelle `sitzungen`** (eine Zeile je Sitzung; Boxen **und** Reinhören):

| Spalte | Typ | Bedeutung |
|---|---|---|
| `quelle` | Text | `box:<box>` (Name der Box aus dem Thema) oder `benutzer:<HA-Benutzer-ID>` (Reinhören). Nur bekannte Boxen (die eingerichteten) werden aufgenommen |
| `sitzung` | Text | UUID (Box: von der Box; Reinhören: von HA) |
| `serie` | Text | Serien-ID zum Zeitpunkt des Hörens; Verschieben und Zusammenführen schreiben sie mit (unten) |
| `folge` | Text | Name der Folge; wie `serie` |
| `folge_dauer_s` | Ganzzahl oder `NULL` | Länge der Folge: der Wert aus der Medieninfo von HA (5a), sonst der der Box |
| `beginn` | Ganzzahl | UTC-Sekunden, von HA bestimmt (`mqtt-v1.md`, 4.5, Punkt 6) |
| `ende_um` | Ganzzahl | UTC-Sekunden der letzten gespielten Sekunde: Beginn + (`ende_boot_s` − `beginn_boot_s`) |
| `datum` | Text | `sicher`, `ungefaehr` oder `unbekannt` |
| `tag` | Text oder `NULL` | `JJJJ-MM-TT` des Beginns in der Zeitzone von HA; `NULL` bei `unbekannt` |
| `stunde` | Ganzzahl 0–23 oder `NULL` | Stunde des Beginns in der Zeitzone von HA; `NULL` bei `unbekannt` |
| `gehoert_s` | Ganzzahl ≥ 1 | Hörzeit, auf die Schranke gekappt (`mqtt-v1.md`, 3.4) |
| `ende` | Text | die Werte der Box (`ende_der_folge`, `wechsel`, `pause`, `herunterfahren`, `dienst_ende`, `abbruch`, `teilweise`) und `verwaist` (nur HA) |
| `grund` | Text oder `NULL` | Pausegrund |
| `neues_mal` | bool | diese Sitzung ist die **erste eines Mals** (Zählregel); von HA gerechnet |
| `mal_zaehlt` | bool | das Mal, dessen erste Sitzung diese ist, hat zusammen mindestens 10 s Hörzeit; nur bei `neues_mal` = wahr belegt |
| `fertig` | bool | die Sitzung zählt als „fertig“ (Zählregel); von HA gerechnet |

*   **Schlüssel: `(quelle, sitzung)`** (Hauptschlüssel). Ein Zwischenstand ersetzt nur Zeilen **derselben** Quelle; eine fremde Box kann so keine Zeile einer anderen überschreiben.
    Indizes: `(quelle, serie, folge, beginn)`, `(serie, folge, beginn)`, `(tag)`, `(beginn)`, `(quelle, beginn)`.
*   **Einfügen und Ersetzen:** nie `INSERT OR REPLACE`, sondern `ON CONFLICT(quelle, sitzung) DO UPDATE`, das nur ersetzt, wenn die vorhandene Zeile **keine Endzeile** ist oder die neue
    **mehr Hörzeit** hat. Eine **Endzeile** (`ende` weder `teilweise`, `abbruch` noch `verwaist`) gewinnt immer; sonst gewinnt die Zeile mit der größeren `gehoert_s`. `verwaist` übernimmt
    `ende_um` des letzten Zwischenstands. Je Nachricht ein `COMMIT`, die Quittung (`mqtt-v1.md`, 4.5) erst danach.
*   **Neuberechnung:** Nach jedem Einfügen rechnet HA `neues_mal`, `mal_zaehlt` und `fertig` für die Gruppe (`quelle`, `serie`, `folge`) **neu**; nachgelieferte Zeilen betreffen nur ihre
    Gruppe. Unbekanntes Datum: jede solche Sitzung ist ein eigenes Mal; `fertig` rechnet für sie die Hörzeit seit dem letzten „fertig“ in **Eingangsreihenfolge** (Reihenfolge des ersten
    Einfügens, `rowid`).
*   **Verwaist:** Eine Zeile mit `ende` = `teilweise`, zu der kein Abschluss mehr kommt, schließt HA als `verwaist`: bei einer Box nach 24 Stunden, bei Reinhören nach 30 Minuten (`ha-websocket-v1.md`, 15.3).
    Eine spätere Endzeile derselben `sitzung` überschreibt `teilweise` **und** `verwaist`.
*   **Löschmarke:** `gehoert/loeschen` (`ha-websocket-v1.md`, Befehl 54) merkt sich je betroffener Quelle die Zeit der Löschung. Danach nachgelieferte Zeilen dieser Quelle, deren `ende_um` **vor**
    der Löschung liegt, verwirft HA und **quittiert sie trotzdem**. Die Marken stehen in der Tabelle **`loeschmarken`** (`quelle` Text, Hauptschlüssel; `zeit` Ganzzahl, UTC-Sekunden) je **konkreter** Quelle (`box:<Name>`, `benutzer:<id>`); eine Sammelquelle (`boxen`, `reinhoeren`, `alle`) setzt eine Marke für **jede betroffene** Quelle (bekannte Boxen bzw. alle Benutzer mit Daten).
*   **Bibliothek ändern:** Verschieben und Zusammenführen von Folgen und Serien schreiben `serie` und `folge` der betroffenen Zeilen mit und rechnen die betroffenen Gruppen neu; **Umbenennen ändert nichts**
    (die ID bzw. der Name der Folge bleibt). „Fertig je Hörspiel“ zählt nur Folgen, die es heute gibt; gelöschte Serien fasst die Abfrage in **einer** Zeile zusammen.
*   **Aufbau der Zwischenspeicher:** `zuletzt_gehoert_am` je Serie und die Sortierung `meist_gehoert` kommen aus einem Zwischenspeicher im Arbeitsspeicher, der beim Ereignis `gehoert` verfällt.

**Tabelle `technik`** (Ereignisse der Boxen für den Verlauf in „Technik“; nur Boxen):

| Spalte | Typ | Bedeutung |
|---|---|---|
| `box` | Text | Box-Name |
| `zeit` | Ganzzahl | UTC-Sekunden: `ts` der Box bei `zeit_ok`, sonst die Empfangszeit |
| `art` | Text | `online`, `offline`, `lader_an`, `lader_aus`, `sync_ok`, `sync_fehler`, `fehler`, `verworfen` |
| `wert` | Text, höchstens 64 Zeichen, oder `NULL` | bei `sync_fehler` und `fehler` der Code, bei `verworfen` die neue Gesamtzahl, sonst `NULL` |

Index `(box, zeit)`. Eine Zeile entsteht nur bei einem **echten Wechsel** gegenüber der letzten gespeicherten Zeile dieser Box (`status.lader`, `online`, Ergebnis des Syncs über
`sync.letzter_ende`, Ereignis `fehler`, Anstieg von `gehoert_verworfen`); der erste `status` nach einem Start von HA wird nur verglichen, nicht als Wechsel geschrieben. Wechsel, die
kürzer sind als der Mindestabstand des `status` (5 s), fehlen. Keine Aufräumregel.

### 12.2 Store `tobibox.favoriten`

HA-`Store` (Version 1, `.storage/`), **für die ganze Familie** (Entscheidung R3, 16.11.; nicht je Benutzer). Je Eintrag ein Stern an einer Serie oder an einer Folge, als **Objekt** (kein zusammengesetzter String):

| Feld | Typ | Bedeutung |
|---|---|---|
| `serie_id` | string | Serien-ID |
| `folge` | string oder `null` | Name der Folge wie in `serie.json`; `null` = Stern an der Serie selbst |
| `gesetzt_von` | string | HA-Benutzer-ID (HA zeigt den Namen; für einen gelöschten Benutzer „unbekannt“) |
| `gesetzt_am` | Zeitstempel | wann der Stern gesetzt wurde |

Höchstens **1 000** Einträge; ein Paar (`serie_id`, `folge`) kommt nur einmal vor. Einträge, deren Serie oder Folge es nicht mehr gibt, fallen **beim Lesen** weg (der Speicher wird nicht sofort bereinigt). Der Store wird, wie `tobibox.hoerstellen`,
im Speicher sofort und auf der Platte gesammelt geschrieben. **Verschieben und Zusammenführen** von Folgen und Serien ziehen die Sterne mit (`serie_id` und `folge` werden umgeschrieben, wie bei den Sitzungen in 12.1; steht der Stern am Ziel schon, bleibt einer). Umbenennen ändert nichts.

### 12.3 Store `tobibox.vorgaben` (Ladeschutz, 02.12.)

HA-`Store` (Version 1, `.storage/`), **je Box** (Muster `tobibox.favoriten`, 12.2). Schlüssel je Box ist ihre Kennung; ohne Eintrag gilt Vorgabe `an`. Jeder Eintrag hat diese Felder:

| Feld | Typ | Bedeutung |
|---|---|---|
| `<box>.ladeschutz.soll` | `an` \| `aus` \| `aus_bis` | gewählte Vorgabe |
| `<box>.ladeschutz.bis` | ganze Zahl (Unix-Sekunden) | nur bei `aus_bis`: Zeitpunkt, ab dem wieder `an` gilt (24 Stunden nach der Wahl) |
| `<box>.ladeschutz.geaendert_am` | Zeitstempel: ISO 8601 in UTC mit `Z`, auf die Sekunde, wie in 1.1 (PL, 02.12.) | wann die Wahl gesetzt wurde |
| `<box>.ladeschutz.geaendert_von` | string oder `null` | HA-Benutzer-ID; `null` bei einer Wahl über die Auswahl-Entität, die keinen Benutzer kennt (PL, 02.12.) |

Beispiel (PL, 02.12.): Box `box1` mit „24 Stunden aus“. Für `box2` ohne Eintrag gilt `an`.

```json
{
  "version": 1,
  "data": {
    "box1": {
      "ladeschutz": {
        "soll": "aus_bis",
        "bis": 1796288400,
        "geaendert_am": "2026-12-02T09:00:00Z",
        "geaendert_von": "benutzer-id"
      }
    }
  }
}
```

Nach Ablauf von `aus_bis` stellt die Integration auf `an` (Design 5, `async_track_point_in_time`). Nach einem Neustart von HA wird der Zeitpunkt aus dem Store neu geplant; liegt er zurück, gilt sofort `an`. Jede Änderung wird an `tobibox/<box>/vorgaben` veröffentlicht (Design 5). Der Store wird nicht gesynct und liegt nicht auf dem NAS; er gehört zur HA-Sicherung.


## 13. Zwischenspeicher der Online-Suche `<config>/tobibox/tonies.json` (18.11., Vertrag W, 3.15)

Die gefilterte Tonie-Liste der Gemeinschaft (`tonies-json`, Design 3.1), geladen von HA beim ersten Bedarf und danach höchstens einmal je 7 Tage (mit ETag). Reiner **Zwischenspeicher**: Er **darf fehlen oder verloren gehen** (HA lädt ihn dann neu; fehlt er und ist das Netz weg, gibt es keine Treffer aus der Tonie-Liste, aber alles andere geht weiter) und ist nicht gesynct, nicht auf dem NAS und der Box unbekannt. Schreiber und Leser ist allein die HA-Integration; geschrieben wird **atomar** (Verfahren wie 1.2, ohne `.bak`; **ersetzt** wird die Datei nur, wenn die Antwort eine gültige Liste ist, mindestens 1 000 benutzbare deutsche Einträge hat und deren Zahl sich um höchstens ±50 % geändert hat; sonst bleibt die alte Datei).

```json
{
  "version": 1,
  "geladen": 1794992400.0,
  "stand": 1794992400.0,
  "etag": "\"abc123\"",
  "eintraege": [
    {
      "model": "01-0033",
      "series": "Bibi Blocksberg",
      "episodes": "Die Junghexenbande",
      "tracks": ["Kapitel 1", "Kapitel 2"],
      "release": "1590000000",
      "category": "audio-play"
    }
  ]
}
```

| Feld | Typ | Bedeutung |
|---|---|---|
| `version` | int | `1` (als erstes Feld; seit 19.11., T9, heißt es wie im Code `version`, nicht `schema_version`) |
| `geladen` | Zahl | UTC-Sekunden des letzten erfolgreichen Abgleichs (auch „unverändert“, 304); steuert den Abstand von 7 Tagen |
| `stand` | Zahl | UTC-Sekunden, zu denen sich der **Inhalt** der Liste zuletzt geändert hat; die Marken `keiner` und `fehler` (5b) verfallen, wenn er sich ändert. Fehlt er (ältere Datei), gilt `geladen` |
| `etag` | string oder `null` | `ETag` der Antwort für die nächste bedingte Anfrage |
| `eintraege` | Liste | nur **benutzbare** Einträge: `language = de-de`, `model` gesetzt, Titel ohne Merkmale anderer Sprachen (Design 3.1) |

Je Eintrag nur, was die Online-Suche benutzt: `model` (string), `series` (string), `episodes` (string), `tracks` (Liste von Titeln; die Zahl der Tracks ist ihre Länge), `release` (string wie in der Quelle) und `category` (string, zum Beispiel `audio-play`, `audio-book`, `music`). Das Bild der Figur (`pic`) und alle anderen Felder der Quelle werden **nicht** abgelegt. Ein Eintrag mit fehlendem oder falsch getyptem Feld wird beim Laden verworfen (Typprüfung je Feld). Größe etwa einige MB; die Quelle hat etwa 6,3 MB und 6 709 Einträge, davon etwa 4 900 benutzbar.

## Festlegungen in diesem Vertrag (Stand 05.11.)

Das Design lässt diese Einzelheiten offen. Entschieden wurde die einfachste
stimmige Lösung. „Bestätigt (05.11.)“ heißt: von Tobias (T) oder der
Projektleitung (P) entschieden oder aus dem Goldfisch-Review übernommen
(`protocol/review-stufe0.md`). Alle anderen Punkte sind noch offen.

1.  **Zusatzfeld `index`** in `resume.json`: Es macht die Regel „nächste
    vorhandene Folge“ für eine gelöschte oder umbenannte Datei bestimmt
    (die Folge, die jetzt am alten Platz steht; hinter dem Ende Folge 1).
2.  **`zaehler` je Serie** (nicht je Datei): zählt die Schreibungen des Zeigers.
3.  **Atomares Schreiben mit hartem Verweis** für `.bak` (1.2), `.defekt` für
    eine ungültige Datei, Löschen der `.tmp`-Reste beim Start. Das Design nennt
    „temporäre Datei → fsync → umbenennen“ und „Rückfall auf `.bak`“, nicht die
    Einzelheiten.
4.  **Unbekannte Felder** werden nur bei `serie.json` beim Schreiben erhalten.
5.  **Migration** im Speicher beim Lesen, neuere Version gilt als ungültig; keine
    Abwärtsmigration. Eine Änderung, die nur optionale Felder ergänzt, erhöht
    `schema_version` nicht.
6.  **Bestätigt (05.11., P): Ortszeit für Leise-Zeiten:** Das Feld
    `leise_zeiten.zeitzone` (IANA-Name) gehört zur Liste in `config.json`, ist
    einstellbar und hat die Vorgabe `Europe/Berlin`. Das Design nennt keine
    Zeitzone. Sommerzeit: Fenster gelten nach Wanduhrzeit, eine nicht
    existierende Startzeit beginnt zur nächsten gültigen Minute, eine mehrdeutige
    gilt als ihr erstes Auftreten. Wochentage als ISO-Zahlen 1 bis 7; Fenster
    über Mitternacht (`bis` < `von`; `bis` = `von` ungültig) gehören zum Tag des
    Beginns; mehrere aktive Fenster: „stumm“ gewinnt, bei „leiser“ die kleinste
    Grenze. Bei unsicherer Uhr lehnt die Box Lernmodus, Sync und Update ab, und
    HA zeigt den Grund (bestätigt, T).
7.  **Wertebereiche:** `timer_min` 1–240, `ausblenden_s` 5–600, höchstens 32
    Fenster, `grenze` 0–100, Listen-ID 16 Zeichen `[0-9a-f]`, Serien-ID 12
    Zeichen `[0-9a-f]` (erzeugt).
8.  **Gleiche `liste_id` und gleiche `revision`:** keine Wirkung und keine
    Meldung (das Design nennt nur „höher“ oder „neue Listen-ID“; bei jedem
    Wiederverbinden liefert der Broker die dauerhafte Nachricht erneut).
9.  **Ganze Liste abgelehnt** bei jedem Fehler in der Konfiguration, nicht nur
    der betroffene Eintrag.
10. **`unknown.json`** enthält neben `unbekannt` auch `gelernt` (das Design führt
    beide Meldungen über den Ereignis-Ausgang); höchstens 200 Einträge.
11. **`update.json`:** ~~Felder `vorige_version`, `gestartet_am`, `grund`, `sicherung`, `gemeldet`; Sicherung der Zustandsdateien im Unterordner `sicherung/<version>`~~ *(ersetzt am 10.12., Abschnitt 7: neue Felder, keine Sicherung)*.
12. **Ereignisprotokoll:** Felder `mono` und `daten`, `ebene`, `meldung` sind
    Zutat; Namen der Felder deutsch wie im Design („Zeit, Zeitquelle,
    Baustein, Ereignis, Ergebnis“, „Vorgangs-ID“).
13. **Exportdatei** `export/config.json` hat das Schema von `config.json` plus
    `exportiert_am` (das Design verlangt eine Exportdatei, nennt aber das Format
    nicht).
14. **Bestätigt (05.11., T): Verweist eine Zuordnung auf eine Serie, die auf der
    Box fehlt,** protokolliert die Box den Grund und wartet, bis die Serie da ist
    (Ohne Überraschung, 04.12., Ü2: Die Box holt sie nach und spielt ab dem ersten
    Track; geht das Holen nicht, sagt sie „Dieses Hörspiel ist noch nicht auf der
    Box.“ und bleibt still). Eine Überraschungs-Serie spielt die Box dafür nicht mehr. Kommt
    die Serie, während der Tobie liegt, startet die Wiedergabe von selbst, wenn der Selbststart
    erlaubt ist (nicht „stumm“, nicht Lernmodus, nicht nach Neustart oder Start durch Strom);
    sonst wartet die Box auf den Hauptknopf.
15. **Bestätigt (05.11., P, Review-Befund 9): Natürliche Sortierung** der
    Dateinamen ist festgelegt (Ziffernblöcke numerisch, Groß-/Kleinschreibung
    ignoriert, Gleichstand nach rohem Byte-String) und wird von Box und
    HA-Integration gleich benutzt. Legt HA `serie.json` für einen Ordner ohne
    Datei an, ist die `id` der Ordnername; Zeiger und Zuordnungen bleiben.
16. **Bestätigt (05.11., P, Review-Befund 8): Bestätigung nur bei Übereinstimmung
    von `zuletzt` und `art`;** HA ignoriert die leere (löschende) Nachricht auf
    `…/unknown/<uid>`.
17. **Bestätigt (05.11., P, Review-Befund 14): Eine neue Liste beginnt mit
    Revision 1;** Fenster mit `bis` = `von` sind ungültig.
18. **Offen: Zeitzonenname unbekannt** macht die ganze Liste ungültig; die Box
    braucht dafür eine Zeitzonendatenbank (`tzdata`). Ordnernamen, die keine
    gültige ID sind, werden nicht gespielt.
19. **Offen:** `position_s` wird auf 1 Nachkommastelle abgerundet (nicht
    gerundet), damit der gespeicherte Zeiger nie weiter vorn liegt als die
    tatsächliche Position.
20. **Bestätigt (05.11., P): Tonpegel in `config.json`:** optionale Felder
    `ton_pegel` und `hinweis_pegel` (Vorgabe 15), 0 bis 100. **Seit Entscheidung J (09.11.)
    hat `ton_pegel` keine Wirkung mehr** (vorher Vorgabe 40) und `hinweis_pegel` hat die
    Untergrenze 10 (vorher 5); beides steht in der Tabelle oben. Sie
    ergänzen nur optionale Felder (damals blieb `schema_version` 1; seit Entscheidung F,
    05.11., ist sie 2, Punkt 22). Regel für die
    Wirkung: `core-interface.md`, Abschnitt 8.1.
21. **Bestätigt (05.11., P): `zuletzt` in `unknown.json`** hat Millisekunden-
    Auflösung (ISO 8601 mit Millisekunden); der `ack` gibt den Wert unverändert
    zurück (`mqtt-v1.md`).
22. **Bestätigt (05.11., Entscheidung F, T/P): Ziel einer Zuordnung.** Eine
    Zuordnung hat ein Feld `ziel` mit `typ` `serie`, `folge` oder `aktion`
    (`config.json`, Abschnitt 2). Das ist eine inkompatible Änderung (Feld
    verschoben, Pflichtfeld neu), deshalb `schema_version` 2 mit Migration
    (1.5). (Ohne Überraschung, 04.12.) Eine Altbestand-Überraschungs-Serie (bis Ü3) verhält sich
    wie ein Ziel `serie`; das Sonderverhalten entfällt.
23. **Bestätigt (05.11., Entscheidung F, T): Zeiger mit Track.** `resume.json`
    Version 2 trägt je Serie den Track und je (Serie, Folge) einen eigenen
    Folgen-Zeiger. Ist eine Folge zu Ende, springt ihr Folgen-Zeiger auf Track
    0 / 0 s zurück, damit das nächste Auflegen sie **von vorn** spielt. Alte
    Einträge (Version 1) gelten als Track 0.
24. **Bestätigt (05.11., Entscheidung F, T): Folge auf der Platte.** Eine Folge
    ist eine Datei oder ein Unterordner mit mehreren Tracks; die Tracks ordnet
    die natürliche Sortierung, Dotfiles werden ignoriert, es gilt dieselbe
    Endungsliste. `serie.json.folgen` nennt Folgen mit Namen (Abschnitt 5).
25. **Teilweise bestätigt (fehlende Folge: 04.12., Ü2; fehlender Track: offen seit 05.11., Entscheidung F, P): Fehlende Folge oder fehlender Track.**
    Ein Folgen-Tobie auf eine Folge, die es auf der Box nicht gibt, wartet wie
    bei fehlender Serie (Ohne Überraschung, 04.12., Ü2; `folge_fehlt`); hat eine Folge
    jetzt weniger Tracks als der Zeiger meint, gilt Track 0 / Position 0
    (`zeiger_track_fehlt`). Beides folgt Punkt 14; der Teil zum fehlenden Track ist von Tobias
    noch nicht bestätigt.
26. **Bestätigt (09.11., P, Vorgabe 10 des Vertrags W): Tobie-Name.** Optionales Feld
    `name` je Zuordnung in `config.json` und `tobibox/config` (Abschnitt 2); die Box
    ignoriert es. Additiv, `schema_version` bleibt 2.
27. **Bestätigt (09.11., P, Entscheidung M): `serie.json` hat optionale Felder**
    `pruefen`, `pruefen_gruende` und `folgen_info` (Anzeigename, Nummer, Datum je
    Folge). Umbenennen ändert nur Anzeigenamen. Additiv, `schema_version` bleibt 1.
28. **Bestätigt (09.11., P, Vorgabe 15): Papierkorb-Eintrag** als Ordner
    `_papierkorb/<id>/` mit `meta.json` und `inhalt/` (Abschnitt 9).
29. **Bestätigt (09.11., P, Entscheidung M): Eingang `eingang/` neben `medien/`;**
    `_…`-Ordner und `eingang` in `medien/` sind keine Serien; Eingang, `_upload/` und
    `_papierkorb/` werden nicht gesynct (Abschnitte 5 und 10).
30. **Bestätigt (09.11., T, Entscheidung N): Lesezeichen mit Ablauf.** `config.json` hat das optionale Feld
    `lesezeichen_tage` (0 bis 365, Vorgabe 14, `0` = nie), `resume.json` je Zeiger das optionale Feld
    `benutzt_am`. Ein Zeiger ohne `benutzt_am` läuft nie ab. Beides additiv, `schema_version` bleibt 2
    (Abschnitte 2 und 3, `core-interface.md` 6.3 und 9 Punkt 33).
31. **Bestätigt (10.11., Tobias, Ein/Aus R4, R10): Tondatei `lader.wav` und Marke des Frühtons.** Neue Tondatei `box/sounds/lader.wav`
    (kurz, −18 LUFS wie die übrigen Töne, mit Eintrag in `box/lautheit.json`; erzeugt von `box/tools/make_sounds.py`). Der Ton `lader` hat den Pegel von
    `hinweis` (`hinweis_pegel`); der frühe Start-Ton `start.wav` des Frühdienstes den eines gewöhnlichen Tons (R10). Die flüchtige Marke
    `/run/tobibox/fruehton` ist in Abschnitt 1.6 beschrieben. Kein Schema ändert sich, `schema_version` bleibt.
32. **Stufe B „Gehört“ (16.11., Entwurf B0; R1 bis R4 Tobias, Rest Projektleitung, `docs/egm/stufe-b/resolve.md`):** Die Box puffert gespielte Sitzungen in **einer** JSON-Datei `gehoert.json` (Rahmen
    mit `verworfen`, `offen`, `zeilen`, höchstens 500 Zeilen), nicht in `resume.json`; sie liegt nicht in der Rückfall-Sicherung. HA speichert Sitzungen in `gehoert.sqlite`
    (Schlüssel `(quelle, sitzung)`, nie `OR REPLACE`) und Favoriten in `tobibox.favoriten` (ganze Familie). Die Kennung eines Tobies wird nie übertragen und nie gespeichert (Frage 9 des Designs gilt weiter).
33. **Schneller Start (07.12., Tobias freigegeben, `docs/designs/schneller-start.md` Rev. 3):** Box-Kopie `.box/<folge>/` mit `stuecke.json` (Abschnitt 5), `kopien` in der Auswahl, Feld `boxkopie` im Store (5a), Übertrag des Zeigers im Zustand beim Laden (3). Alles additiv, `schema_version` bleibt. Offen entschieden durch die Projektleitung: der Zeitpunkt „nicht in `kopien` seit“ liegt als `stand.ohne_kopie_seit` in `var/auswahl.json` (1.6), weil das Design nur „in `var/`“ sagt.
