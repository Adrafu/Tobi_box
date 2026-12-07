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

**Folge von 7 (PL):** Eine lange Datei ohne Kapitel startet über das Relais nicht unter 30 s (75 min mit 128 kbit/s: etwa 69 MiB,
gut 90 s). Wie viele der langen Dateien Kapitel haben und wie lang das erste Kapitel ist, klärt die Messung F1. Danach entscheidet Tobias,
ob Q3 so bleibt.

## Was heute gilt (Fakten)

- Die Box bekommt immer das **Original** aus dem rsync-Modul `medien`; Hörkopien liegen außerhalb und gehen nie auf die Box
  (`docs/data-model.md`, 11).
- HA kennt je Folge Dauer, Spuren, Kapitel und Codecs aus einem `ffprobe`-Lauf (`dauer.py`, Store `tobibox.medieninfo`,
  `docs/data-model.md` 5a). Kapitel gibt es, wenn die Datei mindestens zwei hat.
- Lesezeichen der Box zeigen auf Folge, Track und Position (`docs/protocol/core-interface.md`). „Gehört“ zählt je Folge
  (`docs/designs/gehoert.md`).

## Offen

- **F1 (Messung):** Anteil der langen Einzeldateien mit Kapiteln, Länge des ersten und des längsten Kapitels (Store `tobibox.medieninfo`).
- **Q5 Übergänge:** Zwischen den Stücken darf keine hörbare Lücke sein (MPD lückenlos, Schnitt an mp3-Rahmen).
- **Q6 Verträge:** Folge, Lesezeichen, „Gehört“, Reinhören in HA und die Kapitelanzeige müssen dieselbe Folge meinen, egal ob die Box
  das Original oder die geteilte Kopie hat.
- **Q7 Übergang:** Was passiert mit den Originalen, die schon auf den Boxen liegen (Box 1 hat etwa 80 lange Dateien)?
