# Code-Review Box, Paket Ü-1 (Ohne Überraschung, Design Rev. 3.1)

Prüfer: frischer Code-Prüfer (Goldfisch). Gegenstand: nicht committete Änderungen unter `box/` (ohne `box/config/tobibox.toml*`, ohne `*.pw`),
Schwerpunkt `box/src/tobibox/session.py`. Maßstab: `docs/designs/ohne-ueberraschung.md` Rev. 3.1, `docs/protocol/core-interface.md` (Zeilen „OÜ-“,
Abschnitt 9 Punkt 16, 4, 12.1, 12.3), `docs/designs/spielen-waehrend-sync.md` Rev. 4. Kein Code geändert. Befunde 1 bis 3 sind mit Probe-Skripten gegen
den Kern nachgestellt (Harnisch `Haus` aus `tests/unit/test_session_ohne_ueberraschung.py`), nicht nur gelesen.

Gelaufen: `tests/unit/test_session_ohne_ueberraschung.py` (77 grün) und gezielt 1221 Tests aus `test_auswahl`, `test_library`, `test_selftest`, `test_cli`,
`test_ha_nachrichten`, `test_core`, `test_session*`, `test_sync_auswahl`, `test_led`, `test_status` (alle grün, 2 übersprungen). Grün heißt hier nur, dass die
unten genannten Lücken nicht getestet sind.

## Gesamteindruck

Die Zeilen A1 bis A11, D1 bis D6, W1 bis W13, S1 bis S18 sind bis auf die unten genannten Stellen richtig umgesetzt. Richtig gelöst sind: die Neustart-/Strom-
Entscheidung steht in `_auflegen` vor dem Warten auf Daten (`neustart_uid` geht bei späterer Konfiguration nicht verloren); `wartet_daten` steht im `_takt` vor
den Frühausgängen; `KonfigGeladen` und `BibliothekGeladen` behandeln `wartet_daten` und Stillsein vor `_konfig_figur`; `still_angesagt` bleibt bei „wie
Auflegen“ (`_STILL_AUS` enthält es nicht); K3 (`nur_lesezeichen`) endet nie im Stillsein (A10a, W10, S10); das Warten am Ende (W1-S4) endet nie im Stillsein;
die 2-Minuten-Frist gilt nur bei `nur_lesezeichen`; Netz 10 min mit Bezug `max(holen_seit, letzte_datei, medien_seit)`; `holen_seit` beginnt bei diesem Aufruf.
Es gibt keine Rückfall-Reste im Code. Die Fehler sitzen an den **Rändern** der neuen Logik: wo `_auflegen` ein zweites Mal durchlaufen wird, und an den
Start-Wegen, die nicht über die neuen Zeilen führen.

## Befunde

### CB1 (hoch): Ende des Lernwartens verliert `kein_selbststart`, der Tobie startet nach Neustart oder Strom-Start ohne Tastendruck

`session.py:1052` (`_lern_warten_ende`), `session.py:620-639` (`_auflegen`).
`_auflegen` entscheidet beim ersten Durchlauf `kein_selbststart` (Zeile 639) **vor** dem Lernzweig (Zeile 640) und verbraucht dabei `neustart_uid` und
`start_offen`. `_lern_warten_ende` ruft `_auflegen(..., warten=False, melden=melden)` **ohne** `entschieden=True`. Der zweite Durchlauf rechnet neu: `neustart_uid`
ist leer, `start_offen` ist verbraucht, also `neustart=False`, Entscheidung „ohne“, und Zeile 639 **überschreibt** `kein_selbststart` mit `False`.
Ereignisfolge (nachgestellt): `Haus(neustart_uid=UID_S1)`; `LernenGeaendert(True)`; `Aufgelegt(UID_S1)` → Lernwarten, `kein_selbststart=True`, nichts spielt; 60 s
Takt (Frist) → `Abspielen` + `ZeigerSpeichern`, `kein_selbststart=False`. Dasselbe über `Bestaetigt(abgelehnt)`, `KonfigGeladen` (Zeile 1634, „zugeordnet“) und für den
Strom-Start (HW8). Verstoß gegen P10, P8 und Zeile A11 („wie A4 bis A10“, die auf `kein_selbststart` aufbauen). Beim Dienst-Neustart mit liegendem Tobie startet
die Box also von selbst, sobald Lernmodus an war.
Vorschlag: `_lern_warten_ende` ruft `_auflegen(..., entschieden=True)`. Das ist die Aufgabe des Parameters (Docstring: „zweiter Durchgang“); nur dieser eine
Aufrufer (und der HW8-Zweig, dort ist `start_strom` gesetzt, das ist in Ordnung) fehlt. Test: Neustart-Tobie und Strom-Start je mit Lernwarten, Ende durch Frist,
Ablehnung und Zuordnung; danach `starts(out) == []` und `kein_selbststart`.

### CB2 (mittel): `_konfig_figur` Standardweg startet einen liegenden Tobie ohne `selbststart_erlaubt`

`session.py:1668-1671`.
Für einen `pausiert`-Tobie mit Ziel, dessen Zuordnung sich ändert, startet der Standardweg (Punkt 14) mit `_start(...)`; geprüft wird nur `stumm`. `kein_selbststart` und
`lernt` zählen nicht, obwohl der Auftrag „`selbststart_erlaubt` vor **jedem** Start ohne Tastendruck, auch nach `KonfigGeladen`“ lautet (Design 8, Invariante „nie
`Abspielen` ohne Auflegen oder Tastendruck, wenn `selbststart_erlaubt` falsch ist“).
Ereignisfolge (nachgestellt): `Haus(neustart_uid=UID_S1)`; `Aufgelegt(UID_S1)` → `pausiert` still mit Ziel `s1`, `kein_selbststart=True`; `KonfigGeladen` mit
`UID_S1 → s2` → `Abspielen` von `s2`, ohne Tastendruck. Gleiches im Lernmodus bei einem pausierten Tobie.
Vorschlag: im Zweig `pausiert`/`beendet` bei `not selbststart_erlaubt(z)` nur still umstellen (`_ziel_still_vorbereiten`), nicht starten (wie unter „stumm“, aber ohne
Hinweiston). Im Design Punkt 14 festhalten.

### CB3 (mittel): Entscheidung nach dem Warten auf Daten ignoriert den Lernmodus

`session.py:688-750` (`_entscheiden`), Aufruf aus `_daten_pruefen` (Zeile 977) und `_still_konfig` (S1, Zeile ~960).
`_entscheiden` fragt nur `stumm` und `kein_selbststart`, nie `lernt`. Beim Auflegen fängt der Lernzweig davor ab, bei den Zeilen D1, D2, D4 gibt es ihn nicht.
Ereignisfolge (nachgestellt): `Haus(konfig=False)`; `Aufgelegt(UID_S1)` → `wartet_daten`; `LernenGeaendert(True)` (D6: „nichts“); `KonfigGeladen` → `Abspielen`
im Lernmodus, ohne Tastendruck. Auch ein Tobie ohne Zuordnung bekommt dann Ansage und Stillsein statt Lernwarten (der Lernzweig fehlt in D1). Verstoß gegen P8.
Der Test `test_d6_...` schaltet den Lernmodus vor der Konfiguration wieder aus und prüft den Fall deshalb nicht.
Vorschlag: Entscheidet D1/D2/D4 bei `lernt` und `uid is not None`, geht es in `_lern_warten` (Tobie wird gemeldet, Frist, nichts spielt); mindestens: bei `lernt` wie
`kein_selbststart` still mit Ziel. Festlegen, was Tobias will, und ins Design (D6) schreiben.

### CB4 (mittel): Hauptknopf im Stillsein `fehlt` sagt „fehlt“, obwohl das Ziel schon geholt wird; kein Übergang ins Warten

`session.py:923-936` (`_still_hauptknopf`), `session.py:1361`.
Nach Neustart steht die Box im Stillsein `fehlt` (A10), `ZielHolen(laeuft)` kommt (S6: nur `holen` merken). Der Hauptknopf löscht `kein_selbststart` (richtig, S12) und
spielt den Ton `fehlt` („Dieses Hörspiel ist noch nicht auf der Box“) **während** gerade geholt wird; der Ring bleibt „still“ statt Komet. Die Sitzung geht erst bei einem
weiteren `ZielHolen(laeuft)` ins Warten (S5) oder bei `BibliothekGeladen` (S9) los. Nachgestellt: Ausgabe `['TonSpielen:fehlt']`, `medien_ziel` leer, `holen` gesetzt.
Vorschlag: nach dem Löschen von `kein_selbststart` prüfen: `z.holen` gleich `still_ziel` und `selbststart_erlaubt` → `_still_zu_warten` (Komet, Ton `holen` ist
dort bei `aus_still` ausgeschlossen, also ggf. hier `holen`) statt Ansage. Sonst als gewollt im Design festhalten (S12 sagt es nicht).

### CB5 (niedrig): `kein_selbststart` wird nur im Stillsein vom Hauptknopf gelöscht

`session.py:926`, `session.py:1356-1380`.
S12 gilt für Zustand „beliebig“. Nach Neustart mit spielbarem Ziel (A7, `pausiert` mit Ziel) startet der Hauptknopf über `_ziel_start`, `kein_selbststart` bleibt `True`
(nachgestellt), ebenso nach `_still_verlassen` (S10), A10a und im `wartet_daten`. Folge klein: Solange der Tobie liegt, gibt es keinen Selbststart mehr (nur noch
Auflegen löst es), und `StummEndet`/`LernenGeaendert(False)` verhalten sich anders als vom Design gedacht. Vorschlag: `kein_selbststart` am Anfang von `_hauptknopf`
(nach der Lern-Prüfung) löschen. Im `wartet_daten` bleibt der Hauptknopf sonst stumm (kein Ton, bis zu 15 s oder ohne Ende bei fehlender Konfiguration, D3); überlegen,
ob dort `holen` oder `hinweis` als Rückmeldung gehört.

### CB6 (niedrig): Ansage über den Hauptknopf setzt `still_angesagt` nicht, Ton `fehlt` kommt danach noch einmal

`session.py:933` (`_still_hauptknopf`) gegenüber `_still_beginnen` (Zeile 322).
Nach Neustart ist der Eintritt stumm (`still_angesagt=False`). Hauptknopf → Ton `fehlt` (nur `still_ton_zuletzt` gesetzt); `ZielHolen(laeuft)` → Warten;
`ZielHolen(ende, offline)` → Ton `fehlt` **ein zweites Mal** (nachgestellt). P9 („einmal je Auflegen“, Feld: „Ton schon gespielt“) meint das nicht so.
Vorschlag: `_still_hauptknopf` setzt `still_angesagt=True`, wenn der gespielte Ton nicht `hinweis` ist.

### CB7 (niedrig): A1 deckt das Warten am Anfang nicht ab, P9 gilt dort nicht „solange derselbe Tobie liegt“

`session.py:1077`.
Dieselbe Kennung mit neuer Vorgangs-ID (verlorenes `REMOVED`) im Warten am Anfang (`medien_ziel` gesetzt, auch `aus_still`) geht durch `_TOBIE_AUS` (löscht
`still_angesagt`) in `_auflegen` und beginnt das Warten neu. Nachgestellt: Stillsein `fehlt` (angesagt) → `laeuft` → Warten → `Aufgelegt(UID_NEU, "v2")` →
Ton `holen`, `still_angesagt=False` → `ende` → zweites `fehlt`. A1 nennt nur Stillsein und `wartet_daten`; das ist wörtlich umgesetzt, aber die R2-8-Regel
(„solange derselbe Tobie liegt“) verlangt das Gegenteil. Vorschlag: A1 auf `medien_ziel` (Anfang) ausdehnen oder `_TOBIE_AUS` nur bei anderer Kennung löschen; im
Vertrag eindeutig machen.

### CB8 (niedrig): Start der nächsten Folge nach K3-Warten aus dem Stillsein ohne Ton `holen`

`session.py:820-851` (`_ende_nach_warten`, Zweig `art == "lesezeichen"`).
Nur `_start_nach_warten` spielt bei `aus_still` den Ton `holen` (R2-8). Läuft ein `aus_still`-Warten mit `nur_lesezeichen` in die 2-Minuten-Frist oder `ende`, startet
die nächste vorhandene Folge (W6, W7) ohne Ton (nachgestellt: `['Abspielen', 'ZeigerSpeichern']`). Das Kind hört die Musik ohne Vorwarnung nach einer „fehlt“-Ansage.
Vorschlag: bei `aus_still` auch hier `TonSpielen("holen")` voranstellen, oder im Design als gewollt streichen.

### CB9 (niedrig): Tests: Invariantentest deckt die riskanten Ströme nicht; eine Assertion ist leer; Fälle fehlen

`tests/unit/test_session_ohne_ueberraschung.py:641, 351-359, 580-590, 783-818`.
- Der Zufallstest startet **immer** mit Konfiguration und Bibliothek da, ohne `neustart_uid`, ohne Strom-Start. Damit sind `kein_selbststart`, `wartet_daten` und der
  Lernwarten-Pfad im Invariantentest nie wirksam; CB1 bis CB3 bleiben ungesehen. Vorschlag: Parameter (`neustart_uid`, Konfiguration oder Bibliothek zunächst fehlend,
  `Bereit`+`LaderGeaendert`) auch zufällig ziehen und `LernenGeaendert`-Ketten länger machen. Die Ausnahme `vorher.lern_wartet_bis is not None` und
  `vorher.modus in ("spielt", "beendet", "gehalten")` ist so weit, dass sie Fehler verdeckt; enger fassen.
- `test_s15...` letzte Zeile: `assert h.z.medien_ziel is not None or still(h) == "fehlt"` ist immer wahr (die Sitzung ist entweder im Warten oder im Stillsein). Es soll
  hier das Warten mit `aus_still` belegt werden.
- `test_a11...`: kein Fall mit Neustart oder Strom-Start (CB1); `test_d6...`: schaltet den Lernmodus wieder aus (CB3); `test_s13...`: nur `ohne_zuordnung`, nicht
  `fehlt`/`gesperrt`/`wartet_daten`.
- Nicht belegt: Netz mit Bezug `letzte_datei` (eine neue Datei verschiebt das Netz) und `holen_seit` bei einem schon lange laufenden Holen (der Docstring in
  `_holen_laeuft_warten` begründet es, der Test fehlt); Hauptknopf im `wartet_daten`; Hauptknopf in `wartet_daten` löscht nichts; A1 im Warten (CB7);
  `_still_konfig` S1 mit `aktion` (Zeile `neu.typ == "aktion"` startet die Aktion auch ohne `selbststart_erlaubt`: im Vertrag nicht geregelt, bisher gleich).
- Die übrigen Zeilentests prüfen das Richtige (Ausgaben und Zustandsfelder gegen die Tabelle), nicht nur den Ist-Stand.

### CB10 (niedrig): Kleinigkeiten und Reste

- `session.py:890` Docstring von `_ziel_still_vorbereiten` nennt „die Überraschung gibt es nicht mehr, R2-12“ ohne Zusatz „Ohne Überraschung“; der Suchtest findet das nicht (er
  prüft nur Code), aber Auftrag Punkt 5 sagt „nur P7-Stellen und Kommentare ‚Ohne Überraschung‘“. Ersetzen. Sonst nur P7: `library.py:159, 403`, `events.py:45`.
- `session.py` `_lern_warten` (Zeile 1005): Ist die Konfiguration noch nicht geladen (`zuo is None`), meldet `_lern_warten` den Tobie als `unbekannt` an HA, obwohl
  A3 „nichts melden“ sagt. Gilt nur bei Lernmodus vor Konfiguration, und der Vertrag ordnet Lernen vor dem Warten auf Daten; trotzdem kurz im Design klarstellen.
- `box/sounds/fehlt.wav`, `box/sounds/gesperrt.wav`, `box/sounds/sprache/fehlt.wav`, `box/sounds/sprache/gesperrt.wav` sind **nicht verfolgt** (`??`); `lautheit.json`
  verweist schon darauf. Beim Committen mitnehmen. Ebenfalls untracked: `box/config/tobibox.toml.vor-13`, `box/config/tobibox.toml.vorher` (nicht gelesen; nicht committen).
- `_ende_nach_warten` (Zeile ~830): Der Zweig `zuo is None ... "ohne_ziel"` lässt die Sitzung ohne Stillsein und ohne Ziel zurück (nur Abheben hilft). Im Ablauf nicht
  erreichbar (W11 fängt das Entfernen vorher), aber ein toter Zustand, falls doch; besser Stillsein `ohne_zuordnung` oder Assertion.

## Zu den Prüfpunkten 1 bis 5

1. **Zeilen A bis S und Vorrang:** bis auf CB1, CB2, CB3, CB4 richtig (siehe Gesamteindruck). Alle Fragen des Auftrags einzeln: Neustart-Entscheidung vor dem Warten: ja;
   `neustart_uid` bleibt nicht verloren (`test_neustart_zuordnung_kommt_waehrend_der_tobie_liegt_wartet_daten`); `selbststart_erlaubt` vor jedem Start: Aufgelegt, D, S1, S5, S9, S11,
   S15 ja; **nicht** im Lernwarten-Ende (CB1) und im Standardweg von `KonfigGeladen` (CB2); `ZielHolen(laeuft)` im Stillsein ja (S5/S6); `BibliothekGeladen(Warten)` ja, nur Warten ist ohne
   `kein_selbststart` erreichbar. Hauptknopf löscht `kein_selbststart`: nur im Stillsein (CB5). `still_angesagt` bleibt bei „wie Auflegen“: ja. Ton `holen` beim Start aus `aus_still`:
   ja (CB8 für K3). K3 nie Stillsein auch ohne Selbststart: ja (A10a, W10, S10, S11, Test vorhanden). W1-S4 unverändert und nie Stillsein: ja. Netz-Bezug, 2-Minuten-Frist nur bei
   `nur_lesezeichen`, `wartet_daten` im Takt vor den Frühausgängen, Zweige vor `_konfig_figur`: ja.
2. **Tote Zustände:** Ohne Abheben bleibt nur `wartet_daten` ohne Konfiguration (D3, so entworfen) und Stillsein (Hauptknopf wiederholt). Sonst kein Hänger gefunden;
   die Fristen (Antwortfrist, 2 min, Netz) enden alle. Spielen ohne Tastendruck trotz falschem `selbststart_erlaubt`: CB1, CB2, CB3.
3. **Übrige Module:** `events.py` (`TonSpielen` mit `gesperrt`/`fehlt`, `ZustandMelden.still*`), `status.py` (`still` als Objekt, `folge` `null` bei Ziel `serie`, nur bei `fehlt` mit
   Serie), `core.py` (`_TOENE_UNTER_STUMM` mit `gesperrt`/`fehlt`), `led.py` (Ring `still` hinter „stumm“, vor Pause, nach Lernmodus und `laedt`, auch im Leerlauf mit liegendem
   Tobie), `library.py` (`ueberraschung` wird wie `normal` gelesen), `auswahl.py` (`immer` wird wie `tobie` gelesen; `rang` verschiebt sich nur relativ), `selftest.py` (`medien` nur „lesbar“),
   `cli.py`, `ha.py` (alle Serien), `sync.py` (`immer_passt_nicht` weg): keine Fehler und keine Regression gefunden. Hinweis zu `auswahl.py:195`: Beim Lesen wird `immer` zu `tobie`
   umgeschrieben; schreibt `AuswahlSpeicher` die Liste zurück, steht danach `tobie` im Stand. Das ist so gemeint, sollte aber in `docs/designs/auswahl-je-box.md` stehen.
4. **Tests:** siehe CB9.
5. **Reste:** `grep -rn -i "berraschung\|überraschung" box/src` zeigt außer P7 (`library.py`, `events.py`) nur Kommentare und Docstrings „Ohne Überraschung“; Ausnahme CB10 (`session.py:890`).

## Schlussbericht

Anzahl: hoch 1, mittel 3, niedrig 6 (CB1 bis CB10; CB5 bis CB10 niedrig).
- CB1 (hoch): `_lern_warten_ende` ruft `_auflegen` ohne `entschieden=True`, `kein_selbststart` geht verloren, Start nach Neustart/Strom ohne Tastendruck.
- CB2 (mittel): `_konfig_figur` Standardweg startet einen liegenden Tobie bei geänderter Zuordnung trotz `kein_selbststart` oder Lernmodus.
- CB3 (mittel): `_entscheiden` nach D1/D2/D4 ignoriert den Lernmodus, Start (oder Ansage statt Lernwarten) ohne Tastendruck.
- CB4 (mittel): Hauptknopf im Stillsein `fehlt` sagt „fehlt“ und bleibt im Stillsein, obwohl das Ziel schon geholt wird.
