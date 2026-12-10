# Folge fertig nach dem Abheben (N3-B2): Bericht des Goldfischs

Gegenstand: `design_draft.md` Rev. 1 und `concepts_brief.md`, geprüft gegen den Code (Stand `d0e7936`) und die Verträge.
Zeilenangaben beziehen sich auf den heutigen Stand der Dateien.

## Kurzfassung

Die Richtung stimmt (Box meldet, HA zeigt „bereit“). Die **Regel in 3.1 trägt aber nicht**: „`beendet` ohne `still`“ trennt „Folge fertig“ nicht von „Folge nicht fertig“. Außerdem übersieht der Entwurf zwei Stellen in HA, die `pausiert` lesen.

Befunde: 2 hoch, 4 mittel, 4 niedrig.

## Antworten auf die sechs Fragen

### 1. Fakten in Abschnitt 2

- `_abgehoben` (`session.py:1435`, Zweig `beendet`/`gehalten` bei 1449) stimmt. Beim Abheben fallen `_MEDIEN_AUS`, `_STILL_AUS` und `_TOBIE_AUS` **vor** dem Moduswechsel (1439 bis 1442). Danach ist nicht mehr zu erkennen, ob ein Warten oder ein stilles Warten lief.
- Der Modus `beendet` wird nur an drei Stellen gesetzt:
  1. `_folge_zu_ende`, letzte Zeile (`session.py:1587`, nicht beim Ausblenden): echtes Folgenende.
  2. `_warten_am_ende` (`session.py:751`): **Warten am Ende**, die Folge ist nicht fertig. Das gilt für die stille Frist (`leise_luecke`), das Warten mit Holen (Ring `laedt`) **und** das stille Warten (`luecke_still`).
  3. Zeile 918 (`_entscheiden`, Tobie auflegen unter „stumm“) behält einen alten `beendet`.
- `beendet` bleibt außerdem erhalten, wenn das Warten am Ende endet, **ohne** dass die Folge fertig ist: `_warten_beenden` (`session.py:2127`, Zeile 2133 bis 2134: „Das Warten am Ende endet nur ohne sein Feld, der Zeiger bleibt“) bei Lernmodus (`_lernen`, 2111), Herunterfahren, Dienst-Ende und „stumm“. Dann gilt `beendet`, `medien_ziel` ist `None`, `luecke_still` ist falsch, der Zeiger steht an der fehlenden Stelle.
- `_warten_ende_am_ende` (1164) lässt den Modus `beendet` mit leerem `medien_ziel` stehen. Das ist ein „wie Folgenende“ nach Vertrag („kommt nie“) und darf als fertig gelten.
- `still` im Status ist **nur** `still_grund` oder `luecke_still` (`still_info`, `session.py:238`). Die stille Frist (`leise_luecke`) und das Warten mit Holen haben **kein** `still`.
- `gehalten` stimmt wie beschrieben (Ausblenden, „stumm“). Ein echtes Folgenende beim Ausblenden (1587) ist möglich, aber selten.
- `ZustandMelden` (`core.py:92`, `events.py:769`) wird bei jeder Änderung neu gemeldet (`core.py:292`): ein neues Feld löst bei Änderung eine Meldung aus, ohne Seiteneffekt für `led` (`led.py:494` behandelt `beendet` und `pausiert` gleich).
- `status.py:182`: `figur_liegt` wird nur gesetzt, wenn ein `ZustandMelden` vorliegt. Das Vorbild passt.

### 2. Regel 3.1: Lücken

Siehe FG-1 (Kriterium), FG-2 (Rücksetzen), FG-8 (Neustart, Herunterfahren).

### 3. F1 und F2 aus Elternsicht

Beide stimmen.
- F1: Wer im stillen Warten (oder im Warten auf den Rest) den Tobie abhebt, hat die Folge nicht fertig gehört. „pausiert bei „…““ ist dort richtig und das Lesezeichen bleibt.
- F2: `gehalten` sagt nichts über „fertig“. Anmerkung zu einem vorhandenen Missstand in FG-9.

Wichtig: F1 ist als Absicht richtig, aber das Kriterium „kein `still`“ setzt sie nicht um (FG-1).

### 4. Andere HA-Stellen mit `pausiert`

- `frontend/texte.js:773` `statusSatz`: der einzige Satzbauer. Er wird nur an **einer** Stelle gerufen (`frontend/seiten/geraete.js:278`). Die Box-Detailseite erbt den Satz. Gut.
- `geraete.js:278 bis 283`: Die Felder werden **einzeln** übergeben (`figur_liegt: st?.figur_liegt`). Ohne `folge_fertig: st?.folge_fertig` erreicht das Feld `statusSatz` nie. Siehe FG-3.
- `geraete.js:285` (`const spielt = … ['spielt','pausiert'].includes(st?.zustand)`) steuert Cover, Serienname, Folge und Nummer der Karte. Siehe FG-4.
- `geraete.js:221`: lädt den Serien-Namen bei `spielt`/`pausiert`. Harmlos, nur ein Abruf.
- `texte.js:1228` und `bausteine.js:288`: „Abspiel-Anzeige“ (drei Balken). Sie hängt am Player der Seite, nicht am Boxstatus. Unabhängig von `folge_fertig`, der Entwurf muss das nur nicht als „offene Frage“ führen.
- MQTT-Discovery: Der Sensor `zustand` (`mqtt-v1.md` 6.2, Zeile 942) zeigt weiter `pausiert`. Das ist ein roher technischer Wert. Er sollte so bleiben, gehört aber in den Vertragstext (FG-7).
- Python-Seite der Integration (`mqtt.py`, `hub.py`, `store.py`): Der Status wird unverändert durchgereicht. `figur_liegt` kommt in keiner `.py`-Datei vor. Es ist kein Python-Code zu ändern; auch `ha-websocket-v1.md` nennt die Feldliste des Status nicht (kein Fund). Gehört (`gehoert*.py`) liest `zustand` nicht.
- Das alte Panel (`tobibox-panel.js:1462`) zeigt den rohen Status. Unverändert, kein Widerspruch.

### 5. Verträglichkeit alt/neu und Vertragsliste

Die Verträglichkeit stimmt: Ältere HA ignoriert das Feld, ältere Box sendet es nicht, `v` bleibt 1. „Reihenfolge egal“ gilt. Vollständigkeit: siehe FG-7.

### 6. Einfachere Lösung

Die Minimalform ist ein einziges bool, das **dort gesetzt wird, wo die Folge wirklich endet**, nicht erst beim Abheben (FG-1). Das ist einfacher als „beim Abheben berechnen und bei jedem Moduswechsel löschen“, weil es den Lebenslauf von `ende` mitbenutzt (`_ruhe` setzt es standardmäßig zurück). Weitere Wege (HA merkt sich den Übergang `beendet` → `pausiert`; die Box bleibt nach dem Abheben in `beendet`) sind schlechter, siehe FG-10.

## Befunde

### FG-1 (hoch): „`beendet` ohne `still`“ erkennt eine fertige Folge nicht

Fundstelle: `design_draft.md` 3.1 (zweiter Punkt) und F1; `session.py:751`, `1449`, `2133 bis 2134`, `238`.

Problem: Die Regel „`_abgehoben` setzt `nach_folgenende`, wenn die Sitzung in `beendet` war **ohne** `still`“ gibt `true`, obwohl die Folge **nicht** fertig ist, in diesen Fällen:
- Warten am Ende mit Holen (Ring `laedt`): `beendet`, `medien_ziel` gesetzt, kein `still`. Kind hebt ab, HA sagt „bereit“, der Zeiger steht aber an der fehlenden Stelle.
- Stille Frist der ersten 5 Sekunden einer Lücke (`leise_luecke`): ebenso.
- Warten am Ende, dann Lernmodus oder „stumm“ oder Herunterfahren: `_warten_beenden` löscht `medien_ziel`, lässt `beendet` stehen. Danach ist es nach dem Abheben **nicht mehr** von einem echten Folgenende zu unterscheiden.

Außerdem löscht `_abgehoben` die Felder vor dem Prüfen (Zeile 1439 bis 1442). Selbst `still` und `medien_ziel` sind dann schon weg; der Entwurf legt nicht fest, dass vorher gelesen werden muss.

Vorschlag: Das Feld dort setzen, wo die Folge wirklich endet, nicht beim Abheben:
- `_folge_zu_ende` letzte Zeile (1587, nur nicht beim Ausblenden) und `_warten_ende_am_ende` (1164, Grund „kommt nie“): `folge_fertig_grund = True` (Name frei).
- Als Standard über `_ruhe` (`session.py:594`) auf `False` zurücksetzen, wie `ende` (setdefault). `_warten_am_ende` (751) ruft `_ruhe` und setzt damit `False`.
- `_abgehoben` ändert das Feld nicht (der Moduswechsel `beendet` → `pausiert` bei 1450 behält es).
- `ZustandMelden.folge_fertig = Feld and modus == "pausiert" and figur is None` (siehe FG-2 zum Wächter `figur is None`).

So braucht die Regel kein „vorher lesen“, und Lernmodus oder „stumm“ im Warten am Ende erzeugen kein falsches `true`. Dazu ein Test: Warten am Ende, Lernmodus an, abheben → `false`.

### FG-2 (hoch): Wo das Feld zurückgesetzt werden muss, ist nicht vollständig geregelt

Fundstelle: `design_draft.md` 3.1 (dritter Punkt); `session.py:1392`, `918`, `2180`.

Problem: „Jeder Wechsel des Modus weg von `pausiert`“ ist als Regel unscharf, weil Modi an vielen Stellen mit `replace(z, modus=…)` ohne `_ruhe` gesetzt werden (z. B. 918, 2171, 2183). Es gibt Wege, auf denen das Feld falsch `true` bleibt, wenn man sich auf diese Regel verlässt:
- Tobie A fertig, abgehoben (`pausiert`, Feld wahr), danach Tobie B aufgelegt und in einen `pausiert`-Zustand mit liegendem Tobie gebracht (Lernwarten, Stillsein, `kein_selbststart`). Wäre das Feld nicht gelöscht, zeigte HA „bereit“, obwohl B liegt und still ist.
- Dasselbe nach „stumm“ aus/ein (`gehalten` ↔ `pausiert`, 2180).

Vorschlag (zusätzlich zu FG-1):
1. Das Feld beim Auflegen löschen: einmal in `_figur_gemeldet` (1392, dort stehen schon `_TOBIE_AUS` und `_STILL_AUS`). Die Zeile `_abgehoben` (1441) setzt `_TOBIE_AUS` ebenfalls; wenn das Feld in `_TOBIE_AUS` steht, muss `_abgehoben` es danach aus `beendet` neu setzen. Mit FG-1 entfällt dieses Problem: Das Feld lebt von `ende` und `_ruhe`, nicht von `_abgehoben`.
2. `folge_fertig` zusätzlich nur melden, wenn `figur is None`. Dann kann es bei liegendem Tobie nie wahr sein (belt and braces).
3. Die Liste „alle Übergänge aus `pausiert`“ im Entwurf durch diese zwei Regeln ersetzen. Die Aufzählung in 3.1 („Auflegen, Spielen, Lernmodus, Herunterfahren, Neustart der Sitzung“) trifft nicht, weil Lernmodus, Konfiguration und Herunterfahren bei `figur = None` den Modus gar nicht ändern.

Geprüft und in Ordnung: Hauptknopf, Vor und Zurück ohne Tobie (`session.py:1705 bis 1707`, `1737 bis 1738`: nur Hinweiston); `_stumm_beginnt` im Zustand `pausiert` ohne Warten (2161: ändert nichts); Konfiguration, Lernmodus ein und aus (`_lernen`, `_still_pruefen`: ändern bei `figur None` nichts); zweites `Abgehoben` (`figur is None` → No-op, 1436).

### FG-3 (mittel): `geraete.js` reicht das Feld nicht durch

Fundstelle: `frontend/seiten/geraete.js:278 bis 283`; `design_draft.md` 3.2.

Problem: Der Aufruf von `statusSatz` übergibt jedes Feld einzeln. Der Entwurf ändert nur `texte.js`. Ohne `folge_fertig: st?.folge_fertig` im Aufruf sieht `statusSatz` das Feld nie, und die Tests von `texte.js` (reine Funktion) bestehen trotzdem.

Vorschlag: In 3.2 und FF2 ausdrücklich `geraete.js` nennen und im jsdom-Test `geraete.test.mjs` (Vorbild Zeile 204 ff., Karte mit `figur_liegt`) einen Fall `pausiert` + `folge_fertig: true` bis in den Satz der Karte prüfen. Ebenso den Kopfkommentar von `statusSatz` (`texte.js:724 bis 727`) um das Feld ergänzen.

### FG-4 (mittel): Die Karte zeigt „bereit“ mit Cover und Folge der Serie

Fundstelle: `frontend/seiten/geraete.js:285 bis 289`; `design_draft.md` 3.2 („bleiben unverändert … Ist das stimmig?“).

Problem: `spielt` (die Variable) ist wahr für `pausiert` und schaltet Cover, `serieName`, `folge` und `nummer` der Karte ein. Mit `folge_fertig` meldet der Satz „bereit“ (Lage `bereit`), die Karte zeigt aber das Cover der Serie und nennt die Folge. Das ist die gleiche Art Widerspruch („bereit“ an einer Stelle, „pausiert“ an der anderen), die N3-B2 beheben soll. Bei `beendet` zeigt die Karte heute weder Cover noch Folge, also hätte die Karte nach der Änderung dieselbe Gestalt wie dort.

Vorschlag: In `geraete.js` `spielt = … && !(st?.zustand === 'pausiert' && st?.folge_fertig === true)`; der Aufruf von `_hole(sid)` (221) kann bleiben. Als Test: Karte `pausiert` + `folge_fertig` hat kein Cover und leere Folge.

### FG-5 (mittel): Der Entwurf legt `folge_fertig` bei `figur_liegt` nicht fest

Fundstelle: `design_draft.md` 3.1, 3.2; `texte.js:773 bis 785`.

Problem: `folge_fertig` ist nur bei `figur is None` sinnvoll. Der Entwurf sagt nichts dazu, was HA zeigt, wenn `pausiert`, `folge_fertig = true` und `figur_liegt = true` zusammen ankommen (kann nach FG-2 nicht vorkommen, aber HA ist der Leser des Vertrags). Ebenso fehlt die Reihenfolge der Zweige in `statusSatz`: `still` steht vor `pausiert` (Zeile 756), das ist richtig und muss so bleiben.

Vorschlag: Im Vertrag festlegen: `folge_fertig` ist nur wahr bei `zustand = pausiert` und `figur_liegt = false`. HA wertet es nur bei `pausiert` aus und lässt `still` weiter vor. Der Satz „bereit“ ist dann derselbe wie Zeile 9 der Tabelle (`bereit`, „… Es liegt kein Tobie auf.“). Das als Satz in `ha-oberflaeche.md` 5.1.1 (neue Nr 5b) aufschreiben, damit Tobias den Wortlaut sieht.

### FG-6 (mittel): Tests decken die falschen Fälle von FG-1 nicht ab

Fundstelle: `design_draft.md` 5.

Problem: Die Testliste enthält „Abheben im stillen Warten → false“, aber nicht: Warten am Ende mit Holen, stille Frist, Warten am Ende + Lernmodus/„stumm“/Herunterfahren, `_warten_ende_am_ende` (kommt nie) → `true`, Tobie B nach A aufgelegt, „stumm“ ein und aus bei wahrem Feld, `ZustandMelden`-Gleichheit (das Feld ändert die Meldung bei jedem Wechsel; `core.py:292`).

Vorschlag: Diese Fälle ergänzen. Der Test „Status-JSON enthält das Feld“ gehört in `test_status` der Box (Vorbild `figur_liegt`).

### FG-7 (niedrig): Vertragsliste in Abschnitt 4 ist unvollständig

Fundstelle: `design_draft.md` 4.

Ergänzungen:
- `mqtt-v1.md`: Kopf „Änderung 10.12.“ (wie die Einträge 07.12. und 09.12. oben in der Datei, Zeilen 8 bis 12), 3.3 Tabelle (Zeile 215 als Vorbild), Änderungsliste Punkt 22 (nach 21 in Zeile 1205). Ein Satz, dass der Sensor `zustand` der Discovery (6.2, Zeile 942) den rohen Wert `pausiert` behält.
- `core-interface.md`: Kopf-Änderung (Zeile 12 als Vorbild), Zeile 404 (`ZustandMelden`), 12.1 Tabelle (Zeile 1835 als Vorbild), und der Abheben-Satz (Zeile 1149: „… in `pausiert`, `beendet`, `gehalten` Zustand `pausiert`“) mit Hinweis auf das neue Feld. Der Entwurf nennt „9 Punkt 3“; die tatsächliche Stelle ist der Abschnitt zum Abheben, bitte die Zeile prüfen.
- `ha-oberflaeche.md` 5.1.1: die Quellenliste in Zeile 346 (`status.figur_liegt`, `status.still` …) um `status.folge_fertig` ergänzen, Tabelle Nr 5 (Zeile 357) aufteilen oder eine Nr 5b für `pausiert` + `folge_fertig` einfügen.
- `docs/designs/luecke-ohne-netz.md`, Abschnitt 6 (Zeilen 140 bis 147): die Tabelle ist die Quelle der Zeilen in `ha-oberflaeche.md`; einen Nachtrag-Verweis setzen, damit die beiden nicht auseinanderlaufen.
- `docs/egm/luecke-ohne-netz/abnahme_n3.md` N3-B2 und `CLAUDE.md` (Stand): beim Abschluss den Befund als behoben markieren (Pflege der PL, kein Vertrag).

### FG-8 (niedrig): Neustart und Herunterfahren nicht beschrieben

Fundstelle: `design_draft.md` 3.1.

Problem: Der Entwurf nennt „Neustart der Sitzung“ als Rücksetzpunkt. Ein Dienst-Neustart legt einen neuen `Zustand` an (`neuer_zustand`), das Feld ist dann `false` und der Modus `leer`; nach dem Neustart zeigt HA also „bereit“ wie bei jeder leeren Box. Dienst-Ende und Herunterfahren ändern im Zustand `pausiert` ohne Tobie nichts (`_herunterfahren`, `_dienst_endet`), der Status wechselt dann auf `herunterfahren` und überdeckt das Feld.

Vorschlag: In 3.1 diese drei Sätze statt der unklaren Aufzählung.

### FG-9 (niedrig): Verwandter Fall nach F2, nur festhalten

Fundstelle: `session.py:1449 bis 1450`; `design_draft.md` F2.

Problem: Wer unter „stumm“ einen Tobie auflegt (`gehalten`, nichts gespielt) und abhebt, bekommt `pausiert` und HA sagt „pausiert bei „…““ (Serie und Zeiger sind gesetzt), obwohl nichts gespielt wurde. Ebenso nach dem Abheben aus einem `pausiert` im Stillsein. Das ist nicht N3-B2 und die Entscheidung F2 ist richtig, aber es ist derselbe Satz an der falschen Stelle.

Vorschlag: Nicht in diesem Paket lösen. Als niedrigen Befund `FG-B?` in `docs/egm/folge-fertig/` oder im Stand notieren.

### FG-10 (niedrig): Ausweichlösungen, die der Entwurf nicht nennt, und warum sie schlechter sind

- HA merkt sich den Übergang `beendet` → `pausiert`: fällt bei Neustart von HA oder verpasster Nachricht um und widerspricht der Entscheidung B1 („die Box meldet“).
- Die Box bleibt nach dem Abheben in `beendet`, statt `pausiert` zu werden (HA zeigt dann schon heute „bereit“ ohne Änderung in HA). Das ändert aber den Vertrag (Zeile 1149 in `core-interface.md`), das Verhalten von `Zurueck` (`_zurueck_nach_ende`, Zeile 1787, nutzt `ende`) und `idle` (`SitzungGeaendert.zustand`). Der Brief verbietet neues Verhalten der Sitzung. Nicht empfohlen.

## Was der Entwurf richtig macht

- Additiv, `v` bleibt 1, Reihenfolge des Einspielens egal: stimmt (HA und Box sehen jeweils nur ein optionales Feld).
- Das Vorbild `figur_liegt` im Statussammler (`status.py:182`) passt, der Aufbau (Feld in `ZustandMelden`, aus dem Zustand der Sitzung in `core._zusammenfassung`) ist richtig.
- F1 und F2 sind aus Sicht der Eltern sinnvoll.
- Der Brief (Grenzen: kein neues Verhalten) und der Entwurf bleiben mit FG-1 bis FG-5 innerhalb dieser Grenzen.
