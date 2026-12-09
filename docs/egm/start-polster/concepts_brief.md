# Start mit Polster und leise Lücken: Concepts Brief (Brainstorm)

Stand 09.12. · Status: **Brainstorm abgeschlossen (09.12.), Q1 bis Q5 beantwortet, F1 und F1b gemessen** · weiter mit dem Entwurf · EGM-Schritt 1

## Anlass

Zwei Befunde aus der Abnahme S3 (`docs/egm/schneller-start/abnahme_s3.md`, Schritt 5, 09.12., Box 1 im Hotspot):

- **S3-B10:** Serie „Das Sams“ zugeordnet. Ihre erste Folge ist eine Ordner-Folge (Album aus Tracks). Der erste Track war nach über 1 min noch nicht da.
  Ordner-Folgen bekommen keine Box-Kopie (`docs/designs/schneller-start.md` 1: „Ordner-Folgen und kurze Einzeldateien bleiben, wie sie sind“).
  Ein großer erster Track (etwa 25 bis 50 MB) braucht über das Relais (etwa 0,75 MiB/s) 35 bis 70 s, dazu der Verbindungsaufbau.
- **S3-B11:** Serie „Ostwind“. Ordner-Folge, Track 1 nur 9 s lang. Als er zu Ende war, fehlte Track 2 noch 0,7 s. Die Box spielte mitten in der Folge den
  Ton `holen` und wartete (W1-S4, `medien_warten` `am_ende`, so vorgesehen in `docs/designs/spielen-waehrend-sync.md` 7.2).

Tobias (09.12.): Schneller Start soll **bei allen Folgen und Serien** funktionieren, und mitten in der Folge soll kein Holen-Ton kommen.

## Entscheidungen von Tobias (09.12.)

- **A Leise kurze Lücken:** Fehlt mitten in einer Folge der nächste Track noch, wartet die Box zuerst still. Den Ton `holen` gibt es erst nach **etwa 3 s** Warten.
  Kürzere Lücken bleiben still. **Präzisiert mit Q5 (09.12.): 5 s.**
- **C Start mit Polster:** Die Box startet ein Hörspiel, das sie gerade holt, erst, wenn ein **Polster von etwa 30 bis 60 s Spielzeit** da ist, nicht schon nach
  dem ersten Track.

## Was feststeht (aus dem Bestand)

- **W1** (`docs/designs/spielen-waehrend-sync.md`, Rev. 5): Die Ziel-Phase holt das Ziel zuerst. Bei einer Ordner-Folge je ein eigener rsync-Aufruf für den
  Start-Track und die zwei folgenden, dann der Rest (5.2). Die Sitzung spielt, sobald der Track am Lesezeichen da ist (K14, „Erster Track reicht“; 7.2 Zeile
  „Warten, `BibliothekGeladen`, Lesezeichen-Track jetzt da“). Fehlt beim Weiterspielen der nächste Track, gilt W1-S4: Zeiger auf den fehlenden Track, Ton `holen`,
  Warten, weiter, sobald er da ist (7.2).
- Gespielt wird nie über eine Lücke: Solange geholt wird, bekommt der Player die Track-Liste nur bis vor den ersten fehlenden Track (`gekuerzt`, 7.3).
- **Schneller Start** (`docs/designs/schneller-start.md`): Box-Kopie nur für **lange Einzeldateien**, eine mp3 ab `BOXKOPIE_AB_BYTES` = 20 MB (2). Erstes Stück
  etwa 2 min, weitere etwa 5 min. Abgenommen: Fall A 13,5 s, Fall B 8,3 s über den Hotspot (Abnahme S3, Schritte 5 und 6).
- **Netz** (Brief Schneller Start, `fakten.md`): Relais etwa 0,70 bis 0,75 MiB/s, Verbindungsaufbau je rsync-Aufruf 1,4 bis 1,6 s gemessen (Rechnung 5 bis 8 s),
  zuhause etwa 7 MiB/s.
- **Faustregel Größe:** 128 kbit/s sind 16 kB je Sekunde, also etwa 1 MB je Minute; 30 s Spielzeit sind etwa 0,5 MB. Bei 320 kbit/s etwa 2,4 MB je Minute.
- Unter 30 s über den Hotspot schafft eine Datei nur bis etwa **15 MB** (rund 20 s Holen plus Aufbau und Einlesen).
  Damit liegen zwei Gruppen über dem Ziel: Ordner-Folgen mit großem ersten Track (S3-B10) und Einzeldateien zwischen etwa 15 und 20 MB (unter der Grenze für Box-Kopien).

## Messung F1 (09.12., Box 1 über den Hotspot, `box/tools/messung_erste_tracks.py`)

| Was | Zahl |
|---|---|
| Ordner-Folgen auf dem NAS | 636 |
| erster Track über 5 / 10 / 15 / 25 MB | 391 / 174 / **115** / 55 |
| Median erster Track | 7,05 MB |
| größte erste Tracks | 106, 105, 103, 77 MB (vier Folgen), dann 58 MB abwärts |
| Einzeldatei-Folgen | 168, davon **90 über 15 MB** (Box-Kopien ab 20 MB heute: 89) |
| sehr kleine erste Tracks (unter 0,5 MB, etwa 30 s) | etwa 15 Folgen, z. B. „Ostwind“ (0,35 MB, 50 Tracks) |

Folgerungen der PL:

- Über den Hotspot schafft ein erster Track bis etwa 15 MB den Start unter 30 s. **115 Ordner-Folgen (18 %)** liegen darüber. Sie brauchen eine Box-Kopie (Q3).
- Zwischen 15 und 20 MB liegt nur **etwa eine** Einzeldatei. Die Grenze für Box-Kopien auf 15 MB zu senken kostet fast nichts und gibt eine einheitliche Regel
  für Einzeldateien und Ordner-Folgen (Q4, Vorschlag).
- Gezählt ist nur der **erste** Track. Startet ein Lesezeichen in einem späteren großen Track, gilt dasselbe Problem. Wie viele Ordner-Folgen irgendeinen Track
  über 15 MB haben, zählt F1b:

| F1b (09.12., gleiche Messung, `--nur-zusammenfassung`) | Zahl |
|---|---|
| Ordner-Folgen mit mindestens einem Track über 5 / 10 / 15 / 25 MB | 588 / 403 / **242** / 125 |
| Tracks über 15 MB in Ordner-Folgen zusammen | **1079** |

Folgerung: Mit der Regel „ein Track über 15 MB“ bekommen **242 Ordner-Folgen** (38 %) eine Box-Kopie, dazu 90 Einzeldateien. Das ist fast dreimal so viel
Arbeit für HA wie bei Schneller Start (89 Kopien) und mehr Platz auf dem NAS. Der Entwurf rechnet Bauzeit und Platz durch und prüft, ob nur die großen
Tracks geteilt werden müssen (Q3, Weg „nur große Tracks teilen“) statt der ganzen Folge.

## Fakten, die noch fehlen

- **F1 Größe der ersten Tracks:** erledigt, siehe oben.
- **F1b Größter Track je Ordner-Folge:** erledigt, siehe oben.
- **F2 Kurze Tracks:** wie viele Ordner-Folgen mit sehr kurzen Tracks (unter 30 s) beginnen, also wo das Polster mehr als einen Track braucht.

## Fragen an Tobias

| Nr. | Frage | Antwort Tobias |
|---|---|---|
| Q1 | **Größe des Polsters:** eine feste Zahl, und welche (30 s, 45 s, 60 s)? | **45 s** (09.12.) |
| Q2 | **Polster auch nach einer Lücke?** Wenn die Box doch einmal mitten in der Folge warten musste (länger als 3 s): erst weiter, wenn wieder ein Polster da ist, oder sofort, wenn der nächste Track da ist? | **Wieder mit Polster** (09.12.): weiter erst, wenn wieder 45 s da sind (oder der Rest der Folge ganz da ist). |
| Q3 | **Große erste Tracks (S3-B10):** Wie sollen Ordner-Folgen mit großem ersten Track schnell starten? Vorschlag der PL: Auch sie bekommen eine Box-Kopie in Stücken (Schneller Start ausgeweitet), sobald ein Track über einer Grenze liegt. Andere Wege: nur den ersten Track teilen, oder akzeptieren, dass sie langsamer starten. | **Box-Kopie auch für sie** (09.12.). Grenze nach Messung F1. |
| Q4 | **Einzeldateien zwischen etwa 15 und 20 MB:** Grenze für Box-Kopien senken (zum Beispiel auf 10 MB), damit auch sie unter 30 s starten? | **15 MB** (09.12., nach Messung F1): eine Regel für Einzeldateien und Ordner-Folgen, ein Track über 15 MB bekommt eine Box-Kopie. Nachtrag Tobias: „darf ruhig mehr geteilt werden, das rennt ja nur einmal durch“, „wenn du meinst, 10 MB ist besser, nehmen wir das“ → PL legt **10 MB** fest (`design_draft.md`, E1). |
| Q5 | **Ring und Ton im stillen Warten:** In den ersten 3 s einer Lücke bleibt alles wie beim Spielen (kein Ton, Ring unverändert)? Nach 3 s Ton `holen` und Ring „lädt“ wie heute? | **Ja, aber 5 s statt 3 s** (09.12.): die ersten 5 s einer Lücke ganz unverändert, danach Ton `holen` und Ring „lädt“. Gilt damit auch für A. |

## Annahmen der Projektleitung (PL, 09.12.; im Review prüfen)

- **P1 Polster = Spielzeit ohne Lücke ab der Startstelle:** Gezählt wird die Spielzeit der fertigen Tracks (bzw. Stücke einer Box-Kopie) ab der Startstelle
  (Lesezeichen mit Rücksprung) bis vor den ersten fehlenden Track. Ist die Folge ganz da, ist das Polster immer erfüllt, auch wenn sie kürzer ist.
- **P2 Gilt für alle Folgen gleich:** Ordner-Folgen und Box-Kopien. Bei einer Box-Kopie ist das Polster mit dem ersten Stück (etwa 2 min) meist schon erfüllt;
  sie startet also nicht später als heute.
- **P3 Zuhause gleich:** Zuhause kommt das Polster in wenigen Sekunden. Keine eigene Regel für das Heimnetz.
- **P4 Dauer vor dem Einlesen:** Die Dauer eines fertigen Tracks kennt die Box erst, wenn er da ist (`var/dauern.json`). Fehlt sie noch, schätzt die Box die
  Spielzeit aus der Größe (Bitrate aus dem Kopf der Datei). Der Entwurf prüft, ob das nötig ist.
- **P5 Zeitgrenze bleibt:** Die Sicherheitsnetze aus W1 und Ohne Überraschung bleiben (10 min ohne Fortschritt, 2 min bei `nur_lesezeichen`).
  Kommt das Polster nie, weil die Folge kürzer ist, gilt P1 (Folge ganz da).
- **P6 Kein Ton beim stillen Warten am Start:** Beim ersten Start gibt es wie heute den Ton `holen` zu Beginn des Holens. Das längere Warten auf das Polster
  bringt keinen zweiten Ton.
- **P7 Verträge:** Betroffen sind voraussichtlich `core-interface.md` (Sitzungstabelle, W1-S4, Zeitgeber für 3 s) und `box-software.md` (Tabelle Wiedergabe-Sitzung,
  Tonliste). Bei Q3 und Q4 zusätzlich `schneller-start.md`, `data-model.md` und HA. Änderungen nur mit Zustimmung von Tobias.

## Nächste Schritte

1. Messung F1 und F2 an Box 1 (Werkzeug wird gebaut).
2. Q1 bis Q5 mit Tobias klären.
3. Entwurf `design_draft.md` als Änderung an W1 (Rev. 6), bei Q3 und Q4 auch an Schneller Start.
