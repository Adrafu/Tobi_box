# Start mit Polster: Resolve der Goldfisch-Befunde

Stand 09.12. · Grundlage: `review_goldfisch_box.md` (GB-1 bis GB-19), `review_goldfisch_ha.md` (GH-1 bis GH-14) · Ergebnis: `design_draft.md` Rev. 2.

## Entscheidungen von Tobias (09.12.)

| Nr. | Frage | Entscheidung |
|---|---|---|
| T1 | Was zeigt der Ring in der stillen Frist (GB-4)? | **Weiter „spielt“.** Die Lücke soll wirklich unbemerkt bleiben. Dafür ein kleines Zusatzfeld für Ring und Leerlauf. |
| T2 | „Vor“ auf einen fehlenden Track (GB-18) | **Sofort der Ton `holen`.** Nach einem Tastendruck braucht das Kind eine Rückmeldung. Die stille Frist gilt nur für Lücken, die von selbst entstehen. |
| T3 | Wie wird der Zeiger bei Kopien gespeichert (GB-12)? | **Immer im Original** (Track und Stelle im Original). Kein neues Feld `fassung`; alte Zeiger gelten weiter. |

## Festlegungen der PL

| Befund | Festlegung |
|---|---|
| GB-1 | Das Polster ist **keine** Art von `_ziel_fehlt_art`. Eigene Prüfung, nur an zwei Stellen: beim Auflegen (Entscheidung A7, nur mit Selbststart) und bei `BibliothekGeladen` im Warten am Anfang. Alle Ausgänge von `_ende_nach_warten` (Antwortfrist, Frist, Netz, `ende`) spielen, was da ist. Hauptknopf, stumm, Lernmodus, `kein_selbststart` und Neustart ignorieren das Polster. „Holen ist diese Serie“ heißt `_holt(z, serie.id, art, folge)`. |
| GB-2 | `_warten_am_ende_bereit(mit_polster)`. Nur `BibliothekGeladen` prüft das Polster; `ende` und Netz spielen, sobald der Track da ist. |
| GB-3 | Solange die Sitzung auf Medien wartet (Anfang oder Ende), lädt die App ohne Drosselung (`TEILLADEN_ABSTAND_S` entfällt dann). Messung in der Abnahme: Zeit vom Eintreffen der Datei bis `BibliothekGeladen`. Liegt sie über 4 s, kommt das Thema zurück. |
| GB-4 | Durch T1: neues Feld `leise_luecke` in `ZustandMelden`; Ring zeigt „spielt“, `idle` zählt die stille Frist als belegt. |
| GB-5 | Punkt 6 (Pause in der stillen Frist) entfällt. In der stillen Frist bewirkt der Hauptknopf nichts (wie in der Antwortfrist); auch ein erneutes `ZielHolen(laeuft)` spielt dort keinen Ton. |
| GB-6 | `stille_bis` steht in `_MEDIEN_AUS`. Die stille Frist gilt nur für `FolgeZuEnde(teil)` und „nächste Folge fehlt“ (automatisch), nicht für „Vor“ (T2) und nicht für die Restregel R2-5. |
| GB-7 | Reine Funktion `_start_ort` aus `_start` herauslösen; das Polster rechnet auf dem endgültigen Ort (nach Übertrag, Lesezeichen, Restregel, `_abspielen_ort`). Protokollzeilen nur beim echten Start. |
| GB-8 | Rest des ersten Tracks `max(0, dauer − position)`. Ein vorhandener Track ohne Dauer zählt 0, die Summe läuft weiter. Grenze ist `fehlende_tracks`, nicht `None`. Gezählt wird nur innerhalb der Folge. |
| GB-9 | Polster beim Auflegen nur, solange nicht „offline“ gemeldet wird: Antwortet die App sofort mit `ZielHolen(ende, offline)`, spielt die Box sofort. |
| GB-10 | Regel in 6.3 wörtlich nach dem Vorschlag (Original lokal = mindestens ein Track; leerer Rumpf zählt nicht). Vier Tests. |
| GB-11 | Art `r` gilt auch für Ordner (CB-9 wird aufgehoben), Bauaufgabe in P3. Der Eintrag in `var/teilfolgen.json` fällt mit dem Original weg. `auswahl-je-box.md` steht in der Vertragsliste. |
| GB-12 | Durch T3. |
| GB-13 | `quell_track` ist der Index in `quelle.tracks`, natürlich sortiert wie auf der Box (GH bestätigt: gleicher Schlüssel). Ist das Original lokal und weichen die Namen ab: Folge von vorn, Protokollzeile. |
| GB-14 | `quell_tracks` in `_fassung_halten`. Wechselt die Fassung im Warten am Ende, rechnet die Sitzung den Zeiger über das Original um (mit T3 einfach). |
| GB-15 | Durch GH-3: `start_s` bleibt kumulativ; neu `quell_track` und `quell_start_s`. Fehlen sie (Einzeldatei), gilt `quell_track = 0`, `quell_start_s = start_s`. Rückweg liefert (Track, Position). `_ziel_kopie_start` ist eine eigene Bauaufgabe. |
| GB-16 | `tracks` nutzt die Kapitel-Logik der Knöpfe mit `kapitel_nr = quell_track + 1`. Kein eigener Zweig. |
| GB-17 | Durch GH-12: `folge.quell_track` entfällt. |
| GB-18 | Durch T2. |
| GB-19 | Tests übernommen. Kommen Ereignis und Ablauf der Frist im selben Takt, gilt das Ereignis zuerst. Einspielen: Box zuerst, dann HA. |
| GH-1 | `stat_folge` liefert intern `max_track_bytes`, `nur_mp3` und die Signatur mit (kein zusätzlicher Plattenzugriff). Keine Änderung am Folgen-Objekt im WebSocket-Vertrag. |
| GH-2 | `quelle` bleibt ein Objekt (Summe `bytes`, größte `mtime_ns`, Summe `dauer_s`) und bekommt `tracks` (Liste je Track). „Veraltet“ und „wiedergefunden“ vergleichen für Ordner eine Signatur aus `stat_folge`. P44 wird dafür geändert. |
| GH-3 | `v` bleibt 1, alles Neue additiv. Eine alte Box lehnt `kopie_art = tracks` sauber ab. |
| GH-4 | Neue Fähigkeit `boxkopie_tracks` in `box_faehig`. HA nimmt Ordner-Folgen nur in `kopien` auf, wenn die Box sie meldet (Voraussetzung nur fürs Neu-Anlegen, P21). Härtung: Eine Box zählt eine `stuecke.json` mit unbekannter `kopie_art` nicht als aktiv. |
| GH-5 | `KOPIE_ARTEN` an einer Stelle in HA. Test: Store-Eintrag mit `tracks` bleibt gültig. |
| GH-6 | `BoxAuftrag.tracks` (Einzeldatei = ein Eintrag), `baue_kopie` als Schleife je Track, Nummerierung über die ganze Folge, Plausibilität je Track, `erster_der_folge`, keine ID3-Kapitel bei `tracks`, ReplayGain je Track, Grenzen je Prozess. |
| GH-7 | Bitrate **je Track** entscheiden. `kbit` in der Datei: Zahl, wenn für alle gleich, sonst `null`. Ein Track `kein_mp3` oder `vbr_ohne_lame`: Folge ohne Kopie. |
| GH-8 | Neue Messung **F3** vor dem Bau: (a) Summe der Dauern aller Kandidaten aus der Medieninfo (Platz), dazu die Summe nur der großen Tracks (belegt E3), (b) Probebau einer Ordner-Folge mit etwa 20 Tracks (Bauzeit). Erst danach Kontingent festlegen. |
| GH-9 | Vertragsliste in Abschnitt 8 vervollständigt. |
| GH-10 | Tests Papierkorb und Einsortieren; `lese_kopie` mit einem `scandir` je Kopie statt `stat` je Stück. |
| GH-11 | Herleitung E1 auf F4 umgestellt (etwa 8 s fest). 10 MB bleibt; Abnahme misst eine Ordner-Folge mit Start-Track knapp unter 10 MB. |
| GH-12 | `folge.quell_track` entfällt. R5 entfällt (kein `fassung`). |
| GH-13 | Übernommen (Summen in `quelle`, `NAME_ZU_LANG` mitzählen, Wortlaut „Folgen“ im Zähler, Bündeln beobachten). |
| GH-14 | Geänderte Festlegungen aus Schneller Start werden im Entwurf namentlich genannt (P21, P24, P26, P36, P44, P48). |
