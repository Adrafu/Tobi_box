# Folge fertig nach dem Abheben (N3-B2): Entwurf Rev. 2

Stand 10.12. · Brief: `concepts_brief.md` · Befund: `docs/egm/luecke-ohne-netz/abnahme_n3.md` N3-B2 · Review: `review_goldfisch.md` (FG-1 bis FG-10), Resolve: `resolve.md`

Änderungen gegenüber Rev. 1: Feld wird am echten Folgenende gesetzt, nicht beim Abheben (FG-1); Rücksetzen beim Auflegen und Melden nur ohne Tobie (FG-2); `geraete.js` reicht das Feld durch und zeigt kein Cover (FG-3, FG-4); Regel mit `figur_liegt` im Vertrag (FG-5); Tests ergänzt (FG-6); Vertragsliste vollständig (FG-7); Neustart beschrieben (FG-8).

## 1. Ziel

Nach dem Abheben eines Tobies, dessen Folge fertig war, zeigt HA „Box 1 ist bereit.“ statt „Box 1 ist pausiert bei „…““, und die Karte zeigt kein Cover und keine Folge mehr. Sonst ändert sich nichts.

## 2. Heute

- `session._abgehoben` (`session.py:1435`): aus `spielt`/`unbekannt` → `pausiert` mit Speichern; aus `beendet`/`gehalten` → `pausiert` ohne Speichern.
- `beendet` heißt nicht immer „Folge fertig“: auch das Warten am Ende mit Holen, die stille Frist einer Lücke, das stille Warten (`still.grund = luecke`) und ein Warten am Ende, das Lernmodus, „stumm“ oder Herunterfahren beendet hat (`_warten_beenden`, `session.py:2127`), sind `beendet` (FG-1).
- `gehalten` entsteht unter „stumm“ und beim Ausblenden; mit „Folge fertig“ hat es nichts zu tun.
- HA: `texte.js` `statusSatz` (Zeile 728 ff.) und die Karte in `frontend/seiten/geraete.js` (Zeile 278 ff.), die jedes Statusfeld einzeln an `statusSatz` gibt und bei `pausiert` Cover und Folge zeigt.

## 3. Lösung

### 3.1 Box

- Neues Feld im Zustand der Sitzung: `folge_fertig` (bool, Vorgabe `false`, Name frei für den Bau).
- **Gesetzt** nur dort, wo eine Folge wirklich endet: in `_folge_zu_ende` beim natürlichen Folgenende (nicht beim Ausblenden, nicht wenn daraus ein Warten am Ende wird) und in `_warten_ende_am_ende` (das Warten am Ende endet ohne den Track, „wie Folgenende“).
- **Zurückgesetzt** über `_ruhe` (Vorgabe `false`, wie `ende`) und beim Auflegen in `_figur_gemeldet`. `_abgehoben` fasst das Feld nicht an; der Wechsel `beendet` → `pausiert` behält es.
- **Gemeldet:** `ZustandMelden.folge_fertig` = Feld **und** Modus `pausiert` **und** kein Tobie liegt. Bei liegendem Tobie ist es nie wahr.
- Neustart des Dienstes: neuer Zustand, Feld `false`, Modus `leer` (HA sagt ohnehin „bereit“). Herunterfahren und Dienst-Ende ändern das Feld nicht; der Status `herunterfahren` überdeckt es.
- Hauptknopf, Vor und Zurück ohne Tobie: nur Hinweiston (Entscheidung Q, B2), das Feld bleibt.
- Statussammler (Modul `ha`): optionales Status-Feld `folge_fertig` (bool), Quelle `ZustandMelden.folge_fertig`; gesendet, sobald ein `ZustandMelden` vorliegt, wie `figur_liegt`.

Damit gelten auch die Festlegungen aus Rev. 1: Abheben im stillen Warten gibt kein `folge_fertig` (F1), `gehalten` auch nicht (F2).

### 3.2 HA

- `geraete.js`: `folge_fertig: st?.folge_fertig` an `statusSatz` weitergeben (FG-3). Bei `pausiert` und `folge_fertig === true` keine Cover-, Serien- und Folgen-Anzeige (wie bei `beendet`, FG-4).
- `statusSatz`: `still` bleibt vorn. Bei `zustand = pausiert` und `folge_fertig === true` gilt der Zweig `bereit` (Satz `bereit`, Lage `bereit`, Akku-Nebentext wie dort). Fehlt das Feld oder ist es `false`: wie heute. Kopfkommentar um das Feld ergänzen.
- Die Python-Seite reicht den Status unverändert durch. Der Sensor `zustand` der MQTT-Discovery zeigt weiter den rohen Wert `pausiert` (Technik, keine Elternsicht).

### 3.3 Einspielen

Additiv, `v` bleibt 1. Reihenfolge egal: Ältere HA ignoriert das Feld (zeigt wie heute „pausiert“), ältere Box sendet es nicht.

## 4. Vertragsänderungen (Ja von Tobias nötig)

- `mqtt-v1.md`: Kopfnotiz „Änderung 10.12.“; 3.3 Feld `folge_fertig` (optional, bool): „`true`, wenn die Sitzung nach einer fertig gespielten Folge ohne Tobie in `pausiert` steht; nur bei `zustand = pausiert` und `figur_liegt = false` wahr“; Satz, dass der Discovery-Sensor `zustand` den rohen Wert behält; Änderungsliste Punkt 22.
- `core-interface.md`: Kopfnotiz; `ZustandMelden.folge_fertig` (Abschnitt 4); Abheben-Regel (Zeile 1149) mit Hinweis auf das Feld; 12.1 Quelle des Feldes.
- `ha-oberflaeche.md` 5.1.1: Quellenliste um `status.folge_fertig`; neue Zeile 5b „`pausiert` und `folge_fertig` → Satz `bereit`, kein Cover“.
- `docs/designs/luecke-ohne-netz.md` 6: Verweis auf den Nachtrag.

## 5. Tests

- Box (Sitzung): Folgenende → Abheben → `folge_fertig` wahr; danach Auflegen (gleicher oder anderer Tobie) → falsch; Hauptknopf ohne Tobie → bleibt wahr; „stumm“ an und aus bei wahrem Feld → bleibt wahr, solange kein Tobie liegt; Abheben aus `spielt` → falsch; Abheben im Warten am Ende mit Holen → falsch; in der stillen Frist → falsch; im stillen Warten → falsch; Warten am Ende, dann Lernmodus oder „stumm“ oder Herunterfahren, dann Abheben → falsch; `_warten_ende_am_ende` (kommt nie), dann Abheben → wahr; Abheben aus `gehalten` → falsch; Neustart → falsch.
- Box (Status): Status-JSON enthält `folge_fertig` (Vorbild `figur_liegt`); `ZustandMelden` ändert sich, wenn das Feld wechselt.
- HA (jsdom): `statusSatz` `pausiert` + `folge_fertig: true` → „bereit“; ohne Feld oder `false` → „pausiert bei …“; ohne Serie; `still` hat Vorrang. Karte (`geraete.test.mjs`): `pausiert` + `folge_fertig` → Satz „bereit“, kein Cover, keine Folge.

## 6. Nicht in diesem Paket (FG-9)

Wer unter „stumm“ einen Tobie auflegt und wieder abhebt, bekommt ebenfalls „pausiert bei „…““, obwohl nichts gespielt hat. Notiert als Befund FF-B1 (niedrig), nicht Teil dieses Entwurfs.

## 7. Arbeitspakete

- **FF0 Verträge** (nach Ja; PL).
- **FF1 Box** (Sonnet) und **FF2 HA** (Sonnet), unabhängig.
- **FF3 Abnahme** am Pi: Schritt 3 von N3 wiederholen (Folge zu Ende, abheben → HA „bereit“, kein Cover).
