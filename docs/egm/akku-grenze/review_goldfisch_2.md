# Goldfisch-Review 2: Ladeschutz für den Akku (Design Rev. 2)

Geprüft: `design_draft.md` Rev. 2, nur 4.5 („lädt“), 4.6 (Notregel), Abschnitt 5 (Entität `select`) und Abschnitt 8 (Vertragsliste).
Gegen `box/src/tobibox/power.py`, `homeassistant/custom_components/tobibox/`, die Verträge und `research_pisugar.md`. Nichts geändert außer diesem Bericht.

## Zusammenfassung

Die größte Lücke liegt bei der Notregel: Sie fällt genau dann an, wenn die Box am Strom hängt und trotzdem leerer wird. In diesem Fall greifen
Warnung und Tiefstand in `power.py` nicht (sie verlangen „kein Strom“), die Box läuft also ohne geordnetes Herunterfahren leer (H1). Der `select`
am Gerät der Box ist so, wie er beschrieben ist, nicht tragfähig: Geräte-Kennungen sind Paare (Domäne, Kennung), und die Kennung der Box-Discovery
gehört der Domäne `mqtt` (H2). Die „lädt“-Schätzung ist im Kern schlüssig, aber an drei Stellen offen: Was „stieg um 1 Punkt“ bei schwankenden
ganzen Prozentwerten heißt, woher der Verlauf kommt und was bei kurzem Stromausfall oder Dienst-Neustart passiert (H3, H4). Die Notregel endet
zu spät und löst bei schwachem Netzteil das falsche Mittel aus (H5). Die Vertragsliste in Abschnitt 8 lässt mehrere Stellen aus (H7), und der
Sensor „Lader“ zeigt in HA weiter „lädt“, was R3 widerspricht (H6).

## Befunde

### H1 · hoch · Notregel: Box läuft am Strom leer, ohne Warnung und Tiefstand

- Fundstelle: `design_draft.md:124-130` (4.6, „Warnung und Tiefstand bleiben, wie sie sind (sie greifen nur ohne Strom)“);
  `power.py:307` (`_warnung_pruefen`: `am_lader is not False` → nie) und `power.py:325` (`_tiefstand_pruefen`: gleich).
- Problem: Die Notregel erkennt genau den Fall „Strom am Eingang, Akku unter 30 % und fällt/steht“. Das ist der Fall eines zu schwachen Netzteils
  oder eines losen Kabels, das nur die Erkennung („Strom da“) auslöst. Hier ist `am_lader = True`, also meldet `power` weder `AkkuWarnung` noch
  `AkkuTiefstand`. Der Akku läuft bis 0 % leer, der Pi stirbt hart (SD-Karte, MPD-Zustand, `var/`-Dateien). Das Aussetzen des Ladeschutzes
  hilft dabei nicht, wenn die Ursache das Netzteil ist. Der Befund besteht schon heute, wird mit der Notregel aber zum bekannten, gemeldeten
  Zustand, den das Design nicht behandelt.
- Vorschlag: Solange `notregel = true` (oder allgemein `laedt = false` bei fallendem Akku), behandelt `power` den Strom wie „nicht vorhanden“
  für Warnung und Tiefstand (z. B. `Power` bekommt ein Flag „Strom unwirksam“ von `ladeschutz.py`; `am_lader` bleibt für HA unverändert).
  Test dazu in Abschnitt 9: „Notregel an, Akku fällt auf 5 % → `AkkuTiefstand`“.

### H2 · hoch · `select` am „gleichen Gerät“: Annahme so nicht belegt, Randfälle offen

- Fundstelle: `design_draft.md:147-149` (Abschnitt 5, „gleiche `identifiers` wie die Discovery der Box“), `design_draft.md:50` (P7);
  `mqtt-v1.md:856-868` (6.1, `"identifiers": ["tobibox_box1"]`); `homeassistant/custom_components/tobibox/__init__.py` (keine Plattform,
  kein `async_forward_entry_setups`).
- Problem:
  1. Ein HA-Gerät wird über Paare `(Domäne, Kennung)` gefunden. Die Discovery-Kennung `"tobibox_box1"` legt MQTT als `("mqtt", "tobibox_box1")` an.
     Eine Entität der Integration `tobibox` mit `("tobibox", "tobibox_box1")` ist ein **zweites Gerät**. „Gleiche `identifiers`“ wäre also
     `("mqtt", "tobibox_box1")` aus fremder Domäne. Das ist unüblich und nicht als unterstützter Weg dokumentiert. Die Seite
     `contributors.home-assistant.io/core/integrations/device-registry/` (vom Abrufer gelesen) beschreibt das Zuordnen nur je Config-Entry
     („A physical device that is set up by two integrations is two devices, one per config entry“; Treffer „same config entry, by identifiers
     first and then by connections“). Eine Aussage, dass eine Integration an ein Gerät einer anderen anhängen darf, habe ich nicht gefunden.
     Das ist ein Hinweis, kein Beweis: Ich konnte HA nicht ausführen. Die Annahme muss vor LS2 an einem laufenden HA geprüft werden.
  2. Box nie online: Das Gerät aus der Discovery gibt es nicht. Die Integration kennt ihre Boxen aus der Konfiguration (`hub.py:181`, `self.boxen`),
     würde das Gerät also selbst anlegen, ohne Name, Modell, Version. Kommt später die Discovery, vermischt sich das (bei gleicher Domäne) oder
     bleibt doppelt (bei anderer Domäne).
  3. Gerät gehört zum MQTT-Config-Entry: Wird die Box aus MQTT gelöscht (leere Discovery) oder der MQTT-Eintrag entfernt, bleibt das Gerät wegen
     der Entität der anderen Integration erhalten, oder umgekehrt verschwindet die Entität nicht mit.
  4. Neue Plattform heißt: `async_forward_entry_setups`, Entitäten je Box nachträglich anlegen (`hub.boxen` ist veränderlich, `__init__.py:62-97`
     kennt das nicht), Aufräumen beim Entladen, `unique_id`, Zustand beim Start aus dem Store. Das ist deutlich mehr als „erste Plattform“ klingt.
- Einfacherer Weg (Vorschlag): Die Integration veröffentlicht die Discovery des `select` **selbst über MQTT** (`homeassistant/select/tobibox_<box>/ladeschutz/config`,
  gleiches `device` wie 6.1, `command_topic` z. B. `tobibox/<box>/ui/ladeschutz`, `state_topic` = ein eigener retained Zustand oder das
  Echo `status.ladeschutz`). `mqtt.py` abonniert `tobibox/+/ui/+` ohnehin (`mqtt.py:104`). Dann gelten Gerät, Kennung und Config-Entry der
  vorhandenen Entitäten, es gibt keine neue Plattform, und die Zeile gehört in 6.2. Zweite Möglichkeit: Die Box veröffentlicht den `select`
  (wie `lern_serie`, 6.2); die Wahl geht als `ui/ladeschutz` an HA, HA setzt das Soll. Dritte, kleinste Möglichkeit: F3 mit einem Dienst
  `tobibox.ladeschutz_setzen` (`services.py` besteht) statt Entität; Automationen und Skripte reichen für „vor der Reise“.
  Entscheidung für Tobias, weil F3 („zusätzlich eine HA-Entität je Box“) das Ziel ist und der Weg offen sein darf.

### H3 · mittel · 4.5: „stieg um mindestens 1 Prozentpunkt“ ist bei ganzen, schwankenden Werten nicht eindeutig

- Fundstelle: `design_draft.md:121`; `power.py:152` (`akku()` rundet auf ganze Prozent), `power.py:224` (`intervall_s` 10 s);
  `research_pisugar.md:187-188` (Laden wird alle 3 s unterbrochen, Anzeige „nur eingeschränkt genau“).
- Problem: Offen ist, was verglichen wird: aktueller Wert gegen ältesten Wert im Fenster, Höchstwert gegen Tiefstwert, oder Mittelwerte.
  - An der Ladegrenze (Wert steht still bei 79/80) schwankt die ganze Zahl um ±1. Mit „jetzt minus ältester ≥ 1“ oder „Höchst minus Tiefst ≥ 1“
    kippt `laedt` dauernd auf `true`, obwohl nichts lädt. Das ist genau der Fall, den R3 trennen will („am Strom“ an der Grenze).
  - Umgekehrt: Am Ende der Ladung (Vollladung ohne Schutz) steigt der Akku in 15 min oft weniger als 1 Punkt, obwohl er noch lädt → `false`;
    das ist hinnehmbar, sollte aber so festgehalten sein.
  - Der Zustand springt nach Zeit, nicht nach Ereignis: Dauert die Ladung 14:59 min ohne Anstieg, ist `laedt` noch `true`, danach `false`;
    ohne Hysterese flackert die Seite bei jedem Wert, der gerade die Schwelle berührt.
- Vorschlag: Festlegen: „Median der ersten drei Werte im Fenster gegen Median der letzten drei“, Schwelle +1; Wechsel `true → false` erst nach
  einem vollen Fenster ohne Anstieg, Wechsel `false → true` bei Anstieg um ≥ 2 Punkte oder Strom neu angesteckt. Den Vergleich als reine Funktion
  in `ladeschutz.py` mit Test „Wert flattert 79/80/79/80 → bleibt `false`“.

### H4 · mittel · 4.5: Quelle des Verlaufs, Lücken, kurzer Stromausfall, Neustart

- Fundstelle: `design_draft.md:57-58, 116-122`; `power.py:281-300` (`pruefe`), `power.py:287-289` (Rückkehr bei `PiSugarFehler` vor allem anderen),
  `power.py:225-226` (`self.akku`, `self.am_lader`), `power.py:290-295`.
- Problem:
  1. Der Verlauf ist im Design nicht verankert. `Power` hält nur den letzten Wert; ein Verlauf von 15 min bei 10 s Takt sind 90 Werte. Wer füttert
     `ladeschutz.py` (das „kein I/O“ sein soll), mit welcher Uhr? Die Wanduhr springt (RTC, `zeit_ok`); nötig ist `time.monotonic` (wie `_mono`, `power.py:233`).
  2. Fällt eine Messung aus (`PiSugarFehler`, `power.py:287-289`), kehrt `pruefe` zurück, noch bevor Lader und Akku gelesen sind; der geplante
     Ladeschutz-Schritt „nach Tiefstand“ läuft dann nicht. Ein Fenster mit Lücke darf nicht als „kein Anstieg“ gelten, sondern als unbekannt.
  3. Strom kurz weg (Wackelkontakt, Netzteil umgesteckt, wenige Sekunden): 4.5 sagt „Kein Strom: `null`“, und beim nächsten Anstecken beginnt der
     Verlauf neu. Dann gilt wieder „gerade angesteckt“ (`true` unter der Voll-Grenze) und die Notregel muss erneut 15 min warten. Bei einem
     Wackelkontakt, der alle paar Minuten fällt, kann die Notregel nie auslösen. Es fehlt ein Grundsatz wie `STROM_UNBEKANNT_S = 60`
     (`core-interface.md` Abschnitt 11): Verlauf erst nach so langem Ausfall verwerfen.
  4. Neustart des Dienstes: Verlauf nur im Speicher, nach dem Start also „gerade angesteckt“. Das ist vertretbar (nur 15 min Näherung, keine
     Datei nötig), sollte aber dastehen. Wichtig: Nach `sudo reboot`/Dienst-Neustart bei 70 % und Ladestopp bei 80 % meldet die Box 15 min
     „lädt“, obwohl nichts mehr lädt, wenn M1 die Grenze unter 75 % findet (siehe H8).
  5. 4.4 nennt `laedt = null` auch für „noch keine Schätzung“, 4.5 liefert aber sofort `true`/`false`. Eines von beidem streichen.
- Vorschlag: In 4.1 eine Zeile: „`Power` ruft nach jeder Messung `ladeschutz.beobachte(mono, akku, strom)`; der Verlauf liegt im Speicher, 15 min,
  Lücken über 30 s zählen als unbekannt, Strom-Unterbrechungen unter 60 s verwerfen den Verlauf nicht, Neustart beginnt neu.“

### H5 · mittel · 4.6: Ende der Notregel und Wirkung

- Fundstelle: `design_draft.md:126-130`.
- Problem:
  1. Die Notregel endet nur durch Strom trennen oder Dienst-Neustart. Steigt der Akku nach dem Aussetzen des Schutzes wieder (der Schutz war
     die Ursache), bleibt der Schutz bis zum Abziehen aus: Die Box lädt auf 100 % und bleibt dort, also genau das Verhalten, das die Funktion
     vermeiden soll, ohne dass es jemand merkt (außer dem orangen Hinweis, den die Seite nur bei `notregel` zeigt).
  2. Der Dienst-Neustart beendet sie ebenfalls. War der Schutz die Ursache, ist er danach wieder an und die Notregel braucht 15 min bis zum
     nächsten Auslösen; bei Neustart-Schleifen oder `sudo reboot` bei jedem Anstecken kommt der Fehler `akku_faellt_am_strom` wiederholt.
  3. Ist Soll schon `aus` (oder `aus_bis`), gibt es nichts auszusetzen. Dann nur melden, `notregel` nicht auf `true` setzen oder das Feld anders
     deuten.
  4. Ist die Ursache ein zu schwaches Netzteil oder ein loses Kabel, hilft das Aussetzen des Schutzes nicht (siehe H1); der Text „Bitte ansehen“
     ist dann richtig, „Ladeschutz ausgesetzt“ weckt die falsche Erwartung.
  5. „Schwankt um 30 %“: unkritisch, weil die Notregel ihren Zustand hält; aber ohne Ende-Regel hält sie auch bei 29 → 31 → 29 für immer.
- Löst sie zu Unrecht aus? Leerer Akku frisch angesteckt: nein (die Prüfung verlangt 15 min Verlauf; steigt er, bleibt `laedt = true`).
  Akku stagniert um 29 % mit Last, die gleich dem Netzteilstrom ist (Hörspiel, Sync, WLAN, Ring): ja, und das ist richtig („Netzteil zu schwach“).
  Das sollte im Design als gewollt stehen, damit es niemand als Fehlalarm einstuft.
- Vorschlag: Ende auch, wenn der Akku über 40 % steigt (Hysterese) oder 5 min nach Anstieg ≥ 5 Punkte; Neustart des Dienstes setzt den Zustand
  nicht zurück, wenn der Strom nicht getrennt wurde (kurze Datei oder aus dem Verlauf ableiten ist unnötig: einfach 15 min Wartezeit
  lassen und den Fehler nur einmal je Anstecken melden, in `power`/`ladeschutz` ein Flag „schon gemeldet seit letztem Trennen“).

### H6 · mittel · Sensor „Lader“ bleibt „lädt“ (Widerspruch zu R3)

- Fundstelle: `design_draft.md:38` (R3), `design_draft.md:166-167`; `mqtt-v1.md:886` (6.2: `device_class battery_charging`);
  `box/src/tobibox/ha.py:172-173`.
- Problem: R3 verlangt „HA zeigt ‚lädt‘ nur noch, solange der Akku wirklich Strom bekommt“. Der Hinweis in Abschnitt 6 lässt den Discovery-Sensor
  mit `battery_charging` stehen. Die HA-Gerätseite, Dashboards und Automationen der Eltern zeigen also weiter „Lädt“ am Strom, auch bei
  voll oder an der Grenze, während die eigene Seite „am Strom“ sagt. Der Satz „die Seite ist maßgeblich“ löst den Widerspruch für Dritte nicht.
- Vorschlag (Tobias entscheidet): (a) `device_class` auf `plug` ändern (Anzeige „Angesteckt/Nicht angesteckt“, eine Zeile in 6.2, kein neues
  `v`), oder (b) den Sensor lassen und einen neuen `binary_sensor` „Lädt“ aus `laedt` ergänzen. Beides gehört dann in Abschnitt 8
  (`mqtt-v1.md` 6.2) und `ha.py`. Wegen der Notiz vom 11.11. („HA stellt eine vorhandene Entität nicht immer um“) einen Abnahmeschritt
  „Geräteklasse nach Republish prüfen“ einplanen.

### H7 · mittel · Abschnitt 8: Vertragsliste unvollständig

- Fundstelle: `design_draft.md:176-189`.
- Fehlt oder ist unscharf:
  1. **Änderungsprotokoll am Anfang jedes Vertrags.** Alle vier Verträge führen oben einen Block „Änderung TT.MM. …“ (z. B.
     `mqtt-v1.md:9` für 01.12., `ha-websocket-v1.md:9`, `core-interface.md:11`, `data-model.md:10`) mit „additiv, `v` bleibt 1“. Die Liste nennt sie
     nicht; ohne diese Einträge ist die Änderung nach der eigenen Regel nicht dokumentiert (Abschnitt 8 in `mqtt-v1.md` verlangt keine
     neue Version, aber die Zusicherung „Empfänger ignorieren unbekannte Felder“ gehört in den Eintrag).
  2. **`mqtt-v1.md` 6.2:** falls H6 (Geräteklasse) oder H2 (select per Discovery) so entschieden wird; auch 6.1 bei Anhängen an das Gerät.
  3. **`mqtt-v1.md` 5.3 (Folgerungen aus der Revisionsregel):** „keine Revision“ für `vorgaben` ist eine Ausnahme von 5.1 bis 5.3; sie sollte dort
     stehen, nicht nur in 3.10.
  4. **`ha-websocket-v1.md`:** Übersichtstabelle ab Zeile 332 (Nr. 69 mit Recht, idempotent, MQTT-Wirkung; die Spalte „sendet MQTT“ nennt
     `tobibox/<box>/vorgaben`), „Gemeinsame Objekte“ (Box-Objekt, Zeile 411), 2.3 und 4.1 sind genannt, aber auch 2.4 (Schutz gegen
     Fehlbedienung: „dauerhaft aus“ gehört nicht zu den gefährlichen Befehlen, muss aber bewusst gesagt sein) und der Abschnitt über Version/Additivität (9).
  5. **`core-interface.md`:** Nur 3.5, 3.6, 9 sind genannt. Zusätzlich: Abschnitt 11 (Konstanten: 15 min, 1 Punkt, 95/75 %, 30 %, Rückzugszeiten),
     12.1 (Statusaufbau: neue Felder `ladeschutz`, `laedt`, wer sie baut), 10 (wer sendet welches Ereignis, falls ein Ereignis bei Notregel/H1 neu entsteht),
     6.5 (wie `app.py` die Teile verbindet).
  6. **`data-model.md`:** 1.x ist zu grob: 1.6 (Tabelle „Wer schreibt welche Datei“, je eine Zeile für `var/vorgaben.json` und `tobibox.vorgaben`),
     1.7 (Schreibbudget), 12 (HA-Speicher: ein neuer Unterabschnitt neben 12.2 `tobibox.favoriten`), 8 (Zeile des Ereignisprotokolls: neue
     Ereignisse `power`/`ladeschutz`/`gesetzt|gescheitert|wieder_gut|verloren`), und die Konfiguration `[strom] ladeschutz`, falls
     `tobibox.toml` dort beschrieben ist.
  7. **Texte:** Fehlercode `akku_faellt_am_strom` und die Hinweistexte brauchen einen Eintrag in `frontend/texte.js` (steht in 6, nicht in 8).
  8. **`docs/plan/`:** `CLAUDE.md` verlangt Entscheidungen und Revisionsstand dort; das Design nennt `docs/plan/` nicht.
- Vorschlag: Abschnitt 8 um diese Zeilen ergänzen, besonders 1, 5 und 6.

### H8 · gering · Voll-Grenze 75 % und „frisch angesteckt“

- Fundstelle: `design_draft.md:119-120`; `research_pisugar.md:215-222` (Messung Schritt 2: 99,87 %, 4,10 V mit Schutz an).
- Problem: Die erste Messung mit Schutz zeigt 99,87 % bei eingeschaltetem Schutz; ob und wo der Schutz greift, ist offen (M1). Die Voll-Grenze 75 %
  und der Text „etwa 80 %“ sind Annahmen und im Design als [M1] gekennzeichnet. Ergänzend: Im Bereich zwischen Ladestopp und Voll-Grenze
  (z. B. Stopp bei 70 %) ist „lädt = true“ in den ersten 15 min falsch; im Bereich 75 bis 80 % ist „false“ zu früh. Folge ist eine falsche Anzeige,
  kein Schaden. Vorschlag: Voll-Grenze nicht fest, sondern als Konstante aus M1 und die Anzeige in den ersten 15 min als „am Strom“
  (neutral), statt zu raten.

### H9 · gering · Reiner Modul-Schnitt `ladeschutz.py`

- Fundstelle: `design_draft.md:57-58`.
- Problem: Notregel (4.6) setzt über `Power` den Schutz aus; `ladeschutz.py` soll „kein I/O“ haben. Der Weg „Notregel → Soll auswerten → `Power`
  setzt“ ist in 4.1 nicht beschrieben (wer ruft wen, in welcher Reihenfolge innerhalb `pruefe`). Hängt mit H4 zusammen; mit einer Zeile in 4.1
  zu klären.

## Antworten auf die gestellten Fragen (Kurzfassung)

1. 4.5: schlüssig im Grundgedanken. Offen: Vergleichsregel und Hysterese (H3), Quelle und Lücken des Verlaufs, Stromausfall, Neustart (H4), Voll-Grenzen (H8).
2. 4.6: löst bei leerem, frisch angestecktem Akku nicht zu Unrecht aus; löst bei zu schwachem Netzteil richtig aus, hilft dort aber nicht (H5) und lässt die
   Box ohne Tiefstand leerlaufen (H1). Ende der Regel unzureichend (H5).
3. `select`: Annahme „gleiche `identifiers`“ ist so nicht tragfähig (H2); einfacherer Weg: MQTT-Discovery für den `select` oder ein Dienst.
4. Vertragsliste: nicht vollständig (H7), dazu der Sensor „Lader“ (H6).
