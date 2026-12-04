# Review Goldfisch: Ohne Überraschung, Rev. 2

Prüfung von `design_draft.md` Rev. 2 (`D:` = Zeile dort) gegen `resolve.md`, `review_goldfisch_box.md` (OB), `review_goldfisch_ha.md` (OH),
`box/src/tobibox/session.py` (`S:`), `core.py`, `led.py`, `idle.py`, `status.py`, `zielvermittlung.py`, `docs/designs/spielen-waehrend-sync.md` (`W1:`),
`docs/protocol/*` und den HA-Code. Stufen: **blockierend** (so nicht baubar oder falsches Verhalten auf einem Alltagsweg), **wichtig**, **klein**.

Zählung: blockierend 1, wichtig 9, klein 6 (zusammen 16).

## 1. Stand der Befunde OB1 bis OB16 und OH1 bis OH15

Aufgelistet sind nur die nicht oder falsch gelösten. Alle anderen (OB3, OB9, OB11 bis OB15, OB16, OH2, OH5, OH8 bis OH15) sind in Rev. 2 so umgesetzt, wie `resolve.md` sagt.

| Befund | Stand | Siehe |
|---|---|---|
| OB1 Rückfall-Reste | teilweise: Zeilen gelten ohne Trennung auch für das Warten am Ende (S4) | R2-3 |
| OB2 / OH9 Daten noch nicht da | teilweise: Neustart-Marker geht verloren, Reihenfolge Konfiguration vor Bibliothek, Aufräumen fehlt | R2-2, R2-5, R2-11 |
| OB4 Ring | teilweise: widersprüchlich zu „stumm“ | R2-6 |
| OB5 Frist, Netz, Ton | teilweise: Felder und Bezugszeit fehlen; „einmal je Auflegen“ wird durch „wie `PLACED`“-Zeilen aufgehoben | R2-4, R2-8 |
| OB6 Selbststart | teilweise: Bedingungen sind für `session` nicht prüfbar, Warten-Pfade ungesichert | R2-1, R2-7 |
| OB7 Fehlende Zeilen | teilweise: Punkt 3 (Lernwarten-Ende) und Punkt 5 (neue Vorgangs-ID) fehlerhaft, weitere Lücken | R2-9, R2-10, R2-11 |
| OB8 „stumm“ | teilweise | R2-11 |
| OB10 Verträge | teilweise: `docs/plan/` fehlt | R2-16 |
| OH3 Leere Auswahl | gelöst, neuer Text fehlt in 6.3 | R2-15 |
| OH4 `typ` | teilweise | R2-15 |
| OH6 Verträge | teilweise: Antwortfelder `ueberraschung` von `serie/delete` und `folge/delete` fehlen | R2-14 |
| OH7 Statuszeile | teilweise: Ziel erreicht den Status nicht | R2-13 |

## 2. Befunde

### R2-1 · wichtig · Selbststart-Bedingungen gelten nur in zwei Zeilen; vier andere Wege starten ohne Prüfung (D:108, 110, 112, 116 gegen D:114, Ü6, P8)

Ü6 sagt: nie unter „stumm“, nie im Lernmodus, nie nach Neustart oder Start durch Strom. P8 bindet den Selbststart an „Hauptknopf dürfte jetzt spielen“.
Geprüft wird das nur in D:114 und D:115 (`BibliothekGeladen`, Ziel spielbar). Diese Wege starten aber auch von selbst, ohne dass die Bedingungen genannt werden:

- D:108 und D:110: `KonfigGeladen` bei `ohne_zuordnung` bzw. `fehlt` → „wie `PLACED`“. Liegt der Tobie seit einem Neustart (Entscheidung G), würde er nach der Zuordnung spielen. Das widerspricht Ü6 („nie nach Neustart“), aber Ü1 sagt „wie neu aufgelegt“. Beides steht im Entwurf (D:33, D:40). Im Code verbraucht `_auflegen` den Marker schon beim ersten Durchlauf (`S:582-583`), ein zweiter Durchlauf kennt ihn nicht mehr.
- D:112: `ZielHolen(laeuft)` für `still_ziel` → Warten. Die Zeile prüft weder „stumm“ noch Lernmodus noch den Neustart-Marker. `_auflegen` tritt nie in das Warten ein, wenn „stumm“ gilt oder der Tobie vom Neustart ist (`S:597`, `W1:7.4`). Der Hauptknopf im Stillsein unter „stumm“ stellt nach D:117 trotzdem `SyncBedarf("ziel_fehlt", ziel)` mit Ziel. Dann zeigt der Ring den Kometen unter „stumm“ und `_start_nach_warten` (`S:710`) spielt, wenn das Ziel kommt (W1 E8 verbietet gerade das Ziel unter „stumm“).
- D:116: `BibliothekGeladen`, nur Lesezeichen fehlt → Warten (K3) → nach 2 Minuten Start der nächsten Folge. Auch dieser Selbststart hat keine Bedingung.
- D:88 nennt „Selbststart gesperrt“ für Neustart, aber 5.1 hat dafür kein Feld.

Vorschlag: 5.1 um `kein_selbststart` (bool, gesetzt bei Neustart und Start durch Strom, gelöscht bei Abheben und neuem Auflegen) erweitern. Eine Hilfsfunktion `selbststart_erlaubt(z)` = nicht `stumm`, nicht `lernt`, nicht `kein_selbststart`, und in D:108, 110, 112, 114, 116 vor jedem Übergang nennen. Fällt sie, bleibt der Tobie im Stillsein (D:108, 110, 116) bzw. D:112 tritt nicht ein; bei „nicht erlaubt“ wirkt nur die Zeile 115 („Ziel still setzen“). D:117 sendet unter „stumm“ `SyncBedarf` ohne Ziel (wie E8). Ü1 in D:33 einschränken: „außer nach Neustart/Start durch Strom (Ü6)“.

### R2-2 · blockierend · `wartet_daten` zerstört den Neustart- und den Strom-Start-Schutz (D:80, 84, 85, 88; Entscheidung G, HW8)

D:80 setzt bei „Konfiguration noch nicht geladen“ den Modus `pausiert (wartet)` und gibt nichts aus. D:84 und D:85 rufen später „wie `PLACED`“ auf, also `_auflegen`. Dort gilt:

- `neustart = z.neustart_uid is not None and kennung == z.neustart_uid and z.modus == "leer"` (`S:582`). Der Modus ist dann `pausiert`, nicht `leer`: der Tobie vom Dienst-Neustart gilt nicht mehr als Neustart-Tobie.
- Der Start-Tobie von HW8 (`start_offen`, Fenster `START_TOBIE_FENSTER_S` = 5 s ab `Bereit`, `S:828-833`) ist nach dem Warten (bis 15 s) außerhalb des Fensters: er gilt als normal aufgelegt.

Folge: Genau der Fall, für den `wartet_daten` gebaut wurde (Konfiguration kommt nach dem Leser; OB2), lässt den Tobie nach Dienst-Neustart oder Start durch Strom spielen, wenn Zuordnung und Hörspiel da sind. Das hebt Entscheidung G (06.11.), HW8 und Ü6 auf. D:88 deckt nur „keine Zuordnung oder Ziel fehlt“ ab.

Vorschlag: Beim Eintritt in `wartet_daten` die Entscheidung über den Neustart zuerst treffen (`_start_entscheiden`, Neustart-Prüfung) und das Ergebnis im Feld `kein_selbststart` (R2-1) festhalten; `neustart_uid` darf nicht verbraucht werden, bevor die Daten da sind, und die Prüfung darf nicht auf `modus == "leer"` stehen. Zeile ergänzen: „`wartet_daten` + Neustart-/Strom-Tobie → nach den Daten `pausiert`, still, ohne Ton (nur Stillsein, wenn Zuordnung fehlt oder Ziel fehlt)“. Test: Dienst-Neustart mit liegendem Tobie, Konfiguration 10 s später → startet nicht.

### R2-3 · wichtig · Die Tabelle „Warten“ trennt nicht zwischen Anfang und Warten am Ende (S4) (D:96 bis 100, 5.1 „löscht ziel, serie_id“)

Der Code hat zwei Wartearten: am Anfang (`pausiert`, `medien_ziel`) und am Ende (`beendet`, S4, der Tobie hat schon gehört; `S:1563-1575`, `_warten_ende_am_ende` `S:772`). W1 7.2 unterscheidet sie. Rev. 2 schreibt „Warten“ ohne Zusatz:

- D:100 (`StummBeginnt`, Lernmodus, `HerunterfahrenAngefordert`, `DienstEndet` → Stillsein `fehlt`): Im S4-Warten bleibt der Zeiger der gehörten Serie (`ende` bleibt, Zurück geht danach, `S:1517-1520`). Das Stillsein löscht `ziel`, `serie_id`, `datei`, Index, Track (D:70-71, OB9). Der Tobie verlöre seinen Stand und hörte danach die Ansage „Dieses Hörspiel ist noch nicht auf der Box.“, obwohl er eine halbe Serie gehört hat.
- D:98 gilt dem Wortlaut nach auch für S4 (`ZielHolen(ende)`); dort gilt weiter `_warten_ende_am_ende`.
- D:96 („Frist 2 Minuten ... sonst entfällt“) streicht auch die Frist von W1 R2-5 (neues Warten nach der Restregel, 2 Minuten, `S:540`) und D:97 das Netz von S4 stillschweigend um.

Vorschlag: Die Tabelle in „Warten am Anfang“ (alle Zeilen neu) und „Warten am Ende (S4)“ (unverändert nach W1, ausdrücklich so geschrieben) teilen. Die Tobies in S4 sind nie Stillsein.

### R2-4 · wichtig · K3-Frist, Netz und Antwortfrist: Felder und Bezugszeit fehlen (D:96, 97, 98, 99, 61; P2)

- Die Frist steckt heute in `_holen_laeuft_warten` (`S:701`: `holen[1] + 120` für jede Art). „Beginn beim Wechsel der Art“ (D:44) braucht die Art je Prüfung und eine Merkgröße (z. B. `k3_seit`). Weder die Felder noch die Stelle (`_bibliothek`, Vergleich der Art vor und nach `BibliothekGeladen`) stehen in 5.1. Offen bleibt auch: Ist die Art von Anfang an K3 (Serie da, Lesezeichen-Folge fehlt), beginnt die Frist beim Auflegen oder beim ersten `laeuft`? Jedes weitere `ZielHolen(laeuft)` darf sie nicht neu setzen.
- Das 10-Minuten-Netz (D:97) hat am Anfang keine Bezugszeit: `_warten_beginnen` setzt `letzte_datei=None` (`S:687`), `_medien_takt` prüft das Netz nur in `beendet` (`S:1569`). Hängt rsync nach `laeuft`, ohne dass je eine Datei kommt, endet das Warten nie (Komet ohne Ende, Ü2). Bezug muss `max(holen[1], letzte_datei)` sein, beim Eintritt aus dem Stillsein (D:112) also der Zeitpunkt von `laeuft`.
- Antwortfrist (5 s) bei K3 ohne Antwort: D:98 deckt „nichts spielbar“, D:99 nur `ZielHolen(ende)`. Heute fällt K3 nach der Antwortfrist sofort in den Rückfall (nächste Folge; `S:1575`). Was jetzt gilt, steht nirgends.
- D:96 („Frist → `spielt` (nächste Folge)“): Für einen Folgen-Tobie ohne weiteren Track (K3, `S:743-748`) fehlt der Ausgang in das Stillsein, wenn die Frist abläuft; D:98 nennt ihn nur für `ende`.

Vorschlag: 5.1 um `medien_art` und `k3_seit` ergänzen; Frist und Netz mit Bezugszeit als je eine Zeile; „Antwortfrist abgelaufen“ bei K3 ausdrücklich: wie `ende` (nächste Folge) oder Warten bis 2 Minuten ab Auflegen; D:96 und D:98 für den Folgen-Tobie zusammenführen.

### R2-5 · klein · `wartet_daten`: Konfiguration zuerst, dann Bibliothek (D:83, 84; OB2)

D:84 verlangt „jetzt beides da“. Kommt die Konfiguration zuerst und der Tobie hat keine Zuordnung, trifft keine Zeile zu (D:81 gilt nur für `PLACED`); er wartet bis `BibliothekGeladen` oder 15 s, obwohl `resolve.md` „Ansage und Meldung sofort“ sagt (OB2). Der Fehler kostet bis zu 15 s Schweigen bei jedem neuen Tobie nach dem Start.
Vorschlag: D:84 aufteilen: `KonfigGeladen` entscheidet sofort, sobald die Zuordnung fehlt oder Aktion ist; nur „Zuordnung da und Bibliothek fehlt“ wartet weiter. Dazu: Kommt die Konfiguration nach 15 s noch nicht, entscheidet D:85 mit `konfig is None` → „kenne ich nicht“ plus `Melden("unbekannt")`, das ist der falsche „unbekannt“, den OB2 vermeiden wollte; besser nach 15 s weiter still warten und nur das Protokoll `wartet_daten` „abgelaufen“ schreiben.

### R2-6 · wichtig · Ring `still`: „Vorrang wie `laedt`“ widerspricht „unter ‚stumm‘ kein Pulsieren“ (D:136-138)

`laedt` steht in `led.py` vor „stumm“ (`led.py:569`, danach der Zweig „stumm“ mit Dunkel nach Entscheidung U, `:571-578`). Übernimmt `still` diese Stelle, pulsiert der Ring unter „stumm“; der Entwurf verlangt in derselben Zeile das Gegenteil. `laedt` war unter „stumm“ nie erreichbar (das Warten endet mit „stumm“), `still` ist es sehr wohl (D:87, 100, 121).
Vorschlag: `still` in `_zustand_ohne_laden` hinter den Zweig „stumm“ stellen (nach `if z.ruhe == "stumm": ... return AUS`), aber vor die Pause-Zweige; das Leerlauf-Verhalten (`strom != "aktiv"`) des Tobies mit `figur_liegt` ausdrücklich in den Test (D:208) aufnehmen. Den Satz „Vorrang wie `laedt`“ ersetzen durch „über Pause, unter Lernmodus, `laedt` und „stumm““.

### R2-7 · wichtig · „Gute Nacht und Konflikte im Kern sperren“ ist für `session` nicht prüfbar (D:51, 114)

`session.py` kennt weder `ruhe` noch `bedtime`: sichtbar sind nur `stumm` und `lernt`. Der Kern entfernt ein `Abspielen` nur bei `Herunterfahren` (`core.py:118-124`); Gute Nacht und „leiser“ sperren keinen Start. Der Hauptknopf spielt unter Gute Nacht heute. P8 („nur wenn der Hauptknopf spielen dürfte“) reduziert sich damit auf `stumm` und Lernmodus, der Hinweis „Gute Nacht … sperren“ ist falsch. Entfernt der Kern ein `Abspielen` wegen `Herunterfahren`, steht die Sitzung auf `spielt`, ohne dass MPD spielt (gleiche Lage wie heute, nur durch den Selbststart nun außerhalb eines Tastendrucks möglich).
Vorschlag: Tobias entscheidet: (a) Gute Nacht gilt wie „leiser“ (Selbststart erlaubt, leise); P8 auf „nicht stumm, nicht Lernmodus, nicht Neustart“ kürzen. Oder (b) ein neuer Eingang `RuheGeaendert`/`GuteNachtLaeuft` in die Sitzung (Vertragsänderung); dann in D:51 und der Tabelle benennen.

### R2-8 · wichtig · „Ton `fehlt` einmal je Auflegen“ und Ton `holen` beim Start aus dem Stillsein (D:69, 98, 108, 110, 112, 116; D:62; 5.1)

- 5.1 (D:71-72) löscht bei jedem neuen Auflegen alle `still_*`-Felder, auch `still_angesagt`. D:108, 110 und 116 sind „wie `PLACED`“. D:116 tritt bei jedem `BibliothekGeladen` mit neuer Datei der Serie ein (die Dateien kommen einzeln). Nach jedem gescheiterten Lauf kommt dann wieder Ton `fehlt` (D:98). P9 gilt so nur für die Wiederholung desselben Ziels ohne neue Konfigurations- oder Bibliotheksereignisse.
- D:62 und 4 Schritt 6 sagen „Kommt das Hörspiel: Ton `holen`, spielt“. D:112 sagt „kein Ton“ beim Eintritt in das Warten, und im Warten startet `_start_nach_warten` ohne Ton (W1 7.2 „ohne Ton“, `S:710-722`). Welche Zeile spielt `holen`? D:114 nur für den Weg ohne `ZielHolen`.
Vorschlag: „wie `PLACED`“ in D:108, 110, 116 ausdrücklich „ohne `still_angesagt` zu löschen, solange der Tobie derselbe liegt“ (nur D:90, das Auflegen eines anderen Tobies, und Abheben löschen es). Für den Ton `holen`: eine Zeile „Warten, das aus dem Stillsein kam (`still_ziel` gesetzt) → bei Start `TonSpielen("holen")`“ oder D:62 ändern.

### R2-9 · wichtig · Zwei Zeilen treffen denselben Zustand und dasselbe Ereignis; Vorgangs-ID wird nicht übernommen (D:80 bis 90)

- D:89 („`PLACED` desselben Tobies, neue Vorgangs-ID, im Stillsein → unverändert“) trifft zugleich D:81 bis 87, weil das Stillsein `pausiert` ist und diese Zeilen `leer`, `pausiert`, `beendet` heißen. D:88 (Neustart, Start durch Strom) trifft zugleich D:80, 81, 83, 86. Eine Vorrangregel steht nicht da („beliebig“ in D:89, 90 ist keine).
- D:89 sagt „unverändert“, aber `figur.vorgang` muss auf die neue ID gesetzt werden (wie `S:906-912`, `S:921-923` für Lernwarten und `spielt`). Sonst wiederholt jede weitere Meldung derselben neuen ID (`S:905`: gleiche ID → `return`, ungleiche → `_auflegen`) das Auflegen erneut.
- Die Ausgangszustände der Zeilen D:80 bis 86 nennen `gehalten` nicht, obwohl `_figur_gemeldet` unter „stumm“ aus `gehalten` heraus `_auflegen` aufruft (`S:925-935`). D:87 nennt `beendet` nicht.
Vorschlag: Vorrangregel schreiben: „D:89, D:90 vor D:80 bis 87; D:88 ist eine Bedingung (`kein_selbststart`), keine eigene Zeile“; D:89 „`figur.vorgang` übernehmen“; Ausgangszustände einheitlich „`leer`, `pausiert`, `beendet`, `gehalten`“.

### R2-10 · klein · Lernwarten-Ende und „nicht Lernmodus“ (D:81, 118, 119)

D:81 verlangt „nicht Lernmodus“. Das Ende des Lernwartens ruft `_auflegen(..., warten=False)` bei weiter gesetztem `lernt` (`S:880-899`): „nicht Lernmodus“ wäre dort erfüllt nicht, die Zeile griffe nicht, und der Tobie ohne Zuordnung bekäme weder Ansage noch Stillsein. D:119 beschreibt „Ende des Lernwartens wie Auflegen“ in der Zeile „Stillsein | `LernenGeaendert(True)`“, wo es nicht hingehört (in `_lern_warten` ist die Sitzung nie im Stillsein).
Vorschlag: D:81 „nicht im Lernwarten“ (`warten=True` und `lernt`); das Ende des Lernwartens als eigene Zeile nach D:80 bis 90.

### R2-11 · klein · Weitere fehlende Zeilen (Stillsein, `wartet_daten`)

- `REMOVED`, `Abgehoben` und Auflegen eines anderen Tobies im Zustand `pausiert (wartet)`: nicht beschrieben; `wartet_daten` heißt nicht `still_*` und wird nach D:70-71 nicht gelöscht. Nach dem Abheben liefe die 15-s-Prüfung (D:85) ohne Tobie.
- `StummBeginnt` im Stillsein: Der Modus bleibt `pausiert` (nur der Code `S:1527-1536` ändert ihn für Warten und Spielen), D:121 kennt dann `StummEndet` nur für `gehalten`. Zeile fehlt.
- `ZielHolen(ende)` im Stillsein für `still_ziel`: fehlt (D:113 nennt „anderes Ziel“ und `vorgemerkt`); gemeint ist: `holen` löschen, sonst nichts.
- D:87 nennt `beendet` und `gehalten` nicht (R2-9). D:115 setzt `pausiert`, unter „stumm“ muss es `gehalten` bleiben (D:23).
- D:88: Sendet die Box nach Neustart bei „Ziel fehlt“ `SyncBedarf("ziel_fehlt", ziel)` (und ob mit Ziel)? Ohne Anfrage und ohne offenes Ziel (W1 7.4) kommt das Hörspiel bis zum Hauptknopf nie.
Vorschlag: je eine Zeile; D:88 ausdrücklich: „kein `SyncBedarf`, der Hauptknopf fragt an (D:117)“ oder „`SyncBedarf` mit Ziel“.

### R2-12 · klein · Streichliste und W1-Reste (D:124-126)

- „Entfällt: … `_ziel_still_vorbereiten`“: D:115 („Ziel still setzen“) und D:121 (`StummEndet`, „pausiert mit Ziel“) brauchen aber genau diese Funktion für den Zweig „Ziel da“ (`S:798-814`, ohne den Überraschungs-Zweig). Entweder behalten (gekürzt) oder umbenennen und als Neubau nennen.
- D:125: „Die W1-Zeilen ‚`pausiert`: still tauschen‘ und K9 gelten nur für echtes `pausiert`“. Die Zeile (S3) entfällt nach D:124 ganz, weil es keine Überraschung mehr gibt. Der Satz bleibt ohne Gegenstand; K9 ist die Entscheidung zur S3-Zeile.
Vorschlag: D:125 streichen und `_ziel_still_vorbereiten` ändern statt löschen.

### R2-13 · wichtig · Statuszeile `fehlt`: das Ziel erreicht den Status nicht (D:146, D:70-71, D:175; OH7)

Das Statusfeld `serie` kommt aus `ZustandMelden.serie_id` (`core.py:99-111`, `status.py:149-152`). Das Stillsein löscht `serie_id` (D:70-71, OB9), also ist `serie` im Status `null`; der dritte Satz („„{Serie}“ ist noch nicht auf der Box“) bekommt nichts. Außerdem sucht `status.py:151` den Namen nur in der lokalen Bibliothek, eine fehlende Serie fällt auf die ID zurück, nicht auf den Namen. Das Feld `still` selbst (D:69) trägt nur den Grund.
Vorschlag: `ZustandMelden` um `still_serie` und `still_folge` ergänzen (aus `still_ziel`); `status.py` schreibt sie in `still: {grund, serie_id, folge}`; HA ermittelt den Namen aus der eigenen Bibliothek (nicht aus dem Status). `mqtt-v1.md` und `core-interface.md` (D:191, 193) entsprechend; Ziffer in D:146 „mit `serie` und `folge`“ als Objekt festlegen.

### R2-14 · wichtig · Antwortfelder `ueberraschung` von `serie/delete` und `folge/delete` fehlen (D:165, D:194; OH6)

`media.py:1089` (`serien/list`) und `:1491` (Papierkorb, `serie/delete` und `folge/delete`) liefern `ueberraschung: self.ueberraschung_status()`; `ha-websocket-v1.md:694-697` beschreibt es für `serie/delete`. D:165 und die Vertragstabelle D:194 nennen nur `serien/list`. OH6 nannte die Löschbefehle ausdrücklich. Dazu die Hubgrenze `hub.py:890`, `media.py:1167-1173` (`serie/auf_boxen`, `ueberraschung_immer`), `media.py:1277` (`ueberraschung_existiert`): Der Fall wird indirekt über die Fehlercodes erwähnt, aber der Eingriff in `serie/auf_boxen` steht nicht in 6.2.
Vorschlag: In 6.2 und in der Tabelle 7: „Feld `ueberraschung` in den Antworten von `serien/list`, `serie/delete`, `folge/delete` entfällt (nicht additiv)“, plus Zeile „`serie/auf_boxen` ohne `ueberraschung_immer`“; Fundstellen `ha-websocket-v1.md:527, 694-697, 1898`.

### R2-15 · klein · Rest von OH3 und OH4 (D:157, 162-163, 170, 211)

- Der neue Text „Keine Einträge in der Auswahl“ (D:157) steht nicht in der Tabelle 6.3 (`texte.js:1199` hat nur `summe_leer`).
- D:162 sagt nicht, dass `typ` in den Antworten (`serien/list`, `serie/get`) bleibt; `serie.js:317, 322, 390` und `online.js:51` verlangen `s.typ === 'normal'`. Die Zeile „`online.js:50`“ in D:174 stimmt nicht: Dort steht ein Kommentar, die Prüfung ist `online.js:51` und `=== 'normal'`, nicht `!== 'ueberraschung'`; sie bleibt richtig. Dasselbe prüfen für `eingang.py:1115`, `neu_einsortieren.py:360`, `online.py:1037, 1738, 1787, 2239`, `media.py:1603` (OH4): bleiben sie, lehnen sie eine noch vorhandene `ueberraschung`-Serie bis zu Ü3 ab.
- Der Suchtest (D:212) kennt die „P7-Stellen“ nicht als Liste; Vorschlag: Liste in Abschnitt 7 oder im Test.

### R2-16 · klein · `docs/plan/` fehlt (OB10, `resolve.md` Zeile OB10, CLAUDE.md „Entscheidungen … gehören in `docs/plan/`“)

`resolve.md` sagt: „Ü1 bis Ü6 und P-Festlegungen kommen in `docs/plan/`“. Rev. 2 nennt `docs/plan/` nirgends (Abschnitt 7 und 10); `docs/plan/` enthält noch keinen Eintrag zu „Ohne Überraschung“.
Vorschlag: in Abschnitt 10 ein Paket Ü-0 (Haiku): Entscheidungen Ü1 bis Ü6 und P2 bis P9 in `docs/plan/` eintragen, vor Freigabe der Verträge.

## 3. Prüfung der Zeilen 5.2 (Kurzfassung)

- **Nicht baubar mit der heutigen Struktur ohne Zusatz:** Netz am Anfang (`letzte_datei` bleibt `None`, R2-4), Frist je Art (`S:701`, R2-4), `wartet_daten` im `_takt` (Frühausgänge bei `medien_ziel`, `lern_wartet_bis`, `strom_wartet_bis`, `S:1577-1590`: `wartet_daten` muss davor stehen), `KonfigGeladen` im Stillsein und in `wartet_daten` (der Standardweg `_konfig_figur`, `S:1465-1478`, würde jeden `pausiert`-Tobie mit Zuordnung ohne Zeiger sofort starten; D:109 und D:84 brauchen eigene Zweige vor ihm).
- **Tote Zustände:** Außer den beabsichtigten (Stillsein `gesperrt`, `ohne_zuordnung`, `fehlt` ohne Aussicht, bis zum Abheben oder Abschalten) fand ich keinen, der nur durch Abnehmen lösbar wäre. Ausnahme: ohne R2-4 (Netz) bleibt das Warten am Anfang bei hängendem rsync ohne Ende; ohne R2-11 (`wartet_daten` beim Abheben) läuft die 15-s-Prüfung ohne Tobie.
- **Widersprüche zu W1 Rev. 3:** nur die in Abschnitt 7 des Entwurfs angekündigten (Rev. 4), dazu R2-3 (S4 nicht getrennt) und R2-12 (K9, S3).
