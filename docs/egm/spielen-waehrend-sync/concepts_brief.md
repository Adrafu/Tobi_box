# Spielen während des Syncs (W1): Concepts Brief (Brainstorm)

Stand 04.12. · Status: **Brainstorm abgeschlossen, Antworten von Tobias** · EGM-Schritt 1

## Anlass

Wunsch W1 aus der Abnahme AW5 (`docs/egm/auswahl-je-box/abnahme_aw5.md`, Tobias 02.12.): Ein Tobie, dessen Ziel noch nicht auf
der Box ist, spielt heute bis zum Ende des **ganzen** Syncs die Überraschung (Befund B5, `serie_fehlt`). Unterwegs über den
Handy-Hotspot läuft der Sync über das Tailscale-Relais und dauert Minuten bis Stunden (B2). Erst ein **neues** Auflegen nach
dem Sync spielt das richtige Hörspiel (`docs/designs/box-software.md`, Sync: „ein danach neu aufgelegter Tobie spielt das
richtige Ziel“).

## Was feststeht (aus dem Bestand)

- Sync holt mit **einem** rsync die ganze Auswahl (`docs/designs/auswahl-je-box.md` 5.3), Reihenfolge wie rsync sie wählt.
  Dateien werden erst **fertig** sichtbar: `--partial-dir` und `--temp-dir` außerhalb des Medienordners, danach atomar
  umbenannt (`box-software.md`, Sync). MPD sieht keine halben Dateien.
- Bibliothek und MPD werden erst **am Ende** des Laufs neu eingelesen (5.3 Schritt 5). Seit B14 (04.12.) ist das Neuladen
  schnell (`var/dauern.json`, etwa 1 s für 3438 Dateien).
- Ein aufgelegter Tobie mit fehlendem Ziel startet einen Sync (`ziel_fehlt`, höchstens alle 60 s, Sperren nach 5.5) und
  spielt die Überraschungs-Serie (`box-software.md`, Tabelle Wiedergabe-Sitzung, Entscheidung F).
- Sync-Regel (`syncregel.py`): über den Hotspot nur mit Lader oder Akku über 50 %. B9: Eine neue Auswahl bricht das Holen
  nach 60 s Ruhe ab und startet neu.
- Folge = Datei oder Ordner mit mehreren Tracks. Lesezeichen hängen an Serie, Folge und Track (`data-model.md` 3).
- Verträge (`docs/protocol/`, `docs/data-model.md`) ändern sich nur mit Tobias' Zustimmung.

## Fragen und Antworten (Tobias, 04.12.)

| Nr. | Frage | Antwort Tobias |
|---|---|---|
| S1 | Was holt die Box und ab wann spielt es? | **Dieses Hörspiel zuerst**, vor allem anderen, beginnend mit der Folge, bei der das Lesezeichen steht. Es **spielt, sobald diese eine Datei ganz da ist**. |
| S2 | Was tut die Box, bis die erste Folge da ist? | **Warten mit Anzeige** (keine Überraschung, wenn Holen geht). |
| S3 | Die Folge ist da, während (im Rückfall) die Überraschung läuft und der Tobie liegt? | **Automatisch umschalten** (kurzer Ton, dann das richtige Hörspiel). |
| S4 | Das Kind hört schneller, als die Box holt (Folge 1 zu Ende, Folge 2 fehlt)? | **Pause, weiter, wenn da:** kurzer Ton, Pause; Folge 2 startet von selbst, sobald sie da ist, solange der Tobie liegt. |
| S5 | Holen geht gerade nicht (kein Netz, NAS nicht erreichbar) oder dauert sehr lange? | **Sofort Überraschung**, wenn Holen nicht geht. Geht es, ist die Folge aber **nach 2 Minuten** nicht da, ebenfalls Überraschung. Kommt die Folge später, **schaltet die Box automatisch um** (S3). |
| S6 | Gilt die Hotspot-Regel (Lader oder Akku über 50 %) auch hier? | **Ausnahme für dieses eine Hörspiel:** Die Box holt es auch unter 50 %, aber nicht unter der Akku-Warnung (10 %). Der Rest der Auswahl wartet weiter auf die Regel. |
| S7 | Wie sieht und klingt das Warten aus? | **Kurzer, freundlicher Ton beim Auflegen**, dann eine **eigene Lade-Animation am LED-Ring**, bis das Hörspiel startet. |
| S8 | Soll HA das zeigen? | **Nein, erstmal nicht.** HA bleibt wie heute (Sync-Zeile mit Prozent); kein neues Statusfeld. |

## Annahmen der Projektleitung für den Entwurf (PL, 04.12.; im Review prüfen)

- **P1 „Ganz da“ heißt je Datei (Track):** Bei einer Folge mit mehreren Tracks startet die Box, sobald der Track am Lesezeichen
  da ist; fehlt der nächste Track, gilt S4 (Pause, weiter, wenn da).
- **P2 Vorziehen nur für die aufgelegte Kennung:** Holt die Box gerade für einen Tobie und ein anderer wird aufgelegt, geht der
  neue vor; der alte wird im normalen Lauf geholt.
- **P3 Abnehmen:** Nimmt das Kind den Tobie während des Wartens ab, hört das Warten auf (Animation aus). Das Hörspiel wird
  trotzdem fertig geholt (es steht ja in der Auswahl).
- **P4 Lesezeichen und „Gehört“:** unverändert. Ein Lesezeichen auf eine Folge, die noch fehlt, bestimmt nur die Reihenfolge des
  Holens. Gespielt wird ab Lesezeichen, wenn die Datei da ist.
- **P5 Ziel nicht in der Auswahl:** Ein Tobie, dessen Ziel (noch) nicht in der gültigen Auswahl steht (4.3, „die Auswahl folgt
  gleich“), verhält sich wie S1, sobald es in der Auswahl steht; bis dahin S5 (Überraschung).
- **P6 Weggelassen wegen Platz:** Ist das Ziel bewusst weggelassen (kein Platz, 5.2), gilt S5 sofort (Überraschung), kein Warten.
- **P7 HA-Vertrag unverändert** (S8). Ein neuer Ton und eine neue Ring-Animation sind Box-intern; ob `core-interface.md`
  (Ereignisse, Ring-Zustände, Töne) sich ändert, klärt der Entwurf.

## Offene technische Fragen für den Entwurf

1. **Vorziehen:** eigener kurzer rsync nur für das Ziel (eigener Filter, eigenes Partial) vor oder neben dem laufenden Lauf,
   oder Abbruch des laufenden Laufs wie bei B9 und Neustart mit dem Ziel vorn? Wechselwirkung mit Trockenlauf, Platzprüfung,
   Löschen (5.3), B9, `ziel_fehlt`-Sperren (5.5) und der 25-%-Bestätigung (5.4).
2. **Reihenfolge der Folgen:** Lesezeichen-Folge zuerst, dann die übrigen in natürlicher Reihenfolge (rsync holt einzeln je
   Datei oder in Gruppen?).
3. **Sichtbar machen:** Wann erfährt die Box, dass eine Datei fertig ist (rsync-Ausgabe `--itemize-changes` oder Datei im
   Medienordner), und wie kommen Bibliothek (nur diese Serie) und MPD (`update` für einen Ordner) nach, ohne einen laufenden Track
   zu stören?
4. **Sitzung:** neuer Zustand „wartet auf Medien“ in der Wiedergabe-Sitzung (Tabelle `box-software.md`), Fristen (2 min),
   Umschalten aus der Überraschung (S3), Pause am Folgenende mit Weiter (S4), Zusammenspiel mit `stumm`, Ruhezeiten, Hauptknopf,
   Abnehmen.
5. **Akku-Ausnahme (S6):** wie `syncregel.py` nur für das Ziel lockert, ohne den Rest der Auswahl mitzunehmen.
6. **Ton und Ring (S7):** Ton-Datei, Animation, Lautstärke wie andere Töne (Entscheidung J), Frühton-Regeln.
7. **Tests:** CUJ „Tobie auf fehlendes Hörspiel, Holen langsam“ mit simuliertem Sync (Mac-Prototyp hat keinen rsync; braucht
   eine Simulation des Holens).

## Nächster Schritt

EGM-Schritt 2: Entwurf `design_draft.md` (Projektleitung, abschnittsweise), danach Goldfisch-Review.
