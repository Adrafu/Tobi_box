# Start mit Polster: Review Goldfisch Box-Seite

Gegenstand: `design_draft.md` Rev. 1, Abschnitte 4, 5, 6.3 bis 6.7, 7, 8.
Geprüft gegen `box/src/tobibox/` (session, pointer, library, sync, app, events, led, idle, store, kopie, auswahl) und die angenommenen Designs.
Schwere: hoch = Entwurf so nicht baubar oder falsches Verhalten für Kinder; mittel = Lücke, die der Bau klären muss; niedrig = Feinschliff.
Zeilenangaben sind der Stand im Repo (einige Angaben in `fakten.md` sind um wenige Zeilen verschoben: `_start_nach_warten` steht bei `session.py:832`, `_medien_takt` bei `:1863`).

## Befunde

### GB-1 (hoch): Das Polster in `_start_nach_warten` bricht alle Ausgänge des Wartens (Stillsein „fehlt“ statt Spielen)

Der Entwurf (5.2) sagt: `_start_nach_warten` startet nur, wenn Start-Track **und** Polster da sind. `_start_nach_warten` hat aber zwei Aufrufer:
`_bibliothek` (`session.py:1621`) und `_ende_nach_warten` (`:874`). `_ende_nach_warten` ist der Ausgang für `antwortfrist`, `frist`, `netz` und `ende`
(`_ziel_holen` `:1663`, `_medien_takt` `:1877`, `:1881`). Liefert `_start_nach_warten` dort wegen fehlendem Polster `None`, geht der Code weiter:
`fehlt = _ziel_fehlt_art(...)` ist `None`, also `art = "serie_fehlt"` (`:875`), dann `_holen_loeschen` und `_still_beginnen("fehlt", ...)` (`:888-890`).
Ergebnis: Das Kind hört die Ansage „fehlt“ und die Box schweigt, obwohl der Start-Track da ist. Genau das Gegenteil der Zusage in 5.2
(„spielt, was da ist“ nach `ZielHolen(ende)`, nach der Antwortfrist und nach dem Netz).

Dasselbe Risiko steckt in der „neuen Art `polster`“ (5.2, letzter Absatz): Wird sie von `_ziel_fehlt_art` geliefert, behandeln sie alle Aufrufer als „fehlt“,
außer `fehlt[1] == "lesezeichen"` (`:749`, `:999`, `:1564`, `:1780`, `:1794`). Folgen: Dienst-Neustart oder „stumm“ mit teilweise geholter Folge
→ Stillsein „fehlt“ (`:749-755`), `StummEndet` und Lernmodus-Ende → Stillsein (`:1780`, `:1794`). `_art_von` (`:682`) und `medien_art` kennen die Art auch nicht.

Vorschlag:
- `polster` ist **keine** Art von `_ziel_fehlt_art`. Eine eigene Funktion `_polster_fehlt(z, serie, art, folge) -> bool`, nur aufgerufen an zwei Stellen:
  `_entscheiden` (A7, nur wenn `not stumm and not kein_selbststart`) und `_bibliothek` (Warten am Anfang).
- `_start_nach_warten(z, jetzt, polster: bool)`: `_bibliothek` ruft mit `True`, `_ende_nach_warten` mit `False`. Im Entwurf als Satz festhalten:
  „Alle vier Gründe von `_ende_nach_warten` ignorieren das Polster.“
- Der Hauptknopf (`_ziel_start`), „stumm“, Lernmodus, `kein_selbststart` und Neustart ignorieren das Polster ebenfalls (im Entwurf nicht gesagt, Test dazu).
- „holen ist diese Serie“ in 5.2 soll `_holt(z, serie.id, art, folge)` heißen (`:219`). Ein Holen einer anderen Folge derselben Serie darf kein Polster-Warten auslösen.

### GB-2 (hoch): Polster in `_warten_am_ende_bereit` lässt `ZielHolen(ende)` und das 10-Minuten-Netz die Folge überspringen

5.3 ändert `_warten_am_ende_bereit` (`session.py:892`) so, dass es auch das Polster prüft. Die Funktion hat drei Aufrufer: `_bibliothek` (`:1610`), `_ziel_holen`
bei `ende` (`:1660`) und indirekt die Netzfrist in `_medien_takt` (`:1870`, geht über `_warten_ende_am_ende`).
Kommt `ZielHolen(ende)` (oder das Netz), während der Track da, aber das Polster nicht erfüllt ist, liefert die Funktion `False`. `_warten_ende_am_ende` (`:910-935`) sieht
keine Lücke (`track_fehlt` ist falsch) und setzt den Zeiger auf die **nächste Folge** (Serie) oder auf Track 0 Position 0 (Folgen-Tobie) und speichert ihn.
Das Kind verliert den Rest der Folge, die sauber da ist. Der Entwurf sagt in 4 Punkt 5 für die stille Frist „heutige Zeile“, für die laute Lücke sagt er nichts.

Vorschlag: `_warten_am_ende_bereit(z, mit_polster: bool)`. `ende` und Netz rufen mit `False` und starten, wenn der Track da ist (spielt, was da ist, wie 5.2).
Nur `BibliothekGeladen` ruft mit `True`. Test: laute Lücke, Track da, Polster 10 s, `ZielHolen(ende)` → spielt, Zeiger bleibt in der Folge.

### GB-3 (hoch): Die 5 s „stille Frist“ ist kleiner als die Verzögerung, mit der die Box einen neuen Track überhaupt sieht

Der Entwurf rechnet `stille_bis = jetzt + 5 s` ab dem Track-Ende und nimmt an, dass `BibliothekGeladen` kurz nach der Ankunft des Tracks kommt. Tatsächlich:
`_ziel_beobachter` meldet „Datei da“ alle 2 s (`sync.py:1604 ff.`, `_ziel_schritt`), dann drosselt `TEILLADEN_ABSTAND_S = 5.0` (`app.py:136`, `_teil_lauf` `:948-960`),
dann wartet `_teil_laden` auf MPD `update` (`app.py:978`). Bei Ostwind (S3-B11: Track 2 fehlte 0,7 s) erreicht `BibliothekGeladen` die Sitzung leicht erst nach 4 bis 8 s.
Die stille Frist ist dann schon abgelaufen, der Ton `holen` kommt trotzdem, und der Ring springt auf „lädt“. Das Ziel A wäre in genau dem Fall verfehlt, der den Befund auslöste.
R3 im Entwurf nennt die Drosselung nur für das Polster, nicht für die stille Frist.

Vorschlag (eines davon, im Entwurf festlegen):
a) Solange die Sitzung im Warten am Ende steht, entfällt die Drosselung (`app` bekommt ein Signal, z. B. `SitzungGeaendert.wartet_am_ende`, oder `_teil_zuletzt` wird beim Eintritt zurückgesetzt) und der Beobachter meldet häufiger; oder
b) `STILLE_S` gilt ab dem Eintritt **plus** der bekannten Verzögerung (Wert aus Messung), oder
c) die stille Frist wird nicht an `BibliothekGeladen` gemessen, sondern an „Datei da“ (`_datei_da`), das die Sitzung heute nicht sieht (neues Ereignis, mehr Vertragsarbeit).
In jedem Fall eine Messung (Abnahmeschritt) „Track kommt 1 s nach Ende: Zeit bis `BibliothekGeladen`“ aufnehmen und in die Tests von Abschnitt 8.

### GB-4 (mittel): „Ring bleibt wie beim Spielen“ ist mit dem Zustand `beendet` nicht erreichbar; Leerlauf-Zähler und HA-Status zucken

4 Punkt 1 verspricht, der Ring bleibe unverändert, und setzt nur `wartet_medien` auf falsch. Im Warten am Ende ist der Modus aber `beendet` (`_warten_am_ende` `:617`),
nicht `spielt`. Der Ring (`led.py:582-602`) zeigt für `beendet` die Pause-Anzeige (und nach 10 s dunkel), nicht `LAEUFT`. Zusätzlich:
- `idle.belegt` (`idle.py:176`) ist `spielt or unbekannt or wartet_medien`. Mit `wartet_medien = False` geht `idle` für 5 s in `leerlauf` (`idle.py:383-385`, Protokollzeile `leerlauf bereit`, Zähler startet ohne Strom). Das ist harmlos, aber nicht „unverändert“.
- `SitzungGeaendert` und `ZustandMelden.sitzung` wechseln auf `beendet`; HA sieht das kurz (Status, Hörstellen).
- `_signatur` (`:1976`) enthält `wartet_medien`: der Wechsel nach der Frist erzeugt ein `SitzungGeaendert`, ok.

Vorschlag: Q5 fachlich klären („Ring unverändert“ heißt Pause-Anzeige oder Spiel-Anzeige?). Soll es `LAEUFT` bleiben, braucht der Vertrag ein neues Feld
(`ZustandMelden.leise_luecke`), das der Ring vor der Pause-Anzeige auswertet, und `idle.belegt` muss die stille Frist mitzählen (`wartet_medien` getrennt von „Ring lädt“ führen).
Reicht Pause-Anzeige für 5 s, das im Entwurf so schreiben und die LED-Tabelle (`led.py` 339 ff.) nicht ändern.

### GB-5 (mittel): Pause in der stillen Frist (Punkt 6) gibt es nicht; der Hauptknopf spielt dort den Ton `holen`

4 Punkt 6 beschreibt „Drückt das Kind den Hauptknopf, pausiert die Box wie heute“. Im Warten am Ende steht `beendet`; MPD hält schon. `_hauptknopf` (`:1411-1415`) liefert bei
`medien_ziel is not None` nur den Ton `holen` (wenn nicht `_antwortfrist` und nicht in den letzten 10 s schon gespielt). Es gibt keine Pause, und „Nach dem Weiter … neue stille Frist“ hat keinen Anlass.
Schlimmer: Genau in der stillen Frist ist `_antwortfrist` falsch (Holen läuft), der Knopf spielt also den Ton, den die stille Frist unterdrücken soll, und setzt `holen_ton_zuletzt`, sodass der Ton nach 5 s ausfällt.

Vorschlag: Punkt 6 streichen. Ersetzen durch: „In der stillen Frist wirkt der Hauptknopf wie in der Antwortfrist: nichts.“ Im Code: `_hauptknopf` prüft `_leise(z)` (neuer Helfer) wie `_antwortfrist` (`:1413`).
Gleiches für `_ziel_holen(laeuft)`: Es ruft im Warten am Ende `_holen_laeuft_warten` (`:1649-1650`), das sofort `TonSpielen("holen")` gibt, wenn der letzte Ton über 10 s her ist (`:825`). Ein erneutes `laeuft` mit demselben Ziel in der stillen Frist würde also trotzdem klingen; dort ebenfalls `_leise` prüfen. Beide Fälle in Abschnitt 8 testen.

### GB-6 (mittel): `stille_bis` wird nicht an allen Stellen gelöscht, die das Warten beenden

Der Entwurf nennt vier Stellen (`_auflegen`, `_abgehoben`, `_start`, nach dem Ton). Das Warten endet aber auch über `_warten_beenden` („stumm“ `:1803`, Lernmodus `:1754`, `HerunterfahrenAngefordert`, `DienstEndet`),
`_zurueck_nach_ende` (`:1432`), `_warten_ende_am_ende`, `_still_beginnen`, `_daten_warten`, `_ohne_warten`. Alle gehen über `_MEDIEN_AUS` (`:239`).
Vorschlag: `"stille_bis": None` in `_MEDIEN_AUS` aufnehmen (eine Stelle, deckt alle ab) und die Liste im Entwurf durch diesen Satz ersetzen. Nach dem Ablauf des Tons zusätzlich im `_medien_takt` löschen.
`_warten_am_ende` bekommt einen Parameter `leise: bool`; er ist nur für die drei Wege `FolgeZuEnde(teil)`, nächste Folge fehlt und `Vor` wahr, **nicht** für den Weg der Restregel (`_start` `:563`, R2-5, `ton=False, frist=True`), der heute ohne Ton, aber sofort mit Ring „lädt“ wartet. Das im Entwurf ausdrücklich sagen (sonst bekäme R2-5 versehentlich eine stille Frist).

### GB-7 (mittel): Polster am Start muss auf dem **endgültigen** Start-Ort rechnen, den erst `_start` kennt

5.1 verlangt „Position nach Rücksprung, wie sie `Abspielen` bekommt“. Diese Position entsteht in `_start` (`:545-581`) nach `_uebertragen`, `_lesezeichen` (Ablauf, Entscheidung N), `_rest_regel` (kann in die **nächste Folge** springen oder ins Warten am Ende, R2-5)
und `_abspielen_ort` (Start-Track kann auf den ersten vorhandenen Track rücken, `:480`). Eine Prüfung **vor** `_start` (so liest sich 5.2 und 5.3) rechnet für einen anderen Ort, und `_start` hat Nebenwirkungen (Zustand `_uebertragen`, Protokollzeilen `lesezeichen_abgelaufen`, `rest_regel`).
Läuft die Prüfung bei jedem `BibliothekGeladen`, würde sie diese Zeilen jedes Mal neu schreiben.

Vorschlag: Eine reine Funktion `_start_ort(z, serie, art, folge, jetzt) -> (Ort, Protokoll)` aus `_start` herauslösen; Polster-Prüfung auf `Ort` (nach Restregel), Protokoll nur beim echten Start. `polster_s` bekommt `Ort`-Werte. Test: Rest 10 s und nächste Folge ist Teilfolge; Lesezeichen abgelaufen; Rücksprung über 0.

### GB-8 (mittel): `polster_s` ist nicht vollständig bestimmt

- **Erste Dauer kleiner als Position** (Dauer geschätzt, VBR, `REST_TOLERANZ_S`-Fall `:439`): Ergebnis negativ möglich. Festlegen: auf 0 begrenzen, Rest des ersten Tracks zählt `max(0, dauer − position)`.
- **`None` zählt 0** (5.1) und die Summe läuft **weiter** über den nächsten Track? Der Wortlaut sagt es, aber R4 sagt „kommt erst, wenn die Folge ganz da ist“. Das gilt nur, wenn **alle** übrigen Dauern `None` sind. Festlegen, ob ein `None`-Track den Zähler abbricht (konservativ, wartet länger) oder weiterläuft; beides mit Test.
- **Teilfolge ohne Soll-Länge**: `Serie.dauern` einer fehlenden Datei ist `None` (`library.py:289`), `fehlende_tracks` ist die Grenze; 5.1 ist damit richtig, solange die Summe an `fehlende_tracks` stoppt und nicht an `None`. Das im Entwurf sagen (eine fehlende Datei hat `None`, eine vorhandene ohne Kopf ebenfalls: die Unterscheidung nur über `fehlende_tracks`).
- **Kopie, Einzeldatei, Kapitel**: Stücke haben `dauer_s` aus `stuecke.json` (`library.py:464`), genau. Gut. Die Stücke eines Kapitels (`kapitel`) zählen einzeln, richtig.
- **Gehört und Restregel**: `polster_s` berührt beide nicht (reine Rechnung); die Restregel läuft **vor** dem Polster (GB-7). Im Entwurf einen Satz dazu.
- **Polster für „Folge ganz da“ bei Serien-Tobie**: `alle Tracks … bis zum Ende der Folge` gilt für die Folge, nicht die Serie. Das ist richtig und gewollt; klarstellen, damit der Bau nicht über die Folgen hinweg zählt.
- **Reihenfolge der Ankunft**: Die Ziel-Phase holt Start-Track und zwei folgende einzeln (natürliche Reihenfolge), den Rest als **ein** rsync in Byte-Reihenfolge (`spielen-waehrend-sync.md` 5.3 Zeile 165). Bei Namen ohne führende Nullen („Teil 10“ vor „Teil 2“) liegt das Polster länger bei 0, obwohl viel da ist. Niedrig, aber R3 sollte es nennen.

### GB-9 (mittel): Warten auf Polster bei teilweise vorhandener Folge ohne Netz kostet jedes Mal 5 s

5.2 „neu auch für teilweise vorhandene Folgen“: Start-Track da, Polster fehlt → `SyncBedarf("ziel_fehlt")` und 5 s Antwortfrist, dann Spielen. Bei einer Folge, die dauerhaft eine Teilfolge ist (Box offline, `netz_weg`, Auswahl lässt Tracks weg),
beginnt **jedes** Auflegen mit 5 s Stille. Heute startet sie sofort (K14). Das ist ein spürbarer Rückschritt für den Normalfall „unterwegs ohne Netz, Folge halb da“.
Vorschlag: Die Polster-Prüfung am Auflegen nur, wenn die Box Netz hat oder `holen` schon läuft (`z.holen` ist dieses Ziel); sonst sofort spielen. Die Box kennt den Netzzustand nicht im Kern; Ersatz: Antwortfrist für Art `polster` auf 2 s verkürzen oder `SyncBedarf` nur stellen, wenn `idle`/`app` „Netz da“ melden (neues Feld in `SyncBedarf`-Antwort `ZielHolen(ende, "offline")` kommt heute ohnehin sofort bei offline, `idle.py:285-292`, `app.py:1268`; das genügt, wenn die Sitzung die Antwort nutzt und nicht die 5 s abwartet). Im Entwurf klären und testen („offline“ → startet sofort).

### GB-10 (hoch): `library.py:410` ist nicht das einzige Hindernis; die Regel „Original lokal“ muss für Ordner-Folgen neu gefasst werden

Der Entwurf (6.3) sagt „Die Kopie gilt auch für Ordner-Folgen, Regel aus Schneller Start 5.3 unverändert“. Die Regel lautet im Code (`library.py:409-431`): `stuecke.json` wird nur gelesen, wenn `f not in ordner_tracks` (`:410`); die Kopie gilt, wenn `not fehl or f not in dateien` (`:415`). `dateien` sind **Dateien** im Serien-Ordner (`_vorhandene_dateien`, `:203`); eine Ordner-Folge steht nie darin.
Entfällt nur die Bedingung bei `:410`, ist `f not in dateien` für jede Ordner-Folge wahr: Die **unvollständige** Kopie würde gespielt, obwohl das Original (Ordner) da ist, und der Sync müsste beides holen. Das bricht „Original gilt, bis die Kopie vollständig ist“ (Schneller Start 5.3).
Zweiter Fallstrick: `_folgen_ordner` (`:210-228`) führt leere Ordner mit leerem Tupel (ein von rsync angelegter oder übriggebliebener Rumpf). Mit `f not in ordner_tracks` würde ein leerer Rumpf die Kopie dauerhaft ausschalten.
Dritter: Die Zweige `if f in dateien` / `elif f in ordner_tracks` (`:433-440`) kommen nach dem Kopie-Zweig; `start_s` für den Rückweg (P48, `:412`) muss auch für Ordner-Folgen mit **lokalem** Original gesetzt werden (Original gilt, Kopie liegt da).

Vorschlag für 6.3, wörtlich: „Das Original einer Ordner-Folge ist lokal, wenn `ordner_tracks.get(f)` mindestens einen Track hat (ein leerer Rumpf zählt nicht). Die Kopie gilt, wenn `f in kopien` und (`fehl` leer oder das Original nicht lokal). `start_s` und `quell_tracks` werden für jede Folge mit lokaler gültiger `stuecke.json` gesetzt.“ Tests: Ordner-Folge mit leerem Rumpf und vollständiger Kopie; mit Original voll und Kopie halb (Original gilt); Original teilweise (Teilfolge) und Kopie halb (Original gilt); Original weg und Kopie halb (Kopie, Teilfolge).

### GB-11 (mittel): `var/teilfolgen.json` und „ersetztes Original“ passen nicht zur Aussage „je Folge wie heute“

6.6 sagt, Platzplan und „ersetztes Original“ (Art `r`) gälten für Ordner-Folgen wie heute. Der Code schließt Ordner aus: `auswahl.py:723-726` („nur eine Original-Datei (CB-9), nie einen Ordner“, `any(r.startswith(f + "/") …)` überspringt). Für eine Ordner-Kopie ist `r` also **wirkungslos**; das Original (bis zu 70 MB und mehr je Folge) bleibt neben der Kopie auf der SD-Karte liegen und verdoppelt den Platz. `_original_bytes`, `_original_vollstaendig` (`auswahl.py:~740`) und `kopie_fertig` kennen nur Dateien.
Der Filter `kopie_regeln` (`auswahl.py:784-795`) „`- /<ordner>/<folge>`“ schließt ein Verzeichnis samt Inhalt aus und wirkt für Ordner-Folgen wie gewollt; `_dateien_im_umfang` (`sync.py:1085-1094`) und `abweicht` (`auswahl.py:875-890`, `_passt_zu_folge`) vermutlich auch, aber ungeprüft.
`var/teilfolgen.json` hat für diese Folge einen Soll-Eintrag (Original-Tracks), der nach dem Wechsel zur Kopie stehen bleibt; `soll_tracks` (`library.py:352-357`) ist dann unbenutzt, aber `abgleich`/`nachfuehrung` könnten ihn weiter pflegen. Zu klären, wer den Eintrag nach dem Löschen des Originals entfernt.
Vorschlag: In 6.6 ehrlich „`auswahl.py` Art `r` für Ordner-Folgen erweitern (CB-9 aufheben, Ordner über `.loeschen-<n>`, MPD-Schutz über alle Pfade der Folge)“ als Bauaufgabe in P3 aufnehmen und die Verträge `auswahl-je-box.md` in Abschnitt 7 nennen (fehlt dort).

### GB-12 (mittel): Neues Feld `fassung` in `resume.json`: nötig, aber unvollständig beschrieben; es gibt eine einfachere Alternative

**Nötig?** Ja, die Begründung stimmt: Bei Einzeldateien fallen die beiden Fassungen zusammen (`pointer.py:153`: Track 0 und Position ab `start_s[1]` ist Original; `:157`: Track > 0 bei einem Original-Track ist Stück). Bei einer Ordner-Folge mit gleicher Track-Nummer in beiden Fassungen gibt es keine Heuristik. Die heutige Erkennung reicht nicht.

**Unvollständig:** `ev.Zeiger` (`events.py:100`), `ev.ZeigerSpeichern` (`:698`), `pointer.neuer_zeiger` (`pointer.py:~330`), `pointer.unveraendert`, `store.parse_resume`/`resume_zu_json` (`store.py:309-360`),
`_speichern` (`session.py:~500`), `_uebertragen` (`:362`, Vergleich `neu == alt`) und jede Stelle, die einen `Zeiger` baut, müssen es führen. Der Entwurf nennt nur `data-model.md` 3 und `core-interface.md` 6.3.
Weiter: Das `Ziel` (`events.py`, `Ziel.lesezeichen_track`, `lesezeichen_position_s`) wird in `_ziel_fehlt_art` aus dem **rohen** Zeiger gebaut (`session.py:278`), und `sync.py:1580` rechnet `stueck_am_zeiger(st.start_s, lesezeichen_track, …)`. Steht der Zeiger in Stück-Koordinaten (Kopie war da, wurde vom Platzplan gelöscht, `stuecke.json` ist weg), kann **niemand** mehr umrechnen: Die Folge ist nicht lokal, die Quellenliste fehlt noch. Bei Einzeldateien hat das heute dieselbe Lücke; bei Ordner-Folgen führt es zu einem falschen Start-Track (Fall B holt die falsche Stelle).

**Einfachere, sichere Alternative (zu prüfen, Empfehlung):** Der Zeiger wird **immer in Original-Koordinaten gespeichert** (Quell-Track, Position im Quell-Track). `_speichern` rechnet beim Schreiben Stück → Original (Sitzung kennt `quell_tracks` und `start_s` der laufenden, gehaltenen Fassung, `_fassung_halten`); `_uebertragen` rechnet beim Laden Original → Stück im Zustand (wie heute). Dann
- kein neues Feld, kein Lesen mit Heuristik, kein Rückweg beim Laden (nur noch beim Schreiben),
- alte Zeiger gelten unverändert (alle Original, außer alten Stück-Zeigern von Einzeldateien: für sie bleibt die vorhandene Heuristik `pointer.py:157` als Altlast, unbedenklich),
- `Ziel` und Ziel-Phase bekommen immer Original-Koordinaten (stimmt mit „die **gespeicherte** Position im Original“, Schneller Start 5.6 Punkt 3, überein),
- HA und andere Leser des Zeigers sehen nie Stück-Nummern.
Preis: Eingriff in abgenommenen Code (`_speichern`), `unveraendert` muss in Original-Koordinaten vergleichen, `core-interface.md` 6.3 „Bei einer Folge aus Stücken ist Track = Stück“ ändert sich für den **gespeicherten** Zeiger. Entscheidung für Tobias; mindestens beide Wege gegenüberstellen.

**Wenn `fassung` bleibt:** Alte Zeiger (Feld fehlt): Ordner-Folge ohne Feld gilt als **Original** (früher gab es nie eine Ordner-Kopie, also immer richtig). Einzeldatei ohne Feld: heutige Heuristik. Das im Entwurf festhalten; R5 deutet es an, schreibt es aber nicht. Weiter: Beim Löschen der Kopie (Platzplan, Art `k`) vor dem Löschen Zeiger zurückrechnen oder die Ziel-Phase muss `fassung: kopie` ohne `stuecke.json` erkennen und den Zeiger auf „Folge von vorn“ setzen (sicherer als falsch zu raten).

### GB-13 (mittel): Zuordnung Original-Track ↔ `quell_track` über Index ist zerbrechlich

`quell_track` ist ein Index in `quelle` (HA, „natürlich sortiert“), der Zeiger im Original ein Index in `Serie.tracks` der Box (`library.sortiere_natuerlich`/`audio_tracks`). Beide Sortierungen müssen **gleich** sein, sonst ist Track 5 nicht derselbe Track. Der Entwurf legt das nicht fest (HA hat eigene Sortierung in `media.py`).
Vorschlag: Die Box ordnet über den **Namen**: Original-Track `Serie.tracks[f][t]` → Name → Index in `quelle[].datei` → Stück. Dazu `Serie.quell_namen` (oder `quelle` ganz in der Bibliothek halten). Ist ein Name nicht in `quelle` (Original geändert, HA baut neu): Folge von vorn, Protokollzeile. Test: abweichende Sortierung, fehlender Name, Track-Index ≥ `len(quelle)`.

### GB-14 (mittel): `_fassung_halten` und `Serie` müssen `quell_tracks` führen

`_fassung_halten` (`session.py:1572-1593`) kopiert eine feste Liste von Feldern (`tracks`, `dauern`, `kopie_art`, `start_s`, `kapitel_nr`, `fehlende_tracks`). `quell_tracks` fehlt in der Liste; wechselt die Fassung der spielenden Ordner-Folge (Kopie wird vollständig, während das Original spielt oder in der Pause liegt), passen `tracks` (alt) und `quell_tracks` (neu) nicht zusammen, Vor/Zurück rechnen falsch (6.5). Dazu `events.Serie` (`:60-64`, `kopie_art: Literal["kapitel","abschnitte"]` muss `"tracks"` zulassen), `Serie.__post_init__` und `library.py:424-426`.
Außerdem hält `_fassung_halten` im Modus `beendet` (Warten am Ende!) **nicht** (`:1576`). Wechselt die Fassung einer Ordner-Folge, während die Sitzung im Warten am Ende auf Track 5 steht, zeigt `z.track = 5` plötzlich in die andere Fassung (Original-Track 5 ↔ Stück 5). `_warten_am_ende_bereit` (`:892`) prüft den falschen Track, und `_start` startet an der falschen Stelle. Bei Einzeldateien ist das heute selten, bei Ordner-Kopien (Kopie wird während des Syncs vollständig) wahrscheinlich.
Vorschlag: `quell_tracks` (und `quell_namen`) in die Feldliste; im Warten am Ende die Fassung ebenfalls halten oder den Zeiger beim Fassungswechsel über (Quell-Track, Position) umrechnen (`_uebertragen` auch im `beendet`-Zweig von `_bibliothek`, `:1608`). Test: Fassungswechsel im Warten am Ende.

### GB-15 (mittel): Übertragsformeln (6.4) und `start_s` Version 2: Folgen für bestehende Aufrufer

- `kp.stueck_am_zeiger`, `kp.original_position` (`kopie.py:195-218`), `pointer.uebertrage_zeiger` (`:143-160`), `Serie.start_s` und `sync.py:1580` kennen nur „Stück-Anfang im **Original** (eine Datei)“. Mit Version 2 ist `start_s` je Quell-Track gemessen; jeder bestehende Aufrufer ohne `quell_tracks` rechnet falsch. Version 1 sollte beim Lesen auf `quell_track = 0` und `start_s` unverändert normiert werden, damit es **einen** Pfad gibt (im Entwurf nur „bleibt lesbar“).
- `original_position` gibt nur `float | None` zurück; der Rückweg braucht `(Track, Position)`. Neue Signatur nennen.
- Grenzen: Position ≥ Dauer des Quell-Tracks (falsche Dauer): letztes Stück des Tracks, Position ggf. über dessen Dauer; `quell_track` ohne Stück (Track mit Dauer 0 / übersprungen); Original-Track-Index ≥ `len(quelle)`: Folge von vorn. Entwurf sagt nur „letztes Stück mit `start_s ≤ p`“.
- `Zeiger` für die Restregel: `_rest_regel` rechnet mit `dauern[:track]` der **geladenen** Fassung (`session.py:430-441`); für Ordner-Kopien stimmt es, wenn der Übertrag vorher lief (`_start` Reihenfolge `:545`). Test: Restregel mit übertragenem Ordner-Zeiger (Rest 10 s, Rest 100 s).
- Der Entwurf behauptet, `sync.py:_ziel_kopie_start` rechne „Sekunden in einer einzigen Datei“ (`:1580`): richtig. Für Ordner-Folgen muss `ziel.lesezeichen_track` als Quell-Track gelesen werden, und die Start-Stücke k, k+1 aus (Quell-Track, Position). Die Fall-A-Prüfung (`:1550`, `lesezeichen_folge`, `lesezeichen_position_s is None`) bleibt richtig. Der Entwurf nennt `_ziel_kopie_start` nur in einem Halbsatz; als eigene Bauaufgabe aufführen.

### GB-16 (niedrig): Knöpfe `tracks` (6.5): einfacher als neuer Zweig

Die vorhandene Logik für `kapitel` (`pointer.py:261-262`, `_naechstes_kapitel`, `zurueck` `:333-342`) rechnet „vor“ und „zurück“ über Gruppen gleicher Nummer, mit „zurück unter 3 s“ über die Summe der Dauern ab Kapitelanfang. `tracks` ist genau das mit `kapitel_nr = quell_track`.
Vorschlag: `kopie_art == "tracks"` setzt `kapitel_nr` aus `quell_tracks` und läuft über dieselben Zweige (`kart in ("kapitel", "tracks")`); kein eigener Code. Test: „zurück“ in Stück 3 von Quell-Track 2, Position 4 s des Stücks, aber 130 s im Quell-Track → Anfang des Quell-Tracks; „vor“ im letzten Stück eines Quell-Tracks, nächster Quell-Track fehlt und wird geholt (`weiter` mit `geholt`, `:268`). Gehört gehört nicht dazu, `gehoert.py` rechnet je Track in der geladenen Fassung (`:400-408`) und bleibt richtig.

### GB-17 (niedrig): Status `folge.quell_track` (6.7) fehlt im Vertrag Abschnitt 7

`ZustandMelden` (`events.py:575 ff.`, `core.py:100-114`) trägt `track`; ein neues Feld `quell_track` braucht `core-interface.md` Abschnitt 4 (nicht nur 3.8, 6.3, 9.16) und `mqtt-v1.md` 3.3 (steht dort). `core._zusammenfassung` muss `quell_tracks` der laufenden Serie kennen. Ergänzen. Zusätzlich `ha-websocket-v1.md`, falls HA `track` anzeigt.

### GB-18 (niedrig): Überlappung mit E7/`spielen-waehrend-sync.md` und `ohne-ueberraschung.md`

- E7 („Ein Ton für Warten … und bei der Pause am Folgen- oder Track-Ende (W1-S4)“) wird durch Teil A geändert (Ton erst nach 5 s). Der Entwurf nennt E7 in Abschnitt 7, aber nicht als **Entscheidung von Tobias** (A, Q5). Gut; im Text von `spielen-waehrend-sync.md` 7.2 auch die Zeile „`spielt`, Vor, nächster Track fehlt“ (`:287`) anpassen (Entwurf tut es, Punkt 4).
- `ohne-ueberraschung.md`: Stillsein „bleibt nur, wenn vom Ziel **nichts** Spielbares da ist“ (5.2). Das ist mit OÜ-W2/OÜ-W3 vereinbar, solange GB-1 behoben ist. Ohne die Behebung widerspricht der Entwurf diesem Design.
- `Vor` in der stillen Frist: Ein Kind, das „Vor“ drückt, bekommt keinen Ton mehr (vorher `holen`), und MPD wird sofort pausiert (`_warten_am_ende(pausieren=True)`). 5 s Stille nach einem Tastendruck ohne Rückmeldung kann wie ein Defekt wirken. Für Vor eine kürzere oder keine stille Frist erwägen (Entscheidung Tobias; Q5 sprach von Lücken, nicht von Tastendruck).

### GB-19 (niedrig): Kleinigkeiten und Testlücken

- **Mehrfach-`holen` in 4 Punkt 3**: „unter `HOLEN_TON_ABSTAND_S`“ lässt offen, ob bei gesperrtem Ton trotzdem Ring und `stille_bis = None` gelten. Ja festlegen (Ring immer, Ton nur wenn Abstand erfüllt) und testen: Ton `holen` 4 s vor dem Lückenende (Start-Ton) → Lücke → kein zweiter Ton binnen 10 s.
- **Gleichzeitig `BibliothekGeladen` und Frist im selben Takt** (Track kommt in der 0,1-s-Auflösung genau bei `stille_bis`): Reihenfolge festlegen (Ereignis vor Takt, Track da → spielt ohne Polster). Test mit `SitzungsHarnisch.takt`.
- **Pause vor dem Ende, Track kommt während der Pause** (Liste gekürzt): beim Weiter-Spielen `FolgeZuEnde(teil)` mit vorhandenem nächsten Track, ohne Polster (Kurzlücke gibt es nicht). Prüfen, ob im Entwurf gemeint; Test.
- **Neustart** (Dienst-Neustart im Warten am Ende): Zeiger steht auf dem fehlenden Track, `kein_selbststart`; Hauptknopf → `_ziel_start` ignoriert Polster (GB-1). Test.
- **Lernmodus beginnt im Warten auf das Polster am Anfang**: `_warten_beenden` (`:1767`) setzt still das Ziel (K3-Zweig `lesezeichen`); mit Art `polster` (GB-1) darf nicht Stillsein „fehlt“ entstehen. Test.
- **`KonfigGeladen`** im Warten am Anfang auf Polster: gleiches Ziel → nichts (`:1722`); anderes Ziel → wie neues Auflegen. Test.
- **Netz 10 min im Polster-Warten am Anfang**: `_medien_takt` `:1872-1877` mit Art `polster`; `_ende_nach_warten("netz")` muss spielen (GB-1). Test.
- **`stuecke.json` Version 2 + `kopie_art: tracks` auf einer Box mit alter Software**: `kp.KOPIE_ARTEN = ("kapitel", "abschnitte")` (`kopie.py:22`) lehnt `tracks` ab; die Box ignoriert die Kopie und holt das Original (Rückfall P37). Kein Fehler, aber im Entwurf erwähnen (Reihenfolge der Auslieferung: Box zuerst, dann HA).
- **Abschnitt 8 „Am Pi“**: Es fehlt der Fall „Ordner-Kopie, Original noch da, Kopie halb“ (GB-10) und „Fassungswechsel im Warten am Ende“ (GB-14).
- **Abschnitt 7**: nicht aufgeführt sind `auswahl-je-box.md` (GB-11), `core-interface.md` Abschnitt 4 (GB-17), `data-model.md` `var/teilfolgen.json` (steht dort), `docs/protocol/mqtt-v1.md` (steht dort).

## Geprüft und richtig

- Der Ausgangszustand in Abschnitt 4: Heute startet das Warten am Ende sofort mit Ton `holen` (`session.py:1301-1307` für `teil`, `:1310` für nächste Folge, `:1469` für `Vor`; `_warten_am_ende` `:598-620`).
- Der Weg ohne Ton für „Track kommt rechtzeitig“ (4 Punkt 2) passt zu `_bibliothek` (`:1609-1614`): `_start(..., auto=True)` ohne Polster-Prüfung ist genau das gewünschte Verhalten, solange die Prüfung nur im Zweig „laute Lücke“ steht.
- `Zurück` im Warten am Ende (`_springen` `:1436-1441`, `_zurueck_nach_ende`): löscht `medien_ziel` über `_MEDIEN_AUS`, also auch eine stille Frist (nach GB-6).
- „Abheben beendet das Warten“: `_abgehoben` (`:1169-1186`) setzt `_MEDIEN_AUS` und `pausiert`, Zeiger war schon beim Eintritt gespeichert (`_speichern(z, "folgenende")` in `_warten_am_ende` `:609`). Keine Zeigerverluste.
- „Stumm“ und Lernmodus im Warten am Ende (`_warten_beenden` `:1767-1782`, `beendet` → `_ohne_warten`) enden das Warten ohne Ton; `selbststart_erlaubt` gilt weiter. Der Entwurf muss sie nur ausdrücklich nennen (GB-6).
- Sicherheitsnetze: `MEDIEN_NETZ_S` für Warten am Ende (`:1865-1870`) und am Anfang (`:1872-1877`) laufen unverändert weiter; ein wartendes Polster bleibt nie ewig, **sofern** `ende`/Netz spielen statt überspringen (GB-1, GB-2).
- `_abspielen_ort` kürzt die Liste vor dem ersten fehlenden Track (`:463-486`) und `FolgeZuEnde(teil)` kommt am Ende der gekürzten Liste; das Polster berührt das nicht. Die Behauptung in 5.1, dies sei die Stelle für die Rechnung ab der Startstelle, stimmt.
- `Serie.dauern` ist parallel zu `tracks`, fehlende Tracks `None` (`library.py:281-303`), Dauer eines neuen Tracks ist vor `BibliothekGeladen` bekannt (`dauern`-Speicher, `app.py:972`); `polster_s` kann mit den vorhandenen Daten rechnen.
- Die Angaben zu den Bestandsstellen in 6.3 und 6.4: `library.py:410` (`f not in ordner_tracks`), `pointer.py:150-157` (`uebertrage_zeiger`, hier `:143-160`), `sync.py:1580` (`stueck_am_zeiger` in `_ziel_kopie_start`) sind richtig; `sync.py:1543-1603` stimmt für den Umfang der Funktion.
- `kopie_regeln` (`auswahl.py:777-796`) schließt ein Verzeichnis aus (`- /<ordner>/<folge>`); das Original einer aktiven Ordner-Folge wird damit auch bei rsync nicht geholt.
- Die Zeitberechnung der Abnahme (Fall A 13,5 s, etwa 10 s fest) in E1 ist mit der Abnahme S3 stimmig; die Wahl 10 MB ist begründet.
- `kein_selbststart`, „stumm“ und Lernmodus starten nie von selbst (`selbststart_erlaubt`, `session.py:205`): das Polster-Warten am Auflegen darf dort nicht greifen (A9/A10), der Entwurf sagt es nicht, ist aber verträglich (GB-1).
- Gehört: `gehoert.py` führt Basis und Position je `gen` und `track` in der geladenen Fassung (`:371-408`); Ordner-Kopien ändern daran nichts.

## Zusammenfassung der Empfehlungen (Reihenfolge für die Überarbeitung)

1. GB-1 und GB-2 vor dem nächsten Entwurf klären (Polster nur im `BibliothekGeladen`-Weg und am Auflegen, nie in Ausgängen).
2. GB-3 messen oder die Drosselung ändern; sonst verfehlt Teil A seinen Anlass (Ostwind).
3. GB-10 und GB-11 in 6.3 und 6.6 ehrlich als Bauaufgaben beschreiben (Ordner-Original-Regeln, Art `r`).
4. GB-12 mit Tobias entscheiden: `fassung` oder „immer Original speichern“.
5. Übrige mittlere und niedrige Befunde in den Entwurf Rev. 2 einarbeiten.
