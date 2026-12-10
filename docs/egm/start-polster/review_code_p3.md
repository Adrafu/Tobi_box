# Code-Review P3 „Box Ordner-Kopie“ (Start mit Polster)

Stand: nicht committete Änderungen unter `box/` (Diff und `box/tests/unit/test_kopie_tracks.py`).
Maßstab: `docs/designs/start-polster.md` 6.2 bis 6.6, `core-interface.md` 3.8, `data-model.md` 5.
`tests/unit/test_kopie_tracks.py`: 70 bestanden. Der volle Lauf `tests/unit` war beim Schreiben noch nicht fertig.

Kein blockierender Fehler. Der Zeiger-Übertrag ist in sich stimmig, und ohne Kopie ändert sich nichts.

## Befunde

**CP-1 (niedrig) `_speichern` rechnet mit der Bibliothek, nicht immer mit der gehaltenen Fassung.**
`session.py:574-578`: `_serie(z, z.serie_id)` ist nur in den Modi `spielt`, `unbekannt`, `pausiert` und `gehalten` die gehaltene Fassung (`_fassung_halten`). In `beendet` ist sie es nicht.
Szenario: Die Kopie wird fertig (oder durch `r` ersetzt), während die Sitzung in `beendet` steht. Dann speichert „Zurück in `beendet`“ (9.12) Stück-Koordinaten (k, q) und liest sie mit der neuen Fassung als Original-Koordinaten.
Nur beim Wechsel Kopie zu Original ist das Ergebnis falsch; im umgekehrten Fall bleibt (k, q) unverändert. Das Fenster ist klein, der Schaden ein falsches Lesezeichen.
Vorschlag: In `beendet` die Fassung wie im Warten beim Wechsel umrechnen (`_luecke_fassung` deckt nur `medien_ziel`), oder die Fassung des Stücks im Zustand merken. Mindestens als bekannte Grenze ins Design.

**CP-2 (niedrig) Eine unbekannte `kopie_art` wird im Hauptteil nicht abgefangen (Punkt 4).**
`auswahl.py:436-438` (`aktive_folgen`) und `kopie.py:281-285` (`aktive_kopien`) prüfen nur, ob `stuecke.json` in der Quellenliste steht. Die Box kennt im Plan nur Dateinamen, nicht den Inhalt.
Szenario: Auf dem NAS liegt eine `stuecke.json` mit einer künftigen, unbekannten Art. Der Filter sperrt das Original. `parse_stuecke` erklärt die Kopie lokal für ungültig. Die Folge fehlt dann bei jedem Lauf, weil `stuecke.json` weiter in der Quellenliste steht. Dasselbe gilt schon heute für jede kaputte `stuecke.json`.
In der Ziel-Phase greift der Rückfall (P37, `_lies_aktive_kopien`). Im Hauptteil gibt es ihn nicht.
Vorschlag: Nach dem Holen die lokalen `stuecke.json` lesen und Folgen mit `None` aus `kopie_aktiv` nehmen (zweiter Lauf holt das Original). Oder das Design ehrlich schreiben: „Härtung nur in der Ziel-Phase; HA baut `tracks` nur bei gemeldetem `boxkopie_tracks`“. Das ist eine Vertragsklärung mit Rest-Fehler.

**CP-3 (niedrig) `testkopie.py` prüft die Sortierung von `quelle.tracks` nicht (Punkt 5).**
`box/tools/testkopie.py` ~Z. 66-76: `parse_stuecke` verlangt natürliche Sortierung (`kopie.py:_natuerlich_sortiert`), der Prüfer nicht.
`data-model.md` 5 sagt aber: „Box und HA prüfen gleich, ebenso das Skript `testkopie.py`“. Ein falsch sortiertes Dokument besteht den Prüfer und fällt auf der Box durch.
Vorschlag: Dieselbe Prüfung ergänzen (Schlüssel aus `tobibox.kopie` importieren oder Kopie der Regel) und einen Test für eine falsch sortierte Liste.

**CP-4 (niedrig, Hinweis) Warnung `zeiger_uebertrag` bei jedem Start.**
`session.py:_uebertragen` schreibt bei jedem `_start_ort` ein WARNING, solange der Zeiger auf einen nicht übertragbaren Track zeigt. Er wird erst beim nächsten Speichern überschrieben.
Das ist nur Protokoll-Rauschen. Optional: einmal pro Zeiger melden.

**CP-5 (niedrig, Hinweis) `_luecke_fassung` erkennt nur einen Wechsel der Art.**
`session.py:1910`: Bleibt die Art `tracks` und HA baut die Kopie mit anderen Schnitten neu, wird der Track im Warten nicht umgerechnet.
Das entspricht GB-14 (Wechsel Original gegen Kopie). Der Fall ist selten. Im Design als Grenze erwähnen.

## Die offenen Punkte des Umsetzers

1. `Serie.original_tracks` steht nicht im Vertrag: **Vertragsklärung.** Das Feld wird gebraucht (6.4 Grenzen: „Name weicht ab“) und ist sauber gebaut. Es gehört in `core-interface.md` 3.8: Dateinamen der lokalen Original-Tracks, nur bei `tracks`, die Kopie gilt und das Original lokal ist.
2. `quell_track` steht im Vertrag, aber nicht im Design: **Vertragsklärung.** Der Vertrag ist richtig. Design 6.3 nennt nur `quell_tracks` und `quell_start_s`. `quell_tracks` (Namen) und `quell_track` (Index je Stück) sind verschiedene Dinge, und der Rechenweg braucht beide. Das Design (6.3, 6.4) nachziehen.
3. „`quell_track` steigt nie“ widerspricht dem Beispiel: **Vertragsklärung, kein Fehler.** Gemeint ist „fällt nie“. Die Prüfung des Umsetzers (nie rückwärts, kein Track ausgelassen, jeder Quell-Track beginnt bei 0, `quell_start_s` lückenlos mit ±0,5 s) ist richtig. Den Satz in Design 6.2, `data-model.md` Z. 886 und 889 auf „fällt nie“ ändern. Dieselbe Regel gilt für `pruefe_stuecke` in HA (P2).
4. Härtung gegen eine unbekannte `kopie_art` nur halb: siehe CP-2. **Echter, aber seltener Fehler**, solange das Design sie ohne Einschränkung fordert.
5. `testkopie.py` prüft die Sortierung nicht: siehe CP-3. **Fehler** (niedrig).

## Was stimmt

- Der Übertrag ist stimmig. `z.zeiger` bleibt immer im Original, und `_uebertragen` liefert nur einen Arbeits-Zustand für `_lesezeichen` und `_rest_regel`. So gibt es kein doppeltes Umrechnen (bei `tracks` wäre das nicht eindeutig). `_ort` rechnet selbst um, `_polster_fehlt` und `_ziel_fehlt_art` lesen den Original-Zeiger.
- Der Rückweg in `_speichern` (`im_original`) ist richtig. Ohne Eintrag in `kopie_art` ist er die Identität. Er hat die gehaltene Fassung, `_fassung_halten` führt `quell_*` und `original_tracks` mit.
- Grenzen: Track außerhalb von `quelle.tracks` oder abweichender Name führt zu „von vorn“ mit Protokollzeile. Eine Position hinter dem Track-Ende ergibt das letzte Stück. Die Position am Stückanfang liegt höchstens 0,1 s daneben (`abrunden`), und der Rücksprung landet harmlos davor.
- Einzeldatei-Kopien: Der Übertrag bleibt wie bisher. Alte Stück-Zeiger (Track k > 0) bleiben als Stück-Koordinaten erhalten. Ein Zeiger mit Track 0 und Position ab `start_s[1]` gilt als Original. Beides bleibt unterscheidbar und zeigt auf die richtige Stelle. Beim ersten Speichern wird er in Original-Koordinaten überschrieben.
- Gehört/Hörzeit ist nicht betroffen. `gehoert.py` rechnet aus `PlayerPosition` (Track und Position der Wiedergabe), nicht aus dem gespeicherten Zeiger.
- Knöpfe: `kapitel_nr = quell_track + 1`, und `weiter` und `zurueck` laufen über die Kapitel-Logik. Vor springt zum nächsten Quell-Track, Zurück zum Anfang, unter 3 s zum vorigen.
- `_ziel_kopie_start` rechnet über `start_stueck` (`quell_track`, `quell_start_s`) das Stück k aus. Es holt k und k+1, Fall A bleibt unverändert. `Ziel` trägt Original-Koordinaten, und der Fall `s = lesezeichen_track` im Original-Rückfall passt dazu.
- Art `r` für Ordner: `_passt_zu_folge` gilt für Datei und Ordner, `_entferne` löscht `<serie>/<folge>` über `.loeschen-<n>`, und der MPD-Schutz bleibt. Der Eintrag in `teilfolgen.json` fällt mit `_teilfolge_weg` weg. Der Hauptteil schreibt für aktive Folgen ohne lokales Stück keine Soll-Liste. Ein halbes Original behält sie, bis `r` läuft.
- Verhalten ohne Kopie unverändert: `kopie_art` ohne Eintrag lässt `in_fassung`, `im_original`, `_ziel_in_fassung` und `uebertrage_zeiger` die Identität liefern. Die Zusatzbedingung `not quell_tracks.get(datei)` greift nur bei einer vorhandenen Ordner-Kopie.
- Stilles Warten (Lücke ohne Netz): `_zeiger_luecke` liefert den Original-Track als fünften Wert. Das Warten läuft in Fassungs-Koordinaten, das Ziel (`SyncBedarf("ziel_fehlt")`) in Original-Koordinaten (`ziel_ort`). `_luecke_fassung` rechnet über das Original. `_ende_nach_warten` rechnet die Untergrenze in die Fassung um.
- `boxkopie_tracks` steht in beiden Fähigkeitslisten. `parse_stuecke` prüft für `tracks`: Pflichtfelder, Sortierung, Monotonie, jeder Quell-Track mindestens ein Stück, Dauer je Track ±2 s.
