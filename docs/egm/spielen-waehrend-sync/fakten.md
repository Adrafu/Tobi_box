# Spielen während des Syncs (W1): technische Fakten für den Entwurf

Stand 04.12. · Nur gelesen, nichts geändert (außer dieser Datei). Zu jedem Punkt: Beleg als `Datei:Zeile` (Pfade unter
`box/src/tobibox/`, wenn nicht anders genannt). **Gemessen** heißt: ich habe es mit rsync 3.5.2 (Mac, `/opt/homebrew/bin/rsync`) im
Scratchpad nachgestellt. **Annahme** heißt: aus dem Code geschlossen, nicht ausprobiert. Der Pi läuft mit einem anderen rsync; vor dem
Bauen am Pi kurz gegenprüfen.

## 0. Die fünf wichtigsten Fakten vorweg

1. **rsync kann die Reihenfolge nicht steuern.** Gemessen: rsync überträgt immer in der eigenen, alphabetischen Reihenfolge des
   Dateibaums. Weder die Reihenfolge der Filterregeln noch die Reihenfolge in `--files-from` ändert das. „Dieses Hörspiel zuerst“
   geht nur mit **zwei rsync-Läufen**: erst einer nur für das Ziel, dann der Rest (Abschnitt 2).
2. **Ein Ziel-Lauf ohne `--delete` ist billig und berührt Trockenlauf, Löschen, 25 %-Grenze und Bestätigung nicht** (Abschnitt 1.4).
   Der teure Teil beim Neustart ist die Planphase davor (Quelle listen, Plan, Trockenlauf), nicht das Holen.
3. **Die Bibliothek kennt „fehlende Folgen“ nicht.** `Serie.folgen` enthält nur Folgen, die auf der Platte liegen
   (`library.py:283-296`, `core-interface.md` 3.8). Fehlt Folge 2, wechselt die Sitzung nach Folge 1 zyklisch **wieder auf Folge 1**
   (`pointer.py:122-131`). Für S4 („Pause, weiter wenn da“) braucht der Kern eine Information, die es heute nicht gibt.
4. **Die Sitzung bekommt heute keine Antwort auf „Holen geht / geht nicht“.** `idle` beantwortet `SyncBedarf` nur mit Protokoll oder
   `SyncStarten` (`idle.py:240-260`), `session` hört keine Sync-Ereignisse (`session.py:1119-1152`). Für S2 und S5 braucht der Kern
   neue Eingänge von `app`/`idle` (Abschnitt 4).
5. **Teil-Ordner sind heute nie sichtbar, mit W1 schon.** Die Bibliothek wird erst am Ende des Laufs neu gelesen
   (`sync.py:917-925`). Bei Reload nach jeder Datei sieht sie halbe Serien: Ordner ohne `serie.json` bekommen die Ordnername als
   Serien-ID (`library.py:267-278`), Folgen-Ordner mit nur einem Teil der Tracks sehen aus wie eine kürzere, vollständige Folge
   (`library.py:191-215` liest die Tracks von der Platte). Das braucht eine eigene Regel (Abschnitt 3 und 8).

## 1. Sync-Lauf (`sync.py`)

### 1.1 Ablauf eines Laufs im Auswahl-Modus

`Sync.start` (361-376) erzeugt genau **eine** Aufgabe `_lauf` (421-444). `laeuft` ist „Aufgabe nicht fertig“ (339-341). Läuft schon
einer, gibt `start` `False` zurück, ohne Ereignis (366-368). Es gibt nur **einen** `_prozess` (304) und **einen** `_abbruch_grund` (305).

`_lauf` sendet `SyncGestartet`, ruft `_durchfuehren` (501-510) und sendet am Ende `SyncFertig` oder `SyncAbgebrochen`. Mit gespeicherter
Auswahl geht es in `_durchfuehren_auswahl` (809-925). Die Schritte, mit Zeilen:

| Schritt (Design 5.3) | Code | Was passiert |
|---|---|---|
| 0 Vorarbeit | 814-815, 661-674, 844 | `.loeschen-*` und **`.rsync-tmp` leeren**, Teildateien in `.rsync-partial` aufräumen |
| 1 Quelle prüfen | 820-826 | `rsync --list-only -r -8` über die **ganze** Quelle (nur die festen Ausschlüsse), Größen je Datei |
| 2 Plan | 829-846 | MPD fragen (spielende Datei, Warteschlange), `scanne_lokal`, `rechne_plan` (auswahl.py:417 ff.) |
| 3 Löschgrenze | 849-852 | über 25 % je Lauf oder 24 h: `_lauf_wartet` (927-959) |
| 4 Trockenlauf | 856-866 | `--dry-run --stats [--delete]` mit derselben Filterdatei; liefert `bytes_noetig` und die Löschliste; 20-%-rsync-Schutz |
| 5 Platzprüfung | 869-875 | `bytes_noetig > frei + Löschen − Reserve + Toleranz` → `kein_platz` |
| 6 Vorab-Löschen | 884-895 | nur wenn `frei < bytes_noetig + reserve`; danach streng prüfen |
| 7 Holen | 897-907 | Filterdatei **neu** schreiben, **ein** rsync mit `--delete` (wenn MPD Auskunft gab), `--partial-dir`, `--temp-dir`, `--info=progress2`, `--no-inc-recursive` |
| 8 Aufräumen | 909-911 | Rest der Abgewählten: Umbenennen in `.loeschen-<n>`, dann entfernen |
| 9 Neu einlesen | 917-925 | `einlesen()` (MPD `update`, **ohne Pfad**, 1189), danach `setze_fertig` |

Der rsync wird an **einer** Stelle gestartet: `_rsync_lauf` (1051-1093) mit `asyncio.create_subprocess_exec`; die Befehlszeile baut
`befehl()` (1003-1038: `nice`/`ionice`, `-rt`, `--chmod`, `--timeout=60`, `--contimeout=15`, dann die Optionen, dann
`--include-from=<Filterdatei>`). `_rsync_holen` (569-610) ist der Mantel für den echten Lauf (Zeilen mitlesen).

### 1.2 Filterdatei, Partial, Temp

- Filterdatei `var/auswahl.filter`: `baue_filter` (`auswahl.py:615-641`) in fester Reihenfolge: (1) spielende Datei ausnehmen,
  (2) `AUSSCHLUESSE`, (3) `NIE_AUF_DIE_BOX`, (4) Includes je Ordner (`+ /ordner/`, `+ /ordner/***` oder `serie.json` plus je Folge
  `+ /ordner/folge` und `+ /ordner/folge/***`), (5) `- *`. `_schreibe_filter` (712-719) schreibt sie atomar neu vor **jedem** rsync
  (Trockenlauf und Holen), Rechte 600 (`schreibe_filter`, `auswahl.py:644-659`). `befehl()` hängt im Auswahl-Modus keine eigenen
  `--exclude` an (1025-1031).
- Die Includes kommen aus `plan.umfang` (`fasse_zusammen`, `auswahl.py:216-224`); der Ordner einer Serie steht in `Eintrag.ordner`,
  die Folgen eines Folgen-Ziels in `Eintrag.folgen` (`auswahl.py:112-121`).
- Partial/Temp: `.rsync-partial` (flach, nach Dateiname) und `.rsync-tmp` neben dem Medienordner, gleiches Dateisystem (`sync.py:271-279`,
  `_bereite_partial_vor` 967-971). **Bekannte Falle** (Kommentar `sync.py:19-22`): Im flachen Partial-Ordner stoßen gleiche Dateinamen
  verschiedener Serien zusammen (damals `serie.json`). Ein zweiter, gleichzeitiger rsync mit denselben Ordnern hätte dieselbe Falle.

### 1.3 Abbruch

- `_abbrechen_anfordern(grund)` (403-409) setzt `_abbruch_grund` (nur beim ersten Mal) und schickt dem laufenden rsync **SIGTERM**.
  `_rsync_holen` prüft danach `_pruefe_abbruch()` (607) und wirft `_Abbruch(grund)`; `_lauf` fängt ihn (427-431), ruft
  `_nach_abbruch` (446-472, liest nur neu ein, wenn etwas gelöscht wurde) und sendet `SyncAbgebrochen(grund, geloescht)`.
- B9: `holen_revision` (343-346) ist nur während `_rsync_holen` gesetzt (601-606), nur im Auswahl-Modus (`_holen_naechste`, 906/952).
  `holen_abbrechen(grund)` (348-354) bricht **nur** dann ab (Prüfung und Anforderung ohne `await` dazwischen: „so kann der Abbruch nie
  ein Löschen treffen“). In der Listen-, Plan-, Trockenlauf- und Aufräumphase gibt es `False`.
- `app.py`: `_plane_holen_abbruch` (632-646) startet eine Ruhefrist `AUSWAHL_ABBRUCH_RUHE_S` = 60 s (107, 652); `_holen_abbrechen`
  (648-668) bricht mit Grund `auswahl_neu` ab, wartet auf `warte_ende`, legt dann `SyncStarten("auswahl_neu")` in die Befehlsschlange
  (664). Nur wenn `sy.erlaubt()` (657). `_melde_an_sync` (614-619) unterdrückt bei diesem Grund den doppelten Nachlauf.
- Halb geholte Datei: bleibt im Partial; ein neuer Lauf nimmt sie wieder auf (Tests und AW5 B9: „Halb geholte Dateien bleiben im
  `--partial-dir`“). Nach SIGTERM wartet `_beende_prozess` bis 10 s, dann SIGKILL (1129-1139, `ABBRUCH_WARTEN_S` 87).

### 1.4 Zusammenhang `bytes_noetig`, Trockenlauf, Platz, Löschen

`bytes_noetig` kommt aus der Zeile „Total transferred file size“ des **Trockenlaufs** (`_GROESSE`, 127; 737-739). Er dient (a) der
Platzprüfung (872), (b) dem Vorab-Löschen (884), (c) der Fortschrittsrechnung `übertragene Bytes / bytes_noetig` (`_bytes_geplant`
905; 590-594). Löschliste und 20-%-Schutz kommen aus demselben Trockenlauf. Die 25-%-Grenze (5.4) wird **vor** dem Trockenlauf aus dem
Plan gerechnet (850).

**Folgerung für einen Ziel-Lauf:** Ohne `--delete` und ohne Vorab-Löschen entfallen Löschliste, 20-%-Schutz, 25-%-Grenze und
Bestätigung. Es bleibt: Platz (`_platz()` 614-623: `frei ≥ Größe + reserve`, streng), eine Filterdatei, Partial/Temp, der
Abbruch-Mechanismus und `einlesen`. Die Größe der Zieldatei kennt die Box aus `--list-only` (Schritt 1, `quelle.ordner_dateien`),
muss sie für einen Kurzlauf aber selbst holen (billig mit einem Filter nur auf das Ziel, siehe 2.2).

### 1.5 (a) Zusätzlicher Kurz-Rsync nur für ein Ziel

Aufwand **mittel**. Zwei Wege:

- **Parallel zum laufenden Lauf.** Heute nicht möglich: ein `_prozess`, ein `_abbruch_grund`, `start` liefert bei `laeuft` `False`
  (366). Nötig wäre ein zweiter Prozess-Griff, ein eigener Abbruch (Dienstende, Netz weg, Akku-Tiefstand müssen beide treffen:
  `_abbrechen_anfordern` kennt nur einen Prozess), eigener Partial/Temp (Falle 1.2), und `_raeume_vorarbeit` (661-674) leert
  `.rsync-tmp` beim Start jedes Laufs, also mitten in den zweiten Lauf hinein. Beide Läufe teilen sich zudem die Bandbreite (Relais:
  das Ziel bekäme die Hälfte). **Nicht empfohlen**, Aufwand und Risiko hoch, Gewinn klein.
- **Vor dem Hauptlauf, im selben Lauf als Schritt „Ziel zuerst“** (nach dem Abbruch, siehe 1.6). Aufwand klein bis mittel: neuer
  Kurzlauf in `Sync` mit eigener Filterdatei (`baue_filter` mit einem `umfang` nur für dieses Ziel), `befehl(..., filter_datei=...)`
  wiederverwendbar (1003). Für die Filterdatei des Ziels nimmt man ein eigenes Dateiziel (z. B. `var/auswahl.ziel.filter`), damit die
  Hauptdatei unberührt bleibt.

### 1.6 (b) Abbruch des laufenden Laufs und Neustart mit Ziel vorn

Aufwand **klein bis mittel**, weil das Gerüst schon steht (B9). Stellen: `app._sync_starten` (952-972) liest schon `idle.bedarf_ziel`
(954); `Sync.start` (361) bräuchte einen Parameter für das Ziel; `Sync._lauf`/`_durchfuehren_auswahl` einen Schritt vor Schritt 1 oder 4.

Folgen und Grenzen:
- `holen_abbrechen` greift **nur im Holen** (351-352). Läuft der Lauf in Liste, Plan, Trockenlauf oder Aufräumen, muss das Ziel warten
  oder der Abbruch dort erlaubt werden. `_abbrechen_anfordern` selbst wirkt in jeder Phase; die Beschränkung ist Absicht („kein Abbruch
  beim Löschen“). Beim Aufräumen sind nur `akku_tiefstand` und `dienst_beendet` Abbruchgründe (`_pruefe_abbruch_aufraeumen`, 478-481).
- Der neue Lauf wiederholt die Planphase: `--list-only -r` über die ganze Quelle, Plan, Trockenlauf (Schritte 1 bis 5). Über das
  Relais (Ping etwa 1,3 s, AW5 B2) sind das drei vollständige Dateilisten. **Dauer nicht gemessen** (Annahme: je Liste Sekunden bis
  Minuten). Ein Ziel-Kurzlauf **vor** der Planphase vermeidet das Warten; der Filter nur auf das Ziel lässt den Absender nur diese Ordner
  betreten (**Annahme**, rsync geht bei `- *` nicht in ausgeschlossene Ordner).
- Der Abbruch kostet die laufende Datei nur, wenn sie nicht aus dem Partial fortgesetzt wird (Fortsetzen: siehe 1.3).
- Mehrfach-Abbrüche: Wechselt das Kind den Tobie mehrmals (P2), bricht jedes Mal der Lauf ab. Das ist wie B9, braucht aber eine
  Entprellung (die 60 s Ruhefrist des B9 passen hier **nicht**, W1 will sofort).

### 1.7 Sperren, die greifen

| Sperre | Wo | Wirkung auf W1 |
|---|---|---|
| `ziel_fehlt`, 60 s | `idle.py:88`, 251-252; `bedarf_mono` wird erst nach den Prüfungen „läuft schon“ und „zu früh“ gesetzt (253) | Läuft ein Sync, antwortet `idle` mit „ignoriert, laeuft_schon“ (249-250): **Heute löst ein aufgelegter Tobie während eines Laufs gar nichts aus.** Genau dort setzt W1 an. |
| `sync_offen` / `SYNC_ANTWORT_FRIST_S` 60 s | `idle.py:86`, 162, 257 | Zwischen `SyncStarten` und `SyncGestartet` keine zweite Anforderung |
| Revisions-Sperre | `app._ziel_fehlt_gesperrt` 754-776 | Ziel nicht in der gültigen Auswahl: gesperrt (767-768, passt zu P5). Revision gesperrt und Ziel in `ignoriert` (weggelassen, nicht gefunden): gesperrt (776, passt zu P6). **Im Zustand `wartet` (Löschbestätigung) ist `ziel_fehlt` für alle Ziele gesperrt** (771-772), obwohl der wartende Lauf `immer`/`tobie`-Ziele holt (`_lauf_wartet`, 938-953). W1 müsste das lockern. |
| `ziel_fehlt` mit laufendem Lauf | `app._sync_starten` 959-961 | gesperrt: `SyncAbgebrochen("nichts_zu_holen")` nur, wenn kein Lauf läuft |
| Sync-Regel | siehe Abschnitt 5 | Netz, Lader, Akku |
| Herunterfahren / Update | `idle.py:245-248`, `app._herunterfahren_laeuft` 670-672 | kein Start |
| `Sync.laeuft` hält die Abschaltung auf | `idle.py:168` | ein wartender Tobie hält die Box wach, solange der Sync läuft (gewollt) |

`SyncBedarf` wird **einmal** beim Auflegen ausgegeben (`session.py:421-423, 429-433`), nicht wiederholt. Für „nach 2 Minuten“ (S5)
braucht es kein neues `SyncBedarf`, aber die Antwort „Holen läuft für dich / geht nicht“ muss zurück in die Sitzung.

## 2. Kann rsync eine bestimmte Datei zuerst holen?

### 2.1 Reihenfolge heute

`--no-inc-recursive` seit B8 (`sync.py:553, 899, 950`): rsync liest zuerst die ganze Liste und überträgt dann in der Listenreihenfolge.
**Gemessen (rsync 3.5.2):**

- Die Reihenfolge ist **alphabetisch nach Pfad** (Byte-Reihenfolge, nicht natürlich: `folge-10` vor `folge-2`), unabhängig von der
  Reihenfolge der Filterregeln (`--include-from`) **und** von der Reihenfolge in `--files-from`. Test: `--files-from` mit
  `serie-b/f2.mp3`, `serie-a/folge-10.mp3`, `serie-a/folge-03.mp3`, `serie-a/folge-01.mp3` übertrug `folge-01`, `folge-03`, `folge-10`,
  `f2`.
- `serie.json` liegt alphabetisch **hinter** `folge-*` desselben Ordners (`f` < `s`), kommt im Normallauf also **nach** den Folgen
  (gilt nicht bei Namen wie `Zebra 01.mp3`).
- Ein Lauf nur mit den Regeln `+ /serie-a/`, `+ /serie-a/folge-10.mp3`, `- *` holt **nur** diese Datei. Ein zweiter Lauf mit dem
  vollen Filter holt dann den Rest und überspringt die vorhandene Datei. **Zwei Läufe gehen also.**

### 2.2 Folgerung

Es braucht einen **Vorlauf mit Mini-Filter**: `serie.json` und die Ziel-Datei (bei einem Folgen-Ordner dessen ganze Dateien, `+ /o/folge/***`).
Das ist dieselbe Syntax wie für Folgen-Ziele (`auswahl.py:633-639`). Eine „Gruppe von Dateien in Reihenfolge“ lässt sich nur über
mehrere Läufe oder einen Lauf je Datei erreichen.

**Wissen, welche Datei:** Die Box kennt den Namen der Lesezeichen-Folge ohne `serie.json`: `z.zeiger[("serie", id, "")].datei`
(`session.py:91`, `pointer.py:89-100`; `app` kann `kern.session.zeiger` lesen). Ohne Lesezeichen ist es „Folge 1 laut `serie.json`“ (Reihenfolge
maßgeblich: `library.py:3-4`, `data-model.md` 5): Dann ist **zuerst `serie.json` zu holen** (ein winziger Lauf), zu lesen und erst dann die erste
Folge zu bestimmen. Ob das ein oder zwei Läufe sind, hängt davon ab, ob ein Lesezeichen da ist.

Die Zuordnung Serien-ID → Ordner steht in `Auswahl.eintraege` (`Eintrag.serie`, `.ordner`), nicht in der Bibliothek, solange die Serie fehlt.

## 3. Was weiß die Box, was rsync fertig hat? Neuladen von Bibliothek und MPD

### 3.1 Signale aus rsync

`_rsync_holen` liest stdout zeilenweise (`_lies_zeilen`, 1100-1126; Trennung bei `\n` und `\r`) und kennt drei Zeilenarten:
`*deleting` (zählt), `-i`-Zeilen `>f…` (`_ITEM`, 123; zählt `neu`), `progress2`-Zeilen (`_PROZENT`, 126; Prozent). Es gibt **keine
Meldung je Datei**; nur `SyncFortschritt(prozent, dateien)` (135), höchstens je 1 s und nur steigend (597-599), und `app.verarbeite`
leitet sie nur an den Statussammler (519-520), nicht an den Kern.

**Gemessen:** Die `>f`-Zeile steht am **Anfang** der Datei (nicht am Ende). Das Ende einer Datei zeigt die nächste progress-Zeile mit
`(xfr#N, to-chk=…)` (im Test bei 3,7 s, direkt vor der `>f`-Zeile der nächsten Datei); die Datei erschien danach (innerhalb etwa
0,5 s) im Zielordner. Verlässlichstes Signal für „ganz da“ ist daher **die Datei im Medienordner mit der erwarteten Größe** (Größen
kennt die Box aus `--list-only`, 824) oder das Prozessende des Kurzlaufs. `xfr#N` ist nur Hilfe.
Die letzte Datei eines Laufs meldet rsync erst mit dem Ende.

### 3.2 Bibliothek neu laden

- `app._melde_an_sync` (610-613): bei `SyncFertig` mit `neu` oder `geloescht` und bei `SyncAbgebrochen` mit `geloescht > 0`
  ruft `app` `_bibliothek_neu_laden` (778-793). Bei Abbruch ohne Löschen wird **nicht** neu geladen, auch wenn `neu > 0` (auch beim
  B9-Abbruch). Für W1 nötig: auch dort.
- `_bibliothek_neu_laden` liest den **ganzen** Medienordner (`library.lade_bibliothek`, 325-384), in einem Thread, mit
  `var/dauern.json` (B14: etwa 1 s für 3438 Dateien am Pi laut Brief). Es gibt **keine** Funktion für nur eine Serie; die Bausteine
  sind aber da (`_serie_aus_ordner` 256-310 je Ordner).
- **Falle:** `if self._bibliothek_laedt: return` (780-781, „läuft schon, sie liest den Stand von jetzt“). Kommt während eines
  Ladens eine neue Datei, wird die Anforderung verworfen; das Laden kann die Datei verpasst haben. Bei einem Reload je Datei bräuchte es
  ein „nochmal“-Merkzeichen.
- Das Ergebnis geht als `BibliothekGeladen` (`events.py:285`) in die Ereignisschleife. `session._bibliothek` (934-935) **ersetzt nur
  `z.serien`** und setzt `bibliothek_da`. Es geschieht nichts mit einer laufenden Wiedergabe: Die Warteschlange im MPD bleibt (der
  Player hat sie bei `Abspielen` gebaut). Erst beim nächsten Folgenende zählt die neue Liste (`_folge_zu_ende`, 727-733 mit
  `naechste_folge`). Ein Neuladen mitten im Hören **stört also keinen Track**, ändert aber die Folgen-Reihenfolge ab dann.
- `status`/`ha` lesen `self.bibliothek.serien` live (`app.py:302`, `serien=lambda: self.bibliothek.serien`): Halbe Serien würden
  dort sofort sichtbar (Gehört, Medienliste).

### 3.3 MPD

- `MpdHaken.einlesen` (`sync.py:1184-1197`) macht `update()` **ohne Pfad** (1189), also über den ganzen Bestand, und wartet bis zu
  300 s auf `updating_db` (`MPD_EINLESEN_MAX_S` 89).
- **`update` für einen Ordner geht bereits:** `Player._aktualisiere(uri)` ruft `update(uri)` (`player.py:464-470`) und wartet höchstens
  `UPDATE_WARTEN_S` = 5 s (51). `_add` (448-458) tut das, wenn MPD „No such“ meldet. Vor dem Start prüft `_vorhandene_tracks`
  (185-189) die Dateien **auf der Platte**, nicht im MPD-Bestand. Eine frisch geholte Datei ist also **ohne** vorheriges `update` abspielbar;
  MPD wird beim Start nachgezogen (kostet bis zu 5 s). Ein gezieltes `update <Serienordner>` nach dem Kurzlauf würde diese Wartezeit
  vor dem Start nehmen (`Sync` hat nur den Haken `einlesen`, ein Parameter wäre nötig).
- Während MPD spielt, ist `update` unkritisch (läuft im Hintergrund). Spielende Datei und Warteschlange sind vor Löschen und Ersetzen
  geschützt (Filterzeile (1) und `_fest_ordner`, 645-659); die vorgezogene Datei ist neu und wird nicht gespielt, daher kein Konflikt.

## 4. Wiedergabe-Sitzung (`session.py`)

### 4.1 Zustände und Zustand

`Modus` = `leer, spielt, pausiert, beendet, gehalten, unbekannt` (63). `kennzeichen` ist `modus` (131-132) und geht als
`ZustandMelden.sitzung` an `led` und den Statussammler (`core.py:_zusammenfassung`, `status.py:153`); im Vertrag ist die Menge fest
(`mqtt-v1.md:183`, `core-interface.md:416`, `gui/seite.html:305`). **Vorbild für „Warten“:** Das Warten im Lernmodus und auf die
Strom-Messung ist **kein** neuer Modus, sondern `pausiert` plus ein Feld mit Frist (`lern_wartet_bis` 122, `strom_wartet_bis` 119;
`core-interface.md:1115-1136`: „es gibt keinen neuen Wert für `ZustandMelden.sitzung`“). Dieselbe Bauweise hält `mqtt-v1.md` und die GUI
unberührt. Der Ring braucht dann aber ein anderes Signal (Abschnitt 6).

### 4.2 Heute bei `serie_fehlt` / `folge_fehlt`

`_auflegen` (373-480), Zeilen 417-434: Fehlt die Serie (`_serie` liefert `None`), schreibt die Sitzung `serie_fehlt` ins Protokoll, gibt
`SyncBedarf("ziel_fehlt", ziel=…)` aus (nur wenn `bibliothek_da`) und nimmt `_ueberraschung(z)` (163-168). Bei einem Folgen-Tobie ohne die
Folge dasselbe als `folge_fehlt` (429-434). Dann `_start` (305-353) mit der Überraschung (479-480). `figur.art` bleibt `"serie"` (418, 435);
**es gibt kein Merkzeichen „Rückfall“**; erkennbar nur daran, dass `z.serie_id` die Überraschung ist und die Zuordnung eine andere Serie nennt.
Ein Serien-Tobie, dessen **Serie da ist, aber die Lesezeichen-Folge fehlt**, spielt still eine andere Folge (`ort_am_zeiger`, `pointer.py:89-100`:
Index-Hinweis; Protokoll `zeiger_folge_fehlt`, `session.py:330-331`). Das Design sagt dazu „nächste vorhandene Folge“ (`box-software.md:1681-1685`).
Für S1 müsste „Serie da, aber Lesezeichen-Folge fehlt“ ebenfalls „warten“ werden, nicht „andere Folge spielen“.

### 4.3 Fristen im reinen Kern

Kein Timer im Kern. `app._taktgeber` (844-852) legt alle `TAKT_S` = 0,1 s (86) ein `Takt` in die Schlange; jeder Teilautomat bekommt ihn
(`core.py:227-233`). Fristen sind Felder mit `mono`-Zeitpunkt, die `_takt` (1077-1110) vergleicht, z. B.
`if z.lern_wartet_bis is not None: if jetzt.mono >= z.lern_wartet_bis - _EPS: …` (1082-1085). Test: `SitzungsHarnisch.takt(sekunden)`
(`tests/conftest.py:169`) stellt die Uhr vor, **ohne echte Wartezeit**. Die 2 Minuten (S5) lassen sich also im reinen Kern bauen und
testen. Die Dauern liegen als Konstanten oben in `session.py` (36-60).

### 4.4 Wo „wartet auf Medien“ hinkommt

Ein Feld `medien_wartet_bis: float | None` (und das Ziel, `lern_ziel` 124 zeigt das Muster) im `Zustand` (75-124); Modus bleibt `pausiert`
und `figur` gesetzt. Ein/Aus des Feldes an denselben Stellen wie `lern_wartet_bis`: `_auflegen` (385, 626), `_abgehoben` (626: setzt es
auf `None`, passt zu P3), `_figur_gemeldet` (576-578). Das Warten beginnt in `_auflegen` bei 417-434, **statt** der Überraschung, wenn
„Holen geht“ gilt. Tasten: `_hauptknopf` (815-816) und `_springen` (835-836) ignorieren schon beim Lernwarten; analog.

**Neue Eingänge für den Kern** (der Kern kennt nichts von Netz, Sync, Platte):
1. „Holen läuft für dein Ziel / geht nicht (und warum)“. Heute nicht vorhanden (Abschnitt 0, Punkt 4). Quelle: `app`, weil dort
   `_ziel_fehlt_gesperrt`, `sync.erlaubt()` und der Start sitzen. Ein Quellfehler (NAS nicht erreichbar bei „Netz home“) zeigt sich erst
   im rsync (`contimeout` 15 s: `_grund_aus_code`, 1040-1049: `netz_weg`, `quelle_fehlt`, `anmeldung`); dann müsste der Kern „geht nicht“
   nachträglich erfahren (S5: sofort Überraschung).
2. „Ziel ist da“: sinnvoll ist `BibliothekGeladen` selbst, weil der Kern nur die Bibliothek kennt. Dann braucht es keinen neuen Eingang,
   nur eine Reaktion in `_bibliothek` (934-935). Vorbild: `_konfig_figur` (976-1012) wechselt bei neuer Konfiguration mitten im Spielen auf das
   neue Ziel (`spielt`: `_speichern` plus `_start`; `pausiert`/`beendet`: `_start`; unter `stumm` nur Hinweiston) und prüft schon „ist das
   nicht das zuletzt gestartete Ziel“ (1001-1002); bei fehlender Serie gibt es `return` (994). Das ist fast genau S3. Der Ton `TonSpielen` vor
   `Abspielen` ist durch `app._toene_vor_start` und Entscheidung L abgedeckt (805-819, `core.py` Rang 5/6).
3. Für P1/S4 (Track-Ebene, „Folge 2 fehlt“): ein Wissen über **fehlende** Folgen/Tracks, siehe 4.5.

### 4.5 Folgenende (S4)

`_folge_zu_ende` (711-736) setzt `beendet`, den Zeiger auf die nächste Folge (`naechste_folge`, zyklisch über **vorhandene** Folgen, `pointer.py:129-131`)
und gibt `Pausieren("folgenende")` aus. Ist Folge 2 noch nicht da, steht in `serie.folgen` nur Folge 1: Zeiger springt auf Folge 1 zurück (`n=1`,
`(0+1)%1=0`) und der Zeiger wird gespeichert. **Das wäre falsch für S4** (das Lesezeichen zeigte danach auf Folge 1, nicht auf Folge 2).
Nötig ist eine Soll-Liste: `Serie` bekommt ein Feld für die laut `serie.json` erwarteten, noch fehlenden Folgen (`library.py:283-296`
kennt `fehlend` schon; es wird nur geloggt). Das ändert `Serie` (`events.py:34`, `core-interface.md` 3.8) und die Zeigerregeln 6.3.
Die „Weiter“-Taste (`pointer.weiter`, `session._springen`) hat dasselbe Problem.

**Tracks einer Folge (P1):** `Serie.tracks` kommt von der Platte (`library._folgen_ordner`, 191-215), `Abspielen.tracks` ist die Warteschlange (`player._abspielen`, 405-446).
Kommt ein Folgen-Ordner stückweise, ist die Bibliothek mit 3 von 10 Tracks eine „komplette“ 3-Track-Folge: Nach Track 3 meldet der Player
`FolgeZuEnde`, die Sitzung setzt den Zeiger auf Track 0 der nächsten Folge. Ein Lesezeichen auf Track 5 würde als „Track fehlte → Track 0, Position 0“
verworfen (`pointer._track_und_position` 82-86). **Die Soll-Trackliste (aus `--list-only`) müsste in die Bibliothek**, oder der Kern holt Folgen-Ordner nur
ganz. Das ist die schwierigste Stelle von P1.

### 4.6 `stumm`, Ruhezeiten, Hauptknopf, Abnehmen

- **stumm** (Sitzung): `_auflegen` 446-470: unter „stumm“ startet nichts; Modus `gehalten`, Ton `hinweis`; Zeiger folgt dem neuen Ziel. Ein wartender
  Tobie unter „stumm“ sollte nicht warten (nichts würde danach spielen); `_stumm_beginnt` (1028-1035) betrifft nur `spielt`. Offene Entscheidung für den Entwurf.
- **Ruhezeiten** (`quiet`, „leiser“): Töne folgen der Grenze (`nachfuehrung.ton_pegel`, 59 ff.), „stumm“ macht aus Tönen `hinweis`
  (`core._TOENE_UNTER_STUMM` 43, `_konflikte`).
- **Hauptknopf kurz** in `pausiert`: `_ziel_start` (356-361) startet das zuletzt gespielte Ziel. Beim Warten müsste er (wie beim Lernwarten)
  ignoriert oder als „Überraschung jetzt“ gedeutet werden. Offen.
- **Abnehmen**: `_abgehoben` (622-635) setzt `figur=None` und die Warte-Felder auf `None`; `pausiert`. Der Sync läuft weiter (P3 ohnehin).

## 5. Sync-Regel (`syncregel.py`, `idle.py`)

`sync_erlaubt(klasse, am_lader, akku)` (`syncregel.py:21-33`): `home` immer; `hotspot` nur mit Lader **oder** Akku > 50 % (`HOTSPOT_AKKU_MIN_PROZENT`, 18);
sonst `(False, "regel")`; `offline`: `(False, "netz_weg")`. Es gibt **vier** Stellen, die sie benutzen:

| Stelle | Zweck |
|---|---|
| `idle._sync_bedarf` (`idle.py:254`) | entscheidet, ob aus `SyncBedarf` ein `SyncStarten` wird |
| `Sync.start` (`sync.py:369`) über `erlaubt()` (356-357), `regel_erlaubt` (145-147) | verweigert den Start mit `SyncAbgebrochen("regel")` |
| `Sync.takt` (380) | Takt-Start |
| `app._holen_abbrechen` (657) | B9-Neustart nur, wenn erlaubt |

Die Regel gilt **nur beim Start**. Ein laufender Sync wird nur bei Netzverlust (`setze_netz`, `sync.py:318-319`) oder Akku-Tiefstand (`idle.py:439-441`,
`tiefstand_prozent` 5) beendet; ein Absinken unter 50 % stört ihn nicht (AW5, Schritt 9: „läuft weiter, die Regel gilt nur beim Start“).

**Wo die Ausnahme für ein Ziel hin kann:** `sync_erlaubt` bekommt einen Parameter „nur dieses eine Ziel“ (z. B. `ziel_lauf: bool`), und bei `hotspot` ohne Lader gilt dann
`akku > warnung_prozent` statt `> 50`. Beide Aufrufer (`idle:254`, `sync:357/369`) müssten den Parameter kennen. Der Wert 10 % steht **nur** in der Konfiguration
`[strom] warnung_prozent` (`power.py:252`, `config.py:246, 372`), nicht in `syncregel` oder `idle`; er müsste durchgereicht werden (der Kern darf die Konfiguration nicht
lesen, `idle.neuer_zustand(leerlauf_abschalten)` bekommt nur einen Schalter). Der Rest der Auswahl bleibt beim Hauptlauf unter der alten Regel, weil der Ziel-Lauf
ein eigener, kurzer Lauf mit anderem Parameter wäre; **nach** dem Ziel-Lauf muss der Hauptlauf die alte Regel **neu prüfen** (Schritt dazwischen), sonst läuft er unter 50 % weiter.
Beachten: Der Tiefstand (5 %) bricht auch einen Ziel-Lauf ab (`idle.py:439`); die 10 %-Grenze wird nur beim Start geprüft, ein Lauf, der bei 12 % beginnt, liefe bis 5 %.

## 6. Töne und LED-Ring

### 6.1 Töne

Tondateien `box/sounds/<ton>.wav` (12 Stück: `start, unbekannt, fehler, hinweis, lernen_beginn, lernen_ende, akku_leer, akku_warnung, lader,
gute_nacht, pruef_ok, pruef_fehler`), dazu Sprach-Töne unter `box/sounds/sprache/`. Auslösen: der Kern gibt `TonSpielen(ton)` aus (`events.py:655-668`, Literal),
`app` reiht ihn in `Toene` ein (`sounds.py:211`, `spiele` 308 ff.). `Toene.datei` (258-264) bildet `<ordner>/<ton>.wav`; fehlt die Datei, wird der Ton
gar nicht eingereiht (WARNING, `_brauchbar` 266-280) und die Box bleibt still.

**Entscheidung J (Töne folgen der Lautstärke):** `sounds.pegel` (59-73): alle Töne außer `hinweis` und `lader` spielen mit
`min(grenze, max(TON_MINDEST=10, lautstaerke))`; `hinweis` und `lader` mit `min(grenze, max(10, min(hinweis_pegel, lautstaerke)))`
(`HINWEIS_PEGEL_TOENE`, 55). Der Pegel entsteht erst, wenn der Ton an der Reihe ist (`pegel_quelle`, `app._ton_pegel` 801-803). Ob der neue Ton wie `hinweis`/`lader`
(leise) oder wie ein normaler Ton klingen soll, entscheidet sich über `HINWEIS_PEGEL_TOENE`.

**Töne und Wiedergabe (Entscheidung L):** nie gleichzeitig. `app._toene_vor_start` stellt Töne vor `Abspielen` (805-819); der Player hält laufende Wiedergabe für einen
Ton an (`ton_pause_beginn` 248 ff.) und setzt sie fort. S3 („kurzer Ton, dann das richtige Hörspiel“) hat so schon die richtige Reihenfolge, sobald der Kern
`[TonSpielen, Abspielen]` ausgibt.

**Stellen für einen neuen Ton** (Beispiel: Name `holen`): `events.TonSpielen` (Literal 656-668); `core-interface.md` 4 (Tabelle `TonSpielen`, Zeile 375) und 8.1;
`core._TOENE_UNTER_STUMM` (43, ob der Ton unter „stumm“ zu `hinweis` wird; hier eher nicht nötig, weil unter „stumm“ nichts startet); `tools/make_sounds.py`
(`PEGEL_DB` 28 ff., Notenfolge ~57) und `tools/make_sprache.py` (69); `box/lautheit.json`; die WAV-Dateien; Tests `tests/unit/test_make_sounds.py:26` (feste Menge der Töne),
`test_lautheit.py`, `test_sounds.py`; `box-software.md` Tonliste. Der Frühdienst (`fruehton.py`) betrifft nur `start.wav` beim Booten, nicht den neuen Ton
(der „Frühton-Regeln“ aus dem Brief gibt es für andere Töne nicht).
Bei **S3** (Umschalten von der Überraschung) zusätzlich ein zweiter Ton oder derselbe: offen.

### 6.2 LED-Ring

Zustände in `led.py` (36-49): `aus, laeuft, laeuft_gluehen, pause, akku, unbekannte_karte, aufwachen, lernen, gute_nacht, stumm, leser_unterbrochen, laden, anstecken`.
`LedLogik` (290 ff.) bekommt `ZustandMelden` und die Strom-Ereignisse (`beobachte` 377-418) und entscheidet in `_zustand_ohne_laden` (520-568) nach fester Rangfolge
(Aufwachen, Akku, unbekannte Karte, Leser unterbrochen, Lernmodus, stumm, Gute Nacht, läuft, Pause, aus). Das Bild je Zustand berechnet `ring_fuer` (633-677) in einer
Funktion je Zustand (Beispiele `_lernen` 198, `_aufwachen` 266: Komet mit Schweif, `KOMET_LAENGE`/`KOMET_RUNDEN`). Übergänge werden 0,5 s überblendet (`ring`, 595 ff.); alles
unter dem Deckel 25 %. Der Takt (`LED_TAKT_S` 0,1 s, `app.py:87`) ruft das Bild ab.

**Aufwand einer Animation „lädt“: klein.** Neue Konstante und Zustandsname, eine `_laedt(t)`-Funktion (z. B. ein umlaufender Punkt mit Schweif, Komet als Vorlage), ein Zweig in
`ring_fuer` und `_zustand_ohne_laden`, `ZUSTAENDE` (49), Test in `tests/unit/test_led.py`, CUJ-Eintrag in `docs/designs/box-software.md` (CUJ 18, 949-1018). Die LogiK braucht ein
**Signal**, dass die Sitzung wartet. `ZustandMelden` hat dafür kein Feld; Optionen: (i) neues Feld `wartet_medien: bool = False` in `ZustandMelden` (`events.py:690-700`,
`core._zusammenfassung`, Vertrag `core-interface.md` 379; Standardwert, bestehende Aufrufer bleiben gültig), (ii) neuer Wert für `sitzung` (ändert `mqtt-v1.md:183` und GUI: nicht
empfohlen). Vorrang im Ring: wahrscheinlich über „Pause“, unter „Akku“/„Aufwachen“/„Lernen“; die Sitzung ist `pausiert`, deshalb muss „lädt“ **vor** dem Zweig `pausiert → PAUSE`
(560-568) stehen. Heute zeigt `pausiert` bernstein und geht nach 10 s aus (`PAUSE_ANZEIGE_S`); „lädt“ soll bis zum Start laufen, also darf keine 10-s-Regel greifen.

## 7. Tests

- **Mac-Prototyp / `sim`**: `sim.py` und `simzustand.py` simulieren Leser, Netz-Klasse und Strom (`tobibox sim net`, `sim power`; `sim.py:155-160, 362-401`), **nicht den Sync**
  (kein rsync-Ersatz). Der Mac braucht ein echtes rsync (`brew install rsync`, `pruefe_rsync` `sync.py:202-208`; Apples `openrsync` wird abgelehnt) und einen `[sync]`-Abschnitt.
- **Sync-Tests mit echtem rsync-Daemon:** `tests/sync_helfer.py` startet `rsync --daemon` auf einem freien Port (Module `medien`, `gesichert`, `nas` mit `pfad="medien"`, …).
  Langsames Holen: `sync._zusatz = ("--bwlimit=…",)` (`Sync.__init__` 284; Beispiele `tests/cuj/test_cuj09_sync.py:127, 220`, `test_cuj12_unterwegs.py:183`,
  `tests/unit/test_sync.py:429, 457`). **Damit ist „Holen dauert“ schon simulierbar**, auch für `App` (`a.sync._zusatz = (...)` nach dem Bau).
- **CUJ-Harnisch:** `tests/cuj/` (28 Dateien) nutzt `fixtures/dienst.py` (echte `App`, `FakePlayer`, `FakeToene`, `FakeLeser`, `SimUhr`) und `fixtures/stufe4.py` (Kern plus Ring und
  Bedienung); `test_cuj09b_konfig_neu.py` deckt `ziel_fehlt`/`konfig_neu` mit echtem Daemon ab, `test_cuj12_unterwegs.py` den Sync ohne Netz, `test_cuj09_sync.py` Atomizität.
  `test_app_auswahl.py:136-245` baut `holen_abbrechen`-Fälle mit gesetztem `_holen_revision`.
- **Reiner Kern:** `SitzungsHarnisch` (`tests/conftest.py:143-186`: `sende`, `takt(sekunden)`, `auflegen`, `in_zustand(...)`) für die 2-Minuten-Frist ohne Wartezeit.
- **Für W1 fehlt:** ein langsamer Daemon, bei dem die erste Datei absichtlich spät kommt, **und** ein Weg, den Zeitpunkt „Datei da“ zu steuern. Einfach: `_zusatz = ("--bwlimit=…",)`
  für langsames Holen **und** unabhängig davon Kern-Tests mit künstlichem `BibliothekGeladen`. Eine echte Sync-Simulation (Datei erscheint zur Zeit X) braucht nur einen Test-Haken, der Dateien
  in den Medienordner kopiert und `_bibliothek_neu_laden` anstößt; der Aufbau ist klein.
- Zahl der Tests heute: 3943 grün (AW5-Stand laut `abnahme_aw5.md`, B14).

## 8. Verträge und Designabschnitte, die ein Umbau vermutlich ändert

| Datei, Abschnitt | Warum |
|---|---|
| `docs/protocol/core-interface.md` 3.3 (Ereignisse `BibliothekGeladen`, Wirkung), 3.6 (neues Ereignis „Holen-Antwort“ von `app`/`idle` an `session`, falls so gebaut), 3.8 (`Serie`: Soll-Folgen, evtl. Soll-Tracks), 3.9 (interne Ereignisse), 4 (`ZustandMelden` neues Feld, `TonSpielen` neuer Ton, evtl. `SyncStarten` Grund/Ziel), 5.2 (Tabelle der vier Teilautomaten: Eingänge/Ausgänge von `session` und `idle`), 6.3 (Zeigerregeln: fehlende Folge, Folgenende mit Soll-Liste), 8.1 (Töne), 9 (Fälle: neues Warten, wie 9.8 Lernwarten, Hotspot-Ausnahme) und 11 (Konstanten: 2 min) |
| `docs/designs/box-software.md` Tabelle „Wiedergabe-Sitzung“ (1464-1506; neue Zeilen für Warten, Umschalten, Folgenende ohne Folge), Absatz „Zeiger auf eine fehlende Folge“ (1681-1692), CUJ 18 Ring (949-1018), Sync-Abschnitt „Netz, Sync, Strom“ (ab 1883), Töneliste (649 ff.) |
| `docs/designs/auswahl-je-box.md` 5.3 (Ablauf: Ziel-Kurzlauf, Neuladen nach Abbruch), 5.5 (`ziel_fehlt`-Sperren, `wartet`-Zustand, B9-Konkurrenz), 5.6 (kaum) |
| `docs/data-model.md`: **vermutlich nicht**, solange keine neue Datei unter `var/` entsteht (Filterdatei für das Ziel wäre eine; sie ist wie `auswahl.filter` flüchtig). `serie.json`-Format bleibt. |
| `docs/protocol/mqtt-v1.md`: **nicht** (S8), solange die Sitzung `pausiert` bleibt und `sync.prozent` unverändert. Ändert sich der Wert von `zustand` oder kommt ein Feld hinzu: Änderung (183). |
| `docs/designs/ha-oberflaeche.md`/`ha-websocket-v1.md`: nicht (S8). Aber: Halbe Serien in der Bibliothek erscheinen in HA-Listen, die `serien=` lesen (siehe Risiko 3). |
| `docs/plan/` Revisionsstand, `docs/betrieb/` (Eltern-Anleitung: „Tobie wartet“) |

## 9. Größte Risiken

1. **Reload mit halben Ordnern.** Ohne `serie.json` zeigt die Bibliothek Ordner mit Ordnername als ID (`library.py:267-278`; im Normallauf kommt `serie.json` **nach** den Folgen). Folgen-Ordner
   mit wenigen Tracks gelten als kürzere Folge (Abschnitt 4.5). Lesezeichen verschwinden („Track fehlte“). Gegenmittel: Ziel-Kurzlauf holt `serie.json` **zuerst** und ganze Folgen-Ordner;
   Reload nur nach vollständigen Folgen.
2. **S4 braucht Soll-Wissen.** Ohne Soll-Folge springt der Zeiger nach Folge 1 auf Folge 1 und speichert das als Lesezeichen (4.5). Ändert `Serie` und `pointer.py`.
3. **Teil-Serien werden sichtbar** in `tobibox status`, HA (Medien, „Gehört“, Statusfeld `folge`), Bibliothek-Zähler und `weicht_ab` (`auswahl.py:667 ff.`): Nach einem Kurzlauf liegt eine Serie mit
   einer Folge da; `weicht_ab` meldet „ausgewählter Eintrag fehlt“ erst nach dem Hauptlauf (kein Falschalarm, weil `folgen_ziele` nur Folgen-Ziele schont: **Annahme**, prüfen).
   Außerdem: Eine Serie mit nur einem Teil der Folgen gilt sonst als gewollt gekürzt; mitten im Hauptlauf unterscheidet nichts zwischen „noch unterwegs“ und „weggelassen“.
4. **Abbruch trifft Löschen nicht, aber Wartezeit der Planphase.** Der Hauptlauf bricht nur im Holen ab (1.6). Läuft er in Liste/Trockenlauf (über das Relais Minuten), wartet das Ziel.
   Dauer unbekannt, **messen**.
5. **Halber Zustand nach Abbruch:** Bei Abbruch ohne Löschen lädt `app` die Bibliothek nicht neu (`app.py:612`); bei Ziel-Kurzlauf oder B9-Abbruch bleiben geholte Dateien unsichtbar bis zum
   nächsten Lauf. Ändern.
6. **Dopplung der Quelle der Wahrheit „Holen geht“.** `idle` (Regel), `app` (Revisions-Sperre, `_ziel_fehlt_gesperrt`), `Sync` (`erlaubt`, Quelle erreichbar) entscheiden getrennt.
   Der Kern bekommt sonst nie eine eindeutige Antwort (S5 „sofort Überraschung“). Eine neue Rückmeldung muss alle drei abdecken (inkl. `SyncAbgebrochen("regel"|"netz_weg"|"quelle_fehlt"|…)` im
   Ziel-Lauf).
7. **`_bibliothek_laedt`-Verwerfen** (780-781) kann die letzte Datei verpassen (3.2).
8. **Zeigerzustand und Gehört beim Umschalten (S3):** Das Umschalten ist ein `Abspielen` einer anderen Serie; `gehoert.beobachte` (`app.py:548`) und `ZeigerSpeichern` für die Überraschung laufen mit.
   Nicht untersucht, ob „Gehört“ die kurze Überraschung als Sitzung zählt (Annahme: wie bisher beim Rückfall).
9. **Parallele rsync-Läufe** nicht tragbar (Abschnitt 1.5): Partial-Falle, Aufräumen von `.rsync-tmp`, ein Abbruchpfad. Nur sequentiell.
10. **Akku:** Die S6-Ausnahme gilt am Start; ein Lauf läuft bis 5 % (`idle.py:439`). Das Hotspot-Holen unter 50 % verlängert die Laufzeit der Box im Rucksack (AW5: Schritt 9, 72 °C, Drosselung).
    Entscheidung Tobias schon getroffen (S6), aber „laufender Lauf bei 12 % → 5 % Abbruch“ ist eine Folge, die der Entwurf nennen sollte.
11. **rsync-Reihenfolge-Beobachtungen stammen von rsync 3.5.2 am Mac.** Alphabetische Reihenfolge ist stabiles rsync-Verhalten (Dateiliste wird sortiert), aber den Pi-rsync kurz gegenprüfen.
12. **Nichts im Brief zu `Abspielen` auf eine Datei, die MPD noch nicht kennt:** funktioniert bereits (Player-Update nach „No such“, bis 5 s), kann aber bis zu 5 s zusätzlich kosten. Messen.

## 10. Was ich nicht geprüft habe

- Zeiten am Pi und über das Relais (Planphase, `update`, Reload einer Serie).
- Verhalten des Pi-rsync mit `--files-from`; ich habe nur Filterdateien und `--files-from` am Mac gemessen.
- Ob `weicht_ab` (`auswahl.py:667`) nach einem Kurzlauf Falschalarme auslöst.
- `gehoert.py` im Einzelnen (Sitzungszählung bei kurzer Überraschung).
- `docs/timing.md` (Zeitgrenzen für „Tobie spielt in 3 s“: ein Warten mit Animation ist eine neue Ausnahme dazu).
