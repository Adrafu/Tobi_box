# Folge fertig nach dem Abheben (N3-B2): Brief

Stand 10.12. · Anlass: Abnahme N3 Schritt 3 (`docs/egm/luecke-ohne-netz/abnahme_n3.md`, Befund N3-B2).

## Problem

Eine Folge läuft zu Ende, der Tobie liegt noch. HA zeigt richtig „Box 1: Die Folge ist zu Ende. Der Tobie liegt noch auf.“
Dann hebt man den Tobie ab. Die Box geht von `beendet` nach `pausiert` (Vertrag `core-interface.md` 9 Punkt 3, Code `session._abgehoben`).
HA zeigt daraufhin „Box 1 ist pausiert bei „…““. Das liest sich, als sei mitten in einer Folge angehalten worden. Es ist aber nichts offen: Die Folge war fertig.

## Entscheidungen von Tobias (10.12.)

- **B1:** „Die Box meldet, ob die Folge vorher fertig war, und HA sagt dann „bereit“.“
- **B2:** Der Hauptknopf ohne Tobie bleibt wie heute (Entscheidung Q: nur Hinweiston). Nur die Meldung an HA ändert sich.

## Grenzen

- Kein neues Verhalten der Sitzung: Zustand, Zeiger, Knöpfe, Auflegen, Leerlauf bleiben gleich.
- Änderung an Verträgen (`mqtt-v1.md` 3.3, `core-interface.md` 4 und 12.1, `ha-oberflaeche.md` 5.1.1) nur mit Ja von Tobias.
- Ältere HA mit neuer Box und neue HA mit älterer Box müssen weiter gehen.
