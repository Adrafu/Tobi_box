# Auswahl je Box: Review Goldfisch Box-Seite

Prüfer: Goldfisch ohne Vorwissen · Gegenstand: `design_draft.md` Rev. 1 (01.12.) und `concepts_brief.md` ·
Schwerpunkt Box (`sync.py`, `syncregel.py`, `library.py`, `session.py`, `idle.py`, `store.py`, `ha.py`, `status.py`,
`app.py`, `events.py`) und Verträge (`data-model.md`, `core-interface.md`, `mqtt-v1.md`).

Die rsync-Aussagen habe ich mit einem echten rsync 3.5.2 an einem kleinen Probebaum geprüft (Ordner mit
`[1]*`, Leerzeichen, `-` am Anfang, Folgen-Ordner, Cover, `._`-Dateien). Die Ergebnisse stehen bei den Befunden.
Es wurde keine Projektdatei geändert.

## Kurzfassung

22 Befunde: 6 hoch, 10 mittel, 6 niedrig. Die Richtung (HA rechnet, Box setzt um, Transport über `config`) trägt.
Die Filterlogik in 5.1 funktioniert so, wie sie dasteht, **nicht**: Reihenfolge und Folgen-Ziele sind falsch.
Das Aufräumen hat keinen Schutz mehr gegen eine gültige, aber falsche Auswahl, und die Platzrechnung ist in sich
widersprüchlich.

---

## Hoch

### GB-1 Reihenfolge der Filterregeln fehlt; Includes vor den Ausschlüssen holen Cover und Systemdateien
- **Stelle:** 5.1 Punkt 2 (Filterregeln), nennt keine Reihenfolge.
- **Beleg:** `sync.py:494-497` setzt `AUSSCHLUESSE`, `NIE_AUF_DIE_BOX` und die Ausnahme für die spielende Datei als
  `--exclude` in die Befehlszeile. rsync wertet **die erste passende Regel**. Probe: `--include=/serieA/***` zuerst,
  danach `--exclude=cover*.jpg --exclude='._*' --exclude='@*'` überträgt `cover.jpg`, `._01.mp3` und `@eaDir_x`.
  Mit den Ausschlüssen zuerst bleiben sie draußen. Ohne Ordnung wird auch die spielende Datei (`sync.py:453-464`)
  nicht mehr geschützt, und der Schutz von `.@__*`, `#recycle` usw. (`sync.py:75-83`) ginge verloren.
- **Vorschlag:** Reihenfolge festschreiben: (1) Ausnahme spielende Datei, (2) `AUSSCHLUESSE`, (3) `NIE_AUF_DIE_BOX`,
  (4) Includes der Auswahl, (5) letzte Regel `--exclude=*`. Ein Test prüft genau diese Reihenfolge in
  `befehl()` (der Aufbau steht dort an einer Stelle).

### GB-2 Folgen-Ziele: `--exclude=/*` hält die anderen Folgen nicht draußen
- **Stelle:** 5.1 Punkt 2 („am Ende `--exclude=/*`“) und P5.
- **Beleg:** `/*` trifft nur Namen auf oberster Ebene. Probe: Ziel `/serieB/`, `/serieB/serie.json`, `/serieB/f1.mp3`
  plus `--exclude=/*` überträgt zusätzlich `f2.mp3` und den ganzen Folgen-Ordner `folgenordner/`. Mit letzter Regel
  `--exclude=*` kommt nur das Gewollte. Folge: Das Folgen-Ziel holt die ganze Serie, P5 und die Platzrechnung stimmen nicht.
- **Vorschlag:** Letzte Regel `--exclude=*` (nach allen Includes). Dann schützt rsync nicht ausgewählte Dateien
  auch vor `--delete` (siehe GB-4 und GB-15).

### GB-3 Aufräumen hat keinen Schutz mehr gegen eine gültige, aber falsche Auswahl
- **Stelle:** P6, P8, 5.1 Punkt 3 und Risiko-Tabelle („nie mehr als die Abgewählten“).
- **Beleg:** Der 20-%-Schutz (`sync.py:120-122`, `:390`) zählt nur rsync-Löschungen. Das Aufräumen läuft außerhalb
  von rsync und hat keine Grenze. „Nie mehr als die Abgewählten“ ist eine Tautologie: Eine Auswahl, die nur die
  Überraschungs-Serie enthält, wählt alles andere ab. P8 deckt nur leer, unbekanntes Format und „keine gültigen
  Einträge“ ab. Gültig, aber falsch kann sein: neue `liste_id` oder frisch angelegter HA-Speicher (keine
  Zuordnungen, keine Häkchen), HA-Bibliothek kurz leer (NAS-Freigabe nicht eingebunden), Altersgrenze versehentlich
  „aus“ gesetzt. Dann löschen beide Boxen fast alles, und die Kinder sind unterwegs ohne Hörspiele.
- **Vorschlag:** Mindestens eine dieser Sicherungen, vorzugsweise zwei:
  (a) Löschgrenze wie bisher: löscht das Aufräumen mehr als X % (z. B. 50 %) der lokalen Bytes oder Einträge,
  bricht es mit `auswahl_loeschung_gross` ab, und HA muss bestätigen (Befehl oder Häkchen „Löschen freigeben“);
  (b) Karenz: Abgewähltes wird erst gelöscht, wenn dieselbe Auswahl in zwei Syncs im Abstand von mindestens z. B. 1 h
  gilt; (c) nach Wechsel der `liste_id` nie löschen, bis die Box eine Auswahl dieser Liste einmal vollständig
  umgesetzt hat. Bei Platzmangel gilt GB-4 (nur so viel löschen wie nötig).

### GB-4 Platzrechnung widerspricht der Reihenfolge; Vorrang ist nicht durchsetzbar
- **Stelle:** 5.1 Punkt 1, Punkt 3 und der Absatz danach; F5; Risiko „Aufräumen nur nach erfolgreichem Holen“.
- **Beleg:** Die Formel rechnet `frei + Summe(Größe der abgewählten Ordner)`, setzt also voraus, dass das Abgewählte
  **vor** dem Holen weg ist. Punkt 3 und der Satz „erst holen, dann aufräumen“ sagen das Gegenteil, F5 stellt es als
  offene Frage. Außerdem: „kleinster Vorrang“ für **abgewählte** Ordner ist undefiniert (sie haben keinen).
  Und ein **weggelassener, aber schon vorhandener** Eintrag bleibt liegen (5.1 Punkt 3, letzter Satz). Kommt ein
  neues Tobie-Ziel dazu und der Platz ist von solchen niedrig eingestuften Altbeständen belegt, passt das
  Tobie-Ziel nicht, obwohl S5 (Tobie vor Neu) das Gegenteil verlangt. Die Platte ist mit 59 GB gegen 94,7 GB
  Bibliothek in dem Betrieb praktisch immer fast voll, dieser Fall ist also der Normalfall.
- **Vorschlag:** Einen Ablauf festlegen: (1) Auswahl prüfen (GB-6), (2) Soll berechnen (genommen/weggelassen),
  (3) **Freigeben** = alles Vorhandene, das nicht zur genommenen Menge gehört (abgewählt **und** weggelassen),
  in fester Reihenfolge löschen (z. B. weggelassene mit niedrigstem Vorrang zuerst, dann abgewählte, jeweils
  größte zuerst), und zwar **nur so viel, wie für das Holen nötig ist**, (4) Holen, (5) Rest aufräumen. Löschen
  vor dem Holen verlangt einen Schutz gegen Abbruch (Netz weg nach dem Löschen: es fehlt dann beides). Darum
  Löschen vor dem Holen nur, wenn das Holen sonst `kein_platz` ergibt, und der Trockenlauf vorher gelaufen und
  erreichbar war. Das Ergebnis in den Text von 5.1 schreiben, F5 schließen.

### GB-5 `auswahl` kann die Grenze von 256 KiB reißen und dann die ganze Konfiguration kippen
- **Stelle:** 4.5 („weit unter der Obergrenze“, 2 000 Einträge, 120 Bytes je Eintrag).
- **Beleg:** `ha.py:56-57` und `:795`: Ist die Nachricht größer als `MAX_KONFIG` (256 KiB), wird sie als
  `schema_ungueltig` abgelehnt, **die ganze Liste** mit den Zuordnungen. Rechnung: 2 000 × 120 B = 240 KB, das sind
  rund 92 % der Grenze, nicht „weit darunter“. Dazu kommen die Zuordnungen (je 100 bis 170 B, mit Namen +70 B,
  `data-model.md` 2) und, falls HA `ensure_ascii` nutzt, Umlaute als `ä` (6 statt 2 Bytes). Die Eintragslänge
  steigt auch mit langen Ordnernamen (bis 255 Bytes). Der Abschnitt nennt auch nicht, was bei mehr als 2 000
  Einträgen passiert (abschneiden? Fehler?).
- **Vorschlag:** (a) Grenze und Verhalten festlegen: HA kürzt am Ende der Reihenfolge (das ist der niedrigste Vorrang)
  und setzt `gekuerzt: true`; (b) HA prüft vor dem Veröffentlichen die Gesamtgröße der Liste und kürzt `auswahl`,
  nie die Zuordnungen; (c) kompakte Schlüssel oder ohne `bytes` bei Einträgen, deren Größe die Box selbst misst
  (GB-8); (d) Test mit 2 000 Einträgen und langen Umlaut-Namen.

### GB-6 Ein Fehler in `auswahl` darf die Konfiguration nicht ablehnen; Prüfregeln fehlen
- **Stelle:** 4.5 (letzter Punkt), 5.3 (`auswahl_ungueltig`), P7, P8.
- **Beleg:** `data-model.md` 2, Regel „Gültigkeit“: Ist irgendein Teil ungültig, wird die **ganze Liste** abgelehnt
  (`store.py:446-462`, `annehmen` `:660-680`). Würde `validiere_konfig` das neue Feld streng prüfen, löste ein
  kaputtes `auswahl` einen Verlust der Zuordnungen aus (Tobies stumm). Der Entwurf will aber einen Sync-Abbruch
  `auswahl_ungueltig`, setzt also lockeres Parsen voraus, sagt das aber nirgends. `_KONFIG_FELDER` (`store.py:632-635`)
  behält das Feld roh; `ev.Konfig` kennt es nicht (siehe GB-13).
- **Vorschlag:** Festschreiben: `validiere_konfig` prüft `auswahl` **nicht**; Parsen und Prüfen macht eine eigene
  Funktion (`parse_auswahl`) im Sync, mit Ergebnis „gültig / ungültig / fehlt“. Prüfregeln für `ordner` nennen:
  nichtleer, kein `/`, kein `\`, nicht `.` oder `..`, kein Steuerzeichen, kein `.`, `@`, `#`, `$`, `_` am Anfang,
  nicht `eingang` (ohne Rücksicht auf Groß/Klein; Quelle: `library.py:174`, `sync.py:88`), höchstens 255 Bytes.
  Ungültige Einträge werden einzeln übersprungen und gemeldet; `auswahl_ungueltig` nur, wenn gar kein gültiger
  Eintrag bleibt. Das schützt auch vor Pfad-Tricks (`../`) beim Löschen.

---

## Mittel

### GB-7 Sonderzeichen in Ordner- und Folgennamen: Maskieren und Gleichheit nicht festgelegt
- **Stelle:** 5.1 Punkt 2.
- **Beleg:** Probe: `--include='/a[1]*/'` überträgt den Ordner `a[1]*` **nicht** (ohne Fehlermeldung, Eintrag
  gilt als „nicht gefunden“); mit `a\[1]\*` klappt es. `sync.py:181-183` hat `_maskiere` (`* ? [ \`) für
  `--exclude`; der Entwurf erwähnt es für die Includes nicht. `?` in „Die drei ???“ klappt zufällig (passt auf sich
  selbst), `[`, `*` und `\` nicht. Leerzeichen am Ende und `-` am Anfang gehen (Probe). Groß/Klein: rsync vergleicht
  genau; der NAS-Ordner `ZZ` passt nicht auf `zz` (Probe), HA muss die echte Schreibweise liefern. Unicode:
  Normalisierung (NFC/NFD) und ungültige UTF-8-Bytes (Namen mit `surrogateescape`, `library.py:59`) lassen sich in
  JSON nicht tragen.
- **Vorschlag:** In 5.1 festschreiben: jeder Name geht durch `_maskiere`, die Namen werden **unverändert**
  (kein `casefold`, keine Normalisierung) verglichen. HA lässt Einträge mit nicht darstellbaren Namen weg und meldet
  es. Tests mit `[`, `*`, `?`, `\`, Leerzeichen am Ende, `-` am Anfang, Umlaut NFC und NFD.

### GB-8 Platzrechnung: Quelle der Größen, Abweichung vom Trockenlauf, falscher „frei“-Wert
- **Stelle:** 4.2, 5.1 Punkte 1 und 2, 5.3, Risiko „Größenschätzung weicht ab“.
- **Beleg:** (a) Die Box rechnet mit den `bytes` von HA, prüft dann mit dem Trockenlauf (`sync.py:378-398`), der nur
  die Gesamtzahl liefert (`_GROESSE`, `:97`). Was bei einer Abweichung passiert (vorhandenes `kein_platz` bricht alles
  ab, obwohl „weggelassen“ gedacht war), steht nicht da. (b) Schritt 1 des Syncs (`--list-only -r`, `sync.py:369`)
  liefert schon **echte Größen je Datei**; damit kann die Box die Größe je Eintrag selbst bestimmen und braucht
  die HA-Zahl nur zur Anzeige. (c) `belegt_i` kann größer sein als `bytes_i` (Serie wuchs oder schrumpfte): ohne
  `max(0, …)` wird die Summe falsch. (d) `frei` kommt aus `shutil.disk_usage(...).free` (`sync.py:227`, `ha.py:357`):
  Das ist `f_bfree` inklusive der für root reservierten Blöcke (auf ext4 meist 5 %, bei 59 GB rund 3 GB). Der
  Dienst läuft nicht als root; es gilt `f_bavail`. Bei knapp gefüllter Platte ist das der Unterschied zwischen
  „passt“ und „Schreibfehler“. (e) Nach dem Löschen im Zielordner stimmt `frei` erst, wenn der Dateisystem-Journal
  abgeschlossen ist (kleiner Effekt, nur für den Trockenlauf unmittelbar nach dem Löschen).
- **Vorschlag:** Größen aus der `--list-only`-Ausgabe der Box ableiten (je oberster Ordner, je Folge), HA-`bytes` nur
  für die Anzeige verwenden; `max(0, …)`; `os.statvfs().f_bavail * f_frsize` statt `free`; die Reihenfolge der
  Entscheidung (nehmen/weglassen) auf der echten Größe, danach Trockenlauf nur noch als Sicherheitsnetz mit klar
  festgelegter Folge (`kein_platz`, kein Löschen).

### GB-9 Ordnername auf dem NAS geändert oder Ordner fehlt: rsync meldet nichts, die alte Kopie wird gelöscht
- **Stelle:** Risiko „Ordnername ändert sich“ („Box meldet nicht gefunden“), 4.5 (`ordner`).
- **Beleg:** Probe: Ein Include auf einen Ordner, den es nicht gibt, ist **kein Fehler** (`rsync` gibt 0 zurück,
  kein Hinweis). Liegt der alte Ordner lokal und steht sein Name noch in der Auswahl, löscht `--delete` ihn
  (Probe: `*deleting alt/…`), obwohl die neue Kopie noch nicht in der Auswahl steht. Ein Mechanismus für
  „nicht gefunden“ ist nirgends beschrieben. Beim Aufräumen kommt der umgekehrte Fall: Ein Eintrag, den die Box
  nicht holen konnte, steht nicht in der „genommenen Auswahl“ und würde gelöscht.
- **Vorschlag:** Schritt 1 (Quelle prüfen, `--list-only`) wertet die obersten Ordner aus. Fehlt ein Ordner der
  Auswahl auf der Quelle, bekommt er den Grund `nicht_gefunden` (in `weggelassen` mit Grund), kommt **nicht** in
  die Includes und zählt fürs Aufräumen als „genommen“ (nichts löschen, was das NAS gerade nicht liefert).
  Nach dem Löschen im NAS (HA verschiebt in `_papierkorb`) ist es richtig, wenn die nächste Auswahl es entfernt.

### GB-10 Aufräum-Löschungen erreichen die Bibliothek nicht
- **Stelle:** 5.1 Punkt 4 (Neu einlesen), 5.3 (Sync-Ergebnis).
- **Beleg:** `app.py:553-554`: Die Bibliothek lädt nur neu, wenn `SyncFertig.neu or .geloescht`; `geloescht` zählt
  rsync-`*deleting`-Zeilen (`sync.py:409-412`). Löscht nur das Aufräumen, bleiben `self.bibliothek` und `Zustand.serien`
  der Sitzung alt: Ein Tobie auf einen eben gelöschten Eintrag würde nicht als „fehlt“ erkannt (`session.py:951-958`),
  MPD fände die Dateien nicht, und der Sync-Auslöser `ziel_fehlt` käme nicht. MPD selbst bekommt `update`
  unbedingt (`sync.py:431`), das ist in Ordnung.
- **Vorschlag:** `SyncFertig` (oder ein neues Feld) zählt die Aufräum-Löschungen mit; `geloescht` = rsync +
  Aufräumen. Neues Feld `weggelassen` in `SyncFertig` mit Standardwert (Abwärtsverträglichkeit der Tests), in
  `core-interface.md` 3.6 und in `status.sync` beschreiben.

### GB-11 Mehrere Einträge je Ordner: Zusammenführung auf der Box nicht festgelegt
- **Stelle:** 4.1 letzter Absatz (nur HA-Seite), 5.1 Punkte 1 bis 3, P5.
- **Beleg:** Zwei Tobies auf zwei Folgen derselben Serie ergeben zwei Einträge mit gleichem `ordner`; ein ganzer
  Eintrag plus ein Folgen-Ziel derselben Serie (oder zwei Ordner mit gleicher ID, `library.py:306-315`) ebenso.
  Die Box rechnet je Eintrag (`belegt_i`, `bytes_i`): `serie.json` zählt doppelt, und das Aufräumen „Folgen
  außer der gewählten“ löscht die Folge des anderen Folgen-Ziels. Auch „was ist eine Folge“ beim Aufräumen fehlt:
  `serie.json`, Cover (vom Sync ausgeschlossen, liegen aber evtl. lokal), unbekannte Dateien dürfen nicht
  gelöscht werden; nur Audiodateien und Folgen-Ordner (Regel `library.py:177-206`).
- **Vorschlag:** Die Box fasst die Auswahl **je `ordner`** zusammen: „ganz“ gewinnt, sonst Vereinigung der Folgen.
  Das Aufräumen löscht in einem Folgen-Ziel-Ordner nur Audiodateien und Unterordner mit Audio, die nicht in der
  Vereinigung stehen; alles andere bleibt. Doppelte `ordner` zählen einmal.

### GB-12 Strenge Reihenfolge widerspricht S3; Dauerauslöser bei weggelassenem Tobie-Ziel
- **Stelle:** 5.1 Punkt 1 (F3), 5.2, S3.
- **Beleg:** Passt ein großes Tobie-Ziel nicht, werden **alle späteren Einträge, auch kleinere Tobie-Ziele,**
  weggelassen. Das bricht S3 („Tobie-Ziel sofort holen“). Dazu `session.py:420-433, 951-965`: Ein aufgelegtes Tobie
  mit fehlendem Ziel löst `SyncBedarf("ziel_fehlt")` aus (60 s Sperre, `idle.py:82, 245`), jede neue Konfiguration
  `konfig_neu`. Ist das Ziel dauerhaft weggelassen, startet jedes Auflegen einen ganzen Sync (Quelle prüfen,
  Trockenlauf), der nichts ändert. Die neue Bedingung „ein ausgewählter Eintrag fehlt“ (5.2) hat dasselbe Problem.
- **Vorschlag:** In der Stufe `tobie` (und `immer`) alle nehmen, die passen (überspringen statt abbrechen); ab
  Stufe `haekchen` streng nach Vorrang (F3: nein). Die Box meldet weggelassene Ziele im Status; `_ziel_fehlt` und
  `auswahl_neu` nehmen Einträge aus, die der letzte Sync mit Platzmangel bewusst weggelassen hat (kleine
  Sperre je Auswahl-`stand`, damit sich das nicht endlos wiederholt).

### GB-13 Verdrahtung auf der Box ist nicht beschrieben
- **Stelle:** 5.2, 5.3, Abschnitt 7 (Verträge), 9 (AW3).
- **Beleg:** `session` sieht nur `ev.Konfig` (`session.py:961-966`), das kein Feld `auswahl` hat (`store.py:599-625`
  `konfig_zu_json`, `:632-635`). Der Auslöser „ausgewählter Eintrag fehlt oder nicht ausgewählter noch da“ braucht
  Auswahl **und** Bibliothek in einem Teilautomaten, der eigentlich nichts außer Ereignissen liest. Weitere
  Stellen: `SyncStarten.grund` (`events.py:675`, `core-interface.md` 351), `SyncBedarf.grund` (`events.py:499`),
  `Sync.__init__` bekommt heute nur `SyncKonfig` (`sync.py:196-210`, `app.py:269-274`), nicht die Auswahl;
  `status.als_dict` hat nur `frei_mb` (`status.py:116`); `SyncFertig(neu, geloescht)` hat kein Feld.
  Der Entwurf nennt nur `SyncBedarf("auswahl_neu")` und `auswahl_ungueltig`.
- **Vorschlag:** In 5.2 und 7 festschreiben: (a) `ev.Konfig.auswahl: Auswahl | None` oder ein Haken
  `auswahl=lambda: konfig_store.roh.get("auswahl")` für `Sync`; (b) der Vergleich „Auswahl gegen Bibliothek“
  liegt in `app.py` (Haken, nicht im Kern) und löst `SyncStarten("auswahl_neu")` aus; (c) `events.py`, `idle.py`,
  `core-interface.md` 3.6/4 und Literale mit nachziehen; (d) Status-Schnittstelle (`status.als_dict`, `ha.py`
  `zusatz`). Das gehört in die Arbeitspakete AW1 und AW3.

### GB-14 Status `auswahl`: Haltbarkeit und Größe
- **Stelle:** 5.3, 6 (Einstellungen, Warnung), Abschnitt 7 (Sensor „Auswahl“ mit Attributen).
- **Beleg:** (a) „null, solange keine Auswahl umgesetzt ist“: Der Stand liegt nur im Speicher; nach jedem Neustart der
  Box (häufig, mobile Box mit Akku) ist er `null`, bis der nächste Sync läuft, und HA blendet die Warnung „weggelassen“
  ein und aus. Ein Platz zum Ablegen fehlt (kein Eintrag in `data-model.md` 1.6, Schreibbudget 1.7). (b)
  `weggelassen` ist eine Liste von Serien-IDs (15 B je Eintrag). Bei Hunderten Einträgen sind das mehrere KB, bei
  2 000 rund 30 KB in jeder retained Statusnachricht (`mqtt-v1.md` 3.3, wird bei jeder Zustandsänderung
  gesendet; `MAX_NACHRICHT` 64 KiB, `ha.py:56`). Als Attribut des HA-Sensors überschreitet das die 16-KB-Grenze für
  Zustandsattribute des Rekorders.
- **Vorschlag:** (a) Den Stand `{stand, genommen, weggelassen_anzahl, fehlt_mb}` kurz in einer Datei ablegen
  (`var/auswahl_stand.json`, nur beim Sync-Ende schreiben); (b) im Status nur Zahlen und höchstens z. B. 20 IDs
  (`weggelassen_beispiele`), die volle Liste auf Abruf oder als eigenes, nicht retained `event`; (c) Sensorattribute
  klein halten.

### GB-15 Aufräumen: Abbruch, Netzverlust, spielende Serie, MPD
- **Stelle:** P6, 5.1 Punkt 3, Risiko „spielende Serie wird abgewählt“.
- **Beleg:** (a) Abbruch mittendrin (Akku leer, `dienst_beendet`): ein halb gelöschter Ordner bleibt (Bibliothek
  sieht eine kaputte Serie, Folgen fehlen). `asyncio.to_thread` ist nicht abbrechbar (`sync.py:366`, `:389`),
  `abbrechen` wartet in `warte_ende` (`sync.py:311-314`), beim Herunterfahren gibt es `ABBRUCH_SYNC_WARTEN_S`.
  (b) `setze_netz("offline")` setzt `_abbruch_grund` (`sync.py:248-249`); die Prüfung `_pruefe_abbruch` würde ein
  rein lokales Aufräumen nach einem Netzverlust mit „netz_weg“ abbrechen, obwohl es kein Netz braucht. (c) „Gerade
  spielende Serie“: `currentsong` (`sync.py:629-638`) liefert eine Datei, nicht die Serie; die Schutzliste muss
  der oberste Ordner der Datei sein. Bei Zustand „stop“ ist `currentsong` je nach MPD leer, die Warteschlange kann
  aber noch Dateien aus dem Ordner führen. (d) Das Tobie kann in der Zwischenzeit eine andere, gerade abgewählte
  Serie auflegen (Tobie-Zuordnung steht dann aber in der nächsten Auswahl).
- **Vorschlag:** Je Ordner: (1) direkt **vor** dem Löschen `currentsong` neu fragen (nicht einmal am Anfang);
  (2) Löschen als Umbenennen in `.loeschen-<ordner>` (Dot-Ordner, MPD und Bibliothek sehen ihn nicht), dann
  rekursiv löschen; beim Start und am Anfang jedes Syncs liegen gebliebene `.loeschen-*` entfernen; (3) zwischen
  den Ordnern auf Abbruch `akku_tiefstand` / `dienst_beendet` prüfen, `netz_weg` aber ignorieren; (4) zusätzlich
  Warteschlange fragen (`playlistinfo`), nicht nur `currentsong`. Das Wiederaufsetzen ist unkritisch: Das Aufräumen
  ist idempotent.

### GB-16 Reste in `.rsync-partial` und `.rsync-tmp` belegen dauerhaft Platz
- **Stelle:** 5.1 (Partial), Frage „Partial-Dateien, Aufräumen vor oder nach“.
- **Beleg:** `sync.py:213-221, 402`: Zwischendateien liegen **außerhalb** des Medienordners, aber auf demselben
  Dateisystem; sie zählen nicht in `belegt_i`, sind aber nicht in `frei`. Wird ein Eintrag aus der Auswahl
  genommen, bevor sein Transfer fertig war, bleibt die halbe Datei in `.rsync-partial` liegen (absolut: flach unter
  dem Dateinamen). Nach `SIGKILL` bleibt `.rsync-tmp`. Bei einer Datei von mehreren GB ist das genau der Platz,
  der in der Rechnung fehlt. Der Entwurf erwähnt das nicht.
- **Vorschlag:** Am Ende eines erfolgreichen Syncs (und am Anfang vor der Platzrechnung) `.rsync-tmp` leeren und in
  `.rsync-partial` Dateien entfernen, die älter als z. B. 3 Tage sind oder zu keiner Datei der genommenen Auswahl
  passen. Die Größe der Reste in die Rechnung aufnehmen.

---

## Niedrig

### GB-17 Befehlszeile mit bis zu 4 000 Filterregeln
- **Stelle:** 5.1 Punkt 2.
- **Beleg:** Je Eintrag 2 Regeln, bei 2 000 Einträgen rund 100 bis 250 KB Befehlszeile; jede Einzelzeichenkette liegt
  weit unter dem Limit, die Summe ist aber groß (`ps`, Protokoll, `pruefe_nur_lesend` sieht jede Zeichenkette).
  Zusätzlich vergleicht rsync jede Datei der eingeschlossenen Ordner der Reihe nach mit allen Regeln davor.
- **Vorschlag:** `--include-from=<datei>` mit einer Datei unter `var/` (Rechte 600, atomar geschrieben); der
  Inhalt steht in `befehl()`/Tests, die Befehlszeile bleibt kurz. Auch für die Prüfung der Reihenfolge (GB-1) besser testbar.

### GB-18 Nenner des 20-%-Schutzes ändert sich; Sperre blockiert S3
- **Stelle:** 5.1 Punkt 2 („der 20-%-Schutz gilt dort weiter“).
- **Beleg:** `sync.py:389` zählt **alle** lokalen Dateien (`_zaehle_dateien`) als Nenner, `*deleting` aber nur in den
  eingeschlossenen Ordnern. Bei einer Auswahl, die klein ist gegenüber der lokalen Menge, wird der Schutz zu
  lasch. Umgekehrt bricht eine Löschung auf dem NAS von mehr als 20 % der Dateien in der Auswahl den ganzen Sync ab
  (`zu_viele_loeschungen`), auch das Holen neuer Tobie-Ziele (S3); das war bisher schon so, wird mit weniger
  Dateien in der Auswahl aber öfter getroffen.
- **Vorschlag:** Nenner = Dateien in den eingeschlossenen Ordnern. Der Abbruch darf das Holen nicht für immer
  blockieren: nach `zu_viele_loeschungen` Meldung an HA mit Befehl „Löschung bestätigen“ (oder ein Sync-Lauf
  ohne `--delete`).

### GB-19 Log-Lärm durch Folgen-Ziele
- **Stelle:** P5.
- **Beleg:** Die lokale `serie.json` listet alle Folgen der Serie, vorhanden ist nur eine. `library.py:261-263`
  schreibt je fehlender Folge eine WARNING (`folge_fehlt`) bei **jedem** Laden der Bibliothek (nach jedem Sync, Start).
  Bei einer Serie mit 150 Folgen sind das 149 Zeilen pro Laden.
- **Vorschlag:** Im Entwurf festhalten und bei den Tests prüfen; die Box sollte für Folgen-Ziel-Ordner eine
  zusammengefasste Zeile schreiben oder die Stufe auf INFO senken.

### GB-20 P7: Fehlendes Feld kann nach einem Rückschritt in „alles spiegeln“ kippen
- **Stelle:** P7.
- **Beleg:** `annehmen` ersetzt die ganze Konfiguration (`store.py:660-680`). Eine ältere HA-Integration oder neue
  `liste_id` ohne `auswahl` schaltet die Box in den bisherigen Spiegelmodus. Auf 59 GB endet das in `kein_platz`
  (vor allem harmlos, da der Trockenlauf vor dem Löschen prüft), auf einer größeren Karte würde die Box die
  ganze Bibliothek holen.
- **Vorschlag:** Hat die Box einmal eine Auswahl gesehen, gilt ein fehlendes Feld wie P8 (nichts holen, nichts
  löschen, melden), bis HA `auswahl: null` (Spiegelmodus bewusst) oder eine Liste sendet.

### GB-21 Faktenprüfung und Widersprüche im Entwurf
- **Stimmt:** `sync.py:75-83`, `:120-122`, `:378-398`, `:453-464`, `:475-504`, `:640-653`; `session.py:405-436`;
  `store.py:632-635`; `app.py:555-568` (genau `:558-568`); `events.py:34-48`; Zeiger und „Gehört“ bleiben
  beim Löschen stehen (`data-model.md` 3: „Ein Eintrag für eine Serie oder Folge, die es nicht mehr gibt, bleibt
  stehen“; `store.py` hat keine Aufräumregel für Zeiger; `raeume_auf` löscht nur `*.tmp`).
- **Ungenau:** `store.py:382-424` ist `speichern`, nicht „beim Löschen nicht angefasst“; die Aussage stimmt, die
  Fundstelle ist eher `data-model.md` 3. In Abschnitt 7 und im Kopf heißt es `mqtt-v1.md` „3, 4“ und „Status 4“;
  die Nachrichten stehen in 3.1 (config), 3.3 (status), 6.2 (Discovery); Abschnitt 4 sind Abläufe. `core-interface.md`
  „Sync-Ereignisse“ = 3.6, `SyncStarten` in Abschnitt 4 (Zeile 351).
- **Widersprüche:** (1) 4.5 „weit unter 256 KiB“ gegen die Rechnung (GB-5). (2) 5.1: „erst holen, dann aufräumen“
  gegen Formel mit Platz der abgewählten Ordner und F5 (GB-4). (3) Begriffstabelle „Platz“ (frei + Belegtes der
  Auswahl) gegen die Formel in 5.1 (dort ohne `belegt_i` der weggelassenen). (4) P6 („nie die spielende Serie“)
  gegen 5.1 Punkt 3 (weggelassene bleiben, spielende nicht gelöscht): Der Satz zu weggelassenen Einträgen
  („solange er Platz nicht verdrängt“) ist nicht ausführbar formuliert.
  (5) Tabelle P3: „die Box nimmt sie der Reihe nach“, Risiko-Tabelle „Box rechnet selbst nach, meldet `fehlt_mb`“:
  `fehlt_mb` („Platz, der für alles gefehlt hätte“) ist nicht definiert (Summe der weggelassenen Einträge?).
- **Vorschlag:** Die genannten Stellen in Rev. 2 angleichen.

### GB-22 Tests: Lücken
- **Stelle:** Abschnitt 8.
- **Beleg:** Es fehlen: Reihenfolge der Regeln (GB-1), Folgen-Ziel mit Geschwistern (GB-2), Sonderzeichen (GB-7),
  Umbenennung/fehlender Ordner (GB-9), doppelte Ordner (GB-11), Konfiguration an der 256-KiB-Grenze (GB-5),
  Löschgrenze (GB-3), Abbruch während des Aufräumens und Netzverlust danach (GB-15), Platzrechnung mit
  `f_bavail` (GB-8), Zuordnung zu Ordner, der nur als Ordner ohne `serie.json` existiert, Statusgröße (GB-14).
  Die Probe-Skripte dieses Reviews lassen sich als Vorlage für den rsync-Test nehmen (Probebaum mit `a[1]*`,
  `[x]`, `sp ace `, `-dash`, Folgen-Ordner, Cover, `._`).
- **Vorschlag:** Diese Fälle in Abschnitt 8 aufnehmen.

---

## Lücken: Was ein Agent ohne Rückfragen noch braucht

1. Reihenfolge der Filterregeln und letzte Regel `--exclude=*` (GB-1, GB-2).
2. Genauer Ablauf mit Löschen vor oder nach dem Holen und Löschreihenfolge (GB-4); Löschgrenze (GB-3).
3. Format und Prüfregeln von `auswahl` auf der Box, Grenzfälle der Größe, was bei mehr als 2 000 Einträgen geschieht (GB-5, GB-6).
4. Zusammenführung mehrerer Einträge je `ordner`, Definition „Folge“ beim Löschen (GB-11).
5. Wie die Box „nicht gefunden“ feststellt und behandelt (GB-9).
6. Wiring: Konfig-Feld, Haken, Ereignisse, Literale, Status-Schnittstelle, `SyncFertig` (GB-10, GB-13).
7. Persistenz und Größe des Auswahl-Status (GB-14).
8. Verhalten bei Abbruch und Netzverlust während des Aufräumens (GB-15).
9. Umgang mit `.rsync-partial` und `.rsync-tmp` (GB-16).

## Gesamteinschätzung

Der Aufbau passt zu den Verträgen: `tobibox/config` als Transport, HA als Rechner, Box als Ausführer, Zeiger und
„Gehört“ unberührt (belegt). Zwei Fehler sind aber sofort wirksam, wenn man 5.1 wörtlich umsetzt: die fehlende
Regelreihenfolge (Cover und Systemdateien kommen mit) und die Folgen-Ziele (die ganze Serie kommt mit); beides habe
ich mit rsync nachgestellt. Der gefährlichste Punkt ist das Löschen: Ohne Löschgrenze und ohne Schutz nach einem
Wechsel der Liste kann eine gültige, aber falsche Auswahl beide Boxen fast leeren. Die Platzrechnung muss einen
einzigen, eindeutigen Ablauf bekommen (GB-4), sonst setzt sich S5 („Tobie vor Neu“) in der vollen Karte nicht durch.
Nach Rev. 2 mit den sechs hohen Befunden und den Wiring-Punkten (GB-13) ist der Entwurf baubar; die mittleren
Befunde lassen sich in AW3 einplanen.
