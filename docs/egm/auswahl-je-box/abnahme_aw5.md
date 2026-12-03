# Auswahl je Box: Abnahme AW5

Stand 02.12. · Projektleitung · Grundlage: `docs/designs/auswahl-je-box.md` (Rev. 3, Abschnitte 8 und 9), `resolve.md` Runden 1 bis 5.

Wir gehen die Schritte **gemeinsam im Chat** durch, einen nach dem anderen (CLAUDE.md). Jeder Schritt nennt Befehle und
was Tobias sehen oder hören soll. Ergebnisse trägt die Projektleitung hier ein. Nichts wird nebenher im HA geändert.

## Festlegungen der Projektleitung (PL, 02.12.)

- **Keine Abnahme am Mac.** Die Test-Box am Mac (`boxsim`) hat keinen Sync. Ein rsync vom Mac zum NAS über Tailscale kommt
  wegen der Firmen-Sicherheitssoftware nicht in Frage. Was der Mac zeigen könnte (Auswahl empfangen, Status in HA), zeigt der
  Pi genauso. Box und Seite sind mit Tests abgedeckt (Box 3725, HA 2668, Seite 990 grün).
- **Reihenfolge:**
  1. Rechte im Broker.
  2. HA.
  3. Prüfung der Eingangsdaten (O3).
  4. Pi.
  5. Erst ein kleiner Sync.
  6. Dann der große Sync (rund 40 GB).
  7. Dann eine Änderung über 25 % mit Bestätigung.
- **Der erste Sync mit Auswahl löscht die vier Testserien auf dem Pi** (`lange-serie`, `test-serie`, `track-test`,
  `ueberraschung`). Sie sind kleiner als 1 GB, daher keine Grenze und keine Bestätigung. Die echte Überraschung vom NAS
  ersetzt die Test-Überraschung. Das ist gewollt.
- **Nicht am echten System geprüft:** der Zustand „gesperrt“. Man müsste dafür die HA-Datei `auswahl.json` löschen. Die Tests
  decken ihn ab.
- **Sync auch über den Handy-Hotspot** (Tobias, 02.12.: unbegrenztes Datenvolumen). Dort läuft er nach der Regel der Box nur mit
  Lader oder mit Akku über 50 %.

## Schritte

| Nr. | Schritt | Soll | Ergebnis |
|---|---|---|---|
| 0 | Vorbereitung (PL) | Browserlauf der Seite ohne Befund; Betriebsdoku `docs/betrieb/auswahl-je-box.md` | |
| 1 | Netz des Pi | Klären, in welchem Netz der Pi ist | Hotspot (richtig eingeordnet); Sync darüber ist in Ordnung (Tobias) |
| 2 | Rechte im Broker (Tobias) | In der Zugriffsliste des Mosquitto-Add-ons hat `box1` (und `box2`) die Zeile `topic read tobibox/auswahl` (`docs/betrieb/mqtt-konten.md`) | Es gibt keine eigene Zugriffsliste (`/share/mosquitto/` fehlt, keine ACL-Datei unter `/share` und `/config`). Damit darf jedes angemeldete Konto alles; die Box liest `tobibox/auswahl` ohne Änderung. Befund B1 |
| 3 | HA einspielen | Sicherung `/config/tobibox.vor-auswahl`, Stand von GitHub über das HA-Terminal, Neustart nach Tobias' Ja. Im Protokoll kein Fehler von Tobi Box. Seite: unter „Geräte“ der Abschnitt „Auf den Boxen“ mit kleiner Auswahl (Tobie-Ziele und Überraschung) | Eingespielt a8b7658 über das HA-Terminal, Neustart mit Ja. Protokoll: nur die übliche Warnung „custom integration“. Seite: „Auswahl: 5 Einträge, 0,2 GB“, „Box 1: meldet noch keine Auswahl“, Altersgrenze „Aus“. Bestanden. Hinweis: Die Sicherung `2026-12-02_0923.tgz` wurde von einem zweiten Lauf in derselben Minute mit dem neuen Stand überschrieben; der alte Stand ist `93f0c02` auf GitHub |
| 4 | Eingangsdaten (O3) | Nur lesen, im HA-Terminal: wie viele Serien je Monat `angelegt_am`. Dank `neu_ab` (Tag des Einspielens) gilt nichts davon als neu. Die Zahlen stehen nur im Chat | 340 Serien, alle mit `angelegt_am` im November 2026 (02.12.). Ohne Stichtag wären bis Ende Dezember alle „neu“ gewesen; mit `neu_ab` keine. Bestanden |
| 5 | Pi aktualisieren | `git pull`, `sudo deploy/pi/install.sh`. Nach dem Start holt die Box die Auswahl (höchstens 60 s warten) und synchronisiert: Testserien weg, Tobie-Ziele und Überraschung da. HA „Geräte“: Box „passt“ | `git pull`, `install.sh`; 08:32:13 Sync (Takt) wartet auf das Thema, Auswahl nach 0,3 s angenommen (Revision 1796200097, 5 Einträge, nicht gekürzt), Hotspot; 08:35:26 drei Testserien aufgeräumt, 08:35:27 `sync fertig` (neu 26, gelöscht 3); danach Sperre je Revision (kein zweiter Lauf). Auf der Box: 4 Tobie-Ziele und `ueberraschung`. HA: „Box 1: passt“. Bestanden |
| 6 | Tobie spielt | Echter Tonie mit Zuordnung in HA: Das Hörspiel spielt (dabei auch Probelauf 3.6 teilweise) | Tobie mit Zuordnung aus HA spielt den Eintrag vom NAS über die Klinke; Abheben pausiert, Auflegen spielt an derselben Stelle weiter. Bestanden |
| 7 | Häkchen | Häkchen „Auf die Boxen“ an zwei oder drei Serien. Plakette „Auf Box: Häkchen“ im Filter „Auf den Boxen“. Die Box holt sie | Tobias hat die alten Zuordnungen gelöscht und Häkchen an adrafu, Asterix und Bauernhof Set gesetzt: Plaketten „Häkchen“, „Tobie · nur Folge“, „immer“ stimmen. Je Änderung eine Revision und ein Sync `auswahl_neu`; alte Tobie-Ziele aufgeräumt (08:38:54, gelöscht 3), Häkchen-Serien geholt (bis 08:46:52). Eine Revision mitten im Lauf: Lauf endet normal, danach neu gerechnet. Dazu ein neuer Tonie auf eine Ordner-Folge (`hoerbuch`/`teil-1`): geholt (neu 35), spielt, Trackwechsel. Bestanden |
| 8 | Abwählen, Lesezeichen | Eine Folge einer Häkchen-Serie anhören, Häkchen weg: Die Box löscht die Serie. Häkchen wieder dran: Die Box holt sie, und das Lesezeichen gilt wieder | 8a: Häkchen bei Asterix weg → Revision, Sync `auswahl_neu`, Asterix gelöscht (08:53:51), keine Bestätigung (Box unter 1 GB). 8b–8d mit dem neuen Tonie (`hoerbuch`/`teil-1`, Lesezeichen Track 2): Zuordnung gelöst → neue Auswahl (4 Einträge), Sync löscht `hoerbuch` **nicht**, weil er in der Wiedergabe-Liste steht (Schutz, gewollt); anderer Tobie aufgelegt, „Sync jetzt“ → `hoerbuch` gelöscht (08:56:26). Wieder zugeordnet, geholt, aufgelegt: spielt an der alten Stelle weiter. Bestanden |
| 9 | Altersgrenze, groß | Altersgrenze setzen (Vorschau), Auswahl rund 40 GB. Sync (Hotspot geht). HA zeigt je Box „passt“ oder „es fehlen …“ | Altersgrenze 5 Jahre: „Auswahl: 73 Einträge, 32,4 GB“, keine Rückfrage (nur Zuwachs). HA zeigte sofort „Box 1: passt“ (Befund B7). Sync über das Relais (Stunden), zeitweise auf Akku (läuft weiter, die Regel gilt nur beim Start); die Prozentzahl sprang zurück (B8). Zu Hause im Heim-WLAN neu gestartet und schnell fertig: 22:21 `ok`, 552 neu, frei 22,8 GB. Nebenbei: Auf Akku in der Tasche 72 °C, der Pi drosselte sich kurz selbst (`throttled=0x80008`, weiche Temperaturgrenze), am Lader danach 42 °C; keine Unterspannung. Akkuanzeige sprang beim Anstecken von 21 % auf 52 % (Schätzung des PiSugar aus der Spannung). Bestanden; Blick in HA folgt mit dem neuen Stand |
| 9a | Nachpaket einspielen | Stand `49c1bd8` (Nachpaket B3/B4/B6/B7, B8 und Ladeschutz 94b450b) in HA und am Pi; HA zeigt statt „passt“ die neuen Zustände | 02.12. abends: HA über das HA-Terminal (Sicherung `2026-12-02_2232.tgz`, `REST: 0`), Neustart mit Ja, Protokoll nur „custom integration“. Pi: `git pull` (a8b7658 → 49c1bd8), `install.sh` ohne Fehler; der Start dauerte länger (erste Bibliothek nach dem großen Sync). HA: „Box 1: alles auf der Box“. Bestanden |
| 10 | Zu viel | Altersgrenze so hoch, dass mehr als frei ist: Hinweis „weggelassen“, Filter „Weggelassen“ zeigt die Einträge | 03.12.: Altersgrenze 12 und 18 ergeben nur 90 Einträge, 36,9 GB (die meisten Einträge haben kein Alter); Tobias setzte Häkchen bis 133 Einträge, 56,8 GB. Der laufende Lauf plante noch mit 90 Einträgen (Befund B9); nach `systemctl restart tobiboxd` (10:54) plante die Box mit 133: Vorab-Löschen von 4 Einträgen mit niedrigem Vorrang (Volker Rosin, Rotz 'n' Roll Radio, Lea, Vom Fuchs …), Hinweis „Auf Box 1 ist nicht genug Platz: 4 Einträge fehlen“, der Link öffnet den Filter „Weggelassen“ mit genau diesen 4. Die Zeile „es fehlen X GB“ kommt erst am Ende des Laufs (nicht abgewartet, Tests). Bestanden; dabei Befund B10 |
| 11 | Über 25 % weg | Altersgrenze stark senken: Die Vorschau warnt („Das nimmt N Einträge …“), speichern. Die Box wartet, Hinweis „Box wartet auf Bestätigung“; „Bestätigen“ als Admin: Die Box löscht | |
| 12 | Aufräumen | Lautstärke-Testwerte auf dem Pi zurück (`start`, `max`, `kopfhoerer`), `leerlauf_abschalten = false` entfernen (beides Tobias, später mit dem Lautsprecher) | |

## Befunde

| Nr. | Befund | Entscheidung |
|---|---|---|
| B1 | Im Broker gibt es keine Zugriffsliste. Die Boxen dürfen damit mehr als in `mqtt-konten.md` vorgesehen (z. B. `tobibox/config` schreiben). Für die Abnahme kein Hindernis. | Offen, später mit Tobias (eigener Punkt, nicht Teil von AW5) |
| B2 | Sync über den Handy-Hotspot ist sehr langsam: Tailscale findet keinen direkten Weg zum NAS und läuft über das Relais `fra` (Ping etwa 1,3 s). Zu Hause im selben Netz wäre er direkt. | Kein Fehler der Box-Software. Abhilfe liegt im Netz (z. B. UPnP oder Portfreigabe für Tailscale am Heim-Router); Entscheidung Tobias, nicht Teil von AW5 |
| B3 | Plakette „Tobie · nur Folge“ auch bei einem Einzeltitel, dessen einzige Folge das Tobie-Ziel ist. Nicht falsch, aber irreführend. | Niedrig, später: „nur Folge“ nur zeigen, wenn die Serie mehr als die Ziel-Folgen hat |
| B4 | Bei einem Folgen-Ziel meldet die Bibliothek der Box für jede nicht geholte Geschwister-Folge `folge_fehlt` als WARNING (z. B. `hoerbuch`, eine mp3 neben dem Ziel `teil-1`). Das ist gewollt weggelassen, also nur Lärm. Kein Fehler mit „ß“: Das Ziel war `teil-1`. | Niedrig, später: bei Folgen-Zielen nicht als WARNING melden |
| B5 | Ein Tobie, dessen Ziel gerade erst zugeordnet ist, spielt bis zum Ende des Syncs die Überraschung (`serie_fehlt`), über das langsame Relais einige Minuten. | So gewollt (Design 5.5); Hinweis für die Eltern-Anleitung prüfen |
| B6 | Bleibt ein abgewählter Ordner stehen, weil er in der Wiedergabe-Liste steht, sagt das Protokoll nicht warum (`sync fertig`, `geloescht 0`). Für diese Revision startet die Box danach keinen Lauf mehr (Sperre je Revision); gelöscht wird erst beim nächsten Takt oder mit „Sync jetzt“. | Niedrig, später: eine INFO-Zeile „behalten: spielt / Warteschlange“ |
| B7 | „Box 1: passt“ erscheint schon, wenn nur der Plan aufgeht, auch bevor die Dateien da sind; „passt“ ist außerdem ein komischer Ausdruck (Tobias). | **Tobias, 02.12.:** Vier Zustände je Box: „übernimmt die neue Auswahl“ (Box meldet ältere Revision), „Sync läuft, 44 %“, „alles auf der Box“, „es fehlen … GB, N Einträge weggelassen“ (wie bisher). **Vertragsänderung freigegeben:** neues optionales Feld `sync.prozent` im Box-Status (`mqtt-v1.md` 3.3), gedrosselt (höchstens alle paar Prozent bzw. 30 s); ohne Feld „Sync läuft“. Bau nach der Abnahme |

| B8 | Der Fortschritt des Syncs springt zurück (Schritt 9: 67 % → 61 % bei weiter steigender Dateizahl). Ursache: Die Box nimmt die Prozentzahl von rsync (`--info=progress2`). rsync kennt wegen der schrittweisen Ordnerliste die Gesamtmenge noch nicht und rechnet mit jeder neu gefundenen Datei neu. Mit B7 zeigt HA diese Zahl jetzt an. | Behoben (PL, Tobias: „jetzt beheben“): Die Holen-Läufe haben `--no-inc-recursive` (rsync liest erst die ganze Liste), und die Box meldet in einem Lauf nur steigende Werte. Box-Tests 3736 grün. Wird mit dem Nachpaket nach Schritt 9 auf den Pi gespielt |
| B9 | Eine neue Auswahl wartet, bis der laufende Sync fertig ist (Design 5.5, „Konkurrenz“, G2-14: der Lauf endet normal, danach rechnet die Box neu). Schritt 10 (03.12.): Der Lauf von 08:48:50 UTC plante mit 90 Einträgen (Altersgrenze 12, 4,5 GB); die Häkchen ab 08:50 (bis 133 Einträge, 56,8 GB) kamen erst danach. HA zeigt so lange „übernimmt die neue Auswahl“, über das Relais bis zu Stunden. Gelöscht wird im alten Lauf nichts mehr (`neue_revision_im_lauf`). | **Offen, Tobias entscheidet nach AW5** (Änderung am Design). Vorschlag PL: Bei einer neuen Revision bricht die Box nur das Holen ab, wenn nach einer Sammelzeit nichts mehr kommt, und plant neu; halbe Dateien bleiben in `--partial-dir`. |
| B10 | Der Fortschritt im Auswahl-Modus stimmt nicht. (a) Nach dem Neustart zeigte HA sofort „Sync läuft, 100 %“ und blieb dort: Die Box sucht `Zahl%` in **jeder** rsync-Zeile, auch in der Ordnerzeile `cd+++++++++ 100% Wolf/` (Eintrag mit Häkchen); seit B8 (nur steigende Werte) bleibt der Wert dann für den ganzen Lauf stehen. (b) Davor zeigte der Lauf 4–5 % bei rund 2 GB von 4,5 GB: rsync rechnet die Prozente auf die ganze Auswahl (36,9 GB), Dateien, die schon da sind, zählen nicht. | **Behoben (PL, Tobias 03.12.: „jetzt beheben“):** `_PROZENT` passt nur noch auf echte progress2-Zeilen (Bytes, Prozent, Rate); im Auswahl-Modus rechnet die Box übertragene Bytes gegen `bytes_noetig` des Trockenlaufs (auch beim Warten), im Alle-Modus bleibt die rsync-Zahl. Im Review fiel eine verrutschte Zeile im Warte-Zweig auf (wäre bei zu wenig Platz abgestürzt), korrigiert, mit eigenem Test. Box-Tests 3873 grün. Offen für Tobias: Der Vertrag (`mqtt-v1.md`, `sync.prozent` „Gesamtfortschritt laut rsync“) stimmt im Auswahl-Modus nicht mehr wörtlich; nicht geändert. |

## Wünsche (für später, nicht Teil von AW5)

| Nr. | Wunsch | Stand |
|---|---|---|
| W1 | **Spielen während des Syncs:** Ein Tobie, dessen Ziel gerade geholt wird, spielt, sobald der Anfang da ist, statt bis zum Ende des Syncs die Überraschung (Tobias, 02.12.; Anlass: langsames Relais unterwegs, B2/B5). Offene Fragen: Bibliothek und MPD nach jeder fertigen Datei nachziehen, Verhalten wenn der Sync langsamer ist als das Hören, Lesezeichen und „Gehört“ bei Teil-Folgen. | Notiert, eigenes EGM-Thema |
