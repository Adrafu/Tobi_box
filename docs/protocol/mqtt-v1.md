# MQTT-Schnittstelle Box ↔ Home Assistant, Version 1 (`mqtt-v1`)

*   **Status:** Vertrag, Stufe 0 freigegeben (spätestens 06.11.; Beleg: `docs/protocol/review-stufe0.md` und `docs/plan/stueckliste-und-psp.md`, Eintrag 3.9), seither fortgeschrieben (siehe die Änderungen unten)
*   **Änderung 12.12.:** veraltete Stellen bereinigt (B-087, Freigabe Tobias), keine inhaltliche Änderung
*   **Grundlage:** `docs/designs/box-software.md` (Baustein 4 „MQTT-Schnittstelle
    Box ↔ HA“, CUJ 7a, 7b, 12, „Revisionsregel“, „Lernmodus“)
*   **Gilt für:** Modul `ha` des Box-Dienstes und `mqtt.py` der
    HA-Integration `tobibox`. Schemas der Inhalte: `data-model.md`. Ereignisse
    und Befehle im Kern: `core-interface.md`.
*   **Änderung 11.12. (B-209, Tobias 11.12.; Klarstellung, additiv, `v` bleibt 1):** In `event` `fehler` (3.4) kommt der Code `baustein="update"`, `code="wachter_ausgefallen"` dazu (der Dienst hebt nach 15 min in `testing` oder 20 min in `laeuft` ohne Antwort des Wächters seine Sperren auf und meldet es einmal). In 3.7 gilt für `daten.version` des `update` die Form ohne führende Nullen, je Teil `0` oder `1`–`9` mit bis zu 3 weiteren Ziffern; die Git-Marke heißt entsprechend `box-vX.Y.Z` ohne führende Nullen.
*   **Änderung 10.12. (Box-Update aus HA, Paket U0; Grundlage `docs/designs/box-update.md` Rev. 3, Abschnitte 2, 3, 5, 6, 8; von Tobias freigegeben am 10.12.: „Ja, Verträge und Bau“; additiv, `v` bleibt 1; ersetzt den bisherigen Update-Teil):**
    Neu sind: die Werte `laeuft` und `zurueck` für `update.zustand` und die optionalen Felder `update.ziel` und `update.rueckfall` (3.3); das optionale Statusfeld `commit` neben `version` (3.3); `daten.commit` im `cmd` `update` (3.7); neue `detail`-Texte von `befehl_abgelehnt` (3.4). **Ersetzt:** Der Knopf nimmt Version und Commit der höchsten Git-Marke `box-vX.Y.Z` von GitHub statt der neuesten Version aus `releases/` auf dem NAS (3.8); die Ablehnung „Update kommt mit Stufe 3b.“ (B16) entfällt. Der Rückfall spielt keine Zustandsdateien zurück (`data-model.md`, Abschnitt 7). Eine ältere HA kennt `laeuft` und `zurueck` nicht und sendet `update` ohne `commit`: die Box lehnt das ab (3.7). **Einspielen: HA zuerst, dann die Box.**
*   **Änderung 10.12. (Folge fertig, N3-B2, Paket FF0; Grundlage `docs/egm/folge-fertig/design_draft.md` Rev. 2, Abschnitt 4; von Tobias freigegeben am 10.12.; additiv, `v` bleibt 1):**
    Neu ist das optionale Statusfeld `folge_fertig` (3.3): Die Sitzung steht nach einer fertig gespielten Folge ohne Tobie in `pausiert`. HA zeigt dann „bereit“ statt „pausiert“. Eine ältere HA ignoriert das Feld; Reihenfolge beim Einspielen egal.
*   **Änderung 09.12. (Lücke ohne Netz, Paket N0; Grundlage `docs/designs/luecke-ohne-netz.md` Rev. 2, Abschnitt 7; von Tobias freigegeben am 09.12.; additiv, `v` bleibt 1):**
    Neu sind das optionale Statusfeld `figur_liegt` (3.3) und der Grund `luecke` in `still` (3.3): Ein Tobie liegt, dem Hörspiel fehlt ein Teil, und die Box wartet ohne Holen (stilles Warten, `zustand` `beendet`). Eine ältere HA ignoriert beides (Abschnitt 8). **Einspielen: HA zuerst, dann die Box** (Design E8); sonst zeigt eine ältere HA im stillen Warten „Es liegt kein Tobie auf.“
*   **Änderung 07.12. (Schneller Start, Paket S0; Grundlage `docs/designs/schneller-start.md` Rev. 3.1, Abschnitte 5.1, 5.7, 7; von Tobias freigegeben am 07.12.; additiv, `v` bleibt 1):**
    Neu sind: das optionale Feld `kopien` je Eintrag von `tobibox/auswahl` (3.9) mit Prüfregel, `bytes`, `auswahl_id` und der Regel zum Bündeln; der Wert `boxkopie` in `status.box_faehig` (3.3; **einziger Weg**, die Fähigkeit zu erkennen, keine Versionsprüfung); `status.folge.track` ist bei einer Folge aus Stücken die Nummer des Stücks (3.3). Eine Box ohne diese Änderung kennt `kopien` nicht und ignoriert es (Abschnitt 8): Sie holt dann das Original und die `.box`-Ordner, deshalb baut HA Kopien und nimmt Folgen **neu** in `kopien` auf, erst wenn mindestens eine Box `boxkopie` meldet (nur fürs Neu-Anlegen; das Entfernen aus `kopien` hängt nie davon ab, P21) (Betriebsregel: `docs/betrieb/box-kopien.md`).
*   **Änderung 04.12. (Ohne Überraschung, Ü-0; Grundlage `docs/designs/ohne-ueberraschung.md` Rev. 3.1, Abschnitte 6 und 7; von Tobias freigegeben am 04.12.; additiv, `v` bleibt 1):**
    Neu ist das optionale Status-Feld `still` (Tobie liegt still: `ohne_zuordnung`, `gesperrt`, `fehlt`); eine ältere HA ignoriert es (Abschnitt 8, Versionsregel). Ablauf 4.1 (Unbekannter Tobie): Stillsein statt Überraschungs-Serie. Zuordnung auf eine fehlende Serie oder Folge: Die Box holt nach und wartet, geht das nicht, bleibt sie still. Die Stufe `immer` sendet HA nicht mehr, die Box liest sie wie `tobie` (P7). `typ="ueberraschung"` in `serie.json` ist Altbestand und wird wie `normal` gelesen. Alle Stellen sind mit „Ohne Überraschung, 04.12.“ markiert.
*   **Änderung 02.12. (Ladeschutz, LS0; Grundlage `docs/designs/akku-ladeschutz.md` Rev. 2.2, Abschnitte 4.2, 4.4, 4.6, 5 und 7; Vertragsänderungen von Tobias am 02.12. freigegeben; alles additiv, `v` bleibt 1):**
    Neu sind: das retained Thema `tobibox/<box>/vorgaben` (HA → Box, je Box, QoS 1; Grundsätze 1 und Themenbaum 2) mit neuem Abschnitt 3.10 (Schema, Prüfregeln, keine Revision, Vorgabe `an`); die `status`-Felder `ladeschutz` und `laedt` (3.3);
    der `event`-Fehlercode `akku_faellt_am_strom` (3.4); die Eingabe `tobibox/<box>/ui/ladeschutz` (3.8); das Leserecht des Box-Kontos auf `tobibox/<box>/vorgaben` (Abschnitt 7); die Auswahl-Entität „Ladeschutz“, die die Integration anlegt (6.3); der Abonnier-Schritt beim Verbinden (4.4); die Ausnahme „keine Revision“ (5.3). Eine Box ohne diese Änderung abonniert das neue Thema nicht; eine Integration ohne diese Änderung sendet es nicht (Abschnitt 8).
*   **Änderung 01.12. (Auswahl je Box, AW1; Grundlage `docs/designs/auswahl-je-box.md` Rev. 3, Abschnitte 4.5, 5.1 bis 5.6, 7; Vertragsänderungen von Tobias am 01.12. freigegeben; alles additiv, `v` bleibt 1):**
    Neu sind: das retained Thema `tobibox/auswahl` (HA → Boxen, Schema und eigene Obergrenze 256 KiB, neuer Abschnitt 3.9; Themenbaum 2); die `status`-Felder `speicher_gesamt_mb` und `auswahl` (3.3);
    der Box-Befehl `loeschen_bestaetigen` mit `ttl_s` 120 und den Fehlercodes `stand_veraltet` und `nichts_wartet` (3.7); das Ereignis `auswahl_abgelehnt` (3.4);
    die Revisionsregel für `tobibox/auswahl` (Unix-Zeit in Sekunden, mindestens letzte + 1) und die Listen-ID (neuer Abschnitt 5.4); der Discovery-Sensor „Auswahl“ (6.2);
    das Leserecht des Box-Kontos auf `tobibox/auswahl` (Abschnitt 7). Eine Box ohne diese Änderung ignoriert das neue Thema (sie abonniert es nicht) und beantwortet
    `loeschen_bestaetigen` mit `befehl_unbekannt` (Abschnitt 8). Ein neues Thema ändert keinen vorhandenen Themennamen.
*   **Änderung 16.11. (Stufe B „Gehört“, Paket B0; Entwurf, wartet auf die Freigabe durch Tobias; alles additiv, `v` bleibt 1):**
    Grundlage `docs/egm/stufe-b/design_draft.md` (Rev. 3.1, Abschnitte 3.3 bis 3.7, 4 bis 6, 8, 11) und `docs/egm/stufe-b/resolve.md`.
    Neu sind: die optionalen `status`-Felder `box_faehig`, `gehoert_wartet` und `gehoert_verworfen` und das Neumelden des `status` alle 60 s, solange
    die Box wartet (3.3); die `art` `gespielt` im `event` (3.4); der `befehl` `gehoert_quittung` mit Sonderregel (3.7); der Ablauf Handshake, Senden und
    Quittung (neuer Abschnitt 4.5, ein Schritt mehr in 4.4); die Zusicherung in Abschnitt 8, dass Empfänger eine unbekannte `art` und unbekannte Werte in
    `box_faehig` **ignorieren**. Es entsteht kein neues Thema und keine neue ACL-Regel (Abschnitt 7). Version 1 bleibt: neue `art`, neue Felder und ein neuer
    `befehl` brauchen nach Abschnitt 8 keine Erhöhung. **Nicht rückwärtskompatibel im strengen Sinn ist nur eines:** Eine Integration vor Stufe B legt
    eine unbekannte `art` heute in `box_ereignisse` ab, statt sie zu ignorieren (Abschnitt 8 sicherte das bisher nicht zu). Darum sendet die Box `gespielt`
    erst, wenn eine Integration den Handshake (4.5) beantwortet hat; eine alte Integration antwortet nie und bekommt nichts.
*   **Änderung 11.11. (Anzeige „Freier Speicher“):** Die Discovery des Sensors `speicher_frei` (6.2) trägt zusätzlich
    `suggested_unit_of_measurement` `GB` und `suggested_display_precision` `0` (Kurzformen `sug_unit_of_meas`, `sug_dsp_prc`; beide Schlüssel kennt
    der MQTT-Sensor von Home Assistant, auch in 2026.10/11). Reine Anzeige: Statusfeld `speicher_frei_mb`, Einheit `MB` und `v` bleiben. Die Versionsregel
    (Abschnitt 8) verlangt kein neues `v`. Weil HA eine vorhandene Entität nicht immer umstellt, muss einmalig die Anzeigeeinheit in den Entitätseinstellungen gesetzt werden.
*   **Änderung 10.11. (Ein/Aus, 10.11.; Klarstellung):** Das Statusfeld `lader` (3.3) und der Sensor „Lader“ (6.2) bleiben, wie sie
    waren: Es war schon immer der Wert „externer Strom“ des PiSugar (`battery_power_plugged`), also Strom am Eingang aus jeder Quelle (Netzteil, Sockel, Kabel,
    Powerbank), nicht „lädt gerade“. Die Bedeutung ändert sich nicht (V8); dieser Text stellt es nur klar. Neu ist nur, woher der Wert kommt: bei zwei Quellen
    (`pisugar-server` und Leser) gilt der Leser (`core-interface.md`, Abschnitt 9, Punkt 9). Name, Typ, `device_class` und `v` bleiben, kein neues Feld;
    die Versionsregel (Abschnitt 8) verlangt deshalb kein neues `v`.
*   **Änderung 09.11. (Befunde des Code-Reviews zu AP 3.7 und 4.8, Entscheidung P, Rev. 3.17):** `event` `fehler` bekommt zwei
    Codes der Box (3.4): `kopfhoerer_unlesbar` (Entscheidung P: der Kopfhörer-Kontakt ist nicht lesbar, es gilt die Kopfhörer-Grenze)
    und `herunterfahren_fehlgeschlagen` (B1). `befehl_abgelehnt` für `update` nennt bis Stufe 3b `detail` „Update kommt mit Stufe 3b.“ (B16). *(Ersetzt am 10.12.: Es gibt jetzt ein Update, die Ablehnung entfällt; siehe Änderung 10.12. oben.)*
    Rückwärtskompatibel: `art` und Felder bleiben, `code` ist ein freier Text.
*   **Änderung 09.11. (Tobie-Namen, Vertrag W):** Jede Zuordnung in `tobibox/config` darf
    ein optionales Feld `name` tragen (3.1). Die Box ignoriert es; sie liest nur `ziel`.
    Rückwärtskompatibel: kein neues `schema_version`, keine neue Revisionsregel.
*   **Änderung 09.11. (Entscheidung N, 09.11.):** `tobibox/config` darf das optionale Feld
    `lesezeichen_tage` tragen (3.1; `data-model.md`, Abschnitt 2). Rückwärtskompatibel: kein
    neues `schema_version`, keine neue Revisionsregel.
*   **Änderung 09.11. (Abgleich mit Vertrag W, Abschnitt 13):** 5.1 beschreibt die Listen-ID jetzt
    nach den Zuständen `ok`, `leer_neu` und `export_neuer`; ein leerer Speicher setzt nicht mehr von
    selbst eine neue Listen-ID.
*   **Änderung 09.11. (Befund AP 3.1):** Abschnitt 7 (ACL) noch einmal korrigiert: Das Add-on liest
    alle `*.conf` unter `/share/mosquitto/` als Mosquitto-Konfiguration. Die Regeln stehen deshalb in
    der Datei `accesscontrollist` ohne Endung; `acl.conf` enthält nur `acl_file …` (09.11., Befund AP 3.1).
*   **Änderung 09.11.:** Abschnitt 7 (ACL) korrigiert: In der Form mit
    `pattern` müssen auch die Leserechte für `tobibox/config` und
    `homeassistant/status` `pattern read` heißen; ein `topic read` ohne `user`
    gehört bei Mosquitto zum zuletzt genannten Konto (Test gegen Mosquitto 2.0.18).

## 1. Grundsätze

*   **MQTT ist nur Verteilkanal.** Die Zuordnungen liegen im HA-Speicher (D1);
    die Nachrichten transportieren sie. Die Box spielt ohne Broker alles, was
    sie kennt.
*   **Broker:** Mosquitto-Add-on in HA. Die Box erreicht ihn über Tailscale
    (Heimnetz oder Hotspot, ein einziger Weg).
*   **Protokoll:** MQTT 3.1.1, `paho-mqtt` ab Version 2. TLS ist nicht nötig
    (Tailscale verschlüsselt).
*   **Verbindung der Box:** Konto = Box-Name (siehe 2), Client-ID
    `tobibox-<box>`, **dauerhafte Sitzung** (`clean_session=False`),
    Keep-Alive 30 s, Neuverbinden mit Wartezeit 1 s, 2 s, 5 s, 10 s, dann 30 s.
    Wechselt die Box auf ein Netz (Heimnetz oder Hotspot, auch von einem
    zum anderen), trennt sie eine bestehende Verbindung, versucht sofort neu,
    und die Wartezeiten beginnen wieder bei 1 s (P4-B1, Tobias 10.12.).
    Will-Nachricht (siehe 3.2).
*   **QoS 1** für alle Nachrichten dieses Vertrags (Zustellung mindestens
    einmal). Empfänger verarbeiten **idempotent**: doppelte Zustellung schadet
    nicht (Mittel: `id` der Nachricht, Schlüssel `uid`, Revision).
*   **Nachrichtenformat:** JSON, UTF-8. Jede JSON-Nachricht dieses Vertrags
    enthält `"v": 1` (Abschnitt 8), **außer**: `tobibox/config` (hat
    `schema_version`), `…/online` (reiner Text), `…/ui/*` (feste Texte oder
    Anzeigename aus der HA-Entität), `homeassistant/status` (Text von Home
    Assistant), die Discovery-Nachrichten `homeassistant/…/config` (Format von
    Home Assistant) und die leere Nutzlast, die eine dauerhafte Nachricht
    löscht. Zeitstempel wie in `data-model.md`
    (`2026-11-05T09:30:00Z`). Unbekannte Felder werden ignoriert. Höchstens
    64 KiB je Nachricht, `tobibox/config` höchstens 256 KiB. **(01.12.)** Auch `tobibox/auswahl` darf höchstens 256 KiB
    tragen (eigene Prüfung auf der Box, getrennt von `tobibox/config`, Abschnitt 3.9).
*   **Box-Name** `<box>`: `[a-z0-9][a-z0-9_-]{1,23}`, in `tobibox.toml`
    (`box_id`), z. B. `box1`, `box2`. Er ist zugleich der MQTT-Benutzername.
    Zugangsdaten stehen nie im Repo.
*   **Vorgaben (Ladeschutz, 02.12.):** HA sagt jeder Box per `tobibox/<box>/vorgaben` (retained, QoS 1) den gewünschten Ladeschutz-Zustand (Soll). Die Box nimmt die letzte gültige Nachricht; das Thema hat keine Revision (3.10, 5.3).

## 2. Themenbaum

`<box>` = Box-Name, `<uid>` = kanonische Kennung (`[0-9a-f]`, `reader-v1.md`).

| Thema | Richtung | Veröffentlicht von | Abonniert von | QoS | retained | Zweck |
|---|---|---|---|---|---|---|
| `tobibox/config` | HA → Boxen | HA-Integration | alle Boxen | 1 | **ja** | ganze Konfiguration mit Revision und Listen-ID |
| `tobibox/auswahl` | HA → Boxen | HA-Integration | alle Boxen | 1 | **ja** | (01.12.) die von HA berechnete, geordnete Auswahl der Einträge, die auf die Boxen sollen, mit eigener Revision (3.9) |
| `tobibox/<box>/vorgaben` | HA → Box | HA-Integration | diese Box | 1 | **ja** | (Ladeschutz, 02.12.) Soll des Ladeschutzes, je Box; ohne Revision (3.10) |
| `tobibox/<box>/online` | Box → HA | Box (Birth) und Broker (Will) | HA | 1 | **ja** | Erreichbarkeit der Box |
| `tobibox/<box>/status` | Box → HA | Box | HA | 1 | **ja** | Zustand für Sensoren |
| `tobibox/<box>/event` | Box → HA | Box | HA | 1 | nein | Ereignisse ohne Bestätigung: abgelehnte Liste, Fehler, abgelehnter Befehl; seit 16.11. die gespielten Sitzungen (`gespielt`, 3.4) |
| `tobibox/<box>/unknown/<uid>` | Box → HA | Box | HA | 1 | **ja** | unbekannte oder gelernte Kennung, bis HA bestätigt |
| `tobibox/<box>/unknown/<uid>/ack` | HA → Box | HA-Integration | diese Box | 1 | **nein** | Bestätigung einer Kennung (mit Grund, `zuletzt` und `art` der bestätigten Meldung) |
| `tobibox/<box>/cmd` | HA → Box | HA-Integration | diese Box | 1 | **nein** | Befehle mit Ablaufzeit (Lernmodus, Sync, Update); seit 16.11. die Quittung für gespielte Sitzungen (`gehoert_quittung`, 3.7) |
| `tobibox/<box>/ui/<objekt>` | HA → HA-Integration | Home-Assistant-Entität (Knopf, Auswahl) | HA-Integration | 1 | nein | Eingaben der Entitäten, die die Integration in `cmd` umsetzt, sich merkt oder (`ui/ladeschutz`, 02.12.) wie Befehl 69 verarbeitet (3.8) |
| `homeassistant/<komponente>/tobibox_<box>/<objekt>/config` | Box → HA | Box; die Integration nur `select/…/ladeschutz` (6.3) (PL, 02.12.) | HA | 1 | **ja** | MQTT-Discovery (Abschnitt 6) |
| `homeassistant/status` | HA → alle | Home Assistant | Box | – | – | HA meldet `online` nach dem Start; die Box veröffentlicht daraufhin die Discovery erneut |

Es gibt keine weiteren Themen. Die Box schreibt nie auf `tobibox/config`,
`tobibox/auswahl`, `…/cmd`, `…/ack`, `…/ui/…` oder `…/vorgaben` (Ladeschutz, 02.12.).

## 3. Nachrichten

### 3.1 `tobibox/config` (retained)

Inhalt: genau das Schema von `config.json` (`data-model.md`, Abschnitt 2),
einschließlich `schema_version`, `revision` und `liste_id`. Es gibt kein
zusätzliches `v`; `schema_version` übernimmt diese Rolle. Seit Entscheidung F
(05.11.) ist `schema_version` **2**: Jede Zuordnung trägt ein Feld `ziel`
(`serie`, `folge` oder `aktion`). Eine Box, die nur Version 1 kennt, lehnt die
Liste mit `schema_zu_neu` ab (5.2). **Reihenfolge der Einführung (Entscheidung F,
05.11.): zuerst alle Boxen aktualisieren, danach verteilt HA Version 2.** Eine
Box mit Entscheidung F nimmt auch Listen der Version 1 an (5.2).

*   **Tobie-Name (09.11.):** Eine Zuordnung darf ein optionales Feld `name` tragen
    (Text, 1–60 Zeichen, `data-model.md`, Abschnitt 2), das die HA-Seite als Namen des
    Tobies anzeigt. Die Box **ignoriert** es (Prüfung und Annahme der Liste hängen nur an
    `ziel`; ein vorhandenes `name` macht die Liste nie ungültig) und schreibt es nicht in
    ihre `config.json`. Eine Box ohne diese Änderung ignoriert es ebenso (unbekannte Felder
    werden ignoriert, Abschnitt 1). Auch eine Änderung nur des Namens erhöht die Revision.
*   **Lesezeichen-Frist (Entscheidung N, 09.11.):** Die Liste darf ein optionales Feld
    `lesezeichen_tage` tragen (ganze Zahl 0 bis 365, `0` = Lesezeichen laufen nie ab; fehlt es, gilt 14).
    Anders als `name` **liest die Box es** (`validiere_konfig`, Anzeige und Wirkung in
    `core-interface.md`, 6.3). Ein ungültiger Wert macht die ganze Liste ungültig (`schema_ungueltig`).
    Eine Box ohne Entscheidung N ignoriert das Feld (sie kennt keinen Ablauf).
    HA veröffentlicht das Feld in jeder Liste, bei Bedarf mit der Vorgabe 14 (09.11., Befund AP 3.1). Auch eine Änderung nur
    dieses Feldes erhöht die Revision.
*   HA veröffentlicht nach **jeder** Änderung der Konfiguration (Revision + 1)
    und bei „Liste neu ausrollen“ (neue `liste_id`).
*   Der Broker liefert die dauerhafte Nachricht bei jedem Abonnieren erneut. Die
    Box wendet deshalb die Revisionsregel (Abschnitt 5.2) an und tut bei
    gleicher Fassung nichts.

Beispiel (gekürzt):

```json
{
  "schema_version": 2,
  "revision": 17,
  "liste_id": "a3f9c1e07b2d4856",
  "erzeugt_am": "2026-11-05T09:30:00Z",
  "zuordnungen": {
    "e0040312345678ab": { "ziel": { "typ": "serie", "serie": "3f9a1c07b2d4" }, "name": "Rabe aus Holz" },
    "04a1b2c3": { "ziel": { "typ": "folge", "serie": "8c21d5e9a0b7", "folge": "folge-03.mp3" } },
    "04ffeedd": { "ziel": { "typ": "aktion", "aktion": "status" } }
  },
  "leise_zeiten": { "zeitzone": "Europe/Berlin", "fenster": [] },
  "gute_nacht": { "timer_min": 30, "ausblenden_s": 60 },
  "lesezeichen_tage": 14
}
```

### 3.2 `tobibox/<box>/online` (retained)

Reiner Text, kein JSON: `online` oder `offline`.

*   Die Box setzt beim Verbinden die **Will-Nachricht** `offline`
    (retained, QoS 1) und veröffentlicht nach erfolgreicher Verbindung und dem
    Abonnieren `online` (retained, QoS 1).
*   Ein sauberes Beenden des Dienstes veröffentlicht vor dem Trennen `offline`.

### 3.3 `tobibox/<box>/status` (retained)

Gesamtzustand der Box. Die Box veröffentlicht, wenn sich ein Feld außer `ts`
ändert, zusammengefasst auf höchstens **eine Nachricht je 5 s**, und
unabhängig davon alle 300 s sowie nach jedem Verbinden. **Seit 16.11.:** Solange `gehoert_wartet` `true` ist, veröffentlicht die Box den `status`
zusätzlich alle **60 s** neu, auch ohne Änderung (eine verlorene oder zu früh gekommene Antwort von HA hält den Handshake so nicht auf; 4.5). Wer den Status zusammenbaut
und woher jedes Feld stammt (einschließlich der Abbildung von `leser`), steht in
`core-interface.md`, Abschnitt 12.

| Feld | Typ | Bedeutung |
|---|---|---|
| `v` | int | `1` |
| `ts` | string | Zeitpunkt der Nachricht (Wanduhr der Box) |
| `zustand` | string | Zustand der Wiedergabe-Sitzung: `leer`, `spielt`, `pausiert`, `beendet`, `gehalten`, `unbekannt`; während des Herunterfahrens `herunterfahren`. **(Lücke ohne Netz, 09.12.)** `beendet` mit `still` (Grund `luecke`) ist das stille Warten: Die Box wartet am fehlenden Teil, ohne zu holen |
| `lernmodus` | bool | Lernmodus aktiv |
| `serie` | object oder `null` | aktuelle Serie `{"id": …, "name": …}`; `null`, wenn keine |
| `folge` (optional) | object | aktuelle Folge `{"name": <Name der Folge>, "track": <int ab 0>}` (Entscheidung F, 05.11.); fehlt oder `null`, wenn keine Folge gewählt ist. Optionales Feld, `v` bleibt `1`. **(Schneller Start, 07.12.)** Bei einer Folge aus den Stücken einer Box-Kopie ist `track` die Nummer des **Stücks** (ab 0); `name` bleibt der Name der Folge (des Originals). HA zeigt den Track bei Einzeldateien nicht an |
| `akku_prozent` | int 0–100 oder `null` | `null`, wenn unbekannt (z. B. am Mac ohne Simulation) |
| `lader` | bool oder `null` | Strom am Eingang der Box, aus jeder Quelle (Netzteil, Sockel, Kabel, Powerbank; Ein/Aus, 10.11.); `null`, solange keine Quelle einen Wert geliefert hat |
| `netz` | string | `home`, `hotspot` oder `offline` |
| `sync` | object | `{"zustand": "idle"\|"laeuft"\|"fehler", "letzter_ende": <Zeitstempel oder null>, "ergebnis": "ok"\|"abgebrochen"\|"wartet_bestaetigung"\|null, "grund": <Text oder null>, "neu": <int>, "prozent": <int 0–100>}`. **`prozent` (optional, seit 02.12., B7):** Fortschritt des laufenden Syncs in Prozent: mit Auswahl je Box der Anteil der übertragenen an den geplanten Bytes des Laufs, sonst der Gesamtfortschritt laut rsync (B10, Tobias 03.12.). Das Feld steht nur bei `zustand` = `laeuft`, und auch dann erst, wenn die Box die erste Zahl hat; sonst fehlt es oder ist `null`. **Drosselung:** Die Box schickt einen neuen Status wegen `prozent` erst, wenn die Zahl um mindestens 5 Prozentpunkte von der zuletzt gemeldeten abweicht **und** seit dieser Meldung mindestens 30 s vergangen sind, also zum späteren der beiden Zeitpunkte. Die erste Zahl eines Laufs geht ohne Wartezeit hinaus (es gilt der Mindestabstand des Status von 5 s). Ohne `prozent` zeigt die Oberfläche nur „Sync läuft“. Optionales Feld, `v` bleibt `1` |
| `speicher_frei_mb` | int | freier Platz auf dem Medien-Dateisystem in MB |
| `speicher_gesamt_mb` (optional, seit 01.12.) | int | Größe des Medien-Dateisystems in MB. Fehlt bei einer Box ohne Auswahl je Box |
| `version` | string | Version des Dienstes (**seit 10.12.:** aus der Datei `VERSION` des laufenden Standes, `data-model.md`, Abschnitt 6; ohne sie `0.0.0`; vorher `manifest.json`) |
| `commit` (optional, seit 10.12., Update) | string oder `null` | Git-Commit des laufenden Standes (40 Zeichen `0-9a-f`) aus der Datei `VERSION`; `null` oder fehlt, wenn es keine `VERSION` gibt (Mac, Simulation). Eine ältere HA ignoriert das Feld |
| `firmware` | string oder `null` | `fw` des Lesers aus dem `HELLO`, `null` ohne Verbindung |
| `protokoll` | int | Hauptversion des Leser-Protokolls, die der Dienst spricht |
| `leser` | string | Prüfpunkt Leser: `ok`, `fehler`, `getrennt`, `simulation` |
| `letzter_fehler` | object oder `null` | `{"zeit": <Zeitstempel>, "text": <Text>}` |
| `zeitquelle` | string | `system`, `rtc`, `ntp` oder `unbekannt` |
| `zeit_ok` | bool | Uhrzeit vertrauenswürdig (sonst gelten Leise-Zeiten vorsichtig, siehe Design) |
| `konfig` | object | die gespeicherte Konfiguration `{"revision": <int>, "liste_id": <string>}`; `{"revision": 0, "liste_id": ""}`, wenn keine |
| `update` | object | `{"zustand": "ok"\|"laeuft"\|"testing"\|"zurueck"\|"failed", "version": <string>, "grund": <Text oder null>}` plus die optionalen Felder `ziel` und `rueckfall` (10.12., Update; Bedeutung unter der Tabelle). `laeuft` und `zurueck` sind seit 10.12. neu (Zustände: `data-model.md`, Abschnitt 7). **`version`** ist die **laufende** Version (bei `laeuft` die alte, bei `testing` die neue). **`grund`** ist bei `failed` ein kurzer deutscher Klartext, sonst `null` |
| `box_faehig` (optional, seit 16.11.) | Liste von string | Fähigkeiten der Box-Software für diesen Vertrag; ab Stufe B `["gehoert"]`; **(Schneller Start, 07.12.)** dazu `"boxkopie"` (P41: die Box meldet es **immer**, unabhängig von „Gehört“; die Werte von „Gehört“ wie bisher): die Box kann Folgen aus Box-Kopien (`.box/`, `data-model.md`, Abschnitt 5) holen und spielen. **Einziger Weg**, diese Fähigkeit zu erkennen: HA prüft **keine** Versionsnummer der Box. HA baut Box-Kopien und sendet `kopien` erst, wenn **mindestens eine** Box `boxkopie` meldet (Sperre je Box, nicht für alle). **(Start mit Polster, 09.12.)** dazu `"boxkopie_tracks"`: die Box kann auch **Ordner-Folgen** aus Box-Kopien holen und spielen (`.box/<Ordnername>/`, `docs/designs/start-polster.md`, 6.6). HA nimmt eine Ordner-Folge nur dann in `kopien` auf, wenn **mindestens eine** Box `boxkopie_tracks` meldet; das gilt nur fürs Neu-Anlegen, nie fürs Entfernen (P21). Einspielen: Box zuerst, dann HA. Fehlt bei einer Box ohne diese Software (ohne Stufe B und ohne Box-Kopien). **Nicht zu verwechseln** mit `hello.faehigkeiten` (die sagt das HA-Backend der Seite zu, `ha-websocket-v1.md`). Empfänger ignorieren unbekannte Werte (8) |
| `gehoert_wartet` (optional, seit 16.11.) | bool | `true` ab jedem Verbinden und bei jedem `homeassistant/status` `online`, bis eine Quittung von HA (3.7) eingetroffen ist; solange sendet die Box kein `gespielt` (4.5). Fehlt bei einer Box ohne Stufe B |
| `auswahl` (optional, seit 01.12.) | object oder `null` | Stand der Umsetzung der Auswahl (3.9), siehe unter der Tabelle. `null` nur, wenn nie eine Auswahl umgesetzt wurde. Fehlt bei einer Box ohne Auswahl je Box |
| `gehoert_verworfen` (optional, seit 16.11.) | int ≥ 0 | Gesamtzahl der gespielten Sitzungen, die die Box beim Überlauf ihres Puffers (500 Zeilen) verworfen hat (`data-model.md`, 1.6); wächst nur, geht mit dem Verlust der Puffer-Datei auf 0 zurück |
| `ladeschutz` (optional, seit 02.12., Ladeschutz) | object | Echo des gültigen Solls und seiner Auswertung (Design 4.4): `soll` (`an`, `aus` oder `aus_bis`); `bis` (immer vorhanden; ganze Zahl, Unix-Sekunden, nur bei `aus_bis` vor dem Ablauf; sonst `null`, auch nach dem Ablauf und bei `an`/`aus`, damit der Vergleich in HA mit dem Soll `an` passt; PL, 02.12.); `abgelaufen` (bool; `true`, wenn `bis` erreicht ist, dann meldet die Box `soll` `an`); `an` (bool, ausgewertetes Soll nach 3.10 und der Notregel); `ist` (bool oder `null`, Meldung des PiSugar; `null` = unbekannt, am Mac oder bei der Notbremse); `notregel` (bool, `true`, solange die Notregel den Schutz aussetzt, Design 4.6). Alte Boxen senden das Feld nicht |
| `laedt` (optional, seit 02.12., Ladeschutz) | bool oder `null` | Schätzung, ob der Akku gerade wirklich Strom bekommt (Design 4.5; der PiSugar meldet das nicht). `true` = lädt (Median der letzten 3 min mindestens 3 Punkte über dem von vor 15 min); `false` = lädt nicht (0 oder weniger; an der Grenze: Schutz an und Median mindestens 77 %, oder Schutz aus und Median mindestens 97 %); dazwischen bleibt der vorige Wert. `null` = kein Strom am Eingang oder noch keine 15 min Verlauf am Strom. Alte Boxen senden das Feld nicht |
| `still` (optional, Ohne Überraschung, 04.12.) | object oder fehlt | Liegt ein Tobie still, ein Objekt `{"grund": …, "serie_id": …, "folge": …}`. `grund` ist `ohne_zuordnung` (Kennung gelesen, keine Zuordnung), `gesperrt` (Kennung nicht lesbar) oder `fehlt` (Zuordnung da, Hörspiel nicht auf der Box, Holen läuft nicht). `serie_id` und `folge` gibt es nur bei `fehlt`; `folge` ist bei einem Ziel `serie` `null`. Fehlt das Feld oder ist es `null`, liegt kein Tobie still. **(Lücke ohne Netz, 09.12.)** `grund` kann auch `luecke` sein: Ein Tobie liegt, dem Hörspiel fehlt ein Teil (der Track oder bei einem Serien-Tobie die nächste Folge), und die Box wartet ohne Holen. Bei `luecke` gibt es weder `serie_id` noch `folge`; den Namen der Serie liefert `status.serie`. Additiv: Ältere HA ignoriert das Feld. HA sucht den Seriennamen in der eigenen Bibliothek |
| `folge_fertig` (optional, Folge fertig, 10.12.) | bool | `true`, wenn die Sitzung nach einer fertig gespielten Folge ohne Tobie in `pausiert` steht (Tobie nach dem Folgenende abgehoben). Nur bei `zustand` = `pausiert` und `figur_liegt` = `false` wahr; sonst `false`. Die Box sendet das Feld wie `figur_liegt`, sobald ein Zustand der Sitzung vorliegt. Der Sensor `zustand` der Discovery (6.2) zeigt weiter den rohen Wert `pausiert`. Ältere HA ignoriert das Feld. Quelle: `core-interface.md`, 12.1 |
| `figur_liegt` (optional, Lücke ohne Netz, 09.12.) | bool | `true`, wenn ein Tobie auf der Box liegt, sonst `false`. Die Box sendet das Feld, sobald ein Zustand der Sitzung vorliegt; davor fehlt es. Bei unbekannter oder gesperrter Karte `true`. Eine unterbrochene Leser-Verbindung gilt als liegend. Ältere HA ignoriert das Feld. Die Abbildung steht in `core-interface.md`, 12.1 |

**Update-Felder (10.12., Box-Update).** `update.ziel` (optional): bei `laeuft`, `testing` und `zurueck` die Zielversion `X.Y.Z`; bei `failed` die Version, die gescheitert ist (HA merkt sie sich nur, wenn `rueckfall` = `true` ist, `ha-websocket-v1.md`, 3.7; (11.12., B-208, Tobias: „Ja, nur Rückfall sperrt“)); sonst `null` oder fehlt. `update.rueckfall` (optional, bool): `true`, wenn der Zustand `failed` aus einem Rückfall kommt (der neue Stand war schon umgelegt und die Box ging auf `vorher` zurück); `false` bei `failed` **vor** dem Umlegen (nichts umgelegt); sonst fehlt es. Daraus macht HA die Texte „Update nicht möglich: <Grund>“ und „Zurück auf <version>: <Grund>“ (`docs/designs/box-update.md`, 6). Die Box meldet jede Änderung von `update` wie bisher mit dem `status` (kein neues Thema); der Wächter schreibt `update.json` auch ohne laufenden Dienst, der Dienst liest sie beim Start und bei jedem Wechsel nach (`core-interface.md`, 12.1).

**Beispiel (Lücke ohne Netz, 09.12.)**, nur die betroffenen Felder: Ein Tobie liegt, der Teil der Folge fehlt, die Box wartet ohne Holen.

```json
{"zustand": "beendet", "figur_liegt": true, "still": {"grund": "luecke"}}
```

**`auswahl` (seit 01.12.).** Der Status ist retained und wird bei jeder Änderung gesendet; das Objekt bleibt deshalb klein (höchstens 64 KiB je Nachricht, Abschnitt 1). Aufbau:

```json
{
  "revision": 1764547200,
  "auswahl_id": "9c1f…",
  "genommen": 120,
  "weggelassen_anzahl": 4,
  "weggelassen_ab": 118,
  "uebersprungen": [3],
  "weggelassen_beispiele": ["…"],
  "nicht_gefunden_anzahl": 0,
  "fehlt_mb": 3100,
  "wartet": null,
  "abgelehnt": null
}
```

| Feld | Typ | Bedeutung |
|---|---|---|
| `revision` | int | Revision der Auswahl, die die Box umgesetzt hat (3.9) |
| `auswahl_id` | string | `auswahl_id` dieser Auswahl; HA und Box erkennen daran Gleichheit |
| `genommen` | int | Anzahl der Einträge, die passen und geholt bzw. behalten werden |
| `weggelassen_anzahl` | int | Anzahl der übersprungenen **und** der streng weggelassenen Einträge |
| `weggelassen_ab` | int oder `null` | Position (0-basiert, Index im Array `eintraege`) des ersten Eintrags ab der Stufe `haekchen`, der nicht passte; ab dieser Position ist alles weggelassen. `null`, wenn kein Eintrag ab `haekchen` wegfiel |
| `uebersprungen` | Liste von int | **vollständige** Liste der Positionen (0-basiert), die in den Stufen `immer` und `tobie` übersprungen wurden (höchstens so viele wie Tobies; Stufe `immer` sendet HA nicht mehr, die Box liest sie wie `tobie`, P7, Ohne Überraschung, 04.12.). HA leitet aus `uebersprungen` und `weggelassen_ab` ab, welche Einträge weggelassen sind |
| `weggelassen_beispiele` | Liste von string | höchstens **20** Serien-IDs weggelassener Einträge |
| `nicht_gefunden_anzahl` | int | Anzahl der Einträge, die auf der Quelle fehlen (Grund `nicht_gefunden`; die Box löscht dafür nichts) |
| `fehlt_mb` | int | Summe der Größen der weggelassenen Einträge in MB (Platz, der zusätzlich nötig wäre, damit alles passt); übersprungene Einträge zählen mit |
| `wartet` | object oder `null` | `{"revision": <int>, "bytes": <int>, "anzahl": <int>, "grund": "auswahl" \| "rsync"}`: Die Box wartet auf die Bestätigung des Löschens (Befehl `loeschen_bestaetigen`, 3.7). Im Zustand `wartet` stehen die übrigen Felder weiter mit dem **vollen berechneten Plan** (als wäre bestätigt) |
| `abgelehnt` | object oder `null` | `{"revision": <int>, "grund": "revision_zu_niedrig" \| "liste_id_fremd"}`: die zuletzt abgelehnte Auswahl (5.4). Bei `liste_id_fremd` zeigt HA „Auswahl wartet auf passende Konfiguration“ |

Der Stand liegt auf der Box in `var/auswahl.json` (`data-model.md`, 1.6) und bleibt über Neustarts erhalten; vor dem ersten Lauf nach einem Neustart meldet die Box den
gespeicherten Stand, nicht `null`.

Beispiel:

```json
{
  "v": 1,
  "ts": "2026-11-05T09:30:00Z",
  "zustand": "spielt",
  "lernmodus": false,
  "serie": { "id": "3f9a1c07b2d4", "name": "Der kleine Rabe" },
  "folge": { "name": "folge-02.mp3", "track": 0 },
  "akku_prozent": 76,
  "lader": false,
  "netz": "hotspot",
  "sync": {
    "zustand": "idle",
    "letzter_ende": "2026-11-05T07:00:12Z",
    "ergebnis": "ok",
    "grund": null,
    "neu": 3
  },
  "speicher_frei_mb": 5120,
  "speicher_gesamt_mb": 59000,
  "version": "1.2.0",
  "firmware": "1.0.0",
  "protokoll": 1,
  "leser": "ok",
  "letzter_fehler": null,
  "zeitquelle": "ntp",
  "zeit_ok": true,
  "konfig": { "revision": 17, "liste_id": "a3f9c1e07b2d4856" },
  "update": { "zustand": "ok", "version": "1.2.0", "grund": null },
  "commit": "b7827b2c1d4e5f60718293a4b5c6d7e8f9012345",
  "box_faehig": ["gehoert", "boxkopie"],
  "gehoert_wartet": false,
  "gehoert_verworfen": 0,
  "ladeschutz": { "soll": "an", "bis": null, "abgelaufen": false, "an": true, "ist": true, "notregel": false },
  "laedt": null,
  "auswahl": {
    "revision": 1764547200,
    "auswahl_id": "9c1f0a7e",
    "genommen": 120,
    "weggelassen_anzahl": 0,
    "weggelassen_ab": null,
    "uebersprungen": [],
    "weggelassen_beispiele": [],
    "nicht_gefunden_anzahl": 0,
    "fehlt_mb": 0,
    "wartet": null,
    "abgelehnt": null
  }
}
```

Während eines laufenden Syncs (seit 02.12., B7) trägt `sync` zusätzlich `prozent`:

```json
"sync": { "zustand": "laeuft", "letzter_ende": "2026-11-05T07:00:12Z", "ergebnis": "ok", "grund": null, "neu": 3, "prozent": 44 }
```

### 3.4 `tobibox/<box>/event` (nicht retained)

Einmalige Meldungen ohne Bestätigung.

| Feld | Typ | Bedeutung |
|---|---|---|
| `v` | int | `1` |
| `id` | string | zufällige Kennung der Meldung (UUID); HA wertet doppelte `id` einmal aus |
| `ts` | string | Zeitpunkt |
| `art` | string | `liste_abgelehnt`, `fehler`, `befehl_abgelehnt`, (seit 16.11.) `gespielt` oder (seit 01.12.) `auswahl_abgelehnt` |
| `daten` | object | je nach `art` |

`daten` je Art:

| `art` | Felder in `daten` |
|---|---|
| `liste_abgelehnt` | `liste_id`, `revision` (der abgelehnten Liste), `gespeichert_liste_id`, `gespeichert_revision` (was die Box hat), `grund` ∈ `revision_zu_niedrig`, `schema_ungueltig`, `schema_zu_neu` |
| `fehler` | `baustein` (string), `code` (string), `text` (string). Beispiel: der Update-Rückfall (Zustand `zurueck`, danach `failed`) meldet `baustein="update"`, `code="rueckfall"`, `text=<Grund>`. **(11.12.)** Weiterer Code des Dienstes: `baustein="update"`, `code="wachter_ausgefallen"` (Notbremse: der Wächter hat `update.json` in `testing` 15 min, in `laeuft` 20 min nicht geändert; die Sperren sind aufgehoben; einmal je Stufe; `text`: „Der Update-Wächter antwortet nicht; die Sperren des Updates sind aufgehoben.“). Codes der Box (09.11., Rev. 3.17): `baustein="kopfhoerer"`, `code="kopfhoerer_unlesbar"` (der Schaltkontakt der Buchse ist nicht lesbar; bis er es wieder ist, gilt die Kopfhörer-Grenze; einmal je Störung) und `baustein="power"`, `code="herunterfahren_fehlgeschlagen"` (das Abschalt-Kommando hat nicht gewirkt; die Box läuft weiter, `text` nennt den Grund). Weitere Codes: `v_unbekannt`, `befehl_unbekannt` (`ha`). (Ladeschutz, 02.12.) `baustein="power"`, `code="akku_faellt_am_strom"` (Design 4.6): Der Akku ist unter 30 % am Strom; die Box meldet es einmal je Auslösen der Notregel: `ha` meldet bei jedem Wechsel von `status().notregel` von `false` auf `true` (PL, 02.12.); `text` ist ein kurzer Klartext. |
| `befehl_abgelehnt` | `befehl` ∈ `lernen`, `sync`, `update` (seit 01.12. auch `loeschen_bestaetigen`, nur mit `grund` `zeit_unsicher`), `befehl_id`, `grund` ∈ `bedingung`, `zeit_unsicher`, optional `detail` (Texte für `detail` im Abschnitt darunter; 09.11., AP 4.8) |
| `gespielt` (seit 16.11.) | `boot_id`, `gesendet_boot_s`, `sitzungen` (Liste, 1 bis 20; Aufbau und Grenzen in der Tabelle unter „`gespielt`“ weiter unten) |
| `auswahl_abgelehnt` (seit 01.12.) | `revision` (der abgelehnten Auswahl), `grund` ∈ `revision_zu_niedrig`, `liste_id_fremd` (Regel in 5.4), `text` (kurzer deutscher Klartext, zum Beispiel „Die Auswahl wurde abgelehnt: Revision zu niedrig.“). `revision` und `grund` schreibt die Box auch in `status.auswahl.abgelehnt` (3.3) |

Beispiel:

```json
{
  "v": 1,
  "id": "0c9b7d52-61a8-4f07-b3e4-2d8f1a6c9e10",
  "ts": "2026-11-05T09:40:00Z",
  "art": "liste_abgelehnt",
  "daten": {
    "liste_id": "a3f9c1e07b2d4856",
    "revision": 12,
    "gespeichert_liste_id": "a3f9c1e07b2d4856",
    "gespeichert_revision": 17,
    "grund": "revision_zu_niedrig"
  }
}
```

**`gespielt` (seit 16.11., Stufe B).** Die Box meldet, was sie gespielt hat: eine **Sitzung** ist das zusammenhängende Hören **einer Folge**
(Pausen bis 30 Minuten gehören dazu; die Grenzen stehen im Abschnitt 4.5, Tabelle „`ende`“). Eine Nachricht trägt 1 bis 20 Sitzungen. Die Kennung des
Tobies steht nie darin (Frage 9). Je Nachricht ist `id` neu; eindeutig ist die **Sitzung** (`sitzung`, UUID), nicht die `id` der Hülle: HA dedupliziert über
(Quelle, `sitzung`), nicht über `id` (der Empfänger darf dieselbe Sitzung in mehreren Nachrichten sehen: Wiederholung, Zwischenstand und Abschluss).
`daten`:

| Feld | Pflicht | Typ, Grenze | Bedeutung |
|---|---|---|---|
| `boot_id` | ja | string, 1 bis 64 Zeichen | Gerätestart **beim Senden** (`data-model.md`, 1.6, `lauf.json`); Ist die Kennung des Geräts nicht lesbar, erzeugt die Box eine zufällige je Dienststart |
| `gesendet_boot_s` | ja | int ≥ 0 | Monotonsekunden beim Senden (Uhr der Box seit dem Start des Geräts) |
| `sitzungen` | ja | Liste, 1 bis 20 Einträge | die Sitzungen; je Eintrag die Felder unten |
| ↳ `sitzung` | ja | string, UUID | eindeutig; gleich für Zwischenstände und Abschluss derselben Sitzung |
| ↳ `serie` | ja | string, 1 bis 64 Zeichen | Serien-ID |
| ↳ `folge` | ja | string, 1 bis 255 Bytes (UTF-8) | Name der Folge (wie in `resume.json`, `data-model.md`, 1.1) |
| ↳ `folge_dauer_s` | nein | int > 0 oder `null` | Länge der Folge, wenn der Box bekannt; HA nimmt bei Bedarf den Wert aus der Medieninfo (`data-model.md`, 12) |
| ↳ `beginn` | ja | Zeitstempel (UTC, `Z`) | Wanduhr der Box beim Beginn der Sitzung |
| ↳ `zeit_ok` | ja | bool | die Wanduhr war beim Beginn vertrauenswürdig (3.3) |
| ↳ `boot_id` | ja | string, 1 bis 64 Zeichen | Gerätestart **der Sitzung** (kann von der `boot_id` der Nachricht abweichen: Zeilen aus früheren Starts) |
| ↳ `beginn_boot_s` | ja | int ≥ 0 | Monotonsekunden beim Beginn |
| ↳ `ende_boot_s` | ja | int ≥ `beginn_boot_s` | Monotonsekunden der **letzten gespielten Sekunde** |
| ↳ `gehoert_s` | ja | int ≥ 1, ≤ `ende_boot_s` − `beginn_boot_s` + 2 | Hörzeit: Summe der Inhaltszeit aus dem Fortschritt der Position (Zählregel, `ha-websocket-v1.md`, 15.1). Eine Sitzung mit Hörzeit 0 wird nie gemeldet |
| ↳ `ende` | ja | `ende_der_folge`, `wechsel`, `pause`, `herunterfahren`, `dienst_ende`, `abbruch`, `teilweise` | wie die Sitzung endete (Tabelle in 4.5); `teilweise` = Zwischenstand einer laufenden Sitzung |
| ↳ `grund` | nein | string, höchstens 32 Zeichen | nur bei `pause`: der letzte Pausegrund der Box. Übliche Werte sind die Pausegründe der Box (`abgehoben`, `knopf`, `folgenende`, `stumm`, `gute_nacht`, `leser_unbekannt`, `fehler`); unbekannte Werte sind erlaubt, HA nimmt sie als Text |

HA prüft jede Sitzung einzeln: ein Pflichtfeld fehlt, ein Typ oder eine Grenze passt nicht oder `ende` ist unbekannt → die Sitzung gilt als **ungültig**
(Eintrag im HA-Protokoll, nicht gespeichert, **trotzdem quittiert**, damit die Box sie nicht ewig wiederholt). Ein zu großes `gehoert_s` ist nicht
ungültig, sondern wird auf die Schranke (`ende_boot_s − beginn_boot_s + 2`) gekappt (Eintrag im HA-Protokoll). Doppelte Sitzungen in einer Nachricht zählen einmal.

Beispiel (eine Sitzung, am Ende der Folge beendet):

```json
{
  "v": 1,
  "id": "9b2f4a77-3c1e-4d90-8e65-a4f7c20b1d38",
  "ts": "2026-11-16T18:36:02Z",
  "art": "gespielt",
  "daten": {
    "boot_id": "7c1f9a52-0d3e-4b86-a1c4-5e92d0b8f317",
    "gesendet_boot_s": 51915,
    "sitzungen": [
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
}
```

Abgelaufene Befehle (`jetzt > erzeugt + ttl_s`) erzeugen **keine** Meldung, nur
einen Protokolleintrag auf der Box (Design: „ignorieren, protokollieren“).

**HA nimmt `gespielt` vor der Liste der Meldungen ab** (`box_ereignisse`, `ha-websocket-v1.md`, Befehl 21): Eine gespielte Sitzung erscheint nie in
`boxen/list.ereignisse`. Die Meldungen `liste_abgelehnt`, `auswahl_abgelehnt` (seit 01.12.), `fehler` mit `code` `v_unbekannt` oder
`befehl_unbekannt` und `befehl_abgelehnt` veröffentlicht das Modul `ha` der Box;
`liste_abgelehnt`, `auswahl_abgelehnt` und die beiden `fehler` entstehen dort selbst (Revisionsregel, Nachrichtenversion und
Befehlsname liegen außerhalb des Kerns), `befehl_abgelehnt` kommt als Befehl
`EreignisSenden` aus dem Kern (`core-interface.md`, Abschnitt 9, Punkt 9).

**HA zeigt den Grund an.** Die Integration macht aus jedem `befehl_abgelehnt`
eine Benachrichtigung im Klartext. Bei `grund="zeit_unsicher"`: „Die Box <name>
hat <Befehl> abgelehnt: ihre Uhr ist nicht vertrauenswürdig (Zeitquelle:
<zeitquelle>). Lernmodus, Sync und Update gehen wieder, sobald die Box die
Uhrzeit sicher kennt.“ Bei `grund="bedingung"`: der Text aus `detail`. Der
Sensor „Zeitquelle“ (6.2) zeigt dazu `zeit_ok`.

Beispiele für `detail` (09.11., AP 4.8; heute nur bei `befehl` = `update`, Bedingungen in `core-interface.md`, Abschnitt 9, Punkt 9): „Die Box ist nicht im Heimnetz.“, „Die Box hängt nicht am Lader.“, „Es läuft gerade ein Hörspiel.“, „Es läuft gerade ein Sync.“, „Es läuft schon ein Update.“ Es wird die erste nicht erfüllte Bedingung genannt. **(Update, 10.12.)** Der bisherige Text „Update kommt mit Stufe 3b.“ (B16) **entfällt**; ein `update`-Befehl, der alle Bedingungen erfüllt, wird ausgeführt. **Neu**, in dieser Reihenfolge nach den fünf bisherigen: „Die Box hat zu wenig freien Platz für das Update.“ (weniger als der gemessene Bedarf eines Standes plus 100 MB), „Diese Version ist nicht neuer als die laufende.“ (kein Downgrade), „Diese Version ist schon einmal fehlgeschlagen.“ (`update.json`, `fehlgeschlagen`; seit 11.12. nur nach einem Rückfall, B-208), „Version oder Commit des Befehls sind ungültig.“ (`daten.version` oder `daten.commit` fehlt oder verletzt die Form, 3.7). Die Bedingung **System-Revision** prüft erst `update.sh` nach dem Klon; sie führt nicht zu `befehl_abgelehnt`, sondern zu `update.zustand` `failed` mit `grund` „Dieser Stand braucht einmal Handarbeit am Pi.“

### 3.5 `tobibox/<box>/unknown/<uid>` (retained)

Eine unbekannte oder gelernte Kennung, die HA noch nicht bestätigt hat. Die Box
veröffentlicht sie **dauerhaft (retained)** auf einem eigenen Thema je Kennung.
Dieselbe Kennung überschreibt die vorige Nachricht (neue Zählung).

| Feld | Typ | Bedeutung |
|---|---|---|
| `v` | int | `1` |
| `uid` | string | Kennung, gleich dem Themenende |
| `art` | string | `unbekannt` oder `gelernt` |
| `zuerst` | string | Zeitstempel der ersten Meldung |
| `zuletzt` | string | Zeitstempel der letzten Meldung, ISO 8601 mit Millisekunden (`2026-11-05T09:12:03.412Z`) |
| `anzahl` | int | wie oft die Kennung gemeldet wurde |
| `zeit_ok` | bool | war die Uhrzeit bei der letzten Meldung vertrauenswürdig |
| `befehl_id` | string oder `null` | bei `gelernt` die ID des Lernbefehls |

Beispiel:

```json
{
  "v": 1,
  "uid": "e0040312345678ab",
  "art": "gelernt",
  "zuerst": "2026-11-05T09:12:03Z",
  "zuletzt": "2026-11-05T09:12:03.412Z",
  "anzahl": 1,
  "zeit_ok": true,
  "befehl_id": "6f1c0a7e-3b52-4d1a-9c58-0e2b7a41d9f3"
}
```

Der Inhalt entspricht dem Eintrag in `unknown.json` (`data-model.md`). Ein Tobie, den **beide** Boxen melden, erscheint in HA als **ein** Eintrag
(Schlüssel = Kennung).

**Leere Nachricht:** Löscht die Box die dauerhafte Nachricht (leere Nutzlast,
retained, siehe 4.1), kommt diese leere Nachricht auch bei der HA-Integration an,
die das Thema abonniert hat. Die Integration **ignoriert jede leere Nutzlast** auf
`…/unknown/<uid>`; sie ist keine Meldung und löst weder eine Aufnahme noch eine
Bestätigung aus.

### 3.6 `tobibox/<box>/unknown/<uid>/ack` (nicht retained)

Die Bestätigung von HA. Erst sie lässt die Box den Eintrag löschen. Der PUBACK
des Brokers bestätigt nichts (HA kann gerade neu starten).

| Feld | Typ | Bedeutung |
|---|---|---|
| `v` | int | `1` |
| `ts` | string | Zeitpunkt |
| `zuletzt` | string | `zuletzt` der Meldung, die HA bestätigt (aus der Nachricht auf `…/unknown/<uid>`, **unverändert** zurückgegeben, mit Millisekunden) |
| `art` | string | `art` dieser Meldung (`unbekannt` oder `gelernt`) |
| `grund` | string | `neu` (HA hat den Tobie als „neuer Tobie“ aufgenommen), `bekannt` (die Kennung war schon aufgenommen, z. B. von der anderen Box), `zugeordnet` (Lernmodus: HA hat die Zuordnung geschrieben), `abgelehnt` (HA nimmt sie nicht an, z. B. Lernbefehl abgelaufen) |

Die Box löscht den Eintrag **nur, wenn `zuletzt` und `art` mit dem aktuellen
Eintrag übereinstimmen**, dann bei **jedem** `grund`; unbekannte Gründe werden
protokolliert und wirken wie `bekannt`. Passt eine Bestätigung nicht (sie gehört
zu einer älteren Fassung, die inzwischen überschrieben wurde), tut die Box
nichts außer einem Protokolleintrag (`ack_veraltet`); der neuere Eintrag und
seine dauerhafte Nachricht bleiben stehen, und HA bestätigt sie selbst. Ein
`ack` ohne `zuletzt` (Version 1 verlangt es) wird wie eine unpassende
Bestätigung behandelt. Das Thema ist **nicht** retained, weil eine dauerhafte
Bestätigung eine spätere neue Meldung derselben Kennung sofort „bestätigen“
würde.

Beispiel:

```json
{ "v": 1, "ts": "2026-11-05T09:12:05Z", "zuletzt": "2026-11-05T09:12:03.412Z", "art": "gelernt", "grund": "zugeordnet" }
```

### 3.7 `tobibox/<box>/cmd` (nicht retained)

Befehle an genau eine Box. Sie sind **nicht dauerhaft** und tragen eine
Ablaufzeit.

| Feld | Typ | Bedeutung |
|---|---|---|
| `v` | int | `1` |
| `id` | string | zufällige Kennung des Befehls (UUID) |
| `befehl` | string | `lernen`, `lernen_abbrechen`, `sync`, `update`, (seit 16.11.) `gehoert_quittung`, (seit 01.12.) `loeschen_bestaetigen` |
| `erzeugt` | string | Zeitpunkt, an dem HA den Befehl erzeugt hat (Wanduhr von HA) |
| `ttl_s` | int 1–3600 | Lebensdauer in Sekunden |
| `daten` | object | `{}`; bei `update` `{"version": "<MAJOR.MINOR.PATCH>", "commit": "<40 Zeichen 0-9a-f>"}` (seit 10.12.; **seit 11.12.** `version` je Teil `0` oder `1`–`9` mit bis zu 3 weiteren Ziffern, also **ohne führende Nullen**, als Ausdruck `(0\|[1-9][0-9]{0,3})`; HA und Box prüfen gleich; `commit` ist Pflicht, fehlt er oder ist die Form verletzt, lehnt die Box mit `befehl_abgelehnt`, `grund="bedingung"`, `detail` „Version oder Commit des Befehls sind ungültig.“ ab); bei `gehoert_quittung` `{"sitzungen": [<UUID>…]}`; bei `loeschen_bestaetigen` `{"revision": <int>, "bytes": <int>, "anzahl": <int>}` |

Gültigkeit: Das Modul `ha` der Box berechnet `gueltig_bis = erzeugt + ttl_s` und
gibt es mit dem Ereignis an den Kern; **der Kern** (`learn`, `idle`) prüft mit
`jetzt.wall` und `jetzt.zeit_ok` (Zuständigkeit je Prüfung: `core-interface.md`,
Abschnitt 9, Punkt 9). Er führt den Befehl nur aus, wenn `jetzt.wall ≤ gueltig_bis`
**und** die Uhr vertrauenswürdig ist (`zeit_ok`). Sonst wird er nicht ausgeführt
(abgelaufen: nur Protokoll; Uhr unsicher: zusätzlich `event` mit
`befehl_abgelehnt`, Grund `zeit_unsicher`). Ausnahme `lernen_abbrechen`: Er hat
eine Ablaufzeit, wird aber auch bei unsicherer Uhr ausgeführt (die Ablaufzeit
wird dann nicht geprüft), wird nie mit `befehl_abgelehnt` beantwortet und ist im
Zustand „Lernmodus aus“ wirkungslos.
Voreinstellungen der Integration: `lernen` 60 s, `lernen_abbrechen` 30 s,
`sync` 300 s, `update` 300 s, `gehoert_quittung` 3600 s, `loeschen_bestaetigen` 120 s (seit 01.12.).

Hat ein Befehl bei Ankunft die Ablaufzeit nicht erreicht, aber die Box war
offline (dauerhafte Sitzung stellt Nachrichten später zu), sorgt die
Ablaufzeit dafür, dass er verfällt. Doppelte Zustellung wird über `id`
erkannt (die Box merkt sich die letzten 50 `id`).

| `befehl` | Wirkung auf der Box |
|---|---|
| `lernen` | Ereignis `HaLernmodus`: Lernmodus beginnt, die Box misst die Frist von 2 min selbst |
| `lernen_abbrechen` | Ereignis `HaLernmodusAbbruch` |
| `sync` | Ereignis `HaSyncAnstossen` |
| `update` | Ereignis `HaUpdateAnstossen` mit `daten.version` und (seit 10.12.) `daten.commit` |
| `gehoert_quittung` (seit 16.11.) | **Sonderregel:** Das Modul `ha` der Box behandelt ihn **selbst**, der Kern bekommt ihn nicht. Er ist ein Befehl wie die anderen (Hülle `v`, `id`, `befehl`, `erzeugt`, `ttl_s` 3600), aber `ha` prüft dafür **weder die Ablaufzeit noch `zeit_ok`** (die Quittung muss auch bei unsicherer Uhr und nach langer Offline-Zeit wirken), führt ihn **idempotent** aus und nimmt ihn **nicht** in die 50 gemerkten `id` auf. `daten.sitzungen`: Liste von UUIDs, 0 bis 100. Die Box löscht aus ihrem Puffer **genau** die Zeilen mit diesen `sitzung`s (`data-model.md`, 1.6), unbekannte UUIDs ignoriert sie. Eine Liste mit 0 Einträgen ist der Handshake (4.5). Kein `befehl_abgelehnt`, nie |
| `loeschen_bestaetigen` (seit 01.12.) | Die Box wartet auf die Bestätigung, ein Plan zu löschen (`status.auswahl.wartet`, 3.3), und HA bestätigt ihn (`ha-websocket-v1.md`, Befehl 68). `daten`: `revision` (der Auswahl), `bytes` und `anzahl` des **wartenden** Plans; `anzahl` = Zahl der Ordner bzw. Folgen-Ziele der Löschliste. `ttl_s` ist **120**. Ablaufzeit und `zeit_ok` gelten wie bei den anderen Befehlen (bei unsicherer Uhr `zeit_unsicher`, oben). Die Box nimmt ihn **nur an, wenn gerade ein `wartet` besteht**, sonst Fehlercode `nichts_wartet`; stimmen `revision`, `bytes` und `anzahl` nicht genau mit dem wartenden Plan überein, Fehlercode `stand_veraltet`. So trifft eine alte Zustellung nach dem Wiederverbinden keinen später gleich aussehenden Plan. Angenommen speichert die Box die Bestätigung als **Obergrenze** (`bytes` + 2 % und die Menge der Namen der zu löschenden Ordner bzw. Folgen, `data-model.md`, 1.6) und startet einen Sync (`SyncStarten("loeschen_bestaetigt")`, `core-interface.md`, Abschnitt 4); `sync_erlaubt` gilt weiter. Die Bestätigung gilt für diese Revision, bis der Plan ausgeführt ist; ändert sich die Auswahl vor der Bestätigung, verfällt das Warten. Quittung und Fehlercode laufen auf demselben Weg wie bei den übrigen Befehlen dieses Abschnitts; Ablaufzeit und `zeit_ok` prüft die Box wie bei diesen (bei unsicherer Uhr `befehl_abgelehnt` mit `zeit_unsicher`, 3.4). Kern-Ereignis: `LoeschenBestaetigen` an `app` (`core-interface.md`, 3.4) |

Beispiel:

```json
{
  "v": 1,
  "id": "6f1c0a7e-3b52-4d1a-9c58-0e2b7a41d9f3",
  "befehl": "lernen",
  "erzeugt": "2026-11-05T09:11:50Z",
  "ttl_s": 60,
  "daten": {}
}
```

Beispiel `gehoert_quittung`:

```json
{
  "v": 1,
  "id": "0e5d3b9a-7f14-4c62-9a08-6d1b2c4e8f73",
  "befehl": "gehoert_quittung",
  "erzeugt": "2026-11-16T18:36:03Z",
  "ttl_s": 3600,
  "daten": { "sitzungen": ["e3a8b1c4-52d7-4f09-b6a1-0c9d84e7f215"] }
}
```

Das Ziel für das Lernen hält HA selbst (Box, Ziel, Beginn). Das Ziel ist eine
**Serie** oder eine **einzelne Folge** (Entscheidung F, 05.11.): `typ` (`serie` oder `folge`), `serie_id`,
bei `folge` zusätzlich `folge` (Name der Folge). Die Box bekommt das Ziel nicht;
sie meldet nur die Kennung, und der Inhalt des Befehls `lernen` (`daten`) bleibt
`{}`. Welches Ziel gilt, bestimmt die **HA-Aktion „Lernmodus starten“** (3.8),
nicht die Auswahl der Box.

### 3.8 `tobibox/<box>/ui/<objekt>` (nicht retained)

Eingaben der Home-Assistant-Entitäten, die die Box per Discovery anlegt
(Abschnitt 6). Ein Knopf in HA sendet eine **feste** Nutzlast und kann deshalb
keine frische Ablaufzeit tragen; darum gehen diese Themen **nicht** an die Box,
sondern an die HA-Integration. Sie setzt die Eingabe in einen Befehl auf
`tobibox/<box>/cmd` um und trägt dabei `id`, `erzeugt` und `ttl_s` ein.

| Thema | Nutzlast | Wirkung in der Integration |
|---|---|---|
| `tobibox/<box>/ui/sync` | `PRESS` | `cmd` mit `befehl="sync"` |
| `tobibox/<box>/ui/update` | `PRESS` | `cmd` mit `befehl="update"`, `daten.version` und `daten.commit` der höchsten Git-Marke `box-vX.Y.Z` im öffentlichen Repo (seit 10.12.; vorher die neueste Version aus `releases/`). Die Integration vergleicht numerisch und sendet nichts, wenn GitHub nicht antwortet oder die Version nicht höher ist als `status.version` (`ha-websocket-v1.md`, 3.7) |
| `tobibox/<box>/ui/lernen_abbrechen` | `PRESS` | `cmd` mit `befehl="lernen_abbrechen"` |
| `tobibox/<box>/ui/lern_serie` | Anzeigename der gewählten Serie | merkt sich die Wahl als **Vorbelegung** des Felds „Serie“ der Aktion „Lernmodus starten“ (Auswahl ohne Rückmeldung, `optimistic`); setzt selbst keinen Befehl ab und legt nichts fest |
| `tobibox/<box>/ui/ladeschutz` (Ladeschutz, 02.12.) | `An`, `24 Stunden aus` oder `Aus` (die gewählte Option der Auswahl-Entität „Ladeschutz“, 6.3) | wirkt wie WebSocket-Befehl 69 `tobibox/box/ladeschutz_setzen` (`ha-websocket-v1.md`): die Integration setzt das Soll neu und veröffentlicht `tobibox/<box>/vorgaben` (3.10). Die Box schreibt dieses Thema nicht. Unbekannte Nutzlast (nicht genau `An`, `24 Stunden aus`, `Aus`): ignorieren, Warnung ins HA-Protokoll. `geaendert_von` = `null` (PL, 02.12.). |

Den Lernmodus selbst startet Tobias über die HA-Aktion „Lernmodus starten“
(Box und Ziel), nicht über einen Knopf der Box. Die Aktion trägt das Ziel
**ausdrücklich** (Entscheidung F, 05.11.): `box`, `typ` (`serie` oder `folge`), `serie_id` und bei `folge`
zusätzlich `folge`; die Auswahl `lern_serie` füllt das Feld `serie_id` nur vor.
Typ und Folge wählt Tobias immer in der Aktion. Die Auswahl enthält nur Serien, die die Box schon synchronisiert hat; die
Aktion darf jede Serie der HA-Medienverwaltung nehmen, auch eine noch nicht
synchronisierte (dann holt die Box das Ziel und spielt ab dem ersten Track; geht Holen nicht, bleibt sie still; Ohne Überraschung, 04.12.),
`data-model.md`, Abschnitt 2).

### 3.9 `tobibox/auswahl` (retained, seit 01.12.)

Die **Auswahl**: die von HA berechnete, geordnete Liste der Einträge (Serien, bei einem Folgen-Ziel einzelne Folgen), die auf die Boxen sollen. Grundlage und Regeln der
Berechnung: `docs/designs/auswahl-je-box.md` (4.5 und 5.1). QoS 1, **retained**; HA schreibt, alle Boxen lesen. Eigenes Thema und eigene Revision, nicht Teil von
`tobibox/config`: Die Revision der Konfiguration behält ihre Bedeutung „ein Mensch hat etwas geändert“. Die Auswahl wird nie exportiert und nie aus einer Datei gelesen;
HA rechnet sie bei „Aus dem Export holen“ und „Liste neu ausrollen“ neu.

Kompaktes JSON (UTF-8, ohne `ensure_ascii`):

```json
{
  "v": 1,
  "revision": 1764547200,
  "liste_id": "a3f9c1e07b2d4856",
  "auswahl_id": "9c1f0a7e5d3b4c21",
  "gekuerzt": false,
  "eintraege": [
    { "serie": "5e1a0c7d9b31", "ordner": "test-serie",    "grund": "tobie", "bytes": 734003200 },
    { "serie": "8c21d5e9a0b7", "ordner": "irgendwas",     "grund": "tobie", "bytes": 41943040,
      "folgen": ["folge-03.mp3", "folge-07.mp3"], "kopien": ["folge-03.mp3"] },
    { "serie": "7b3f2a6e8c14", "ordner": "lange-serie",   "grund": "neu",   "bytes": 2147483648 }
  ]
}
```

| Feld | Typ | Bedeutung |
|---|---|---|
| `v` | int | `1` |
| `revision` | int | **Unix-Zeit in Sekunden** der Veröffentlichung, mindestens die zuletzt veröffentlichte Revision + 1 (5.4). HA vergibt sie nur bei echter Änderung der Auswahl |
| `liste_id` | string | die Listen-ID der Konfiguration (5.1); die Box setzt eine Auswahl nur um, wenn sie der ihrer gespeicherten Konfiguration entspricht (5.4) |
| `auswahl_id` | string | Hash über Reihenfolge, Serien, Gründe, Ordner und Folgen (ohne `bytes`); Box und HA erkennen damit Gleichheit; **nur HA rechnet** den Wert, die Box vergleicht ihn (P42). **(Schneller Start, 07.12.)** `kopien` zählt mit, **nur wenn das Feld vorhanden ist** (Einträge ohne `kopien` hashen wie bisher, alte `auswahl_id` bleiben gleich) |
| `gekuerzt` | bool | `true`, wenn HA am Ende der Reihenfolge (niedrigster Vorrang) gekürzt hat, auch wenn es Namen weggelassen hat, die JSON nicht trägt (ungültiges UTF-8). Dann behandelt die Box lokale Ordner, die nicht in der Liste stehen, als Weggelassenes, nicht als Abgewähltes |
| `eintraege` | Liste | **Reihenfolge = Vorrang** (höchster zuerst) |
| ↳ `serie` | string | Serien-ID |
| ↳ `ordner` | string | relativer Ordnername auf dem NAS (kann von der ID abweichen, `data-model.md`, Abschnitt 5) |
| ↳ `grund` | string | `tobie`, `haekchen`, `alter`, `neu`. `immer` sendet HA nicht mehr; die Box liest ihn weiter wie `tobie` (Übergang P7, Ohne Überraschung, 04.12.) |
| ↳ `bytes` | int | Schätzung von HA, nur zur Anzeige; die Box rechnet mit den echten Größen aus ihrem `--list-only`-Lauf |
| ↳ `folgen` (optional) | Liste von string | nur bei einem Folgen-Ziel: die Dateinamen der Folgen, die die Box holt (plus `serie.json`) |
| ↳ `kopien` (optional, seit 07.12., Schneller Start) | Liste von string | Namen der Folgen dieses Eintrags mit fertiger, zum Original passender Box-Kopie (`.box/<folge>/`, `data-model.md`, Abschnitt 5). Auch bei ganzen Serien. **(Start mit Polster, 09.12.)** Auch Ordner-Folgen: dort ist der Folgenname der Ordnername (`.box/<Ordnername>/`); HA nimmt sie nur auf, wenn eine Box `boxkopie_tracks` meldet (3.3). **Fehlt das Feld, gibt es keine Kopien**; eine leere Liste `[]` gilt gleich wie ein fehlendes Feld (HA hängt das Feld nur an, wenn es Einträge hat) (HA hängt es nur an, wenn es Einträge hat). Prüfregel wie `folgen` (Dateinamen, keine Muster); bei einem Folgen-Ziel muss `kopien` eine Teilmenge von `folgen` sein, sonst ist der **Eintrag** ungültig (wird übersprungen und gemeldet, wie oben) |

**`bytes` und `kopien` (Schneller Start, 07.12.):** `bytes` eines Eintrags rechnet für Folgen in `kopien` mit den Stücken plus 4096 je Stück plus `stuecke.json` statt mit dem Original. **Bündeln:** Neue Folgen in `kopien` aus dem Bestandslauf führen höchstens alle 15 min zu einer neuen Revision; eine Folge, die gerade ein Tobie braucht, sofort. **Entfernen aus `kopien` wird nie gebündelt**, sondern sofort veröffentlicht; erst 10 s danach löscht HA `.box/<folge>/`. Eine Folge fällt nur aus fachlichem Grund aus `kopien` (Original veraltet oder gelöscht, Kopie weg oder kaputt, Folge oder Serie abgewählt), nie wegen einer kurz fehlenden Voraussetzung (`schneller-start.md` 4.1, 5.1).

**`ordner` und `folgen` sind Dateinamen, keine Muster.** Die Box vergleicht alle Namen unverändert (kein `casefold`, keine Normalisierung) und maskiert sie im rsync-Filter.
Ein `ordner` ist gültig, wenn er nichtleer ist, höchstens 255 Bytes hat, kein `/` und kein `\` enthält, nicht `.` oder `..` heißt, kein Steuerzeichen enthält, nicht mit `.`, `@`, `#`,
`$` oder `_` beginnt und nicht `eingang` heißt (ohne Rücksicht auf Groß/Klein); `folgen` sind Dateinamen ohne `/` und `\`.

**Größe:** höchstens **256 KiB** je Nachricht (eigene Ausnahme zu den 64 KiB, Abschnitt 1; eigene Prüfung auf der Box, getrennt von `tobibox/config`). HA misst die tatsächlich
veröffentlichten (kompakten) Bytes, kürzt am Ende der Reihenfolge und setzt `gekuerzt: true`. Die Zahl der Einträge ist durch die Bytes begrenzt, nicht durch eine feste Zahl.

**Prüfung auf der Box:** getrennt von `config` (eine eigene Funktion `parse_auswahl`; ein Fehler darin kann die Zuordnungen nicht verwerfen). Ungültige Einträge werden einzeln
übersprungen und gemeldet; sie schützen ihren lokalen Ordner vor dem Löschen. Sind **mehr als 1 %** der Einträge ungültig **und mindestens 3**, oder bleibt kein gültiger Eintrag,
ist die ganze Nachricht ungültig: Die Box verwirft sie, **überschreibt nie den gespeicherten Stand**, arbeitet mit dem gespeicherten Stand weiter und meldet `auswahl_ungueltig`
(`core-interface.md`, 3.6). Eine leere oder fehlende Nachricht ändert nichts. Eine Box, die nie eine Auswahl gesehen hat, spiegelt weiter alles (Schneller Start, P35: im Spiegelmodus schließt der Filter `.box/` **ganz** aus, die Box holt und spielt nur Originale); hat sie einmal eine umgesetzt, behält
sie deren Stand, auch wenn das Thema fehlt oder leer ist.

Die Revisionsregel steht in 5.4, die Rechte in Abschnitt 7.

### 3.10 `tobibox/<box>/vorgaben` (retained, seit 02.12., Ladeschutz)

Der gewünschte Zustand des Ladeschutzes (Soll) für **diese** Box. HA schreibt, die Box liest; QoS 1, **retained**. Grundlage: `docs/designs/akku-ladeschutz.md`, Abschnitte 3 (P3, P4), 4.2 und 4.4. Die Box merkt sich das Soll in `var/vorgaben.json` (Design P6; Schema der Datei in `data-model.md`).

Schema:

```json
{ "v": 1, "ladeschutz": { "soll": "an" | "aus" | "aus_bis", "bis": <int> } }
```

Beispiel (24 Stunden aus):

```json
{ "v": 1, "ladeschutz": { "soll": "aus_bis", "bis": 1764776400 } }
```

*   `v` ist `1`. `soll` ist `an`, `aus` oder `aus_bis`. `bis` ist eine ganze Zahl in Unix-Sekunden und nur bei `aus_bis` vorhanden. Bei `an` und `aus` wird ein vorhandenes `bis` ignoriert (PL, 02.12.).
*   **Prüfregeln:** Gültig ist nur ein JSON-Objekt mit `v` = 1 und einem `soll` aus den drei Werten. Bei `aus_bis` ist `bis` eine ganze Zahl (kein bool, keine Kommazahl; PL, 02.12.) und höchstens 48 Stunden nach der Uhr der Box. Ist die Uhr unsicher, wird diese Grenze nicht geprüft. Unbekannte Felder werden ignoriert.
*   Ungültig: Die Box verwirft die Nachricht, behält den bisherigen Stand und schreibt eine Warnung ins Protokoll. Eine leere Nutzlast ändert nichts.
*   **Auswertung** (Soll → Schutz an?):

    | `soll` | Schutz an? |
    |---|---|
    | `an` | ja |
    | `aus` | nein |
    | `aus_bis` | nein, solange die Uhr unsicher ist oder `jetzt < bis`; ja, sobald die Uhr sicher ist und `jetzt ≥ bis`. Dann meldet die Box `soll` `an` und `abgelaufen` `true` (Status, 3.3) |

*   **Keine Revision:** Das Thema hat kein `revision`-Feld und folgt nicht der Regel aus 5.2. Die Box nimmt die letzte gültige Nachricht. Grund: Retained liefert immer die letzte Nachricht; eine Revision aus der Uhr würde nach einem Uhrfehler von HA sperren (Design P4).
*   **Ohne Nachricht** gilt `an` (Design F1). Vor der ersten Verbindung gilt der Stand aus `var/vorgaben.json`. Fehlt die Datei, ist sie kaputt oder von einer neueren Version, gilt `an`; gelesen wird `var/vorgaben.json` nach `data-model.md` 1.3 und 1.5 (kaputt → `.defekt`, `.bak` versuchen, sonst Vorgabe `an`) (PL, 02.12.) (Design 4.2).
*   **Wer sendet:** die HA-Integration, nach jeder Änderung und beim Start für jede bekannte Box. Die Integration vergleicht mit dem zuletzt gesendeten Inhalt in ihrem Speicher; beim Start der Integration und beim Wiederverbinden wird immer gesendet (PL, 02.12.).

## 4. Abläufe

### 4.1 Unbekannter Tobie (CUJ 7a, 12)

1.  Die Box legt die Kennung in `unknown.json` (`art="unbekannt"`) und sagt „Diesen Tobie kenne ich noch nicht.“ (Ton `unbekannt`; einmal je Auflegen, nicht bei Neustart-Schutz, unter „stumm“ nur der Hinweiston). Danach ist sie still
    (Ohne Überraschung, 04.12.). Die Überraschungs-Serie entfällt.
2.  Sobald die Verbindung steht (sofort oder später, auch nach Tagen
    offline), veröffentlicht die Box **jeden** noch offenen Eintrag auf
    `tobibox/<box>/unknown/<uid>` (retained, QoS 1).
3.  HA nimmt die Kennung als „neuer Tobie“ auf (gleiche Kennung von beiden
    Boxen = ein Eintrag) und antwortet auf `…/ack` mit `grund` `neu` oder
    `bekannt` sowie `zuletzt` und `art` der bestätigten Meldung.
4.  Passen `zuletzt` und `art` zum aktuellen Eintrag, löscht die Box auf den `ack`
    hin zuerst die dauerhafte Nachricht (leere Nutzlast, retained, QoS 1, auf
    `tobibox/<box>/unknown/<uid>`; HA ignoriert diese leere Nachricht, 3.5), und
    nach dem PUBACK dieses Löschens den Eintrag in `unknown.json`, sofern er sich
    inzwischen nicht geändert hat (sonst bleibt er und wird erneut
    veröffentlicht). Passen sie nicht, bleibt alles stehen. Stürzt die Box
    dazwischen ab, ist die Nachricht weg und der Eintrag bleibt: Er wird beim
    nächsten Verbinden erneut veröffentlicht, HA bestätigt erneut (idempotent).
5.  Kommt der `ack` nie (HA aus), bleibt der Eintrag stehen; die dauerhafte
    Nachricht wartet im Broker, bis HA sie liest.
6.  Wählt Tobias in HA den Typ (Serie oder einzelne Folge) und das Ziel, ändert
    HA die Konfiguration (Revision + 1) (Entscheidung F, 05.11.) und veröffentlicht `tobibox/config`. Die Box übernimmt die Liste. Ist der Selbststart erlaubt (nicht „stumm“, nicht Lernmodus, nicht nach Neustart oder
    Start durch Strom), wechselt die Box auf die Serie (Kern: neues `Aufgelegt` nicht
    nötig; der Wechsel geschieht durch `KonfigGeladen`, wie im Design). Sonst setzt sie das Ziel still, und der
    Hauptknopf spielt.

### 4.2 Lernmodus (CUJ 7b)

1.  Tobias startet in HA die Aktion „Lernmodus starten“ mit Box, Typ und Ziel
    (`typ` `serie` oder `folge`, `serie_id` und bei `folge` die `folge`
    ausdrücklich in der Aktion; die Auswahl `lern_serie` füllt die Serie nur
    vor) (Entscheidung F, 05.11.). Die Integration merkt sich Box, Ziel und Beginn und sendet auf
    `tobibox/<box>/cmd` `befehl="lernen"` (`ttl_s` 60).
2.  Die Box prüft Gültigkeit und Uhr (3.7), beginnt den Lernmodus und misst
    2 min selbst.
3.  Wird in dieser Zeit ein Tobie mit Kennung aufgelegt, meldet die Box ihn als
    `art="gelernt"` mit `befehl_id` auf `tobibox/<box>/unknown/<uid>`.
4.  HA ordnet die Kennung dem Ziel aus der Aktion zu (`ziel` `serie` oder `folge`). Ist die Kennung schon
    zugeordnet, fragt HA vor dem Überschreiben nach. Lehnt HA ab (oder fragt Tobias und er verneint), gibt es
    keine neue Konfiguration; weiter mit Schritt 6.
5.  HA veröffentlicht **zuerst** die neue Konfiguration; das Ziel spielt (die Serie an ihrem
    Zeiger, die Folge von vorn oder an ihrem Zeiger).
6.  **Danach** antwortet HA auf `…/ack` mit `grund="zugeordnet"` (oder `abgelehnt`) und
    `zuletzt`/`art` der Meldung. Die Reihenfolge Konfiguration, dann `ack` (Entscheidung H, 07.11.)
    verhindert, dass der `ack` den Eintrag löscht, bevor die Box das Ziel kennt.
    **Ablauf aus Sicht der Box (Entscheidung H, 07.11.):** Von Schritt 3 bis zur Antwort
    spielt die Box **nichts**: Beim Auflegen kommt nur der Lernton (`lernen_ende`), kein
    Ton `unbekannt` (Ansage „Diesen Tobie kenne ich noch nicht.“), auch nicht bei einem schon bekannten Tobie (Ohne Überraschung, 04.12.).
    Die Box wartet bis zu **10 s** (`LERN_ANTWORT_FRIST_S`, gemessen auf der
    Box) auf HA. Es gilt, was zuerst eintrifft:
    *   Eine neue Konfiguration, die diesem Tobie ein **anderes** Ziel gibt als beim
        Auflegen (ein unbekannter Tobie: überhaupt eines) (Schritt 5): das Ziel
        startet sofort. Eine andere Konfiguration (anderer Tobie geändert, gleiches Ziel für
        diesen Tobie) beendet das Warten nicht. Ein `ack` mit `grund="zugeordnet"` allein
        beendet das Warten auch nicht; HA schickt deshalb die Konfiguration **vor** dem `ack`.
    *   Der `ack` mit `grund="abgelehnt"` (Schritt 6): das Warten endet sofort. Die Box
        verhält sich wie bei einem normalen Auflegen, ein bekannter Tobie spielt sein
        Ziel, ein unbekannter den Ton `unbekannt` (Ansage „Diesen Tobie kenne ich noch nicht.“) und bleibt dann still (Ohne Überraschung, 04.12.). Der `ack` hat den
        Eintrag gelöscht; für einen unbekannten Tobie meldet die Box ihn danach **erneut** als
        `art="unbekannt"` (neuer Eintrag in `unknown.json`), HA sieht ihn wieder als „neuer
        Tobie“. Der `ack` zählt nur, wenn er einen offenen Eintrag mit passendem
        `zuletzt` und `art` trifft (Abschnitt 3.6); ein veraltetes oder doppeltes `ack` ändert nichts.
    *   10 s ohne Antwort: wie bei „abgelehnt“, aber ohne neue Meldung; der Eintrag bleibt als
        `gelernt` offen. Eine Aktionskarte löst jetzt ihre Aktion aus. Kommt die Konfiguration
        später doch, wechselt die Box darauf (Abschnitt 4.1, Schritt 6).
    *   Der Tobie wird abgehoben: das Warten endet, nichts spielt.
    *   **Gewollt (Rückfrage beim Überschreiben):** Muss Tobias in HA die Rückfrage aus Schritt 4
        beantworten und braucht dafür länger als 10 s, spielt ein bekannter Tobie zuerst sein
        altes Ziel. Mit der späteren Zuordnung wechselt die Box auf das neue Ziel, wie bei jeder
        Konfigurationsänderung mit liegendem Tobie. Es gibt keine Verlängerung der Frist.
    Die Meldung `gelernt` und der Eintrag in `unknown.json` bleiben unverändert; der
    `ack` löscht den Eintrag wie bisher. Hauptknopf, Vor und Zurück bewirken während des
    Wartens nichts, die Lautstärke wirkt.
7.  `lernen_abbrechen` beendet den Lernmodus jederzeit. Nach 2 min ohne Tobie
    endet er von selbst.

### 4.3 Konfiguration verteilen

1.  HA ändert die Konfiguration → `revision` + 1, gleiche `liste_id` →
    Veröffentlichung auf `tobibox/config` (retained).
2.  Jede Box wendet die **Revisionsregel** an (5.2).
3.  Angenommen: Box prüft das Schema (`data-model.md`), schreibt `config.json`
    und meldet `KonfigGeladen` an den Kern. Der Status zeigt die neue Revision.
4.  Abgelehnt: Box behält ihre Kopie und veröffentlicht `event` mit
    `art="liste_abgelehnt"`.
5.  Hat der Broker nichts, behält die Box ihre letzte Kopie.

### 4.4 Verbinden

Reihenfolge bei jedem Verbinden der Box:

1.  Verbinden mit Will `offline`.
2.  Abonnieren: `tobibox/config`, `tobibox/auswahl` (seit 01.12.), `tobibox/<box>/cmd`,
    `tobibox/<box>/unknown/+/ack`, `homeassistant/status`, `tobibox/<box>/vorgaben` (seit 02.12., Ladeschutz).
3.  `online` (retained) veröffentlichen.
4.  Discovery veröffentlichen (Abschnitt 6) und `status` (seit 16.11. mit `gehoert_wartet` `true`, wenn die Box Stufe B kann; 4.5).
5.  Offene Einträge aus `unknown.json` veröffentlichen.
6.  Die retained `tobibox/config` trifft ein und wird nach 5.2 behandelt; ebenso die retained `tobibox/auswahl` nach 5.4 (seit 01.12.) und die retained `tobibox/<box>/vorgaben` nach 3.10 (seit 02.12.).

### 4.5 Gehört melden: Handshake, Senden, Quittung (seit 16.11., Stufe B)

Die Box meldet gespielte Sitzungen (`gespielt`, 3.4) und löscht sie erst, wenn HA sie quittiert hat (`gehoert_quittung`, 3.7). Die Box ist oft offline;
die Zeilen warten im Puffer `gehoert.json` (`data-model.md`, 1.6). Es gilt:

1.  **Handshake über den Zustand.** Bei jedem Verbinden und bei jedem `homeassistant/status` `online` setzt die Box `status.gehoert_wartet = true`
    und sendet **nichts**. HA antwortet auf **jeden** `status` mit `gehoert_wartet = true` und `box_faehig` ∋ `gehoert` mit einer Quittung mit **leerer
    Liste** (nur, wenn HA die Fähigkeit hat, also die Datenbank für „Gehört“ offen ist; sonst antwortet HA nicht). Sobald die Quittung eingetroffen ist
    (**jede** Quittung beendet den Handshake, auch eine nicht leere), meldet die Box
    `gehoert_wartet = false` und sendet. Eine alte Integration antwortet nie: Die Box sendet ihr nichts. Ein alter retained `status` löst höchstens eine
    überflüssige, harmlose Quittung aus. Solange die Box wartet, meldet sie den `status` alle 60 s neu (3.3). Die Reihenfolge, in der HA und Box
    eingespielt werden, ist durch den Handshake gleichgültig.
2.  **Senden.** Nach dem Handshake alle Zeilen des Puffers, danach bei **jedem Sitzungsende** alle Zeilen, danach alle **10 Minuten**, solange Zeilen
    da sind. Je Nachricht höchstens 20 Sitzungen, höchstens 20 Nachrichten je Sekunde. Jede Nachricht trägt `boot_id` und `gesendet_boot_s` (3.4).
3.  **Zwischenstand.** Läuft eine Sitzung länger als 15 Minuten und ist die Box verbunden, sendet sie alle 15 Minuten `gespielt` mit `ende` =
    `teilweise` (nur über MQTT, nicht im Puffer, **kein** Zwischenstand, solange `gehoert_wartet` `true` ist). Zwischenstände werden **nicht quittiert**.
    Der Abschluss derselben `sitzung` ersetzt den Zwischenstand in HA.
4.  **Quittung (HA → Box).** HA quittiert die `sitzung`s, die es **gespeichert** hat oder **schon kannte**, auch **ungültige** (Protokoll). Erst **nach**
    dem `COMMIT` der Datenbank. Die Quittung läuft nachlaufend: höchstens 2 s nach der letzten empfangenen Zeile, höchstens 100 UUIDs je Nachricht. Die Box
    löscht genau diese Zeilen. Eine geklonte Karte oder ein zurückgespielter Stand kann so nichts Fremdes löschen (es gibt keine laufenden Nummern).
5.  **Ohne Fähigkeit in HA.** Antwortet HA nicht (alte Integration, Datenbank nicht zu öffnen), puffert die Box bis zur Grenze von 500 Zeilen und verwirft
    dann die **ältesten**; `status.gehoert_verworfen` zählt sie (Gesamtzahl, 3.3).
6.  **Beginn der Sitzung bestimmt HA** (die Uhr der Box kann falsch sein, `zeit_ok`). Alle Dauern der Box rechnen auf Monotonzeit. In dieser Reihenfolge:
    (a) `zeit_ok = true` → `beginn` der Zeile (Datum **sicher**); (b) sonst, wenn die Nachricht dieselbe `boot_id` trägt wie die Zeile → Empfangszeit −
    (`gesendet_boot_s` − `beginn_boot_s`) (sicher); (c) sonst, wenn `beginn` nach dem 1.1.2026 und vor dem Empfang liegt → `beginn`, **ungefähr**;
    (d) sonst Datum **unbekannt**. `ende_um` = Beginn + (`ende_boot_s` − `beginn_boot_s`). Wird die Uhr der Box im selben Gerätestart gut, korrigiert sie
    alle Zeilen dieses Starts im Puffer.
7.  **Dauer und Folge.** `folge_dauer_s` nimmt HA, wenn es die Dauer der Folge selbst kennt (Medieninfo), sonst den Wert der Box.

`ende` (Vorrang von oben nach unten, wenn mehrere Anlässe zusammenfallen):

| `ende` | Anlass |
|---|---|
| `herunterfahren` | das Gerät fährt herunter |
| `dienst_ende` | der Dienst endet (Neustart der Box-Software) |
| `abbruch` | beim Start liegt in `gehoert.json` eine offene Sitzung (Strom weg, Absturz); die Box macht daraus die Zeile |
| `ende_der_folge` | das Ereignis „Folge zu Ende“ für die laufende Folge |
| `wechsel` | die erste gespielte Sekunde einer **anderen** Folge (anderer Tobie, Weiter oder Zurück in eine andere Folge) |
| `pause` | seit 30 Minuten keine gespielte Sekunde, jede Pause (auch `fehler`, `leser_unbekannt`, `gute_nacht`); `grund` = letzter Pausegrund |
| `teilweise` | Zwischenstand (3) |

Ein Wechsel des Tracks in einer Ordner-Folge und Springen innerhalb der Folge beenden die Sitzung nicht. Der Wert `verwaist` gehört nur zu HA
(`data-model.md`, 12.1) und wird von der Box nie gesendet.

## 5. Konfiguration: Revision und Listen-ID

### 5.1 Begriffe

*   **Revision:** Versionsnummer der Konfiguration, eine für alles (Zuordnungen,
    Leise-Zeiten, Gute-Nacht-Einstellungen). HA erhöht sie bei jeder Änderung
    um 1.
*   **Listen-ID:** zufällige Kennung des HA-Speichers (16 Zeichen `[0-9a-f]`). Sie
    ändert sich nur in diesen Fällen (Vertrag W, Abschnitt 13):
    *   **Erststart:** Es gibt weder einen Export noch eine Box, die eine `liste_id` meldet. Die
        Integration legt eine neue Liste an (Revision 1) und veröffentlicht sie (Zustand `ok`).
    *   **HA-Aktion „Liste neu ausrollen“** (`liste/neu_ausrollen`): neue Listen-ID aus dem Stand in HA.
        Das ist auch der Weg aus dem Zustand `leer_neu` (dann mit einer **leeren** Liste; die
        Seite warnt vorher).
    *   **„Aus dem Export holen“** (`konfig/aus_export`): neue Listen-ID und Revision 1.

    **Ein leerer Speicher setzt nicht von selbst eine neue Listen-ID.** Ist der HA-Speicher leer,
    obwohl es schon einmal eine Konfiguration gab (Zustand `leer_neu`), veröffentlicht die Integration
    **nichts**, bis Tobias entscheidet; ebenso nicht, wenn der Export neuer ist als der Speicher
    (Zustand `export_neuer`). Im Normalbetrieb (`ok`) bleibt die Listen-ID gleich, und HA erhöht
    nur die Revision. So überschreibt nie eine leere oder alte Liste die Zuordnungen der Boxen.

### 5.2 Regel auf der Box

Die Box vergleicht die eingehende Liste (`L_neu`, `R_neu`) mit der gespeicherten
(`L_alt`, `R_alt`; ohne Datei `""` und `0`):

| Fall | Wirkung |
|---|---|
| `L_neu ≠ L_alt` | **angenommen**, unabhängig von der Revision |
| `L_neu = L_alt` und `R_neu > R_alt` | **angenommen** |
| `L_neu = L_alt` und `R_neu = R_alt` | nichts zu tun, keine Meldung (derselbe Stand, etwa erneute Zustellung der dauerhaften Nachricht) |
| `L_neu = L_alt` und `R_neu < R_alt` | **abgelehnt**, Meldung `liste_abgelehnt` mit Grund `revision_zu_niedrig` |
| Schema ungültig (`data-model.md`) | **abgelehnt**, Grund `schema_ungueltig` |
| `schema_version` neuer als bekannt | **abgelehnt**, Grund `schema_zu_neu` |

Eine Liste der Version 1 (ohne `ziel`) nimmt die Box an und **migriert sie im
Speicher nach Version 2**, bevor sie geprüft wird (`data-model.md`, Abschnitt 2);
gespeichert wird danach Version 2 (Entscheidung F, 05.11.).

### 5.3 Folgerungen

*   Eine **HA-Wiederherstellung** mit neuer Listen-ID wird von allen Boxen
    angenommen, auch bei niedrigerer Revision.
*   Wird HA aus einer Sicherung wiederhergestellt, die die **alte** Listen-ID
    enthält, lehnen die Boxen die Liste mit niedrigerer Revision ab. Dann hilft
    die HA-Aktion „Liste neu ausrollen“ (neue Listen-ID), wie das Betriebshandbuch
    es beschreibt.
*   Die Box merkt sich nur die jeweils gespeicherte Liste, keine Historie.
*   **Ausnahme (Ladeschutz, 02.12.):** Das Thema `tobibox/<box>/vorgaben` (3.10) hat **keine Revision**. Es gilt nicht die Regel aus 5.2, sondern die letzte gültige Nachricht (3.10). Grund: `docs/designs/akku-ladeschutz.md`, P4.

### 5.4 Revision und Listen-ID der Auswahl (seit 01.12.)

Für `tobibox/auswahl` (3.9) gelten Revision und Listen-ID so (`docs/designs/auswahl-je-box.md`, 4.5):

*   **Revision (Unix-Zeit):** Der **Wert** ist die Unix-Zeit in Sekunden der Veröffentlichung, mindestens die zuletzt veröffentlichte Revision + 1
    (`revision = max(jetzt_s, letzte + 1)`). Sie wird nur bei echter Änderung der Auswahl neu vergeben (Reihenfolge, Serien, Gründe, Folgen; kein Zeitstempel im Vergleich).
    Sie überlebt den Verlust des HA-Speichers der Auswahl, weil sie aus der Uhr kommt und nicht aus einem Zähler. Die Revision der Konfiguration (5.1) ist davon unabhängig.
*   **Regel auf der Box:** Die Regel ist die von 5.2: Bei gleicher `liste_id` wird eine Revision **kleiner oder gleich** dem gespeicherten Stand der Auswahl (`var/auswahl.json`) **nicht angenommen**;
    bei **gleicher** Revision ist es derselbe Stand (zum Beispiel die erneute Zustellung der retained Nachricht bei jedem Verbinden): nichts zu tun, **keine Meldung** (wie in 5.2).
    Die Box setzt eine Auswahl nur um, wenn ihre `liste_id` der `liste_id` der **gespeicherten Konfiguration** entspricht.

| Fall | Wirkung |
|---|---|
| `liste_id` ≠ `liste_id` der Konfiguration | **abgelehnt**, Ereignis `auswahl_abgelehnt` mit Grund `liste_id_fremd` und Eintrag in `status.auswahl.abgelehnt` (3.3). Der alte Stand bleibt in Kraft (nichts aus der neuen Nachricht wird geholt oder gelöscht); HA zeigt „Auswahl wartet auf passende Konfiguration“. Sobald Konfiguration und Auswahl dieselbe `liste_id` haben (zum Beispiel nach „Liste neu ausrollen“), setzt die Box die Auswahl um |
| gleiche `liste_id`, Revision **kleiner** als der gespeicherte Stand | **nicht angenommen**, Ereignis `auswahl_abgelehnt` mit Grund `revision_zu_niedrig` und Eintrag in `status.auswahl.abgelehnt` |
| gleiche `liste_id`, Revision **gleich** dem gespeicherten Stand | nichts zu tun, keine Meldung (derselbe Stand) |
| gleiche `liste_id`, Revision größer | **angenommen**; es entsteht `AuswahlNeu` (`core-interface.md`, 3.6) |

**Listen-ID:** Es ist die der Konfiguration (5.1); HA ändert sie nur in den dort genannten Fällen und rechnet die Auswahl im selben Schritt neu.

## 6. Home-Assistant-Discovery (Entitäten je Box)

Die Box veröffentlicht je Entität eine retained Nachricht auf
`homeassistant/<komponente>/tobibox_<box>/<objekt>/config` (QoS 1). Sie
veröffentlicht alle Nachrichten erneut: bei jedem Verbinden, wenn
`homeassistant/status` den Text `online` meldet, wenn sich `version` oder die
Serienliste ändert (für die Auswahl).

### 6.1 Gerät

Alle Entitäten einer Box gehören zu einem Gerät:

```json
"device": {
  "identifiers": ["tobibox_box1"],
  "name": "Tobi Box box1",
  "manufacturer": "Tobi Box",
  "model": "NFC-Audiobox",
  "sw_version": "1.2.0"
}
```

`name` = `Tobi Box <anzeigename>`; `anzeigename` steht in `tobibox.toml`, Vorgabe
ist der Box-Name. Jede Entität trägt außerdem:
`"unique_id": "tobibox_<box>_<objekt>"`, `"has_entity_name": true`,
`"availability_topic": "tobibox/<box>/online"`, `"payload_available": "online"`,
`"payload_not_available": "offline"`.

### 6.2 Entitäten

Alle Sensoren lesen `tobibox/<box>/status` (`state_topic`) und werten die Felder
mit `value_template` aus.

| Komponente | `<objekt>` | Anzeigename (`name`) | Wert | Zusatz |
|---|---|---|---|---|
| `sensor` | `zustand` | Zustand | `{{ value_json.zustand }}` | |
| `sensor` | `serie` | Läuft gerade | `{{ value_json.serie.name if value_json.serie else 'keine' }}` | |
| `sensor` | `akku` | Akku | `{{ value_json.akku_prozent }}` | `device_class` `battery`, Einheit `%`, `state_class` `measurement` |
| `binary_sensor` | `lader` | Lader | `{% if value_json.lader is none %}None{% else %}{{ 'ON' if value_json.lader else 'OFF' }}{% endif %}` (bei `null` also „unbekannt“, nicht `OFF`; Home Assistant liest den Text `None` als unbekannt). Bedeutung „Strom am Eingang, jede Quelle“ (Ein/Aus, 10.11.) | `device_class` `battery_charging` |
| `sensor` | `netz` | Netz | `{{ value_json.netz }}` | `device_class` `enum`, Optionen `home`, `hotspot`, `offline` |
| `sensor` | `sync` | Sync-Stand | `{{ value_json.sync.zustand }}` | `json_attributes_topic` = Status, `json_attributes_template` `{{ value_json.sync \| tojson }}` (zeigt Zeitpunkt, Ergebnis, Grund) |
| `sensor` | `speicher_frei` | Freier Speicher | `{{ value_json.speicher_frei_mb }}` | Einheit `MB`, `device_class` `data_size`, `state_class` `measurement`; Anzeige (11.11.): `suggested_unit_of_measurement` `GB`, `suggested_display_precision` `0` (HA zeigt „445 GB“ statt „456.194,00 MB“; der gesendete Wert bleibt in MB). Hat HA die Entität schon angelegt, übernimmt es den Vorschlag nicht immer: dann einmalig in den Entitätseinstellungen die Anzeigeeinheit auf GB stellen |
| `sensor` | `auswahl` | Auswahl | `{{ value_json.auswahl.weggelassen_anzahl if value_json.auswahl else 'unbekannt' }}` (seit 01.12.: Zahl der weggelassenen Einträge) | Attribute **klein** (unter 16 KB): `revision`, `genommen`, `fehlt_mb`, `wartet` (true/false), `abgelehnt_grund` (aus `status.auswahl`). Eine Taste „Löschen bestätigen“ gibt es **nicht**: die Bestätigung läuft über die HA-Oberfläche (`ha-websocket-v1.md`, Befehl 68) |
| `sensor` | `version` | Version | `{{ value_json.version }}` | `entity_category` `diagnostic` |
| `sensor` | `letzter_fehler` | Letzter Fehler | `{{ value_json.letzter_fehler.text if value_json.letzter_fehler else 'kein Fehler' }}` | Attribute: Zeit |
| `sensor` | `zeitquelle` | Zeitquelle | `{{ value_json.zeitquelle }}` | Attribut `zeit_ok` (`json_attributes_template` `{{ {'zeit_ok': value_json.zeit_ok} \| tojson }}`); `entity_category` `diagnostic`. Erklärt, warum die Box Lernmodus, Sync und Update ablehnt (3.4) |
| `button` | `sync_jetzt` | Sync jetzt | – | `command_topic` `tobibox/<box>/ui/sync`, `payload_press` `PRESS` |
| `button` | `update` | Update | – | `command_topic` `tobibox/<box>/ui/update`, `payload_press` `PRESS` |
| `button` | `lernen_abbrechen` | Lernmodus abbrechen | – | `command_topic` `tobibox/<box>/ui/lernen_abbrechen`, `payload_press` `PRESS` |
| `select` | `lern_serie` | Serie für Lernmodus | – | **Vorbelegung** für die Aktion „Lernmodus starten“ (3.8), kein Befehl; Typ (Serie oder Folge) und Folge wählt Tobias in der Aktion. `options` = Anzeigenamen der Serien auf der Box (bei doppelten Namen hängt die Box ` (<id>)` an), `command_topic` `tobibox/<box>/ui/lern_serie`, `optimistic` `true` |

Beispiel der Nachricht für den Sensor „Akku“ (Thema
`homeassistant/sensor/tobibox_box1/akku/config`):

```json
{
  "name": "Akku",
  "unique_id": "tobibox_box1_akku",
  "has_entity_name": true,
  "state_topic": "tobibox/box1/status",
  "value_template": "{{ value_json.akku_prozent }}",
  "device_class": "battery",
  "unit_of_measurement": "%",
  "state_class": "measurement",
  "availability_topic": "tobibox/box1/online",
  "payload_available": "online",
  "payload_not_available": "offline",
  "device": {
    "identifiers": ["tobibox_box1"],
    "name": "Tobi Box box1",
    "manufacturer": "Tobi Box",
    "model": "NFC-Audiobox",
    "sw_version": "1.2.0"
  }
}
```

Beispiel der Nachricht für den Knopf „Sync jetzt“ (Thema
`homeassistant/button/tobibox_box1/sync_jetzt/config`):

```json
{
  "name": "Sync jetzt",
  "unique_id": "tobibox_box1_sync_jetzt",
  "has_entity_name": true,
  "command_topic": "tobibox/box1/ui/sync",
  "payload_press": "PRESS",
  "availability_topic": "tobibox/box1/online",
  "payload_available": "online",
  "payload_not_available": "offline",
  "device": { "identifiers": ["tobibox_box1"], "name": "Tobi Box box1" }
}
```

### 6.3 Auswahl „Ladeschutz“ (seit 02.12., Ladeschutz)

Die **HA-Integration** (nicht die Box) legt je Box eine Auswahl `select` an. Sie darf als Konto `homeassistant` alle Themen schreiben. Die Box löscht fremde Discovery-Themen nicht. Die Angaben stehen in `docs/designs/akku-ladeschutz.md`, Abschnitt 5. Das ist die Ausnahme zu Abschnitt 6 oben: Diese Auswahl hat **kein** `availability_topic`, sie bleibt also auch bei einer offline Box bedienbar.

*   Thema: `homeassistant/select/tobibox_<box>/ladeschutz/config`, retained, QoS 1.
*   Gerät: **nur** `identifiers: ["tobibox_<box>"]` wie in 6.1, also dasselbe Gerät wie die Box. Kein `name` und keine weiteren Geräteangaben: Die kennt nur die Box (Anzeigename, Version), sie gelten aus ihrer Discovery. **(PL, 02.12.)**
*   `unique_id`: `tobibox_<box>_ladeschutz`.
*   Optionen: `An`, `24 Stunden aus`, `Aus`.
*   `state_topic`: `tobibox/<box>/vorgaben` (3.10). Der angezeigte Wert kommt aus `ladeschutz.soll` (`an` → `An`, `aus_bis` → `24 Stunden aus`, `aus` → `Aus`), siehe `value_template` im Beispiel.
*   `command_topic`: `tobibox/<box>/ui/ladeschutz` (3.8).
*   Die Integration veröffentlicht diese Discovery beim Start und bei jedem Wiederverbinden mit MQTT für jede bekannte Box; sie löscht sie nicht. (PL, 02.12.)

Beispiel der Nachricht (Box 1, Thema `homeassistant/select/tobibox_box1/ladeschutz/config`):

```json
{
  "name": "Ladeschutz",
  "unique_id": "tobibox_box1_ladeschutz",
  "has_entity_name": true,
  "options": ["An", "24 Stunden aus", "Aus"],
  "state_topic": "tobibox/box1/vorgaben",
  "value_template": "{% if value_json.ladeschutz.soll == 'aus_bis' %}24 Stunden aus{% elif value_json.ladeschutz.soll == 'aus' %}Aus{% else %}An{% endif %}",
  "command_topic": "tobibox/box1/ui/ladeschutz",
  "device": { "identifiers": ["tobibox_box1"] }
}
```

## 7. Mosquitto-Rechte je Box-Konto

Das Mosquitto-Add-on in HA (7.1.3) läuft mit `customize.active: true`. Die Box-Konten werden
unter `logins` angelegt, sind **keine** HA-Administratoren. Die Konten `homeassistant` und
`addons` bleiben unbeschränkt (`topic readwrite #`). Beispieldateien liegen in
`homeassistant/mosquitto/`.

**Zwei Dateien (09.11., Befund AP 3.1):** Das Add-on liest jede `*.conf` unter `/share/mosquitto/`
als Mosquitto-**Konfiguration**. Regeln mit `user`, `topic` oder `pattern` dürfen deshalb nicht in
einer `*.conf` stehen; Mosquitto würde sie als Konfiguration lesen und abbrechen.

*   `/share/mosquitto/acl.conf` enthält nur die eine Zeile
    `acl_file /share/mosquitto/accesscontrollist` (Vorlage `acl.conf.example`).
*   `/share/mosquitto/accesscontrollist` (**ohne** Endung) enthält alle Regeln dieses
    Abschnitts (Vorlage `accesscontrollist.example`).
*   Nach jeder Änderung das Add-on neu starten.

Rechte für das Konto `box1` (für `box2` entsprechend; ein Konto je Box):

```
user box1
topic read tobibox/config
topic read tobibox/auswahl
topic read tobibox/box1/vorgaben
topic read tobibox/box1/cmd
topic read tobibox/box1/unknown/+/ack
topic read homeassistant/status
topic write tobibox/box1/online
topic write tobibox/box1/status
topic write tobibox/box1/event
topic write tobibox/box1/unknown/+
topic write homeassistant/+/tobibox_box1/+/config
```

*   Die Box darf **nicht**: `tobibox/config`, `tobibox/auswahl` und `tobibox/<box>/vorgaben` schreiben (Ladeschutz, 02.12.: nur lesen), `…/cmd`, `…/ack` und
    `…/ui/…` schreiben, Themen anderer Boxen lesen oder schreiben, Themen unter
    `homeassistant/` außer der eigenen Discovery schreiben.
*   `topic write tobibox/box1/unknown/+` erlaubt auch das Löschen der
    dauerhaften Nachricht (leere Nutzlast).
*   Gleichwertig ist eine einzige Regel mit `pattern` und `%u` (Benutzername =
    Box-Name):

    ```
    pattern read tobibox/%u/cmd
    pattern read tobibox/%u/unknown/+/ack
    pattern read tobibox/%u/vorgaben
    pattern write tobibox/%u/online
    pattern write tobibox/%u/status
    pattern write tobibox/%u/event
    pattern write tobibox/%u/unknown/+
    pattern write homeassistant/+/tobibox_%u/+/config
    pattern read tobibox/config
    pattern read tobibox/auswahl
    pattern read homeassistant/status
    ```

    Wichtig (Änderung 09.11.): Die drei letzten Zeilen müssen `pattern` sein (`tobibox/auswahl` seit 01.12.).
    Eine Zeile `topic …` ohne eigenes `user` rechnet Mosquitto dem zuletzt
    genannten `user` zu (oder, vor dem ersten `user`, allen anonymen
    Verbindungen). Als `topic read tobibox/config` neben den `pattern`-Zeilen
    bekamen die Boxen deshalb weder die Konfiguration noch den HA-Status.
    Belegt durch einen Test gegen Mosquitto 2.0.18. In der Form mit `user` je
    Konto (oben) steht jede `topic`-Zeile im `user`-Block des Kontos und ist
    richtig.
*   Passwörter der Box-Konten stehen nur auf der Box (`tobibox.toml`,
    gitignored) und im Add-on, nie im Repo.
*   **Auswahl je Box (01.12.):** Das Konto jeder Box darf `tobibox/auswahl` **lesen**, nie schreiben; die HA-Integration (Konto `homeassistant`, unbeschränkt) schreibt. Neu ist
    die Zeile `topic read tobibox/auswahl` je Box-Block bzw. `pattern read tobibox/auswahl` in der Form mit `pattern` (oben). Die Beispieldatei
    `homeassistant/mosquitto/accesscontrollist.example` und `docs/betrieb/mqtt-konten.md` sind nachgezogen; auf dem HA-Rechner die Datei `accesscontrollist` entsprechend ergänzen
    und das Add-on neu starten. Der Befehl `loeschen_bestaetigen` und das Ereignis `auswahl_abgelehnt` brauchen **keine** neue Regel (`…/cmd` und `…/event` stehen schon in der Liste).
*   **Ladeschutz (02.12.):** Das Konto jeder Box darf `tobibox/<box>/vorgaben` **lesen**, nie schreiben; die HA-Integration (Konto `homeassistant`) schreibt. Neu sind die Zeile `topic read tobibox/<box>/vorgaben` je Box-Block bzw. `pattern read tobibox/%u/vorgaben` in der Form mit `pattern` (oben). Nach der Änderung das Add-on neu starten, **nur nach Tobias' Ja** (Design 7). Die Beispieldatei `homeassistant/mosquitto/accesscontrollist.example` und `docs/betrieb/mqtt-konten.md` sind nachgezogen; auf dem HA-Rechner die Datei `accesscontrollist` entsprechend ergänzen. Eine Box ohne diese Regel bekommt das Thema nicht und bleibt bei Vorgabe bzw. Datei.
*   Stufe B (16.11.) braucht **keine** neue Regel: `gespielt` geht auf `tobibox/<box>/event`, die Quittung auf `tobibox/<box>/cmd` (beide stehen schon
    in der Liste).

## 8. Versionierung

*   Jede JSON-Nachricht hat das Feld `v`, mit den Ausnahmen aus Abschnitt 1
    (`tobibox/config` hat `schema_version`; `…/online`, `…/ui/*`,
    `homeassistant/status` und die Discovery-Nachrichten sind Text bzw. Format
    von Home Assistant). Beide Versionen sind hier `1`.
*   **Ohne Erhöhung** erlaubt: neue optionale Felder, neue `art`-Werte in
    `event`, neue Entitäten, neue `befehl`-Werte, **(01.12.)** ein neues Thema, das alte Boxen nicht abonnieren (`tobibox/auswahl`, 3.9) und **(Ladeschutz, 02.12.)** `tobibox/<box>/vorgaben` (3.10). Empfänger ignorieren
    Unbekanntes: unbekannte Felder werden ignoriert, ein unbekannter `befehl`
    wird mit `event` `art="fehler"` (`code="befehl_unbekannt"`) beantwortet und
    sonst verworfen. **Neu zugesichert (16.11.):** Ein Empfänger **ignoriert** auch eine unbekannte `art` in `event`
    (HA legt sie nicht ab, die Box hat keine) und unbekannte Werte in `status.box_faehig`. Das galt vor Stufe B für die Integration nicht (sie
    legte jede `art` in die Liste der Meldungen); darum schützt der Handshake (4.5): Eine Box sendet `gespielt` nur an eine Integration, die ihn
    beantwortet hat.
*   **Lücke ohne Netz (09.12.):** Ein Empfänger behandelt einen unbekannten `still.grund` wie fehlendes `still`. Neue Felder und der neue Grund `luecke` sind additiv; `v` bleibt 1.
*   **Ladeschutz (02.12.), Zusammenspiel:** Eine alte Box abonniert `vorgaben` nicht und sendet die neuen `status`-Felder `ladeschutz` und `laedt` nicht. Eine alte Integration sendet `vorgaben` nicht. Die Box nimmt dann die Vorgabe `an` bzw. den Stand aus `var/vorgaben.json` (3.10). `v` bleibt 1.
*   **Erhöhung** von `v` bei: Feld entfernt oder umbenannt, Bedeutung oder
    Wertebereich geändert, neues Pflichtfeld. Ein Empfänger, der ein größeres `v`
    sieht als er kennt, verwirft die Nachricht und protokolliert sie; die Box
    meldet zusätzlich ein `event` mit `art="fehler"` (`code="v_unbekannt"`).
*   Die Themennamen ändern sich nicht innerhalb einer Hauptversion. Würde eine
    Hauptversion die Themen ändern, bekommt sie einen neuen Wurzelnamen
    (`tobibox2/…`) und läuft neben der alten, bis alle Boxen aktualisiert sind.
*   Eine Änderung dieses Vertrags geht an die Projektleitung.

## Festlegungen in diesem Vertrag (Stand 05.11.)

Das Design lässt diese Einzelheiten offen. Entschieden wurde die einfachste
stimmige Lösung. „Bestätigt (05.11.)“ heißt: von Tobias (T) oder der
Projektleitung (P) entschieden oder aus dem Goldfisch-Review übernommen
(`review-stufe0.md`). Alle anderen Punkte sind noch offen.

1.  **MQTT 3.1.1** mit dauerhafter Sitzung, Keep-Alive 30 s, Client-ID
    `tobibox-<box>`. Verzichtet wird auf MQTT 5 (die HA-Veröffentlichung kann die
    „Message Expiry“-Eigenschaft nicht setzen); die Ablaufzeit steht deshalb in
    der Nachricht (`erzeugt` + `ttl_s`).
2.  **Bestätigt (05.11., T): Ablaufzeit mit Wanduhr:** Eine Box mit unsicherer
    Uhrzeit führt Lernmodus, Sync und Update nicht aus (Sicherheit, vor allem beim
    Update), und HA zeigt den Grund (3.4). Das Design nennt nur die Ablaufzeit.
    Der Abbruch des Lernmodus ist davon ausgenommen (3.7).
3.  **Gelernte Kennungen** laufen wie unbekannte über `…/unknown/<uid>` mit
    Bestätigung (`art="gelernt"`). Das Design nennt im Themenbaum „gelernt“ unter
    `…/event`, führt aber im Abschnitt „Ereignis-Ausgang mit Bestätigung“ beide
    Meldungen über den Ausgang mit Bestätigung; dieser Vertrag folgt dem
    zweiten. `…/event` trägt nur `liste_abgelehnt`, `fehler`, `befehl_abgelehnt` (seit 16.11. auch `gespielt`, 3.4).
4.  **Knöpfe und Auswahl** der Box senden an `tobibox/<box>/ui/…` und die
    Integration macht daraus `cmd` mit Ablaufzeit. Grund: Eine Discovery-
    Entität sendet eine feste Nutzlast ohne frische Zeit. Das Design legt die
    Entitäten auf der Box an; ihr `command_topic` ist hier ein anderes.
5.  **`ack` nicht retained** (sonst würde er eine spätere neue Meldung derselben
    Kennung sofort bestätigen). Die Box löscht erst die dauerhafte Nachricht,
    danach den Eintrag in `unknown.json`. **Bestätigt (05.11., P, Review-Befund 8):**
    Der `ack` trägt `zuletzt` und `art`; die Box löscht nur bei Übereinstimmung;
    HA ignoriert die leere (löschende) Nachricht auf `…/unknown/<uid>`.
6.  **`ack`-Gründe** `neu`, `bekannt`, `zugeordnet`, `abgelehnt`; die Box löscht
    bei jedem (bei passendem `zuletzt`). **Bestätigt (05.11., P):** `zuletzt`
    hat Millisekunden-Auflösung (ISO 8601 mit Millisekunden), damit zwei
    Meldungen kurz nacheinander nicht denselben Wert tragen.
7.  **Gleiche Liste (gleiche Listen-ID und gleiche Revision)** wird still
    ignoriert; das Design nennt „alles andere wird abgelehnt“, aber die
    dauerhafte Nachricht kommt bei jedem Verbinden erneut.
8.  **Status:** Felder wie in 3.3; Veröffentlichung bei Änderung (höchstens alle
    5 s) und alle 300 s; `retained`. **Bestätigt (05.11., P, Review-Befund 5):**
    Quelle je Feld und Abbildung von `leser` in `core-interface.md`, Abschnitt 12.
9.  **Befehlsarten** `lernen`, `lernen_abbrechen`, `sync`, `update` und die
    Lebensdauern 60/30/300/300 s.
10. **Box-Namen** `box1`, `box2` als Beispiel; Regel `[a-z0-9][a-z0-9_-]{1,23}`.
11. **Entitätsnamen** wie in 6.2 (deutsch, wie im Design aufgezählt). Die
    Diagnose-Kategorien für Version und Zeitquelle sind eine Zutat.
12. **Wiederholte Veröffentlichung** der Discovery bei jedem Verbinden und bei
    `homeassistant/status` = `online`.
13. **Bestätigt (05.11., P, Review-Befund 6): Der Wechsel auf die zugeordnete
    Serie** bei liegendem Tobie (CUJ 7a) wird im Kern durch `KonfigGeladen`
    ausgelöst (`core-interface.md`, Abschnitt 9, Punkt 14), auch in `pausiert`
    und `beendet`; unter „stumm“ nur mit Hinweiston.
14. **Bestätigt (05.11., P, Review-Befund 8): Lernmodus-Serie ausdrücklich.** Die
    HA-Aktion „Lernmodus starten“ trägt die Serien-ID; die Auswahl `lern_serie`
    füllt sie nur vor. **Erweitert (05.11., Entscheidung F, T):** Die Aktion
    wählt auch den Typ (`serie` oder `folge`) und bei `folge` die Folge; der
    Befehl `lernen` an die Box bleibt unverändert (`daten` = `{}`).
15. **Bestätigt (05.11., P, Review-Befund 7 und 15): Zuständigkeiten** (`ha`
    prüft `v`, Befehlsname, `id`-Dublette und die Revisionsregel; der Kern prüft
    Ablaufzeit und Uhr), vollständige Ausnahmeliste für `v`, Lader `null` wird zu
    „unbekannt“.
16. **Bestätigt (05.11., Entscheidung F, T/P): `tobibox/config` hat
    `schema_version` 2** (Zuordnung mit `ziel`: `serie`, `folge` oder `aktion`,
    `data-model.md`, Abschnitt 2). Das ist eine inkompatible Änderung; eine Box mit
    Software von vor Entscheidung F lehnt die Liste mit `schema_zu_neu` ab (5.2).
    **Entschieden (05.11., Entscheidung F):** Zuerst werden alle Boxen aktualisiert,
    dann verteilt HA Version 2 (Auflösung des Widerspruchs zu 3.1). Es stehen noch
    keine Boxen im Feld; das Betriebshandbuch (AP 3.12) nennt die Reihenfolge. Die
    Box migriert Version-1-Listen von MQTT und die gespeicherte Datei im Speicher
    (5.2).
17. **Bestätigt (09.11., P, Vorgabe 10 des Vertrags W): Tobie-Name.** `tobibox/config` darf je
    Zuordnung ein optionales Feld `name` tragen; die Box ignoriert es (3.1). Additiv,
    `schema_version` bleibt 2. Das Beispiel in 3.1 zeigt es.
18. **Stufe B „Gehört“ (16.11., Entwurf B0; Entscheidungen R1 bis R4 Tobias, Rest Projektleitung, `docs/egm/stufe-b/resolve.md`):** `gespielt` auf
    `…/event`, Quittung als `befehl` auf `…/cmd`, Handshake über `status.gehoert_wartet`, Puffer auf der Box (`data-model.md`, 1.6), Quittung über die
    Sitzungs-UUIDs statt über Nummern. Additiv, `v` bleibt 1; Abschnitt 8 sichert das Ignorieren unbekannter `art` neu zu.
19. **Auswahl je Box (01.12., AW1; Design `docs/designs/auswahl-je-box.md` Rev. 3, Entscheidungen von Tobias am 01.12. freigegeben):** eigenes retained Thema `tobibox/auswahl`
    (3.9) mit Revision als Unix-Zeit (5.4), `status.auswahl` und `status.speicher_gesamt_mb` (3.3), Box-Befehl `loeschen_bestaetigen` (3.7), Ereignis `auswahl_abgelehnt` (3.4),
    Sensor „Auswahl“ (6.2), Leserecht (7). Additiv, `v` bleibt 1.
20. **Ladeschutz (02.12., LS0; Design `docs/designs/akku-ladeschutz.md` Rev. 2.2, Abschnitt 8, von Tobias freigegeben):** eigenes retained Thema `tobibox/<box>/vorgaben` ohne Revision (3.10; P3, P4), Statusfelder `ladeschutz` und `laedt` (3.3), Fehlercode `akku_faellt_am_strom` (3.4), Eingabe `ui/ladeschutz` (3.8), Auswahl-Entität durch die Integration (6.3), Leserecht (7). Additiv, `v` bleibt 1.
21. **Lücke ohne Netz (09.12., N0; Design `docs/designs/luecke-ohne-netz.md` Rev. 2, Abschnitt 7, von Tobias freigegeben):** Status-Feld `figur_liegt` (3.3), Grund `luecke` in `still` (3.3), `zustand` `beendet` mit `still` als stilles Warten. Einspielen HA zuerst, dann Box (E8). Additiv, `v` bleibt 1.
22. **Folge fertig (10.12., FF0; Entwurf `docs/egm/folge-fertig/design_draft.md` Rev. 2, Abschnitt 4, von Tobias freigegeben):** Status-Feld `folge_fertig` (3.3). Additiv, `v` bleibt 1.
