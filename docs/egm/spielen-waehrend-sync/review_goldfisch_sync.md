# W1 Spielen während des Syncs: Goldfisch-Review, Schwerpunkt Sync-Seite und `app`

Stand 04.12. · Prüfer: Goldfisch (ohne Gesprächsverlauf) · Gegenstand: `design_draft.md` Rev. 1, Abschnitte 4, 5, 6, 10 bis 13
Gelesen: Entwurf, `concepts_brief.md`, `fakten.md`, `box/src/tobibox/sync.py`, `idle.py`, `app.py`, `syncregel.py`, `auswahl.py`,
`docs/designs/auswahl-je-box.md`, `docs/protocol/core-interface.md`, `mqtt-v1.md`, `data-model.md`. Nichts geändert außer dieser Datei.

## Gesamturteil

Die Richtung stimmt: Ziel zuerst als eigener Teil desselben Laufs, nie zwei rsync gleichzeitig, kein Löschen in der Ziel-Phase.
S1 bis S8 sind im Kern abgedeckt. Aber drei Stellen tragen nicht, so wie sie stehen:

1. `idle` lässt die Anforderung gar nicht durch (G1).
2. Der Weg über `--delay-updates` läuft in die bekannte Partial-Falle (G2).
3. Ein Abbruch der Ziel-Phase lässt die Sitzung hängen (G3).

Dazu kommen mehrere Lücken bei Revision, Aufräumen und dem Datenweg Ziel → Sync.

## Blockierend

### G1 · blockierend · `idle` lässt `ziel_fehlt` nicht durch; Antwortweg fehlt

- **Stelle:** Abschnitt 4, Schritte 2 und 3; 5.1 („Lauf aktiv …: abbrechen“); 6.1 („genau ein `ZielHolen` je `SyncBedarf`“); Abschnitt 10 (Vertragsliste).
- **Beleg:** `idle.py:249-250` (`sync_laeuft` oder `sync_offen` → „ignoriert, laeuft_schon“, kein `SyncStarten`); `idle.py:251-252` (`ZIEL_FEHLT_SPERRE_S` = 60 s
  für **jedes** Ziel); `idle.py:254-256` (`nein(grund)` gibt nur ein Protokoll aus); `core-interface.md:350` und `:382`; `fakten.md` 1.7.
- **Problem:** Der Entwurf lässt `idle` unverändert („wie heute“) und setzt voraus, dass `app` den Auftrag sieht. Das tut es nicht:
  - Läuft schon ein Lauf (genau der Fall, den 5.1 behandelt), kommt kein `SyncStarten` bei `app` an. Der Abbruch für das neue Ziel findet nie statt.
  - Wird ein zweiter Tobie innerhalb von 60 s aufgelegt, wird er ignoriert (`zu_frueh`). Das widerspricht P2 und dem Test „zwei Tobies nacheinander“.
  - Wird derselbe Tobie neu aufgelegt, passiert dasselbe: Die Sitzung startet eine neue 5-s-Antwortfrist, aber es kommt keine Antwort.
  - Verbietet die Regel (Hotspot, Akku unter 10 %, offline) oder das Herunterfahren den Start, gibt `idle` nur ein Protokoll aus.
    Es kommt kein `ZielHolen(geht_nicht)`. Die Sitzung wartet dann die vollen 5 s statt „sofort“ (S5).
  - Der Fall „`bibliothek_da` noch nicht wahr“ (`session.py:421-423`) ist nicht beschrieben.
- **Vorschlag:**
  - `idle` ändert sich ausdrücklich und kommt in die Vertragsliste (Abschnitt 10, `core-interface.md` 5.2):
    - `ziel_fehlt` mit gesetztem `ziel` wird bei laufendem oder offenem Sync **nicht** ignoriert, sondern als `SyncStarten("ziel_fehlt")` mit `ziel` weitergereicht.
    - Die 60-s-Sperre gilt je Ziel (nur dasselbe Ziel binnen 60 s ignorieren).
    - Verbot durch Regel, Netz oder Herunterfahren erzeugt ein `ZielHolen(geht_nicht, grund)`.
  - Zusätzlich prüft die Sitzung beim Auflegen selbst: Steht das Ziel schon in `ziel_holen_laeuft`, wartet sie ohne neues `SyncBedarf`.
  - Alternativ gleich einfacher: `SyncBedarf("ziel_fehlt")` geht an `app` (nicht über `idle`). `app` entscheidet und antwortet immer mit `ZielHolen`. Dann gibt es nur noch **einen** Entscheider.

### G2 · blockierend · `--delay-updates` mit eigenem Partial-Ordner: die Falle ist nicht umgangen

- **Stelle:** 5.3 („Die Falle … greift nicht: ein Schritt holt höchstens eine Serie“); E1; R4; 5.2 (Z5).
- **Beleg:** `sync.py:19-22` (Fund aus CUJ 9: absolutes `--partial-dir` plus `--delay-updates` hält zurückgestellte Dateien **flach unter ihrem Dateinamen**).
- **Problem:**
  - Die Falle betrifft nicht nur zwei Serien. Sie betrifft **jeden** Schritt mit zwei Dateien gleichen Namens.
    Z5 holt „alle übrigen Folgen“ in einem Schritt. Hat jeder Folgen-Ordner einen Track `01.mp3` (der Normalfall), stoßen sie im flachen Partial zusammen
    und rsync bricht mit `rsync_fehler` ab. „Höchstens eine Serie“ schützt nicht davor.
  - Bei Z1 mit `serie.json` plus Folge gilt das auch, sobald die Folge selbst ein `serie.json`-artiges Duplikat hat. Unwahrscheinlich, aber nicht ausgeschlossen.
  - 5.3 sagt, der Partial-Ordner werde **vor jedem Schritt geleert** und beim nächsten Lauf wieder. Dann gehen bei Abbruch, Neustart der Box
    (mitten in Z1) und Tobie-Wechsel alle halb geholten Dateien verloren. Das widerspricht 5.1 („Halbe Dateien bleiben im Partial“).
    Über das Relais ist das teuer: Eine große Folge beginnt bei jedem Wechsel von vorn.
  - `_raeume_vorarbeit` (`sync.py:661-674`) und `_raeume_teildateien` kennen `.rsync-partial-ziel` nicht. Der Entwurf muss die Aufräumregeln nennen.
- **Vorschlag:** Kein `--delay-updates`. Besser ein **Staging-Ordner je Folge**:
  - rsync holt den Folgen-Ordner in `<var oder Nachbar von medien>/.ziel-neu/<serie>/<folge>/` (gleiches Dateisystem, außerhalb der Medien, mit `--temp-dir` wie heute).
  - Nach Prozessende (Code 0) benennt die Box den Ordner mit `os.rename` atomar in den Medienordner um.
  - Bei Abbruch bleibt das Staging liegen und der nächste Versuch setzt fort.
  - Die Aufräumregel: Staging nur löschen, wenn die Folge nicht mehr Ziel ist oder älter als 3 Tage.
  - Das ist weniger rsync-Magie, löst die Falle und gibt E1 („Folge ganz oder gar nicht“) sauber her. Einzeldateien bleiben wie bisher.
  - Z5 wird ohne Staging nur für Einzeldateien nutzbar oder je Folge ein Aufruf. Siehe auch G14.

### G3 · blockierend · Ziel-Phase wird von B9 und anderen Abbrüchen getroffen; Sitzung hängt

- **Stelle:** 5.1, 5.5, 6.1, Zeile „Warten (ohne Frist, S4)“ in 7.2; Abschnitt 4, Schritt 7.
- **Beleg:** `sync.py:343-354` (`holen_revision`, `holen_abbrechen`); `sync.py:601-606` (`_holen_revision` wird in `_rsync_holen` gesetzt);
  `app.py:632-668` (B9: Nach 60 s Ruhe bricht `_holen_abbrechen` das Holen ab und startet `SyncStarten("auswahl_neu")` ohne Ziel).
- **Problem:**
  - Nutzt die Ziel-Phase `_rsync_holen`, kann B9 sie abbrechen, sobald eine neue Revision kommt. Der neue Lauf kennt das Ziel nicht.
    Die Sitzung wartet bis zur 120-s-Frist (S5) und fällt zurück, obwohl nur ein Neustart nötig wäre.
  - Dasselbe gilt für Akku-Tiefstand, Netz weg (`setze_netz`), Dienstende und `SyncAbgebrochen("regel")`. Nur die Fehlerfälle aus 5.5 senden ein `ZielHolen(geht_nicht)`.
  - Im S4-Warten **ohne Frist** bleibt `ziel_holen_laeuft` gesetzt, wenn ein Abbruch kein `ZielHolen` auslöst.
    Das Kind wartet ewig mit Ring „lädt“, der Tobie liegt, nichts geschieht.
  - Nach dem Rückfall holt das Ziel erst der Hauptteil in alphabetischer Reihenfolge. Ein Takt- oder „Netz wieder da“-Lauf
    startet **keine** Ziel-Phase mehr (kein neues Auflegen). S3 greift dann sehr spät.
- **Vorschlag:**
  - Die Ziel-Phase setzt `_holen_revision` nicht (B9 darf sie nicht abbrechen). B9 wirkt erst im Hauptteil.
  - `app` ist der **eine** Ort, der `ZielHolen` ausgibt, und zwar zentral in `_melde_an_sync` bei **jedem** `SyncFertig` und `SyncAbgebrochen` (je offenem Ziel).
    So bleibt nie ein Ziel auf „läuft“ stehen.
  - `app` hält ein `offenes_ziel`, abgeleitet aus dem Kern: Ein Tobie liegt, sein Ziel fehlt, nicht „stumm“.
    `Sync.start` fragt es bei **jedem** Lauf ab (auch Takt, Netz neu, `auswahl_neu`) und beginnt dann mit der Ziel-Phase.
    So bleiben Neustart, Regel und S3 nach Netzverlust von selbst richtig.

## Wichtig

### G4 · wichtig · Zustände der Sitzung: Lücken und ein Wettlauf

- **Stelle:** 7.2 (Zeilen „Warten“ mit Frist, „Warten (ohne Frist, S4)“), 5.5 („Ziel-Phase fertig: `ZielHolen(fertig)`“), 6.2.
- **Problem:**
  - **Wettlauf:** `fertig` kann vor dem letzten `BibliothekGeladen` ankommen (das Laden dauert etwa 1 s, neue Dateien kosten mehr).
    Die Zeile „`fertig` und Folge fehlt weiter → `beendet`“ beendet dann ein Hörspiel, dessen Folge gerade eintrifft.
  - **Fehlende Zeile:** Warten **mit** Frist plus `ZielHolen(fertig)` und die Zielfolge fehlt weiter (die `serie.json` nennt eine Folge, die die NAS nicht hat).
    Es gibt keine Zeile, die Sitzung wartet zwecklos bis 120 s.
  - **Frist beim erneuten Auflegen:** „120 s ab Auflegen“ startet bei jedem neuen Auflegen neu. Wer den Tobie ständig neu auflegt, erreicht nie den Rückfall.
- **Vorschlag:**
  - `app` sendet `fertig` und jedes `geht_nicht` erst **nach** dem Neuladen der Bibliothek, das auf den letzten Schritt folgt (Reihenfolge `BibliothekGeladen`, dann `ZielHolen`).
  - Eine Zeile ergänzen: Warten mit Frist, `ZielHolen(fertig)` und Ziel fehlt weiter → sofort Rückfall.
  - Die Frist hängt am Ziel und am Lauf, nicht am Auflegen (der erste Beginn zählt, solange der Tobie derselbe ist).

### G5 · wichtig · Datenweg Ziel → Sync unvollständig; Z1 ist zwei Schritte

- **Stelle:** 5.1 (`SyncStarten.ziel: (serie_id, folge | None)`), 5.2 (Z1 bis Z4), 6.1.
- **Beleg:** `fakten.md` 2.2 (Folge 1 steht erst in `serie.json`; Serien-ID → Ordner nur in `Auswahl.eintraege`; Lesezeichen in `z.zeiger`); `app.py:117-125` (`_ziel_in_auswahl`).
- **Problem:**
  - `SyncStarten.ziel` enthält weder den Ordner noch die Lesezeichen-Folge. Wie `Sync` an beides kommt, steht nirgends.
  - „Fehlt kein Lesezeichen: Folge 1“ geht nur **nach** dem Lesen von `serie.json`. Z1 sind also zwei rsync-Aufrufe (erst `serie.json`, dann die Folge).
    Auch Z2 bis Z4 brauchen die Reihenfolge aus `serie.json`, nicht die alphabetische.
  - Die Lesezeichen-Folge steht nur als Dateiname im Zeiger. Sie muss gegen die Reihenfolge der `serie.json` aufgelöst werden (`_passt_zu_folge`, `pointer.py`).
  - Die Dauer im Relais (R2) ist damit eher sechs als fünf Aufrufe.
- **Vorschlag:** Zielangaben als kleines Objekt: `Ziel(serie_id, ordner, folge | None, lesezeichen_datei | None)`. `app` füllt Ordner und Lesezeichen aus `Auswahl` und Zeiger.
  Z1a: `serie.json` holen und lesen. Z1b: die Lesezeichen-Folge. In 5.2 benennen. Die Zeit bis zum ersten Ton in R2 entsprechend messen.

### G6 · wichtig · Revision ändert sich, Ziel fliegt aus der Auswahl, Ordner wird gelöscht

- **Stelle:** fehlt im Entwurf. Berührt 5.1, 5.4, Abschnitt 6.
- **Beleg:** `auswahl-je-box.md` 5.4/5.5 (Aufräumen, Revisionsprüfung vor jedem Löschen, G2-14); `sync.py:884-911` (Vorab-Löschen und Aufräumen schützen nur spielende Datei und Warteschlange laut `_fest_ordner`); `app.py:754-776`.
- **Problem:**
  - Neue Revision mitten in der Ziel-Phase: Läuft sie bis zum Ende (nach G3 ja), prüft sie die Revision nicht neu. Ist das Ziel in der neuen Revision weg
    (Häkchen entfernt, Altersgrenze, `weggelassen`), hat die Box etwas geholt, das der Hauptteil danach sofort abräumt.
  - Das Aufräumen kann gerade das Ziel löschen, auf das ein Tobie wartet. Geschützt ist nur, was MPD spielt. Ein **wartender** Tobie liegt nicht in MPD.
    Die Sitzung wartet auf eine Folge, die weggeräumt wird, bis zum Rückfall nach 120 s.
  - Löschen in einem Ordner, der gerade Ziel ist: Der Hauptteil benennt ihn in `.loeschen-<n>` um; die Staging- oder Partial-Reste bleiben (siehe G2).
  - Das Ziel steht nach der Auswahl „weggelassen“ (P6) und wird in einem früheren Lauf geholt: Der Entwurf sagt nicht, ob es dann gelöscht wird.
- **Vorschlag:** Die Ziel-Phase prüft nur am **Start** gegen die gültige Auswahl (wie P5/P6). Das Ziel eines liegenden Tobies zählt im Hauptteil als
  „fest“ (wie die spielende Serie), solange der Tobie liegt. Das braucht einen Satz in 5.4 oder 6.1 und einen Test („Revision ohne das Ziel kommt während Z1“;
  „Aufräumen trifft das wartende Ziel nicht“).

### G7 · wichtig · Nach jeder Ziel-Phase folgt ein voller Hauptteil

- **Stelle:** Abschnitt 4 Schritt 6 („Danach der Hauptteil wie heute“); 5.1, letzter Punkt (Lockerung von `wartet`).
- **Beleg:** `app.py:766-777` (`_ziel_fehlt_gesperrt`: bei `sperre == revision` und `wartet_aktiv()` ist `ziel_fehlt` für alle gesperrt, genau damit nicht jede Karte einen Lauf auslöst);
  `sync.py:820-866` (Liste und Trockenlauf über die ganze Quelle).
- **Problem:** Die Sperre soll verhindern, dass jeder Tobie einen vollen Lauf auslöst. Der Entwurf hebt sie im Zustand `wartet` auf und hängt den Hauptteil immer an.
  Dann kostet **jedes** Auflegen eines fehlenden Ziels eine komplette Planphase über das Relais (Liste, Plan, Trockenlauf; Minuten, R1), auch wenn die Revision fertig ist
  oder auf Bestätigung wartet und nichts Neues ansteht. Im Zustand `wartet` holt der Hauptteil zudem erneut nur das, was ohne Löschen passt.
- **Vorschlag:** Ein Modus „nur Ziel-Phase“: Ist die Revision fertig oder `wartet` (Sperre gesetzt), endet der Lauf nach der Ziel-Phase mit `SyncFertig`.
  Der volle Hauptteil läuft nur, wenn er sowieso dran wäre (Takt, `auswahl_neu`, Bestätigung). Das lockert die Sperre nur für die Ziel-Phase und spart Relais-Last.

### G8 · wichtig · Abbruchstellen und Neustart: Phasen, Regel, Gründe, Latenz

- **Stelle:** 5.1 (Netz-Phase / lokale Phase; „sofort neu starten“).
- **Beleg:** `sync.py:348-354` (die Garantie „Prüfung und Anforderung ohne `await`“); `sync.py:403-409` (`_abbruch_grund` behält nur den **ersten** Grund);
  `sync.py:884-911` (Vorab-Löschen, Aufräumen); `app.py:657` (B9 prüft `sy.erlaubt()` vor dem Neustart); `sync.py:1129-1139` (`ABBRUCH_WARTEN_S`, SIGTERM, dann SIGKILL).
- **Problem:**
  - Es gibt heute **keine** Phasenmarke außer `_holen_revision`. „Netz-Phase“ vs. „lokale Phase“ braucht eine neue, und sie muss ohne `await` zwischen Prüfung und
    Anforderung gesetzt und gelöscht werden. Zwischen dem Ende der Liste (`_pruefe_abbruch`) und dem Beginn des Löschens liegt ein Fenster. Der Entwurf sagt das nicht.
  - Der Neustart für das Ziel prüft die Regel nicht. B9 tut es (`erlaubt()`). Mit `nur_ziel` ist die richtige Regel „Ziel-Regel“; sonst stoppt der Lauf und der neue Lauf wird abgelehnt: Ziel weg, kein `ZielHolen`.
  - Der Abbruchgrund bleibt der erste. Kommt zwischen Anforderung und Ende ein Akku-Tiefstand oder `dienst_beendet`, bleibt der Grund `ziel`, und `app` startet neu, statt zu beenden.
  - Entprellung: Nur „derselbe Tobie“ ist entprellt. Wechselt das Kind schnell zwischen vier Tobies, gibt es vier Abbrüche; jeder wartet bis 10 s auf rsync (`ABBRUCH_WARTEN_S`) und
    wiederholt die Verbindung über das Relais. Dazu gehört ein Satz mit einer kurzen Ruhefrist (zum Beispiel 3 s) oder eine bewusste Entscheidung „kein Schutz“.
- **Vorschlag:** In 5.1 die Phasenmarke benennen (`_abbruch_erlaubt`, gesetzt je Phase wie `_holen_revision`) und Erst-Grund-gewinnt nutzen: Neustart nur, wenn der Grund noch `ziel` ist
  und die Ziel-Regel erlaubt. Ein Test je Fall.

### G9 · wichtig · Teil-Serien: `weicht_ab` verdeckt, was fehlt (R3 ist beantwortbar)

- **Stelle:** 12, R3 („Prüfen“); 5.5 („Schon geholte Folgen bleiben“).
- **Beleg:** `auswahl.py:667-695`: Bei einem Eintrag „ganze Serie“ (`z.ganz`) prüft `weicht_ab` nur, ob der **Ordner** lokal da ist, nicht die Folgen.
- **Problem:** Bricht die Ziel-Phase ab und läuft kein Hauptteil mehr (Regel, Netz, G7), liegt eine Teil-Serie auf der Box. Dann meldet `weicht_ab` „keine Abweichung“.
  `auswahl_neu` löst nichts aus. Der Rest kommt erst mit dem nächsten Takt-Lauf. Das ist kein Falschalarm, sondern ein stilles Verschlucken.
  Dazu zählt `scanne_lokal` die Teil-Serie als vorhanden; die Größenrechnung des Plans stimmt trotzdem, weil die Dateigrößen aus der Quelle kommen.
  Das ist noch zu prüfen.
- **Vorschlag:** In R3 die Antwort festhalten: Der Rest kommt über den Takt, und `auswahl_neu` löst es nicht aus. Entscheiden, ob das reicht
  (Takt ist so oder so sicher), und es im Entwurf sagen. Test: Teil-Serie plus neue Revision.

## Klein

### G10 · klein · Z0: leere Liste, uneinheitliche Fehlerwege

- **Stelle:** 5.2 (Z0), 5.5.
- **Problem:** Eine leere `--list-only`-Liste für den Ordner (Ziel nicht auf der Quelle) ist kein Fehlercode von rsync; der Entwurf sagt nicht, dass das `geht_nicht(nicht_gefunden)` ist (sonst käme `fertig`).
  `kein_platz` in Z0 lässt den Hauptteil laufen, alle anderen Fehler beenden den Lauf: Das ist nicht begründet. Die Platzprüfung verlangt Platz für das **ganze** Ziel,
  obwohl für den Start eine Folge reicht. Bei knappem Platz verliert das Kind so das Warten.
- **Vorschlag:** Leere Liste = `geht_nicht(nicht_gefunden)`; die Wirkung aller Fehler in einer Tabelle (Ziel-Phase endet / Lauf endet / Hauptteil läuft). Platz für die erste Folge plus Reserve genügt für den Start.
  Der Rest wird in den Schritten geprüft.

### G11 · klein · `SyncAbgebrochen("regel")` nach erfolgreicher Ziel-Phase

- **Stelle:** 5.4, Absatz „Hauptteil“.
- **Beleg:** `app.py:610-613` (neu laden nur bei `SyncFertig` mit `neu` oder bei Abbruch mit `geloescht`); `app.py:614-619` (Grund `regel` löst `_nach_lauf` nicht aus); `mqtt-v1.md:190` (`ergebnis`, `neu`).
- **Problem:** HA sieht „abgebrochen / regel“, obwohl die Box das Ziel geholt hat. `neu` ist 0. Der Entwurf gleicht das in 6.2 teilweise aus (Neuladen nach jedem Abbruch mit Ergebnis), nennt aber die
  Statusanzeige nicht.
- **Vorschlag:** Endet der Lauf nach der Ziel-Phase, meldet er `SyncFertig(neu=…)` und schreibt „Rest wartet auf die Regel“ nur ins Protokoll. Das ändert HA nicht (S8).

### G12 · klein · `sync.prozent` „bleibt 0“ widerspricht dem Vertragstext

- **Stelle:** 5.2 letzter Absatz, Abschnitt 9.
- **Beleg:** `mqtt-v1.md:190`: `prozent` steht nur, **wenn die Box die erste Zahl hat**; sonst fehlt es oder ist `null`.
- **Problem:** „Prozent bleibt 0“ ist erlaubt, wirkt in HA aber wie ein hängender Lauf. Der Vertrag lässt `null` ausdrücklich zu. Auch S8 („Sync-Zeile mit Prozent“) ist damit erfüllt.
  Der neue Abbruchgrund `ziel` erscheint als Freitext im `grund`; `mqtt-v1.md` bleibt unverändert (bestätigt).
- **Vorschlag:** In der Ziel-Phase `prozent` weglassen (null). Ab Hauptteil wie heute.

### G13 · klein · Schreiblast und `data-model.md`

- **Stelle:** Abschnitt 10 (letzter Punkt), 5.2 (`var/ziel.filter`), 6.2.
- **Beleg:** `data-model.md:201` und `:410` führen `var/auswahl.filter` in der Dateitabelle und im Schreibbudget; `data-model.md:413` (höchstens eine Schreibung von `dauern.json` je Laden, nur bei Änderung).
- **Problem:** `var/ziel.filter` ist dieselbe Art Datei wie `auswahl.filter`. „Keine Änderung, falls …“ stimmt nicht, wenn die Dateitabelle die Dateien führt (dort steht sie schon).
  Der Entwurf rechnet die Last nicht: bis zu 6 Filter-Schreibungen je Ziel; ein Neuladen der Bibliothek je Schritt (bis 5 je Ziel),
  jedes mit einer `dauern.json`-Schreibung von rund 350 KB, weil jede neue Folge Einträge ändert. Wechselt das Kind den Tobie, vervielfacht sich das.
- **Vorschlag:** `data-model.md` 1.6/1.7 eine Zeile (oder `ziel.filter` unter `/run`, falls es das Verzeichnis gibt). Die Zahl in 6.2 nennen
  (zum Beispiel: nach Z1 und am Ende neu laden, dazwischen nur, wenn das Kind es braucht, S4). `dauern.json` nur beim letzten Laden eines Schritts schreiben.

### G14 · klein · Vereinfachung und kleine Nachträge

- Z2 bis Z4 plus Z5 als zwei Sonderfälle lassen sich als eine Schleife schreiben: „je fehlende Folge ein Schritt, in der Reihenfolge der `serie.json`, nach N=3 den Rest in einem Schritt“.
  Mit Staging (G2) ist der Rest-Schritt je Folge ein eigenes Rename. Das macht Z5 zum Sonderfall mit klaren Grenzen. Einfacher wäre „immer je Folge, kein Rest-Schritt“, wenn R2 es erlaubt.
- `ZielHolen` mit drei Ständen reicht auf zwei zu kürzen: `laeuft` und `aus(grund | fertig)`. `ziel_holen_laeuft` ist dann die ganze Wahrheit der Sitzung.
- E7: Ein Ton `holen` für drei Anlässe (Beginn, Umschalten, Pause). Beim Umschalten (S3) folgt der Ton auf ein laufendes Hörspiel. Das ist gewollt, sollte in `box-software.md` als bewusst vermerkt sein.
- Zwei Boxen: kein Befund für diese Seite. Jede Box hat ihren eigenen Lauf, `var/`, Staging und Revision. Beide ziehen über dasselbe Relais und teilen die Bandbreite; das ist kein Entwurfsfehler.
  Ob der rsync-Daemon der NAS genug gleichzeitige Verbindungen für zwei Boxen mit je einem Aufruf je Schritt erlaubt, ist nicht geprüft (kein Hinweis auf eine Grenze gefunden).

## Antworten auf die Fragen

- **S1 bis S8:** im Kern erfüllt. S5 („sofort“) nur, wenn G1 behoben ist. S6 nur mit dem durchgereichten `warnung_prozent` und der Prüfung im Neustart (G8).
  S8 (HA unverändert): `mqtt-v1.md` bleibt unverändert, wenn `prozent` in der Ziel-Phase weggelassen wird (G12).
- **Widerspruch zum Bestand:** `idle` (G1), die Partial-Falle `sync.py:19-22` (G2), B9 und `holen_revision` (G3), `_ziel_fehlt_gesperrt` im Zustand `wartet` (G7), `weicht_ab` (G9).
- **Fehlende Fälle:** Revision mitten in der Ziel-Phase, Ziel aus der Auswahl, Aufräumen des wartenden Ziels (G6); Neustart mitten in Z1 (G2); derselbe Tobie neu aufgelegt (G1, G4);
  zwei Boxen (G14, kein Befund); Abbruch ohne `ZielHolen` (G3).
- **Zu kompliziert:** Der Ablauf Z0 bis Z5 mit `--delay-updates` (G2, G14). Einfacher: Staging je Folge mit `rename`, Schleife je Folge, `app` als einziger Entscheider mit einem `offenen_ziel` (G3).
