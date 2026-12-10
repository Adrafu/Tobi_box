# Folge fertig nach dem Abheben (N3-B2): Entwurf Rev. 1

Stand 10.12. · Brief: `concepts_brief.md` · Befund: `docs/egm/luecke-ohne-netz/abnahme_n3.md` N3-B2

## 1. Ziel

Nach dem Abheben eines Tobies, dessen Folge fertig war, zeigt HA „Box 1 ist bereit.“ statt „Box 1 ist pausiert bei „…““.
Sonst ändert sich nichts.

## 2. Heute

- Box, `box/src/tobibox/session.py` `_abgehoben` (Zeile 1435): aus `spielt`/`unbekannt` → `pausiert` mit Speichern; aus `beendet`/`gehalten` → `pausiert` ohne Speichern.
- `beendet` heißt: Folge natürlich zu Ende (Zeiger `folgenende`) **oder**, seit Lücke ohne Netz, stilles Warten an einer Lücke (`beendet` mit `still.grund = luecke`).
- `gehalten` entsteht unter „stumm“ und beim Ausblenden (`core-interface.md` 693, 1163). Mit „Folge fertig“ hat es nichts zu tun.
- Status: Der Statussammler (`core-interface.md` 12.1) nimmt `zustand` aus `ZustandMelden.sitzung`.
- HA, `homeassistant/custom_components/tobibox/frontend/texte.js` `statusSatz` (Zeile 728 ff.): `pausiert` → Satz `pausiert`/`pausiert_ohne_serie`; `beendet`/`gehalten`/`unbekannt` ohne liegenden Tobie → Satz `bereit`.

## 3. Lösung

### 3.1 Box

- Neues Feld im Zustand der Sitzung: `nach_folgenende: bool` (Vorgabe `false`).
- `_abgehoben` setzt es auf `true`, wenn die Sitzung in `beendet` **ohne** stilles Warten war (kein `still`). Sonst `false`.
- Jeder Wechsel des Modus weg von `pausiert` setzt es auf `false` (Auflegen, Spielen, Lernmodus, Herunterfahren, Neustart der Sitzung). Der Hauptknopf ohne Tobie ändert den Modus nicht (B2), das Feld bleibt.
- `ZustandMelden` bekommt `folge_fertig: bool` (= `nach_folgenende` und Modus `pausiert`).
- Statussammler: optionales Status-Feld `folge_fertig` (bool). Die Box sendet es immer, sobald ein `ZustandMelden` vorliegt, wie `figur_liegt`.

**PL-Festlegung F1:** Abheben im stillen Warten (`beendet` mit `still`) gibt **kein** `folge_fertig`. Dort ist die Folge nicht fertig (Track-Lücke) oder die nächste Folge fehlt noch; „pausiert bei „…““ ist richtig.
**PL-Festlegung F2:** `gehalten` gibt kein `folge_fertig`.

### 3.2 HA

- `statusSatz`: Bei `zustand = pausiert` und `folge_fertig === true` gilt der Zweig `bereit` (Satz `bereit`, Lage `bereit`, Akku-Nebentext wie dort).
- Fehlt das Feld (ältere Box) oder ist es `false`: wie heute.
- Andere Stellen, die `pausiert` lesen (z. B. Abspiel-Anzeige in der Bibliothek, `texte.js` 1228; Sensor `zustand` der MQTT-Discovery), bleiben unverändert. Offene Frage an die Goldfische: Ist das stimmig?

### 3.3 Einspielen

Additiv, `v` bleibt 1. Reihenfolge egal: Ältere HA ignoriert das Feld (zeigt wie heute „pausiert“), ältere Box sendet es nicht.

## 4. Vertragsänderungen (Ja von Tobias nötig)

- `mqtt-v1.md` 3.3: Feld `folge_fertig` (optional, bool) mit Bedeutung; Änderungsliste (Punkt 22).
- `core-interface.md`: 4 `ZustandMelden.folge_fertig`; 9 Punkt 3 Satz zu `nach_folgenende`; 12.1 Quelle des Feldes; Sitzungstabelle, falls dort Felder des Zustands stehen.
- `ha-oberflaeche.md` 5.1.1: Regel „pausiert nach fertiger Folge → bereit“.

## 5. Tests

- Box: Folgenende → Abheben → `folge_fertig` true; danach Auflegen → false; Hauptknopf ohne Tobie → bleibt true; Abheben aus `spielt` → false; Abheben im stillen Warten → false; Abheben aus `gehalten` → false; Status-JSON enthält das Feld.
- HA (jsdom): `pausiert` + `folge_fertig: true` → „bereit“; `pausiert` + `false` oder ohne Feld → „pausiert bei …“; ohne Serie.

## 6. Arbeitspakete

- **FF0 Verträge** (nach Ja; PL).
- **FF1 Box** (Sonnet) und **FF2 HA** (Sonnet), unabhängig.
- **FF3 Abnahme** am Pi: Schritt 3 von N3 wiederholen (Folge zu Ende, abheben → HA „bereit“).
