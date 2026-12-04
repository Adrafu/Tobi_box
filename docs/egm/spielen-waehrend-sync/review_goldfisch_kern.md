# W1 Spielen während des Syncs: Goldfisch-Review, Schwerpunkt Kern

Prüfer: Goldfisch (frischer Agent, kein Gesprächsverlauf) · Stand 04.12. · geprüft: `design_draft.md` Rev. 1 gegen `concepts_brief.md`,
`fakten.md`, `box/src/tobibox/` (`session.py`, `pointer.py`, `library.py`, `events.py`, `core.py`, `led.py`, `idle.py`, `sounds.py`),
`docs/protocol/core-interface.md`, `docs/designs/box-software.md`, `docs/data-model.md`.
Schwerpunkt: Abschnitte 2, 3, 4, 7, 8, 10, 11. Nichts am Entwurf geändert.

Schwere: **blockierend** (so nicht baubar oder widerspricht dem Vertrag), **wichtig** (Kind erlebt Fehler oder Lücke im Design), **klein**.

## Kurzantwort auf S1 bis S8

| | Erfüllt? | Anmerkung |
|---|---|---|
| S1 Ziel zuerst, ab Lesezeichen | ja, mit Abstrichen | Bei Ordner-Folgen wartet das Kind auf den **ganzen** Ordner (E1), nicht auf „diese eine Datei“ (K13). |
| S2 Warten mit Anzeige | teilweise | Ton und Ring kommen schon vor der Antwort „Holen geht“ (K5). |
| S3 Umschalten im Rückfall | teilweise | Zustände `beendet`, `gehalten`, `pausiert` fehlen; „Ruhe“ ungeklärt (K9, K10). Widerspricht dem heutigen Vertragstext (K8). |
| S4 Pause, weiter wenn da | teilweise | Ohne Frist, kann hängen (K7); Reihenfolge der Folgen nicht berechenbar (K2); Race mit `fertig` (K4). |
| S5 sofort Überraschung / 2 Minuten | teilweise | „Sofort“ ist nicht baubar, weil `app` die Ablehnung durch `idle` nie sieht (K1). |
| S6 Akku über 10 % | ja | Der Weg über `idle` fehlt im Paketplan (K1). |
| S7 Ton, dann Ring | ja, mit Abstrichen | Ring-Helligkeit in Ruhezeiten fehlt (K17). |
| S8 HA unverändert | ja | `sitzung` bleibt `pausiert`; stimmt mit `mqtt-v1.md` überein. |

## Befunde

### K1 · blockierend · `ZielHolen` „genau eins je `SyncBedarf`“ ist nicht baubar; `idle` fehlt im Entwurf

- **Stelle:** Abschnitt 4 Schritt 3, 5.1 (Lauf aktiv), 6.1, 10, 13.
- **Beleg:** `events.py:528-535` (`SyncBedarf` ist `InternesEreignis`, „verlässt den Kern nie“); `core-interface.md:350, 419`;
  `idle.py:240-260`: `idle` lehnt ab bei `herunterfahren`, `update`, `laeuft_schon` (Zeile 249-250), `zu_frueh` (60 s, Zeile 251-252), `regel` (Zeile 255-257)
  und gibt dann **nur Protokoll** aus. `app` sieht nur ein fertiges `SyncStarten`.
- **Problem:** (a) Wird `ziel_fehlt` von `idle` abgelehnt, erfährt `app` nichts und kann kein `ZielHolen(geht_nicht)` senden. Die Sitzung wartet dann 5 s und spielt erst
  dann die Überraschung. Gerade der häufige Fall (kein Netz, Hotspot mit Regel, Sperre 60 s) bricht „sofort“. (b) Läuft schon ein Hauptlauf (genau der Fall W1), antwortet
  `idle` mit `laeuft_schon`. Der Abbruch aus 5.1 wird also nie ausgelöst. (c) Die 60-s-Sperre `ZIEL_FEHLT_SPERRE_S` blockiert ein zweites Auflegen
  (anderer oder gleicher Tobie) innerhalb einer Minute. (d) S6 braucht `sync_erlaubt(nur_ziel=True)` in `idle._sync_bedarf` (Zeile 254); `idle.py` steht in keinem Arbeitspaket
  und nicht in der Vertragsliste (Abschnitt 10: `core-interface.md` 5.2, Zeile `idle`).
- **Vorschlag:** `idle` entscheidet für `ziel_fehlt` mit Ziel neu: Bei „nein“ gibt `idle` sofort ein internes Ereignis an `session` aus
  (`ZielAntwort(geht_nicht, grund)`), bei „ja“ ein `SyncStarten("ziel_fehlt")` mit Ziel. `laeuft_schon` und `zu_frueh` gelten für ein Ziel nicht (stattdessen: Lauf wird
  abgebrochen und mit Ziel neu gestartet; Sperre je Ziel statt je Box). `app` meldet `laeuft` und spätere Fehler wie im Entwurf. `idle.py` und `core-interface.md` 5.2
  in W1-2 aufnehmen. Alternativ: `app` bekommt `SyncBedarf` als Befehl (das ändert den Vertrag stärker; nicht empfohlen).

### K2 · blockierend · Reihenfolge der Folgen ist nicht berechenbar; „natürliche Reihenfolge“ widerspricht dem Vertrag

- **Stelle:** 3 E4, 5.2 (Z2 bis Z4), 7.1 (`Serie.fehlend`), 7.2 (letzter Absatz).
- **Beleg:** `library.py:3-4` und `data-model.md` Abschnitt 5, Zeile 681 und 705: „Die Liste `folgen` ist maßgeblich“ (natürliche Sortierung nur ohne `serie.json`).
  `library.py:283-296`: `fehlend` ist eine Liste von Namen, ohne Platz in der Reihenfolge.
- **Problem:** Der Entwurf schreibt zweimal „natürliche Reihenfolge“ (5.2, 7.2). Das ist falsch, sobald `serie.json` eine andere Reihenfolge hat (Einzeltitel, Umsortierung
  in HA). `Serie.folgen` (nur Vorhandene) plus `Serie.fehlend` (nur Fehlende) kann man nicht zu **einer** Reihenfolge verschmelzen. Damit sind „nächste Folge nach dem
  Lesezeichen“ (Z2 bis Z4, S4, Weiter) und „Folge 1“ (ohne Lesezeichen, wenn Folge 1 fehlt, aber Folge 2 da ist) nicht definiert.
  Ohne `serie.json` (Ordner-Serie, `library.py:262-278`) gibt es gar keine Soll-Liste, die Box kann also nichts als „fehlend“ erkennen.
- **Vorschlag:** `Serie.soll: tuple[str, ...]` = alle Folgen laut `serie.json` in dieser Reihenfolge (ohne gewollt Weggelassene, B4); `fehlend` wird daraus abgeleitet
  (`soll` minus `folgen`). Z2 bis Z4 und `naechste_folge` benutzen `soll`. Für Ordner ohne `serie.json`: Z0-Liste in natürlicher Sortierung, und der Entwurf sagt ausdrücklich,
  dass S4 dort nicht gilt (oder Z0 liefert die Soll-Liste an die Bibliothek).

### K3 · wichtig · „Serie da, Lesezeichen-Folge fehlt“ landet im Rückfall auf der Überraschung (Rückschritt)

- **Stelle:** 7.2 Zeile 157 und letzter Absatz „Lesezeichen-Folge fehlt, Serie da“.
- **Beleg:** `session.py:330-331` und `box-software.md:1681-1685`: heute spielt die Box still die nächste vorhandene Folge der **eigenen Serie**.
- **Problem:** Gibt es die Folge nie (auf dem NAS gelöscht oder umbenannt, `serie.json` noch alt), endet das Warten nach `geht_nicht` oder 120 s in der Überraschung. Heute hört das
  Kind seine Serie. Kommt die Folge später, springt S3 mitten aus Folge 6 zurück auf Folge 5. Das ist für ein Kind falsch.
- **Vorschlag:** Der Rückfall hängt vom Fall ab: Serie fehlt oder Folgen-Ziel fehlt → Überraschung (wie im Entwurf). **Serie da, nur die Lesezeichen-Folge fehlt** → Rückfall ist das heutige Verhalten
  (nächste vorhandene Folge der Serie), kein S3. Das macht auch den Schluss einfacher: Die Überraschung ist nur für „Serie oder Folge ganz unbekannt“ da.

### K4 · wichtig · Reihenfolge `BibliothekGeladen` / `ZielHolen(fertig)`: Race

- **Stelle:** 5.2 (letzter Aufzählungspunkt), 5.5, 6.2, 7.2 Zeilen 162-164.
- **Beleg:** `fakten.md` 3.2 (Neuladen dauert etwa 1 s, läuft im Thread); Entwurf 6.2.
- **Problem:** `Sync` meldet „Schritt fertig“ und `ZielHolen(fertig)`; `app` lädt die Bibliothek danach in einem Thread. Kommt `fertig` **vor** dem `BibliothekGeladen`, endet
  S4 in `beendet` („Folge fehlt weiter“), und eine Sekunde später ist die Folge doch da, aber nichts spielt. Beim ersten Warten genauso: Rückfall, dann S3 mit Ton `holen`.
  Dasselbe bei `geht_nicht` nach einem Teilerfolg.
- **Vorschlag:** In 6.2 festschreiben: `app` sendet `ZielHolen(fertig | geht_nicht)` **erst nach** dem letzten `BibliothekGeladen` dieses Laufs (gleiche Warteschlange, feste Reihenfolge).
  Zusätzlich im Kern: bei `fertig` / `geht_nicht` zuerst prüfen, ob die Folge inzwischen in `folgen` steht. Test: beide Reihenfolgen.

### K5 · wichtig · Ton `holen` und Ring kommen vor der Antwort „Holen geht“

- **Stelle:** 3 E7 und S7, 4 Schritt 2, 7.2 Zeile 155, 8.
- **Beleg:** `core.py` `_konflikte` und `_RANG` (Ton Rang 6); Entwurf 4 Schritt 2 gegen Schritt 3.
- **Problem:** Die Sitzung spielt `holen` und zeigt den Ring „lädt“ beim Auflegen und wartet erst dann auf die Antwort. Ist Holen nicht möglich (kein Netz, Hotspot unter 10 %, nicht in der
  Auswahl, `weggelassen`), hört das Kind „holen“ und gleich danach die Überraschung. Das widerspricht S5 („sofort Überraschung“) und lügt das Kind an. Auf Hotspot und offline ist das
  der Alltag, nicht der Randfall.
- **Vorschlag:** Ton und Ring erst bei `ZielHolen(laeuft)`. Die 5 s bleiben als Netz, aber ohne Ton und Ring. (Antwort kommt normal in unter einer Sekunde.) S7 bleibt erfüllt:
  Ton beim Beginn des echten Wartens.

### K6 · wichtig · `ziel_holen_laeuft: set` wird alt; kurz abheben und wieder auflegen

- **Stelle:** 7.1, 7.2 Zeilen 155-156, 5.1 „Entprellung (P2)“.
- **Beleg:** `session.py:622-635` (`_abgehoben` löscht Warte-Felder); `idle.py:249-252` (zweites `SyncBedarf` wird ignoriert, siehe K1).
- **Problem:** (a) Tobie A abheben, nach 2 s wieder auflegen: `PLACED` startet ein neues Warten mit 5 s Antwortfrist. `idle` ignoriert das zweite `SyncBedarf` (Sperre oder läuft schon), also
  kommt keine Antwort, und nach 5 s spielt die Überraschung, obwohl die Ziel-Phase seit Sekunden läuft und gleich fertig ist. Der Entwurf nennt das nur als „kein Abbruch“ (5.1), nicht für die Sitzung.
  (b) Wird Tobie B aufgelegt, bricht die Ziel-Phase von A ab (E2). Es kommt weder `fertig` noch `geht_nicht` für A, A bleibt für immer im `set`. Legt das Kind A später wieder auf,
  wartet die Sitzung 120 s auf ein Holen, das nicht läuft. (c) Der Ton `holen` käme bei jedem Auflegen neu (Kleinkinder legen oft auf und ab).
- **Vorschlag:** Statt `set` ein einzelnes Feld `holen: (ziel, "laeuft") | None` (es gibt nur eine Ziel-Phase). `app` sendet beim Abbruch für ein anderes Ziel `ZielHolen(ersetzt)` für das alte.
  Beim `PLACED` prüft die Sitzung zuerst `holen`: gleiches Ziel und „läuft“ → sofort Warten mit 120 s (ab diesem Auflegen), ohne neue Antwortfrist. Wie beim Lernwarten
  (`session.py:578-580`) gilt derselbe Tobie mit neuer Vorgangs-ID als Fortsetzung. Ton `holen` höchstens alle 10 s.

### K7 · wichtig · S4 „ohne Frist“ kann ewig hängen

- **Stelle:** 7.2 Zeilen 162 bis 164.
- **Beleg:** Entwurf 5.5 nennt nur Fehler **der Ziel-Phase**; `session.py` bekommt `SyncAbgebrochen` nicht (`fakten.md` 0 Punkt 4).
- **Problem:** Das Warten am Folgenende hat keine Frist. Es endet nur durch `fertig`, `geht_nicht`, Folge da oder Abheben. Beim Abbruch der Ziel-Phase aus anderen Gründen
  (Dienst-Ende, Akku-Tiefstand, Netz weg mitten im Lauf, Abbruch für ein anderes Ziel, `SyncAbgebrochen("regel")`, App-Neustart des Laufs) ist nicht gesichert, dass ein `ZielHolen` kommt.
  Das Kind sitzt dann vor einer leuchtenden Box, die nie weitermacht (und `idle` hält sie wach).
- **Vorschlag:** (1) Jeder Abbruchgrund, jeder Fall von „Lauf endet“ wird in `app` auf genau ein `ZielHolen(geht_nicht | fertig | ersetzt)` abgebildet (Tabelle in 5.5). (2) Zusätzlich eine
  Sicherheitsfrist im Kern: z. B. 120 s ohne neues `BibliothekGeladen` mit Fortschritt (ohne neue Folge in `folgen`) beendet das Warten wie `geht_nicht`. Dann hängt nichts ewig.

### K8 · wichtig · Vertragstexte, die S3 direkt widersprechen, fehlen in Abschnitt 10

- **Stelle:** 10.
- **Beleg:** `core-interface.md:670-672`: „Kommt die Serie später (`BibliothekGeladen`), gilt die Zuordnung beim **nächsten Auflegen**; die laufende Überraschungs-Serie wird dadurch nicht gewechselt.“
  `box-software.md` Tabelle Wiedergabe-Sitzung, Zeile „`PLACED` … fehlende Serie oder Folge“ (um Zeile 1480) und Absatz „Zeiger auf eine fehlende Folge“ (`:1681-1692`: „kommt die Folge später,
  gilt die Zuordnung beim nächsten Auflegen“). Auch `core-interface.md` Abschnitt 9 (Fälle) und `box-software.md` Zeile `leer, pausiert | PLACED … stumm`.
- **Problem:** Die Liste nennt „Zeigerregel 6.3“ und „Sitzungstabelle (9)“, aber nicht diesen Satz. Er steht in zwei Dokumenten und sagt das Gegenteil von S3.
  Ein Bauauftrag nach dem Entwurf lässt ihn stehen.
- **Vorschlag:** In Abschnitt 10 diese drei Stellen ausdrücklich nennen und den neuen Wortlaut vorgeben. Die Zeile „Kein `Melden`“ bleibt (der Tobie ist zugeordnet).

### K9 · wichtig · S3 (Rückfall → Umschalten): Zustände, Folgenende, „pausiert“

- **Stelle:** 7.2 Zeile 161, 3 S3.
- **Beleg:** `session.py:711-736` (`_folge_zu_ende`: `beendet`/`gehalten`); `session.py:976-1012` (`_konfig_figur` startet in `pausiert` und `beendet`, nicht in `gehalten`);
  `box-software.md` „`gehalten` | stumm endet: Wiedergabe startet nicht von selbst“.
- **Problem:** (a) Die Zeile nennt `spielt` und `pausiert`, aber nicht `beendet`. „Überraschung läuft und das Ziel kommt genau am Folgenende“: Kommt `BibliothekGeladen` **nach** `FolgeZuEnde`,
  steht die Sitzung in `beendet`. Ohne Zeile bleibt es dort, und das Kind drückt „Hauptknopf“ und bekommt die nächste Überraschung, obwohl sein Hörspiel da ist. Kommt `BibliothekGeladen`
  **vor** dem `FolgeZuEnde`, wechselt die Sitzung mit `gen+1`; ein spätes `FolgeZuEnde` der alten Wiedergabe wird durch `_veraltet` ignoriert (gut, aber nicht getestet im Entwurf).
  (b) `pausiert` mit liegendem Tobie heißt oft: das Kind oder ein Elternteil hat **bewusst** pausiert. Die Box fängt dann von selbst an zu spielen. Das ist neu, in S3 nicht gesagt
  („solange der Tobie liegt“ meint den Rückfall, nicht die Pause). (c) Wie erkennt die Sitzung „Rückfall“? Ein eigenes Feld `rueckfall_fuer` muss an vielen Stellen gelöscht werden (K12).
- **Vorschlag:** S3 gilt in `spielt` und `beendet` (mit Ton `holen`). In `pausiert` nur, wenn die Pause nicht vom Kind kam (z. B. Hauptknopf): dort stattdessen **still** das Ziel tauschen,
  damit der nächste Hauptknopf das richtige Hörspiel spielt (Tobias entscheiden). Test: beide Reihenfolgen am Folgenende. **Einfacher:** das Feld `rueckfall_fuer` weglassen.
  Rückfall ist ableitbar: Tobie liegt, `Zuordnung` zeigt auf Serie X, `z.serie_id` ist die Überraschung. Die Prüfung ist fast die von `_konfig_figur` (`fakten.md` 4.4); gemeinsam benutzen.

### K10 · wichtig · Ruhezeit „stumm“ und Warten, S3, S4

- **Stelle:** 3 E6, 7.2 (Zeilen 161, 163, 165), 12 R7.
- **Beleg:** `session.py:1028-1045` (`_stumm_beginnt` nur für `spielt`; `_stumm_endet` macht `gehalten` zu `pausiert`); `box-software.md` „stumm endet: Wiedergabe startet nicht von selbst“.
- **Problem:** E6 regelt nur „Auflegen unter stumm“. Offen: (a) „stumm“ beginnt **während** Warten (S4 hat keine Frist): `_stumm_beginnt` tut für `pausiert` nichts, kommt dann die Folge,
  spielt die Box mitten in der Ruhezeit los. (b) S3 unter „stumm“: in `_konfig_figur` nur Hinweiston. Der Entwurf sagt nichts. (c) Ton `holen` ist nicht in `_TOENE_UNTER_STUMM`
  (`core.py:43`); schlüpft er bei einem Fehler durch, wird er unter „stumm“ nicht zu `hinweis`. (d) „leiser“ und Gute Nacht: Ton folgt der Grenze (J), aber der Ring (K17).
- **Vorschlag:** Regel: Während „stumm“ startet die Sitzung **nie** von selbst. `StummBeginnt` im Warten endet das Warten (Zustand `gehalten`, Hinweiston wie beim Auflegen unter „stumm“);
  S3 unter „stumm“: nur Hinweiston, kein Umschalten. Ton `holen` in `_TOENE_UNTER_STUMM` aufnehmen (sicher ist sicher). Tests für alle drei.

### K11 · wichtig · `naechste_folge`, Restregel und Vor/Weiter kennen `soll` nicht

- **Stelle:** 7.2 (Absatz „Zeiger bei fehlender nächster Folge“), 11.
- **Beleg:** `pointer.py:122-131` (`springe`, `naechste_folge` zyklisch über `folgen`); Aufrufer `session.py:222` (`_rest_regel`), `731` (`_folge_zu_ende`), `757` (`_player_fehler`),
  `pointer.py:144-155` (`weiter`, `_springen`).
- **Problem:** Der Entwurf ändert `naechste_folge` für das Folgenende, aber nicht die anderen Aufrufer.
  (a) **Restregel (Entscheidung I)** und **Lesezeichen-Ablauf (N)** laufen in `_start`. Nach S1 liegt nur die Lesezeichen-Folge 3 da, ihr Rest ist unter 15 s: `_rest_regel` sagt „nächste Folge
  von vorn“, `naechste_folge` ergibt bei einer Folge in `folgen` wieder Folge 3. Das Kind hört die Folge 3 noch einmal. (b) **Vor** (`weiter`) am letzten Track von Folge 1,
  Folge 2 fehlt: `springe` springt zyklisch auf Folge 1. Das Kind drückt „Vor“ und hört dieselbe Folge. (c) `_player_fehler` ähnlich.
- **Vorschlag:** Alle Aufrufer über eine Funktion mit `soll`: ist die nächste Folge in `fehlend` und `holen` läuft, gilt S4 (Ton `holen`, Pause, Warten), sonst wie heute. In `_start`
  (Warten → Abspielen) muss die Restregel erneut geprüft werden, und ihr Ergebnis kann wieder „Warten“ sein. Tests für Vor, Restregel, Fehler.

### K12 · wichtig · Warte-Felder und Reihenfolge in `_auflegen`, `_takt`, `KonfigGeladen`, Aktionskarte

- **Stelle:** 7.1, 7.2.
- **Beleg:** `session.py:373-480` (`_auflegen`: Reihenfolge Lernen → Strom-Start → Aktion → stumm/Neustart → Start), `299-301` (`_ruhe`), `622-635` (`_abgehoben`),
  `976-1012` (`_konfig_figur`), `1077-1110` (`_takt`: `if z.modus != "spielt": return`), `568-580`.
- **Problem:** Die Tabelle zeigt Zeilen, nicht die Stellen im Code. Folgen sind: (a) Wechsel auf einen anderen Tobie oder eine Aktionskarte (`_auflegen` Zeile 410 gibt vorher zurück)
  ließen `medien_*` stehen, wenn sie nicht am **Anfang** von `_auflegen` gelöscht werden. (b) Das Warten muss **nach** den Zweigen Lernen, Strom-Start (HW8), Dienst-Neustart, stumm
  und Aktion kommen (Tobie, der beim Start liegt, soll nicht warten, Entscheidung G); sonst ändert sich das Verhalten dort. (c) `_takt` hat `return` für alles außer `spielt`; das Warten braucht
  einen Zweig davor. (d) Legt HA während des Wartens eine **andere** Zuordnung fest, tut `_konfig_figur` nichts (Zeile 996: Serie fehlt → `return`); das Warten läuft für das alte Ziel weiter.
  (e) Bei jedem Start (`_start`) und `_abgehoben` müssen `medien_*` und Rückfall-Zustand gelöscht werden. `_ruhe` löscht sie nicht, `_pausiere` ruft `_ruhe`: Ein Hauptknopf-Pausieren im
  Rückfall darf `rueckfall_fuer` **nicht** löschen.
- **Vorschlag:** In 7.2 einen Absatz „Wo im Code“: Felder am Anfang von `_auflegen` und in `_abgehoben` löschen; Warten nach Zeile 446-470 prüfen; `_takt`-Zweig vor `modus != spielt`;
  `KonfigGeladen` im Warten: anderes Ziel → `_auflegen` neu. Mit K9 (kein Feld `rueckfall_fuer`) entfällt (e) zur Hälfte.

### K13 · wichtig · Ziel gar nicht auf dem NAS, und Z0/Z1 ohne `serie.json`

- **Stelle:** 5.2 Z0/Z1, 5.5.
- **Beleg:** `fakten.md` 2.2 (Name der Lesezeichen-Folge steht im Zeiger, nicht auf dem NAS bestätigt); Entwurf 5.2 „Fehlt kein Lesezeichen: Folge 1“.
- **Problem:** Steht das Ziel in der Zuordnung, gibt es aber auf dem NAS keinen Ordner (Tobie nie bestückt, Serie gelöscht, Folge umbenannt), listet Z0 nichts. Der Entwurf sagt nicht, was
  dann passiert. Ohne Antwort wartet das Kind 120 s auf nichts. Auch: Lesezeichen-Folge steht nicht mehr in der NAS-Liste: Welche Folge wird geholt?
- **Vorschlag:** Z0 liefert `ZielHolen(geht_nicht, "nicht_auf_nas")`, wenn der Ordner oder die Folge fehlt. Ist nur die Lesezeichen-Folge weg, nimmt Z1 die erste Folge des `serie.json`
  (wie `zeiger_folge_fehlt`, nur im Soll). Eigener Test.

### K14 · wichtig · E1 weicht von S1 ab (ganzer Ordner statt „eine Datei“): Tobias entscheiden

- **Stelle:** 3 E1, 5.3, 12 R2.
- **Beleg:** `concepts_brief.md` S1 „spielt, sobald diese eine Datei ganz da ist“; P1 (PL-Annahme, „im Review prüfen“); `fakten.md` 4.5.
- **Problem:** E1 begründet sauber, ändert aber, worauf das Kind wartet. Ein Hörbuch als Ordner mit vielen Tracks kann hunderte MB haben. Über das Relais bleiben 120 s oft zu kurz: Das Kind
  erlebt immer Überraschung, dann S3 irgendwo mitten drin. Das ist ein Kompromiss, den Tobias entscheiden soll, nicht die Projektleitung.
- **Vorschlag:** Im Resolve ausdrücklich als Entscheidung von Tobias führen. Dazu eine Messung: Größe typischer Ordner-Folgen. Alternativen: Frist nach Größe (z. B. 120 s plus Zeit nach
  `--list-only`-Größe), oder Ordner-Folgen im ersten Wurf als „kein Warten“ (nur Rückfall + S3).

### K15 · klein · „ohne Frist“ lässt sich mit `medien_wartet_bis: float | None` nicht ausdrücken

- **Stelle:** 7.1, 7.2 Zeile 163.
- **Beleg:** `session.py:122` (`lern_wartet_bis`: `None` heißt „wir warten nicht“).
- **Problem:** Bei S4 gibt es das Warten, aber kein Fristende. `None` hieße „wartet nicht“. `ZustandMelden.wartet_medien` und der Ring brauchen einen eindeutigen Wert.
- **Vorschlag:** `medien_ziel` (nicht `None`) bedeutet Warten; `medien_wartet_bis` ist nur die Frist (`None` = ohne). `wartet_medien = medien_ziel is not None`, Funktion in `session.py`
  wie `kennzeichen`, aufgerufen von `core._zusammenfassung`.

### K16 · klein · `bibliothek_da` und leere Ordner (`folge_leer`)

- **Stelle:** 7.2 Zeile 155, 7.1 (`fehlend`).
- **Beleg:** `session.py:~421` (SyncBedarf nur wenn `z.bibliothek_da`); `library.py:~260-280` (leerer Folgen-Ordner: `folge_leer`, weder in `folgen` noch in `fehlend`).
- **Problem:** (a) Das Warten darf nur bei `bibliothek_da` anfangen (vorher sieht jedes Ziel „fehlend“ aus); der Entwurf sagt es nicht. (b) rsync legt den Folgen-Ordner früh an. Wird die Bibliothek
  währenddessen aus anderem Grund neu gelesen, ist die Folge weder `folgen` noch `fehlend` und ein **neues** Auflegen dazwischen sähe „Ziel fehlt nicht“.
- **Vorschlag:** (a) im Entwurf festhalten. (b) `folge_leer` als `fehlend` zählen (vier Zeilen in `library.py`) oder `soll` aus K2 benutzen.

### K17 · klein · Ring „lädt“: Helligkeit in Ruhezeiten, Dauer, `leerlauf`

- **Stelle:** 8.
- **Beleg:** `led.py:~410-440` (`akku_helligkeit`, `laden_helligkeit`: 5 % in „leiser“, 3 % in „stumm“); `_zustand_ohne_laden` (`led.py:~520-568`): `leerlauf` mit liegendem Tobie zeigt die Pause.
- **Problem:** „Blau 12 bis 25 %“ gilt immer, auch nachts in „leiser“ oder bei Gute Nacht. S4 hat keine Frist, ein blauer Ring im Kinderzimmer kann lange leuchten.
  Auch: Die Box ist während des Wartens in `idle`-Zustand `leerlauf` (es spielt nichts, `idle.py:150-153`); der Ring-Zweig muss auch dann „lädt“ zeigen (nach der Zeile mit `figur_liegt`).
- **Vorschlag:** In „leiser“ und bei Gute Nacht wie `LADEN_HELL_RUHE`/`AKKU_HELL_LEISER` dämpfen; Test mit `strom="leerlauf"`. CUJ 18 ergänzen.

### K18 · klein · Tasten im Warten, besonders S4

- **Stelle:** 3 E6, 7.2 Zeilen 160, 162.
- **Beleg:** `session.py:~812-870` (`beendet` + Zurück spielt die eben beendete Folge; Quelle `z.ende`); Entwurf Zeile 162 setzt `pausiert` und `_ruhe(ende=None)`.
- **Problem:** Im S4-Warten gehen Hauptknopf, Vor, Zurück ins Leere, ohne Rückmeldung. Zurück (die eben gehörte Folge noch einmal) war vorher möglich und fällt weg, weil `ende` weg ist.
  Das Kind drückt wiederholt, nichts passiert.
- **Vorschlag:** S4 bleibt im Zustand `beendet` mit Warten-Feld; Zurück bleibt möglich. Hauptknopf kurz im Warten: entweder Hinweiston oder „Überraschung jetzt“ (Kind will nicht warten);
  Tobias entscheiden. Test.

### K19 · klein · Neustart der Box und des Dienstes während des Wartens

- **Stelle:** nicht im Entwurf.
- **Beleg:** `session.py:386-392` (Dienst-Neustart: Tobie startet nicht von selbst), `_start_entscheiden` (HW8).
- **Problem:** Warten und Ziel-Phase überleben keinen Neustart. Nach dem Neustart liegt der Tobie, nichts spielt, nichts holt.
- **Vorschlag:** Ein Satz: Warten wird nicht gespeichert, Entscheidung G gilt, Kind hebt ab und legt auf (dann neues `SyncBedarf`). Zeiger ist durch S4 schon gespeichert. Test: Neustart im Warten.

### K20 · klein · Entprellung A → B → A

- **Stelle:** 5.1.
- **Problem:** Jedes neue Ziel bricht die laufende Ziel-Phase ab und startet neu (E2). Wechselt das Kind schnell A, B, A, gibt es drei Abbrüche, drei Z0-Listen über das Relais,
  und B wird nie fertig (es wurde ersetzt). Nur „derselbe Tobie“ ist entprellt.
- **Vorschlag:** Mindestens 5 s Ruhe, bevor ein **anderes** Ziel eine laufende Ziel-Phase abbricht, ersetzte Ziele in eine kleine Warteschlange (Hauptteil holt sie), und `ZielHolen(ersetzt)` (siehe K6).

### K21 · klein · `Zeiger.index` zeigt in `soll`, nicht in `folgen`

- **Stelle:** 7.2 Zeile 162.
- **Beleg:** `data-model.md:550` (`index` = „Nummer der Folge in der Reihenfolge der Serie“); `pointer.py:72-80`.
- **Problem:** Der Zeiger wird auf eine Folge gespeichert, die nicht in `folgen` steht; Index = Platz in `soll` (K2). Wird derselbe Zeiger später mit teilweise vorhandenen Folgen gespeichert,
  stimmt der Hinweis nicht mit der vollständigen Serie überein (nur bei fehlender Datei wirksam).
- **Vorschlag:** Index immer aus `soll`; Test mit Teil-Serie.

### K22 · klein · Ziel-Phase unter „stumm“

- **Stelle:** 7.2 Zeile 165.
- **Problem:** Unter „stumm“ wartet niemand, aber „zusätzlich `SyncBedarf`“ löst die volle Ziel-Phase aus: Abbruch eines laufenden Hauptlaufs (E2) und Hotspot-Regel bis 10 % (S6) für ein Hörspiel,
  das nachts niemand hören will.
- **Vorschlag:** Unter „stumm“ `SyncBedarf` ohne Ziel-Vorrang (normaler Weg wie heute). Das hält auch die Akku-Folge von S6 klein.

## Geprüft, ohne Befund

- **Reinheit des Kerns:** Der Entwurf bleibt rein (Fristen auf `jetzt.mono`, keine Konfiguration im Kern, `warnung_prozent` kommt von `app`; Weg dorthin in 5.4 nur angedeutet).
  Ton, `ZielHolen`, `ZustandMelden.wartet_medien` sind Daten. `takt`-Tests wie bei `lern_wartet_bis` gehen.
- **Schreibbudget Zeiger:** S4 speichert beim Folgenende (wie heute), der Start von Folge 2 ist „unverändert“ (`pointer.unveraendert`), also keine zweite Schreibung. S3 speichert den
  Zeiger der Überraschung mit `figurwechsel`, wie `_konfig_figur`. Pro Auflegen höchstens eine zusätzliche Schreibung.
- **Gute Nacht, Hauptknopf lang, Abnehmen:** `_abgehoben` (Zeile 622) beendet das Warten, Hauptknopf lang gehört `idle`, Gute Nacht wirkt nur während `spielt`. Kein neuer Konflikt, sobald K12 umgesetzt ist.
- **Zeigerregel „nie zurück auf Folge 1“:** nur mit `soll` (K2) und in allen Aufrufern (K11) einhaltbar.

## Zusammenfassung

22 Befunde: **blockierend 2** (K1, K2), **wichtig 12** (K3 bis K14), **klein 8** (K15 bis K22).

Die wichtigsten drei:

1. **K1:** `SyncBedarf` ist ein internes Ereignis, `idle` lehnt ab und `app` hört nie davon. „Genau ein `ZielHolen` je Bedarf“ und „sofort Überraschung“ (S5) sind so nicht baubar;
   `idle.py` (Sperren `laeuft_schon`, `zu_frueh`, Regel für S6) gehört in den Entwurf und in die Pakete.
2. **K2:** Die Reihenfolge der Folgen ist nicht definiert („natürliche Reihenfolge“ widerspricht `serie.json` als maßgeblich). Es braucht eine Soll-Liste (`Serie.soll`) in der Reihenfolge von `serie.json`;
   sonst funktionieren S4, Z2 bis Z4, Vor und Restregel nicht (K11).
3. **K3 / K5 / K6 zusammen (Kindererlebnis):** Ton und Ring kommen vor der Antwort „Holen geht“ (K5); „Serie da, Folge fehlt“ landet in der Überraschung statt in der eigenen Serie (K3);
   kurz abheben und wieder auflegen führt nach 5 s zur Überraschung, obwohl die Ziel-Phase läuft (K6).
