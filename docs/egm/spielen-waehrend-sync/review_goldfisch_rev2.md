# Spielen während des Syncs (W1): Goldfisch-Review Rev. 2

Stand 04.12. · Prüfer: Goldfisch (frisch, ohne Vorwissen) · Gegenstand: `design_draft.md` Rev. 2, nur die neuen Teile (Track-Ebene K14, offenes Ziel in `app`, `idle`, Sitzungstabelle 7.2 mit Rückfall K3, Modus „nur Ziel-Phase“).

**Gelesen:** `design_draft.md`, `resolve.md`, `concepts_brief.md`; Code: `sync.py` (Start, `_lauf`, `_durchfuehren_auswahl`, `_lauf_wartet`, Filter, Teildateien), `auswahl.py` (`baue_filter`), `app.py` (`_melde_an_sync`, `_sync_starten`, `_bibliothek_neu_laden`, Takt), `idle.py` (`_sync_bedarf`, `_auswerten`, Zustand), `core.py` (Ablauf der Teilautomaten), `session.py` (`_auflegen`, `_start`, `_rest_regel`, `_lesezeichen`, `_folge_zu_ende`, `_springen`, `_takt`), `pointer.py`, `library.py`, `dauerspeicher.py`, `player.py` (`abspielen`, `_vorhandene_tracks`, `_add`), `gehoert.py`, `syncregel.py`; Vertrag `core-interface.md` (SyncBedarf, SyncStarten, Zeilen um 660 bis 680). `docs/data-model.md` und `auswahl-je-box.md` nur punktuell.

Die Befunde der ersten zwei Prüfer wiederhole ich nicht. Gesamtbild: Die Richtung trägt. Zwei Stellen sind aber noch nicht baubar (R2-1, R2-2).

---

## Blockierend

### R2-1 `ZielHolen(ende)`: Zeitpunkt, Zuordnung und Wege ohne Lauf sind nicht eindeutig

**Stelle:** 5.5 (Tabelle), 6.1, 6.2 „Reihenfolge“, 6.3.

**Beleg:** `sync.py:361-376` (`start` meldet bei `regel` ein `SyncAbgebrochen` ohne `SyncGestartet`), `sync.py:421-444` (`_lauf`), `app.py:597-626` (`_melde_an_sync`: `regel`, `nicht_eingerichtet`, `nichts_zu_holen` lösen kein `_nach_lauf` aus), `app.py:952-975` (`_sync_starten`: `sync.start` kann still `False` liefern), `app.py:837` (Takt ruft `sync.takt()` am Befehlsweg vorbei).

**Problem:**

1. **Zwei Bedeutungen von „Ende“.** Die Tabelle 5.5 meldet `ende` mitten im Lauf („Ziel-Phase fertig“, `kein_platz`, `nicht_auf_nas`), danach läuft der Hauptteil weiter. 6.1 sagt dagegen: „genau ein `ZielHolen(ende)` je Laufende“, und 6.2 schiebt es hinter das letzte `BibliothekGeladen` des Laufs. Der Hauptteil kann Stunden dauern. Dann bleibt `holen` in der Sitzung stundenlang auf „läuft“, obwohl die Ziel-Phase längst fertig ist. Folge: S4-Warten auf ein Ziel, das gar nicht mehr geholt wird (nur das 10-min-Netz fängt es), und `SyncBedarf` für andere Tobies wird als „holt schon“ behandelt. Es muss festgelegt werden: `ende` gehört zur **Ziel-Phase** (also genau einmal je Ziel-Phase, auch wenn der Lauf danach weitergeht), nicht zum Lauf.
2. **Welches Ziel?** 6.1 sagt „für das Ziel, das gerade geholt wurde“, 6.3 hat nur das „offene Ziel“. Beim Ersetzen (A läuft, Tobie B wird aufgelegt) gibt es zwei Meldungen für A (`ende("ersetzt")` sofort, dann bei `SyncAbgebrochen("ziel")` am Laufende noch eins). Schlimmer: Zum Zeitpunkt des Abbruch-Endes ist das offene Ziel schon B. Meldet `app` „offenes Ziel“, geht `ende(B, "ziel")` an die Sitzung, die auf B wartet, und löst den Rückfall für B aus, obwohl B gleich startet. `app` braucht je Lauf ein eigenes Feld „Ziel dieses Laufs“ (beim Start gesetzt, beim Ende gelesen und gelöscht) und eine Regel gegen doppelte Meldungen.
3. **Wege ohne Lauf.** Es gibt Antworten, die nie ein Laufende sind: `SyncAbgebrochen("regel")` aus `start`, `nicht_eingerichtet`, `nichts_zu_holen` (gesperrtes Ziel), und der Fall `sync.start` liefert `False`, weil zwischen Idle-Entscheidung und Start ein Takt-Lauf begann (kein Ereignis). Für alle muss `app` die 5-s-Antwort selbst geben. Die Tabelle 5.5 nennt `nicht_eingerichtet` und `laeuft_schon` nicht.
4. **Takt-Läufe** (`app.py:837`) laufen am Befehlsweg vorbei. Hat `app` ein offenes Ziel, beginnt der Lauf mit Ziel-Phase, aber die Sitzung hat nie `laeuft` gesehen. Kommt später ein Tobie mit demselben Ziel, muss `app` ein `laeuft` nachreichen (Ziel-Phase aktiv) oder ein `ende` (Ziel-Phase vorbei). Das steht nirgends.

**Vorschlag:** Eine kleine Zustandstabelle in 6.1: je Lauf `lauf_ziel` und `phase` (`ziel` / `haupt` / `aus`). Regeln: (a) `laeuft` bei Ziel-Phase-Beginn und als Antwort auf jede Anfrage, solange `phase == ziel` für dasselbe Ziel; (b) genau ein `ende` beim Verlassen von `phase == ziel` (aus jedem Grund, auch Abbruch), danach `lauf_ziel = None`; (c) `ersetzt` ist kein eigenes Ende, sondern der Grund des Endes des alten Ziels, und es kommt erst, wenn der alte Lauf wirklich aufhört; (d) Antworten ohne Lauf kommen direkt als `ende(grund)`. Die Reihenfolge „nach dem letzten `BibliothekGeladen`“ gilt für das Ende der Ziel-Phase (kurze Wartezeit), nicht für das Laufende.

### R2-2 Ende eines Stücks (Teilfolge) ist nicht das Ende einer Folge: Player, Sitzung und „Gehört“

**Stelle:** 5.3, 7.2 (Zeilen „Folge oder Teilfolge zu Ende“, „S4“), 7.3 (letzter Absatz).

**Beleg:** `session.py:711-736` (`_folge_zu_ende` setzt Zeiger auf die nächste Folge und `beendet`), `session.py:832-865` (`_springen`, `pointer.weiter`: `pointer.py:144-152`), `gehoert.py:414-421` und Kopf `gehoert.py:16` (`FolgeZuEnde` beendet die Sitzung mit `ende_der_folge`), `docs/designs/gehoert.md:39` (fertig: 80 % der Dauer, „ohne bekannte Dauer mindestens 60 s“), `player.py:185-206`.

**Problem:** Spielt die Box eine Teilfolge, ist `Abspielen.tracks` gekürzt (7.3). MPD meldet dann `FolgeZuEnde` am Ende des Stücks. Das ist für die Sitzung eine Folge **in Bewegung**, für alle anderen Teile aber ein echtes Folgenende:

1. **„Gehört“** sieht dasselbe `FolgeZuEnde`, schließt die Sitzung mit `ende_der_folge` und zählt sie als **fertig**: Die Dauer der Teilfolge ist unbekannt (Tracks fehlen, `_folge_dauer_s` in `app.py:571-581` liefert `None`), dann gilt „mindestens 60 s“. Der Kind hat ein Hörbuch also nach einer Minute „fertig gehört“. Das ist falsch, und der Entwurf (R5) nennt nur die Überraschung. Dazu beginnt nach S4 eine neue „Gehört“-Sitzung derselben Folge (`neues_mal`?).
2. **Fehlende Zeile:** Das Stück endet, während inzwischen der nächste Track angekommen ist (Neuladen lief im Hintergrund, die MPD-Warteschlange kennt ihn aber nicht). 7.2 hat nur die Zeile „nächster Track fehlt“. Gebraucht wird eine Zeile „`spielt`, `FolgeZuEnde`, Folge noch nicht zu Ende laut Soll-Liste, nächster Track jetzt da“: `Abspielen` ab dem nächsten Track (ohne Ton, ohne `beendet` und ohne `Pausieren("folgenende")`), mit kurzer Lücke.
3. **`Vor` im Spielen** (`pointer.weiter` springt innerhalb der Soll-Liste auf den nächsten Track, auch wenn er fehlt): `Abspielen` bekommt eine leere Liste, der Player meldet `nichts_zu_spielen` / `datei_fehlt`. 7.2 sagt nur „Warten, `Vor`: nichts“ und 7.3 nur Folgen-Ebene. Es fehlt „Vor auf fehlenden Track“ (S4-Warten oder Hinweiston).
4. **Zeiger und Zurück:** `Zurück` auf einen Track vor dem Lesezeichen (kommt in der Ziel-Phase zuletzt) spielt, weil der Player Lücken überspringt, still den aktuellen Track neu. Harmlos, aber zu nennen.

**Vorschlag:** `FolgeZuEnde` bekommt ein Feld `teil: bool` (oder `Abspielen` bekommt `ende_ist_folgenende`). Der Player setzt es, wenn die Liste gekürzt war. Sitzung und „Gehört“ behandeln `teil=True` wie einen Track-Wechsel ohne Folgenende (Gehört: Sitzung bleibt offen, solange sie in 30 Minuten weitergeht). Die Tabelle 7.2 bekommt die Zeilen aus 2 und 3.

---

## Wichtig

### R2-3 Gekürzte Liste ohne laufendes Holen schneidet Tracks ab; Einträge können nie verfallen

**Stelle:** 5.3 („Ein Eintrag fällt weg …“), 7.3 (Abspielen einer Teilfolge), 7.2 (S4 nur bei `holen`).

**Beleg:** `player.py:185-206` (heute werden Lücken übersprungen, es wird weitergespielt), Entwurf 7.3 letzter Absatz.

**Problem:** Der Schnitt „bis vor den ersten fehlenden Track“ gilt im Entwurf immer. Hat die Box eine Teilfolge im Eintrag, aber **kein** `holen` für diese Serie (Takt-Lauf noch nicht dran, Netz weg, Dienst-Neustart: das offene Ziel ist nicht gespeichert, 6.3), endet die Wiedergabe an der Lücke und springt zur nächsten Folge. Tracks hinter der Lücke gehen verloren, obwohl sie da sind (heute würden sie gespielt). Dazu: Fällt ein Track auf dem NAS weg, nachdem Z0 den Eintrag schrieb, wird die Teilfolge nie vollständig. Der Eintrag hat nur die Auflöse-Bedingungen „alle Tracks da“ und „Serie weg“. Dauerhafte Lücke.

**Vorschlag:** (a) Kürzen nur, wenn `holen` für diese Serie gilt. Sonst alle vorhandenen Tracks wie heute. (b) Eintrag trägt einen Zeitstempel; älter als z. B. 24 Stunden und kein laufendes Holen: Eintrag ignorieren oder löschen. (c) Z0 ersetzt den Eintrag der Folge immer vollständig (nicht ergänzend).

### R2-4 Teilfolgen entstehen auch ohne Eintrag: R4 ist durch W1 häufiger, nicht „kein neues Verhalten“

**Stelle:** 12 (R4), 5.1 („Abbruch … Holen des Hauptteils“).

**Beleg:** `sync.py:569-612` (Abbruch im `_rsync_holen` mitten in einer Datei), `library.py:191-209` (`_folgen_ordner` liest, was im Ordner liegt), `pointer.py:82-86` (`track >= len(tracks)` setzt auf Track 0).

**Problem:** Neu in W1: Jede Anfrage für ein anderes Ziel bricht das Holen des Hauptteils ab (5.1). Das kann mitten in einer Ordner-Folge passieren. Danach sieht die Bibliothek (ohne Eintrag) eine kürzere, scheinbar vollständige Folge. Ein Tobie, dessen Lesezeichen weiter hinten steht, spielt wegen `track_fehlte` ab Track 0 und springt am (kurzen) Ende zur nächsten Folge. Das Lesezeichen geht still verloren. Das war vorher selten (Abbruch nur durch Netzverlust oder B9), jetzt kommt es beim normalen Gebrauch vor.

**Vorschlag:** Der Hauptteil kennt die Quellen-Liste schon (`parse_list_only`, `sync.py` Schritt 1). Er soll den Eintrag für alle Ordner-Folgen im Plan mit fehlenden Tracks genauso schreiben wie Z0. Kosten: ein Vergleich, eine kleine Datei.

### R2-5 Lesezeichen-Ablauf und Restregel verschieben den Start; die Ziel-Phase holt aber ab dem alten Lesezeichen

**Stelle:** 5.1 (`Ziel.lesezeichen_track`), 5.2 (Start-Folge ab Lesezeichen-Track), 7.3 („Nach dem Warten prüft der Start …“).

**Beleg:** `session.py:232-262` (`_lesezeichen`: nach `lesezeichen_tage` = 14 Tage von vorn, Track 0), `session.py:186-229` (`_rest_regel`: nächste Folge), `session.py:305-355` (`_start` wendet beides erst beim Start an).

**Problem:** Ist das Lesezeichen älter als 14 Tage (nach einem Urlaub: genau der Fall, für den Hotspot-Sync gedacht ist), startet die Box später bei Track 0. Die Ziel-Phase aber holt die Tracks **ab dem Lesezeichen-Track** zuerst und die Tracks davor ganz zuletzt (nach den nächsten drei Folgen). Die Box wartet dann auf Track 0, bis alles andere geholt ist, und fällt nach 2 Minuten zurück. Der Entwurf löst das mit „kann wieder Warten sein“, aber dieses zweite Warten hat keinen Auslöser für ein neues Holen und keine Frist. Die Restregel kann erst auswerten, wenn die ganze Folge (Dauern) da ist, wird also bei Teilfolgen übersprungen (`dauer_unbekannt`), das ist in Ordnung.

**Vorschlag:** Die Sitzung füllt `lesezeichen_track` mit dem **wirksamen** Start: Ablauf-Regel (braucht nur Zeiger und Uhr, keine Dauern) vorher anwenden. Dann stimmt der Ziel-Startpunkt. Den Satz „zweites Warten“ in 7.3 streichen oder die Frist dort ausdrücklich neu setzen.

### R2-6 rsync sortiert Bytes: „kurz länger warten“ kann viele Tracks bedeuten

**Stelle:** 5.2 (Schleife), 5.3 („Bekannte Grenze“).

**Beleg:** `sync.py:1003-1038` (ein rsync-Aufruf je Schritt, Reihenfolge bestimmt rsync), Entwurf 5.3.

**Problem:** Hörbücher mit Namen ohne führende Null (`1.mp3` … `100.mp3`) sind üblich. Liegt das Lesezeichen bei `2.mp3`, holt der Schritt „ab Lesezeichen-Track“ zuerst `10`, `100`, `11`, … (Bytes), erst nach rund 90 Dateien `2.mp3`. Das ist kein „kurz länger“, das Kind wartet auf das ganze Buch, und S4 (Track-Ebene) greift im Alltag ständig. Die Zeile im Entwurf unterschätzt das.

**Vorschlag:** Den Start-Track (und im S4-Fall den jeweils nächsten) als **eigenen** kleinen Schritt holen, bevor der Rest der Start-Folge kommt. Das ist ein Verbindungsaufbau mehr (R2 im Entwurf zählt schon). Alternativ die ersten drei Tracks in natürlicher Reihenfolge je einzeln.

### R2-7 Serie mit `serie.json`, aber ohne eine einzige Folge

**Stelle:** 7.2 („Ziel fehlt“, Rückfall K3), 5.2 Z1.

**Beleg:** `library.py:256-313` (`_serie_aus_ordner` gibt bei `serie.json` auch eine Serie mit `folgen=()` zurück), `session.py:356-362` (`_start`: `ort is None` ergibt `serie_leer`, Fehlerton, `pausiert`).

**Problem:** Z1 holt `serie.json` vor der ersten Folge. Wird die Bibliothek in dem Fenster geladen (auch wegen eines anderen Anlasses), gibt es die Serie, aber ohne Folge. „Ziel fehlt“ ist dann richtig (Warten). Fällt die Box aber zurück, gilt „Serie da“ und damit K3 („nächste vorhandene Folge der eigenen Serie“), und es gibt keine: `serie_leer`, Fehlerton, kein Hörspiel. Gleiches beim Auflegen in diesem Fenster ohne SyncBedarf.

**Vorschlag:** Definition ändern: **Serie da** heißt mindestens eine Folge da (`folgen != ()`). Sonst gilt „Serie fehlt“ (Überraschung, S3 später möglich). In 7.2 und in Abschnitt 10 festhalten.

### R2-8 `idle`: Abschaltlücke beim Neustart des Laufs, Warten zählt nicht als belegt, `sync_offen` bleibt hängen

**Stelle:** 5.1 (Abbruch und Neustart), 7.1 (`idle` reicht `SyncStarten` bei laufendem Sync weiter).

**Beleg:** `idle.py:474-477` (`SyncAbgebrochen` und `SyncFertig` setzen `sync_laeuft=False` und `sync_offen_bis=None`), `idle.py:152-168` (`belegt` nur `spielt`/`unbekannt`, `blockiert` nur Lernen/Sync/Update), `idle.py:302-348` (`faellig` und nicht `blockiert` ergibt sofort `_herunterfahren`), `idle.py:74` (`LEERLAUF_S = 600`), `idle.py:86` (`SYNC_ANTWORT_FRIST_S = 60`, danach WARNING `sync_antwort fehlt`), `idle.py:410-413` (Auflegen ist keine Bedienung).

**Problem:**

1. Ohne Strom ist der Leerlauf-Zähler nach 10 Minuten `faellig` und wird nur vom laufenden Sync aufgehalten. Legt das Kind jetzt einen Tobie auf und `app` bricht den laufenden Takt-Lauf für das Ziel ab, kommt `SyncAbgebrochen("ziel")`. `idle` setzt `sync_laeuft=False`, `blockiert` ist falsch, und `_auswerten` fährt **sofort herunter**, bevor der neue `SyncGestartet` da ist. Dasselbe beim 3-s-Entprellen mit Neustart. Der Entwurf nennt die Lücke nicht. Das Kind legt den Tobie auf, und die Box geht aus.
2. Ein Tobie im Warten ist nicht `belegt`: Zeigt der Zähler „fällig“, beendet das Ende des Syncs das Warten durch Abschalten.
3. Reicht `idle` ein `SyncStarten` bei laufendem Sync weiter, setzt es `sync_offen_bis` (60 s), aber `app` antwortet nur mit `ZielHolen(laeuft)`. Das löscht `sync_offen` nicht. Folge: 60 s lang ungewollt blockiert und dann eine WARNING.

**Vorschlag:** (a) `SyncAbgebrochen("ziel")` darf `sync_offen` nicht löschen, wenn `app` gleich neu startet (oder `app` meldet den Neustart vor dem Abbruch an `idle`, z. B. `SyncStarten`-Antwort „Neustart folgt“). (b) „Warten auf Medien“ in `SitzungGeaendert` mitgeben und in `belegt` zählen, solange `holen` läuft. (c) `ZielHolen(laeuft)` löscht `sync_offen` in `idle`.

### R2-9 „Abbruch nicht erlaubt“: Antwort und Ton sind offen, das Warten kann Minuten sinnlos laufen

**Stelle:** 5.1 („Lauf aktiv, Abbruch nicht erlaubt“), 6.1, 7.2 (`laeuft` löst Ton, Ring und Frist aus).

**Beleg:** `sync.py:809-925` (Vorab-Löschen, Aufräumen, Einlesen), `sync.py:89` (`MPD_EINLESEN_MAX_S = 300`).

**Problem:** In diesem Fall merkt sich `app` das Ziel „für danach“. Der Entwurf sagt nicht, was die Sitzung hört. Antwortet `app` mit `laeuft`, spielt die Box den Ton `holen` und zeigt den Ring „lädt“, obwohl nichts geholt wird (der Einlese-Schritt von MPD darf bis zu 5 Minuten dauern). Die Frist von 2 Minuten läuft ab, bevor der erste Byte fließt. Das widerspricht K5 („Ton und Ring erst, wenn Holen wirklich läuft“).

**Vorschlag:** In diesem Fall antwortet `app` mit einem dritten Stand `ZielHolen(stand="queued")` (Sitzung wartet still, Frist beginnt erst bei `laeuft`), oder die Sitzung zählt die Frist erst ab `laeuft`. In 6.1 festhalten.

### R2-10 Ganze Bibliothek alle 5 Sekunden neu laden; Dauern nur „im Speicher“ ist nicht gebaut

**Stelle:** 6.2.

**Beleg:** `app.py:778-794` (`_bibliothek_neu_laden` lädt immer alles), `library.py:325-384`, `dauerspeicher.py:123-194` (`DauerLauf` kennt keinen Speicher über mehrere Läufe, schreibt in `beende`).

**Problem:** (1) Jedes „Datei da“ lädt alle Serien neu (Verzeichnisse, `stat` je Datei, Header je neuer Datei). Auf dem Pi 3A+ mit laufendem rsync, `ionice` und MPD ist das alle 5 Sekunden spürbare Last, auch wenn B14 es auf etwa 1 s gebracht hat. Das Konzept (`concepts_brief.md`, Frage 3) fragte nach „nur diese Serie“. (2) „Nur lesen, neue Dauern im Speicher“ gibt es nicht: ohne Schreiben liest jedes Neuladen die Köpfe aller seit dem Start neu angekommenen Dateien noch einmal (MP3-Prüfung bis 256 KB je Datei, `audiodauer.py:30`), und das wächst mit jedem Track. Bei einer Serie mit mehreren hundert Dateien liest die Box Dutzende MB je Neuladen.

**Vorschlag:** (a) Teilladen: `_serie_aus_ordner` nur für den Ordner des Ziels, Ergebnis in die Serienliste tauschen. (b) Dauern: ein Speicher im Prozess (Dict), der von `DauerLauf` mitgenutzt wird; Schreiben weiter nur beim Laufende.

### R2-11 Modus „nur Ziel-Phase“, Takt und `Sync.start`: Regel und Auslöser

**Stelle:** 5.1 (Modus), 5.4 (Regel), 6.3.

**Beleg:** `sync.py:361-388` (`start` und `takt` prüfen `erlaubt()` mit der normalen Regel, melden sonst `regel`), `syncregel.py:21-33`, `app.py:837`.

**Problem:** (1) „Hauptteil nur, wenn er auch ohne Ziel dran wäre“ ist für einen Takt-Lauf immer wahr (Takt läuft heute den vollen Hauptteil, auch bei fertiger Revision). Als Bedingung „Revision nicht fertig“ gelesen, würde ein Takt-Lauf den Hauptteil überspringen. Der Modus muss vom **Auslöser** abhängen: nur bei `ziel_fehlt` gilt „nur Ziel-Phase“. (2) `Sync.start` und `Sync.takt` müssen die Ziel-Regel (`nur_ziel`) für den Ziel-Fall kennen, sonst meldet `start` im Hotspot bei 30 % Akku `regel`, obwohl S6 es erlaubt. (3) Umgekehrt startet ein Takt mit offenem Ziel im Hotspot unter 50 % nie, das ist wohl gewollt, sollte aber dastehen.

**Vorschlag:** In 5.1 den Modus an den Auslöser binden. `Sync.start(grund, ziel=None)` mit eigener Regelprüfung je Fall.

---

## Klein

### R2-12 Sitzungstabelle 7.2: fehlende Ereignisse und Zustände

**Beleg:** `session.py:1015-1020` (`LernenGeaendert`), `session.py:1051-1075` (`HerunterfahrenAngefordert`, `AusschaltenAusblenden`, `DienstEndet`), `session.py:812-830` (`_hauptknopf`).

Nicht geregelt: `LernenGeaendert(True)` im Warten; `HerunterfahrenAngefordert` und `AusschaltenAusblenden` im Warten (Flags löschen? 7.4 lässt sie bei `_ruhe` und `_pausiere` stehen); `GuteNachtEnde`; `PLACED` im S4-Warten (neuer Tobie); `KonfigGeladen`, wenn die Zuordnung gleich bleibt; welcher Modus gilt im Warten, wenn man aus `leer` kommt. Das 10-Minuten-Sicherheitsnetz braucht ein Feld „letzte neue Datei des Ziels“ (nicht in 7.1). Ein `ZielHolen(ende)` für ein **anderes** Ziel als `medien_ziel` muss ausdrücklich ignoriert werden (Zeile 205 gleicht das Ziel nicht ab). Rückfall aus der Antwortfrist (5 s) ohne `ZielHolen` hat im Entwurf keine Zeile, nur den Text unter 4.

### R2-13 Soll-Liste: Namensabgleich, Ersetzen und Größen

**Beleg:** `library.py:180-209` (`_ist_audio`, `dateiname_gueltig`, `sortiere_natuerlich`), `sync.py:96-121` (Ausschlüsse), `dauerspeicher.py:138-163`.

(a) Z0 muss dieselbe Audio-Erkennung, dieselben Ausschlüsse und dieselbe natürliche Sortierung benutzen wie die Bibliothek. Sonst steht ein Track in der Soll-Liste, den die Bibliothek nie zählt (oder umgekehrt), und die Teilfolge wird nie vollständig. Eine gemeinsame Funktion in `library.py`, die `sync.py` aufruft. Z0 braucht wie Schritt 1 `-8`. (b) **Ersetzt rsync einen schon vorhandenen Track** (neuere Fassung auf dem NAS): Die Datei am Zielort ist ganz (rsync benennt um), sie zählt als „da“ und spielt in der alten Fassung. Das „Datei da“ der 2-s-Prüfung (nur `stat`, Namen) sieht den Wechsel nicht, es gibt kein Neuladen. Der Dauer-Zwischenspeicher passt beim nächsten Laden (Größe und Zeit, `dauerspeicher.py:150-154`). Die spielende Datei schützt Regel (1) im Filter (`auswahl.py:625`), aber nur zum Zeitpunkt des Schritts. Folge: harmlos, aber im Entwurf sagen. (c) „Unvollständige Ordner-Folge“ in 5.2 ist nur anhand der Namen definiert; Größenabweichung unklar.

### R2-14 Verträge: Liste in Abschnitt 10 unvollständig

`SyncBedarf.ziel` ist heute `tuple[str, str|None]` (`core-interface.md:350`, `idle.py:116`); es muss zum Typ `Ziel` mit Lesezeichen werden, das steht nicht in Abschnitt 10. Ebenso: `bedarf_ziel` (ein Platz) wird zur Tabelle je Ziel. `Ziel` braucht eine Gleichheit nur über `(serie_id, folge)`, nicht über das Lesezeichen (sonst ist „Dasselbe Ziel bricht nie ab“ falsch, wenn sich das Lesezeichen ändert). `SyncStarten` (`core-interface.md:382`) sagt bisher „nicht doppelt“; die Änderung ist unter 5.2 `idle` genannt, aber der Satz im Vertrag zu `SyncStarten` auch.

### R2-15 Offenes Ziel bei `kein_platz` bleibt offen

6.3 nimmt nur `nicht_in_auswahl`, `weggelassen`, `nicht_auf_nas` aus. Bei `kein_platz` bleibt das Ziel offen, jeder Lauf beginnt wieder mit Ziel-Liste (Z0) und scheitert, bis der Hauptteil Platz schafft. Über das Relais ist das eine teure Liste je Lauf. Vorschlag: bei `kein_platz` das Ziel erst nach dem Hauptteil des Laufs wieder öffnen oder die Z0-Liste mit der Hauptteil-Liste teilen.

### R2-16 `Zeiger.index` zählt in `soll`, die Zeigerfunktionen in `folgen`

`pointer.py:72-79`, `89-100`, `114-132`: `index_am_zeiger`, `ort_am_zeiger`, `aktueller_index`, `springe` arbeiten auf `serie.folgen` (nur vorhandene). Mit K21 (Index in `soll`) und K3 („nächste vorhandene Folge“) muss die Rückfall-Wahl „erste vorhandene Folge in `soll` nach der Stelle des Lesezeichens“ sein, nicht `folgen[index]`. Sonst wird bei Lücken in `folgen` die falsche Folge gewählt. In 7.3 als Aufgabe nennen.

### R2-17 Regel `nur_ziel`: Akku unbekannt und Weitergabe von `warnung_prozent`

`syncregel.py:21-33`: Hotspot mit unbekanntem Akku und ohne Lader ist „nicht erlaubt“. 5.4 sagt nicht, ob das für `nur_ziel` gleich gilt. Die Weitergabe von `warnung_prozent` an `idle` hat ein Vorbild (`neuer_zustand(leerlauf_abschalten)`, `idle.py:144`), das im Entwurf nicht genannt wird; ebenso läuft die Ziel-Regel in `sync_erlaubt` (eine Regel, `syncregel.py`) und nicht ein zweites Mal in `idle` und `Sync`.

---

## Zu den fünf Prüffragen kurz

1. **Track-Ebene:** Lesezeichen und Dauern gehen zusammen, wenn die Soll-Liste Namen trägt (Lücken in `dauern` sind `None`, die Restregel überspringt dann, `library.py`/`session.py:_folge_dauer`). Der Player übernimmt die gekürzte Liste, solange die Tracks der Soll-Nummern erhalten bleiben (`player.py:185`). Bruchstellen: R2-2 (Ende des Stücks, „Gehört“), R2-3, R2-4, R2-5, R2-6, R2-10, R2-13. Ersetzt rsync einen vorhandenen Track: R2-13 (b).
2. **Offenes Ziel und genau ein `ende`:** baubar, aber nur mit Lauf-Ziel und Phase je Lauf (R2-1). Heute gibt es Wege ohne Ende (kein Lauf, Takt, `start` liefert `False`) und Wege mit zwei (ersetzt plus Abbruch), siehe R2-1.
3. **`idle`:** Weitergabe, Sperre je Ziel und Ablehnung als `ZielHolen(ende)` passen zu `core.py` (interne Ereignisse laufen hinten in die Warteschlange). Widersprüche: `sync_offen` und Abschaltlücke (R2-8), Vertragssatz „nicht doppelt“ (R2-14), Regelweitergabe (R2-17).
4. **Sitzungstabelle und K3:** Lücken siehe R2-2, R2-7, R2-12; kein Zustand ohne Ausgang außer der Antwortfrist ohne Zeile und dem Warten nach Herunterfahren oder Lernen (R2-12); S4 hat den Ausgang über das 10-Minuten-Netz, aber nicht über ein eigenes Feld.
5. **Modus „nur Ziel-Phase“ und Schutz:** Auslöserabhängigkeit fehlt (R2-11). Schutz im Hauptteil (`_fest_ordner`, `sync.py:645`) ist baubar, braucht eine Eingabe von `app` an `Sync`, die der Entwurf nicht nennt.

---

## Zusammenfassung

2 blockierend, 9 wichtig, 6 klein (17 Befunde).

Die drei wichtigsten:

1. **R2-1:** `ZielHolen(ende)` hat zwei Bedeutungen (Ende der Ziel-Phase oder des Laufs). Dazu verwechselt das offene Ziel beim Ersetzen das alte mit dem neuen Ziel, und es gibt Antwortwege ohne Lauf. Lösung: Ziel und Phase je Lauf in `app`, `ende` am Ende der Ziel-Phase.
2. **R2-2:** Das Ende eines gekürzten Stücks sieht aus wie ein Folgenende. „Gehört“ zählt es als fertig (60-s-Regel bei unbekannter Dauer), `Vor` und der Fall „nächster Track inzwischen da“ haben keine Zeile. Lösung: Feld `teil` am `FolgeZuEnde` und zwei neue Tabellenzeilen.
3. **R2-8** (wichtig, aber für das Kind am sichtbarsten): Beim Abbruch und Neustart des Laufs für ein neues Ziel kann `idle` ohne Strom sofort herunterfahren. Danach R2-3 und R2-4: Das Kürzen der Liste und die vielen Abbrüche des Hauptteils lassen Lesezeichen und Tracks hinter einer Lücke still verloren gehen.
