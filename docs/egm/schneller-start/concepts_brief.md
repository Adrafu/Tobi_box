# Schneller Start bei langen Einzeldateien: Concepts Brief

Stand 07.12. · Projektleitung · Anlass: Befund Ü3-B8 (`docs/egm/ohne-ueberraschung/abnahme_ue3.md`)

## Problem

Fehlt ein Hörspiel auf der Box, holt sie es zuerst (W1, `docs/designs/spielen-waehrend-sync.md`) und spielt, sobald der erste
Track da ist. Bei Ordner-Folgen (eine Datei je Kapitel) ist das schnell. Viele Tobies sind aber **eine Folge in einer Datei**. Eine mp3
kann die Box erst spielen, wenn sie ganz da ist. Über den Handy-Hotspot läuft Tailscale über das Relais, und dann wartet das Kind über
eine Minute.

## Messungen (07.12., Box 1)

| Was | Wert |
|---|---|
| Formate auf der Box | nur mp3 (3463 Dateien) |
| Größen | unter 10 MB: 2673 · 10 bis 30 MB: 709 · 30 bis 60 MB: 50 · 60 bis 120 MB: 26 · über 120 MB: 5 |
| Größte Dateien | 171, 157, 150, 128, 126 MB (Schlaf- und Liedersammlungen, ein Film-Hörspiel) |
| Bitrate einer großen Datei | 171 MB, 4501 s (75 min) → etwa 320 kbit/s |
| Weitere große Folgen (Ordner, gelöscht nach der Abnahme) | 307 MB, 234 MB, 196 MB |
| Relais (Hotspot, Ü-3 Schritt 5) | Serie 54 MiB in 72 s → etwa 0,75 MiB/s (6 Mbit/s) |
| Zuhause (Ü-3 Schritt 4e) | Serie 72 MiB in etwa 10 s → etwa 7 MiB/s |

**Rechnung für das Ziel unter 30 s über das Relais:** Nach etwa 3 s Vorlauf bleiben rund 27 s, also etwa **20 MiB** bis zum ersten
spielbaren Stück. Bei 320 kbit/s sind das knapp 9 Minuten Audio, bei 128 kbit/s etwa 22 Minuten. Eine ganze Folge von 75 min passt auch
kleiner kodiert nicht hinein (96 kbit/s: 52 MiB, 70 s). **Teilen ist der Haupthebel, kleiner kodieren hilft zusätzlich** (Gesamtzeit,
Platz auf der SD-Karte).

## Vorgaben von Tobias (07.12.)

1. **Wo geholt wird:** zuhause und unterwegs (Hotspot) etwa gleich oft. Der Hotspot-Fall zählt voll.
2. **Ziel:** vom Auflegen bis zum Hörspiel **unter 30 s**, auch über den Hotspot.
3. **Kein Eingriff am Router:** kein UPnP, keine Portfreigabe für Tailscale. Das Relais bleibt (AW5-B2 nicht über das Netz lösen).
4. **HA darf eigene Kopien für die Boxen anlegen** (geteilt und/oder kleiner kodiert), wie heute die Hörkopien für den Browser
   (`docs/data-model.md`, 11). Platz auf dem NAS ist da.

### Runde 2 (07.12.)

5. **Q1 Knopf „vor“:** springt bei einer geteilten Folge zum **nächsten Kapitel**, wie heute bei Ordner-Folgen.
6. **Q2 Welche:** HA teilt Einzeldateien **ab etwa 20 MB** (Größe des Originals; auf Box 1 gut 800 Dateien).
7. **Q3 Wonach:** **nur an den Kapiteln** der Datei. Dateien ohne Kapitel bleiben ganz.
8. **Q4 Kodieren:** Die Box-Kopien werden **mit 128 kbit/s** neu kodiert.

**Messung F1 (07.12., HA-Store `tobibox.medieninfo`):** In der ganzen Bibliothek gibt es **89 lange Einzeldateien** (eine Datei je
Folge, ab etwa 8 min). **Keine davon hat Kapitel.** „Nur an Kapiteln“ (7) würde nichts teilen; eine Datei ohne Kapitel startet auch mit
128 kbit/s über das Relais nicht unter 30 s (75 min: etwa 69 MiB, gut 90 s). Die gut 800 Dateien von 10 bis 30 MB auf Box 1 (6) sind
also fast alle Tracks von Ordner-Folgen, nicht Einzeldateien.

### Runde 3 (07.12., nach F1)

9. **Q3 neu, wonach teilen:** **An Kapiteln, wenn die Datei welche hat; sonst an Pausen, etwa alle 5 min** (HA sucht nahe jeder
   5. Minute eine stille Stelle, kein Schnitt mitten im Wort). Ersetzt 7.
10. **Q1 neu, Knopf „vor“:** Bei Abschnitten an Pausen springt „vor“ **wie heute zur nächsten Folge**; die Abschnitte sind unsichtbar.
    Bei echten Kapiteln bleibt 5 (nächstes Kapitel) (Lesart PL aus 5 und 10).
11. **Welche (zu 6):** praktisch die 89 langen Einzeldateien; die Grenze „ab etwa 20 MB“ bleibt als Regel.

**Messung F2 (07.12.):** Von den 89 langen Einzeldateien sind **31 die einzige Folge ihrer Serie**, 29 gehören zu Serien mit 2 bis 5
Folgen, 29 zu Serien mit mehr als 5. Heute (`box-software.md` F6, `core-interface.md` `Weiter`) springt „vor“ beim letzten Track bei
`serie` zur nächsten Folge (nach der letzten wieder zur ersten, bei nur einer Folge also von vorn), bei `folge` kommt nur ein Hinweiston.

12. **Q1 endgültig, Knopf „vor“ bei Abschnitten an Pausen (Tobias, 07.12.):** Hat die Serie **nur eine Folge** oder zeigt der Tobie auf
    **genau eine Folge**, springt „vor“ zum **nächsten Abschnitt** (etwa 5 min weiter). Sonst wie heute zur nächsten Folge. Ersetzt 10 für
    diese Fälle. „Zurück“ klärt der Entwurf (Q9).

## Was heute gilt (Fakten)

- Die Box bekommt immer das **Original** aus dem rsync-Modul `medien`; Hörkopien liegen außerhalb und gehen nie auf die Box
  (`docs/data-model.md`, 11).
- HA kennt je Folge Dauer, Spuren, Kapitel und Codecs aus einem `ffprobe`-Lauf (`dauer.py`, Store `tobibox.medieninfo`,
  `docs/data-model.md` 5a). Kapitel gibt es, wenn die Datei mindestens zwei hat.
- Lesezeichen der Box zeigen auf Folge, Track und Position (`docs/protocol/core-interface.md`). „Gehört“ zählt je Folge
  (`docs/designs/gehoert.md`).

## Offen

- **Q5 Übergänge:** Zwischen den Stücken darf keine hörbare Lücke sein (MPD lückenlos, Schnitt an mp3-Rahmen).
- **Q6 Verträge:** Folge, Lesezeichen, „Gehört“, Reinhören in HA und die Kapitelanzeige müssen dieselbe Folge meinen, egal ob die Box
  das Original oder die geteilte Kopie hat.
- **Q7 Übergang:** Was passiert mit den Originalen, die schon auf den Boxen liegen (Box 1 hat etwa 80 lange Dateien)?
- **Q8 Stillen-Suche:** Wie findet HA die Pause (Schwelle, Suchfenster um die 5. Minute, was ohne Pause, z. B. Musik ohne Lücke)?

Brainstorm abgeschlossen (07.12.): Problem und Grenzen sind klar. - **Q9 Knopf „zurück“:** Heute startet „zurück“ eine Einzeldatei neu. Mit Abschnitten: Abschnitt neu oder ganze Folge neu?

Q5 bis Q9 klärt der Entwurf.
