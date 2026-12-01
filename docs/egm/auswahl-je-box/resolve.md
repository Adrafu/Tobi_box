# Auswahl je Box: Resolve

EGM-Schritt 4. Grundlage: `design_draft.md` Rev. 1, Reviews `review_goldfisch_box.md` (GB-1 bis GB-22) und
`review_goldfisch_ha.md` (GH-1 bis GH-20).

## Runde 1 (01.12.) — Entscheidungen von Tobias

| Nr. | Frage | Entscheidung Tobias | Löst |
|---|---|---|---|
| R1 | Wie kommt die Auswahl zur Box? | **Eigenes retained MQTT-Thema `tobibox/auswahl` mit eigener Revision**, nicht in `config.json`. Zuordnungen, Konfliktschutz (`erwartet_revision`) und die frühere-Stände-Rotation bleiben unberührt | GB-5, GB-6, GH-1, GH-2, GH-4, GH-6 |
| R2 | Schutz gegen Massenlöschung | **Grenze plus Bestätigung:** Würde ein Sync mehr als 25 % der Medien auf der Box löschen, wartet die Box; HA zeigt „Box will X GB löschen“ mit Knopf „Bestätigen“. Zusätzlich rechnet HA die Auswahl erst nach vollständiger Prüfung der Bibliothek | GB-3, GH-3, GH-10 |
| R3 | Rechte | **Häkchen `alltag`, Altersgrenze `admin`** (wie `lesezeichen_tage`) | GH-9 |
| R4 | Vorrang auf voller Karte | **Verdrängen:** Niedrigerer Vorrang wird gelöscht, wenn Platz für höheren gebraucht wird. Unter den Tobies kommt die **jüngste Zuordnung zuerst** | GB-4, GH-11 |

Dazu die Antworten F1–F6 (Tobias, 01.12.) im `concepts_brief.md`.

## Runde 1 — Festlegungen der Projektleitung (PL)

Folgen in Rev. 2 des Entwurfs; Zuordnung je Befund siehe Tabelle unten (wird mit Rev. 2 ergänzt).
