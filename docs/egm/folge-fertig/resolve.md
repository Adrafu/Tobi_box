# Folge fertig (N3-B2): Resolve

Stand 10.12. · Review `review_goldfisch.md`

| Befund | Schwere | Entscheidung (PL) |
|---|---|---|
| FG-1 | hoch | angenommen: Feld am echten Folgenende setzen (`_folge_zu_ende`, `_warten_ende_am_ende`), nicht beim Abheben; im Code geprüft (`session.py:2133`: `_warten_beenden` lässt `beendet` stehen) |
| FG-2 | hoch | angenommen: Rücksetzen über `_ruhe` und beim Auflegen; melden nur ohne Tobie |
| FG-3 | mittel | angenommen: `geraete.js` reicht das Feld durch (im Code geprüft, Zeile 278) |
| FG-4 | mittel | angenommen: kein Cover und keine Folge bei `folge_fertig` |
| FG-5 | mittel | angenommen: Regel mit `figur_liegt` im Vertrag, neue Zeile 5b |
| FG-6 | mittel | angenommen: Tests ergänzt |
| FG-7 | niedrig | angenommen: Vertragsliste ergänzt |
| FG-8 | niedrig | angenommen: Neustart und Herunterfahren in 3.1 |
| FG-9 | niedrig | notiert als FF-B1, nicht in diesem Paket |
| FG-10 | niedrig | zur Kenntnis; Alternativen verworfen (HA merkt sich nichts, Box bleibt nicht in `beendet`) |

**Angenommen 10.12. (Tobias: „Ja, freigeben“), Verträge geschrieben (FF0).** Weiter: FF1 Box, FF2 HA (nach P2, weil P2 dieselben HA-Dateien ändert), FF3 Abnahme.
