# Auswahl je Box: Concepts Brief (Brainstorm)

Stand 01.12. · Status: **Brainstorm, offene Fragen an Tobias** · EGM-Schritt 1

## Anlass

Erster Sync am Pi (01.12.): Die Box bricht mit `kein_platz` ab. Die Bibliothek auf dem NAS
(`tobibox/medien`) braucht rund **94,7 GB**, die SD-Karte der Box hat 59 GB (53 GB frei). Bisher spiegelt jede
Box den ganzen Ordner `medien/` (Design Box-Software, Sync; `box/src/tobibox/sync.py`).

**Entscheidung Tobias (01.12.):** Nicht einfach eine größere SD-Karte, sondern eine **Auswahl je Box**.

## Was feststeht (aus dem Bestand)

- Sync: rsync vom QNAP-rsync-Server über Tailscale, Modul `tobibox`, Pfad `medien`, `--delete` mit Schutz
  (Abbruch bei mehr als 20 % Löschungen), Platzprüfung vorab, Fortsetzen mit `--partial-dir`
  (`box/src/tobibox/sync.py`, Design Box-Software, Baustein Sync).
- Zuordnungen Tobie → Serie oder Folge kommen aus HA (`tobibox/config`, `config.json`, `docs/data-model.md`).
  Eine Zuordnung auf fehlende Medien löst sofort einen Sync aus (`konfig_neu`, `ziel_fehlt`, Entscheidung 12.11.).
- Ein Tobie funktioniert heute auf beiden Boxen gleich (Zuordnungen sind nicht je Box).
- In HA gibt es den Altersfilter der Bibliothek (`docs/designs/altersfilter.md`), bewusst ohne Wirkung auf Box,
  MQTT oder Sync.
- Verträge (`docs/protocol/`, `docs/data-model.md`) ändern sich nur mit Tobias' Zustimmung.

## Offene Fragen (Brainstorm)

1. **Was kommt auf eine Box?** Mögliche Regeln, einzeln oder kombiniert:
   a) alles, worauf ein Tobie zeigt (Zuordnungen),
   b) eine Auswahl von Hand in HA je Box (Häkchen je Serie),
   c) eine Altersgrenze je Box (Altersfilter),
   d) zuletzt gehört / neu eingegangen.
2. **Je Box verschieden?** Haben Box 1 und Box 2 eine eigene Auswahl?
3. **Tobie zeigt auf etwas, das nicht auf der Box ist:** sofort holen (wie heute `ziel_fehlt`), Hinweiston, oder
   gilt die Zuordnung automatisch als Auswahl?
4. **Platz knapp trotz Auswahl:** Was hat Vorrang, was bleibt weg, wer bekommt Bescheid?
5. **Abwählen:** Löscht die Box eine abgewählte Serie beim nächsten Sync? Lesezeichen und „Gehört“ bleiben?
6. **Wo wählt man?** In der HA-Seite (welche Ansicht), von wem (nur Eltern/Admins)?

## Antworten (Tobias, 01.12.)

| Nr. | Frage | Entscheidung |
|---|---|---|
| S1 | Was kommt auf eine Box? | **Vier Regeln, verknüpft mit „oder“ (Vereinigung):** (a) alles, worauf ein Tobie zeigt; (b) Häkchen in HA; (c) alles bis zu einer Altersgrenze; (d) neu eingegangen |
| S2 | Je Box verschieden? | **Nein, beide Boxen gleich.** Eine gemeinsame Auswahl, auch eine gemeinsame Altersgrenze |
| S3 | Tobie zeigt auf etwas, das fehlt | **Sofort holen**, wie heute (`ziel_fehlt`); über Regel (a) gehört es ohnehin zur Auswahl |
| S4 | „Neu eingegangen“ | **30 Tage** ab dem Einsortieren in HA |
| S5 | Vorrang, wenn der Platz nicht reicht | **Tobie > Häkchen > Altersgrenze > Neu.** Was nicht passt, bleibt weg; HA warnt |
| S6 | Eintrag ohne Alter (weder Shop noch von Hand) | **Passt nicht** zur Altersgrenze; kommt nur über Tobie, Häkchen oder Neu auf die Box |
| S7 | Abwählen | **Beim nächsten Sync löschen.** Lesezeichen und „Gehört“ bleiben erhalten und gelten wieder, wenn der Eintrag zurückkommt |
| S8 | Wo und von wem | **In der Bibliothek der HA-Seite**, Häkchen „auf die Boxen“ an Serie bzw. Eintrag; Altersgrenze in den Einstellungen; nur wer bearbeiten darf |

### Antworten auf die Fragen F1–F6 des Entwurfs (Tobias, 01.12.)

| Nr. | Entscheidung |
|---|---|
| F1 | Neue Folge in alter Serie: die **ganze Serie** gilt 30 Tage als neu |
| F2 | Tobie auf eine Folge: **nur diese Folge** (plus `serie.json`) auf die Box |
| F3 | Platzmangel: **streng nach Vorrang**, keine Lücken mit kleineren späteren Einträgen füllen |
| F4 | Bibliotheksfilter „neu“ bleibt 14 Tage, Auswahl „neu“ 30 Tage |
| F5 | Reicht der Platz erst nach dem Löschen: **zuerst Abgewähltes löschen**, dann holen |
| F6 | Altersgrenze am Anfang **aus** |

## Folgen und Fragen für den Entwurf (PL)

- Die Auswahl rechnet HA aus (es kennt Zuordnungen, Alter, Eingangsdatum und Größen). Die Box braucht nur die
  Liste der Einträge. Wie sie zur Box kommt (über `tobibox/config`, eine Datei auf dem NAS, beides), klärt der
  Entwurf; beides ändert Verträge (`mqtt-v1.md`, `data-model.md`).
- Der Löschschutz des Syncs (Abbruch bei mehr als 20 % Löschungen) passt nicht mehr, wenn Abwählen gewollt
  löscht. Er muss sich auf die Auswahl beziehen, nicht auf den ganzen Ordner.
- Für den Vorrang braucht HA den Platz der Box (frei und gesamt). Die Box meldet ihn heute nicht; Status erweitern.
- Lesezeichen und „Gehört“ hängen an Kennungen, nicht an Dateien; der Entwurf prüft, dass Löschen sie nicht
  verwirft (`resume.json`, Stufe B „Gehört“).
- Zwischenstand: Bis das gebaut ist, synchronisiert die Box nichts (`kein_platz`). Für Tests gibt es
  `install.sh --testmedien`.
