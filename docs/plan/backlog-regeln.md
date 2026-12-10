# Backlog: Regeln

`docs/plan/backlog.md` ist seit 10.12.2026 die **einzige Quelle für alles Offene** im Projekt (Software, Hardware, Bestellungen, Befunde, Tests, Ideen). Andere Dateien (resolve.md, Abnahmen, Nachtberichte) halten Details; ob etwas offen ist, steht nur im Board.

## Aufbau

- Kanban in einer Markdown-Datei. Spalten sind `##`-Überschriften, Karten sind `- [ ]`-Zeilen. Das Format versteht auch das Kanban-Plugin von Obsidian (Karten ziehen mit der Maus), lesbar in der GitHub-App.
- Spalten: **Tobias: entscheiden** · **Tobias: bestellen** · **Test mit Tobias** · **In Arbeit (Claude)** · **Bereit (Claude)** · **Hardware** (wartet auf die Hardware-Phase) · **Ideen** · **Erledigt**.
- Innerhalb einer Spalte gilt: weiter oben = wichtiger.
- Karte: `**B-123** Titel #bereich · Größe (S/M/L) · Quelle`. Bereiche: `#box #ha #firmware #hardware #bestellung #nas #betrieb #plan #update #idee`.
- Nummern werden nie neu vergeben, auch nicht nach dem Löschen. Neue Karten bekommen die nächste freie Nummer (höchste Nummer + 1).

## Wie Tobias es bedient

- **Board-Seite am Handy:** eine private Seite in der Claude-App zeigt das Board mit Spalten, Suche und Filter. Sie wird aus `backlog.md` gebaut (`python3 docs/plan/backlog_seite.py <datei.html>`) und von Claude nach jeder Änderung neu veröffentlicht. Sie ist nur Ansicht.

- Lesen in der GitHub-App oder im Chat („was ist offen?“, „zeig mir Spalte Tobias“).
- Neue Wünsche einfach im Chat sagen; Claude legt die Karte an.
- Wer selbst etwas ändert (Obsidian, GitHub), schiebt Karten zwischen Spalten oder hakt sie ab; Claude liest das Board vor jeder Antwort neu.

## Wie Claude es pflegt

- Jede neue Aufgabe, jeder Befund, jede Entscheidung, die etwas öffnet oder schließt: Karte anlegen oder verschieben, **im selben Commit** wie die Arbeit.
- Erledigt: Karte nach „Erledigt“, `[x]`, Commit-SHA dazu. Erledigt hält etwa 14 Tage, ältere Karten wandern nach `docs/plan/backlog-archiv.md`.
- Vor jeder Antwort auf „was ist offen?“ das Board lesen, nicht das Gedächtnis.
- Keine privaten Daten in Karten (Repo ist öffentlich).
