# Code-Review P2 (HA Ordner-Kopie), Commit `deed801`

Stand: 10.12. Prüfer: Goldfisch (Sonnet). Maßstab: `docs/designs/start-polster.md` 6.1, 6.2, 6.6, 9 (HA-Teil), `data-model.md` 5 und 5a,
`ha-websocket-v1.md`, `mqtt-v1.md` 3.3 und 3.9; Gegenstück `box/src/tobibox/kopie.py` (`parse_stuecke`), `library.py`.
Pfade unter `homeassistant/custom_components/tobibox/`, Zeilen nach Stand `deed801`.

## Ergebnis in einem Satz

Kein Befund hoch. Die Kopien, die HA baut, sieht die Box als gültig (Feldnamen, Reihenfolge, `quell_start_s`, Toleranzen und Sortierung stimmen; die Tests halten
`pruefe_stuecke` gegen die echte `parse_stuecke`). Veraltet, Wiedergefunden und Papierkorb sind in sich stimmig; bestehende Einzeldatei-Kopien ändern sich nicht.
Es bleiben **0 hoch, 3 mittel, 7 niedrig** und einige Testlücken.

## Testlauf

Volle Python-Reihe in `homeassistant/` (`.venv-test/bin/python -m pytest`, Python 3.14.6, mit echtem ffmpeg): **2868 bestanden, 1 rot, 13 übersprungen** in 12 min 14 s.
Der eine rote Test ist der bekannte `tests/test_ffprobe.py::test_tags_ogg_stehen_im_strom` (ffmpeg dieses Rechners kann `libvorbis` nicht, Rückgabewert 8 beim Erzeugen der Testdatei).
Die 26 neuen Tests in `tests/test_boxkopie_ordner.py` sind alle grün. Die Frontend-Tests (`tests/frontend/*.mjs`, Node) habe ich nicht gesondert gestartet.

## Geprüft und in Ordnung (kurz, damit niemand es doppelt prüft)

- **Box nimmt die Kopie an:** `baue_stuecke` schreibt `quell_track` und `quell_start_s` je Stück, `quelle.tracks[]` mit `datei`, `bytes`, `mtime_ns`, `dauer_s`, `titel` immer
  (`null`), kein `kapitel` bei `tracks`. `pruefe_stuecke` (HA) und `parse_stuecke` (Box) prüfen dieselben Regeln (erstes Stück Track 0 bei 0, Track steigt nur um 1 und beginnt
  bei 0, letzter Track hat ein Stück, Summe je Track ±2 s, `START_TOLERANZ_S` 0,5). Der Test `beide_gueltig` zieht beide gegeneinander.
- **Reihenfolge:** HA (`_lies_tracks`, `lese_fassung`, `stat_folge`) und Box (`library.py:113`, `sortiere_natuerlich`) nutzen denselben Schlüssel (Zeichen für Zeichen gleich).
  Namen stehen als reiner Dateiname in `quelle.tracks` (`tracks_in_ordner` kennt keine Unterordner), also kein Pfad mit Unterordner.
- **Nummerierung:** `breit` (ab 1000 Stücken) wird vor dem ersten ffmpeg-Lauf aus der Summe der Pläne bestimmt und gilt für `-segment_start_number` und `baue_stuecke` gleich.
- **Signatur:** `lese_fassung` (Platte, `lege_ab`, `lese_befund`), `fassung_aus_stat` (Speicher) und `_quelle_dict` (Bau) rechnen `bytes` = Summe, `mtime_ns` = größte, Liste in
  natürlicher Reihenfolge gleich. Ein nicht lesbarer Track gibt in `stat_folge` keine Auskunft statt eines falschen „veraltet“ (`len(signatur) != tracks`, `boxkopie.py:254`).
  Eine Folge wird dadurch nie endlos neu gebaut: Bau, `lege_ab`, `_pruefe_serie` und `_nach_pruefung` vergleichen dieselbe Signatur.
- **Einzeldatei-Bestand:** `fassung_passt` verlangt bei Einzeldatei nur `bytes` und `mtime_ns` (Store ohne `tracks` bleibt gültig, kein Neubau); `_store_quelle` hängt `tracks`
  nur bei `kopie_art = tracks` an; `KOPIE_ARTEN` ersetzt die zwei Stellen (`medieninfo.py:234`, `pruefe_stuecke`). Die einzige Wirkung auf den Bestand ist die Schwelle 20 → 10 MB
  (gewollt): Einzeldateien zwischen 10 und 20 MB werden neu Kandidaten, vorhandene Kopien bleiben.
- **Fähigkeits-Sperre:** `_ist_kandidat` (`boxkopie.py:989`), `_arbeite` (`ordner and not darf_tracks`, `boxkopie.py:1270`) und `kopien_buendeln(darf=…)` wirken nur aufs Neu-Aufnehmen;
  `behalten` (Bestand in `kopien`), `folge_weg` und `_nach_pruefung` hängen an keiner Fähigkeit.
- **Schlange und Zähler:** `schlange_zaehler` summiert `auftrag.groesse` (Summe aller Tracks, beim Bau frisch gelesen); eine Ordner-Folge ist ein Auftrag. Die Schlange `boxkopie`
  bleibt getrennt von den Hörkopien. Das Feld heißt weiter `dateien` (Vertrag unverändert).
- **Kontingent:** 500 GB, Prüfung vor jedem Bau aus dem Store; Ordner-Kopien zählen über `gesamtbytes`. Platzprüfung über die Summe auf HA-Temp und NAS (`boxkopie.py:549`, Faktor 1,2).
- **Frontend:** Texte „Folgen“ statt „Dateien“ und die Tests dazu stimmen; `FolgenStat` bleibt aus dem WebSocket-Objekt heraus (`_folge_objekt` entpackt `*_intern`).

## Befunde

### CP2-1 (mittel): Fehler, die sich nicht ändern lassen, werden alle 6 h und bei jedem Start neu gebaut, bei Ordner-Folgen mit allen Tracks

Fundstelle: `boxkopie.py:1185` (`_ist_endgueltig` kennt nur `KEIN_MP3`), `boxkopie.py:1381` (`_plane_wiederholen`), `boxkopie.py:1225` (`_einreihen_wenn_noetig`),
`boxkopie.py:1146` (`_pruefe_serie`), `boxkopie.py:418-460` (`_untersuche_track`).

Szenario: Eine Ordner-Folge hat neben den großen Tracks einen kaputten oder leeren Bonus-Track (`ffprobe` ohne Audio), oder einen VBR-Track bei fehlendem `libmp3lame`, eine Summe über
`DAUER_DECKEL_S` oder einen zu langen Ordnernamen. Jeder Versuch beginnt wieder mit Durchgang 1: ein `ffprobe` je Track und, wo der Kopf fehlt (kein Xing/Info), ein **volles Dekodieren**
(`messe_dekodiert`, Zeitgrenze bis zur halben Dauer) für jeden Track vor dem schlechten. Bei einem Ordner mit 20 Tracks ist das bei jedem Neustart und alle 6 h Last auf NAS und HA-Rechner, ohne
dass sich das Ergebnis ändern kann. Bei Einzeldateien war der Preis ein Probe-Lauf, hier ist es die ganze Folge der Tracks.

Vorschlag: Für Gründe, die nur von der Fassung abhängen (`KODIEREN_FEHLGESCHLAGEN` aus `_untersuche_track`, `ZU_LANG`, `NAME_ZU_LANG`, `VBR_OHNE_LAME`), nur dann wiederholen, wenn sich die Signatur
geändert hat (`fassung_passt(fassung, store["quelle"])` geht jetzt auch für Ordner, weil `quelle.tracks` im Fehler-Eintrag steht; bei `NAME_ZU_LANG` und dem Fehler nach `VERALTET_MAX` steht dort nur
`bytes` und `mtime_ns = 0`, die brauchen einen eigenen Weg). „Neu erzeugen“ und eine geänderte Fassung bleiben die Gründe zum Wiederholen. Mindestens: in `_untersuche_track` das teure
`messe_dekodiert` erst machen, wenn die billigen Prüfungen **aller** Tracks (ffprobe, Endung, Codec) durch sind.

### CP2-2 (mittel): Ein laufender Bau wird nicht abgebrochen, wenn die Folge inzwischen weg ist oder sich ändert

Fundstelle: `boxkopie.py:1270` (`_arbeite`), `boxkopie.py:1394` (`folge_weg` nimmt nur Wartende aus der Schlange, `_aus_schlange`), `boxkopie.py:505-636` (`baue_kopie` prüft nur `halter["abgebrochen"]`).

Szenario: Tobias löscht, verschiebt oder ordnet eine Ordner-Folge neu ein, während sie gebaut wird. `folge_weg` entfernt den Store-Eintrag und die wartenden Aufträge, der **laufende** Auftrag
(`self._laeuft`) wird bis zum Ende gebaut (bei einer langen Ordner-Folge viele Minuten, beim ersten Bau nach P2 nicht gemessen) und erst in `lege_ab` mit `VERWORFEN` verworfen. Das gleiche gilt, wenn
ein Track dazukommt: der Bau läuft zu Ende und endet in `VERALTET`, danach bis zu zweimal noch einmal (`VERALTET_MAX` = 3). In der Zeit steht die ganze Schlange (eine Datei zugleich).

Vorschlag: `folge_weg` und `serie_weg` setzen für den laufenden Auftrag eine Marke (`halter["verwerfen"] = schluessel`); `baue_kopie` prüft sie dort, wo es `halter.get("abgebrochen")` schon tut,
und beendet den ffmpeg-Prozess über `_beende`. Billiger: vor jedem Track in Durchgang 3 `lese_fassung` gegen `quelle_dict` halten und mit `VERALTET` aufhören, statt erst in `lege_ab`.

### CP2-3 (mittel): Gültige Kopie fällt beim ersten Schritt einer wachsenden Ordner-Folge weg, Neubau mitten im Kopieren (kein Entprellen)

Fundstelle: `boxkopie.py:1046-1075` (`_nach_pruefung`), `boxkopie.py:1394` (`folge_weg(neu_bauen=True)`), `boxkopie.py:1447` (`_loesche`), `boxkopie.py:1341-1362` (`_merke_ergebnis`).

Szenario: Tobias kopiert 20 neue Tracks per SMB in einen Folgen-Ordner (Minuten). Die Prüfung der Freigabe (alle 10 min, auch `medien/pruefen`) sieht nach dem ersten Track eine andere Signatur:
die Kopie wird sofort aus dem Store genommen und aus `kopien` entfernt (die Box fällt aufs Original zurück), `.box/<folge>/` wird nach 10 s gelöscht und der Neubau beginnt **sofort**, mitten im
Kopieren. Er endet mehrfach in `VERALTET`, danach `ORIGINAL_AENDERT_SICH` und 6 h Pause. Die Entscheidung ist richtig (die Kopie passt nicht mehr), aber die Folge ist bis zu 6 h ohne Kopie, obwohl das
Kopieren längst fertig ist. Bei einer Einzeldatei ist das Fenster eine Datei, bei einer Ordner-Folge sind es viele.

Vorschlag: Eine geänderte Signatur zählt erst, wenn sie bei zwei Prüfungen in Folge gleich war oder die größte `mtime_ns` mehr als etwa 60 s zurückliegt (Muster wie `_halten` in der Auswahl).
Zusätzlich in `_merke_ergebnis` nach `VERALTET_MAX` die Wiederholung früher planen (z. B. 15 min statt 6 h).

### CP2-4 (niedrig): Ein Fehler wartet bis zu 6 h, auch wenn der Nutzer das Original inzwischen repariert hat

Fundstelle: `boxkopie.py:1046` (`_nach_pruefung` nur Zustand `fertig`), `boxkopie.py:1225` (`_einreihen_wenn_noetig`), `boxkopie.py:1146` (`_pruefe_serie`: `fehler` und `_versucht` und nicht fällig → weiter).

Szenario: Eine Ordner-Folge hat Zustand `fehler` (z. B. kaputter Track). Tobias ersetzt den Track. Nichts vergleicht die neue Signatur mit der im Fehler-Eintrag; der Bestandslauf hält den Versuch
über `_versucht` und die 6-h-Regel zurück. Die Kopie kommt erst nach bis zu 6 h oder einem Neustart.

Vorschlag: In `_nach_pruefung` auch `fehler`-Einträge mit `tracks` in `quelle` gegen `fassung_aus_stat` halten; bei Abweichung `_versucht.discard` und `_einreihen_wenn_noetig`. Hängt mit CP2-1 zusammen.

### CP2-5 (niedrig): Fähigkeit `boxkopie_tracks` kommt, während der Bestandslauf gerade einreiht: schon geprüfte Serien holt niemand nach

Fundstelle: `boxkopie.py:914-935` (`status_gesehen`), `boxkopie.py:1079` (`_plane_bestand` kehrt zurück, wenn `_bestand_task` läuft).

Szenario: Die Box meldet `boxkopie_tracks` zum ersten Mal (Box-Update, Neustart der Box), während der Bestandslauf gerade durch die Serien geht. `_tracks_bereit` wird `True`, aber `_plane_bestand(0)`
tut nichts, weil der Lauf noch aktiv ist. Serien, die der Lauf schon hinter sich hat (`_ist_kandidat` → `darf_tracks` war falsch), bekommen ihre Ordner-Folgen erst beim nächsten Start, bei einem fälligen
Fehler (`_plane_wiederholen`) oder durch Auslöser 1/2/„anstoßen“. Das Fenster ist klein (der Lauf reiht nur ein, er baut nicht); im Normalfall (Box zuerst, dann HA) tritt es nicht auf.

Vorschlag: Am Ende von `bestandslauf` prüfen, ob `darf_tracks` seit dem Beginn von falsch auf wahr gewechselt ist, und dann einen zweiten Lauf mit 0 s planen.

### CP2-6 (niedrig): `pruefe_stuecke` (HA) lässt NaN und unendlich durch, `parse_stuecke` (Box) nicht

Fundstelle: `boxkopie_plan.py:501` (`_zahl` ohne `math.isfinite`), Gegenstück `box/src/tobibox/kopie.py:104-105`.

Szenario: Heute kann HA so etwas nicht schreiben (`_untersuche_track` und `plausibel` weisen jede Dauer ab, die nicht `> 0` ist, und NaN ist nie `> 0`), aber die Zusage „HA und Box prüfen gleich“ (P49)
gilt nur, solange das so bleibt. Eine von Hand oder fremd geschriebene `stuecke.json` mit `NaN` wäre für HA gültig (`lese_kopie` → „wiedergefunden“, `fertig`), die Box lehnt sie ab und spielt das Original.

Vorschlag: `_zahl` mit `math.isfinite` angleichen; einen Fall mit `NaN` bei `dauer_s` und `quell_start_s` in `test_pruefe_stuecke_tracks_gueltig_und_jede_zusatzregel_einzeln` ergänzen
(`beide_gueltig` fängt jede Abweichung).

### CP2-7 (niedrig): Toleranz je Track ohne Reserve zwischen Bau und Prüfung

Fundstelle: `boxkopie.py:620` (`plausibel(…, BOXKOPIE_SUMME_TOLERANZ_S = 2)`) gegen `boxkopie_plan.py:38` (`TRACK_TOLERANZ_S = 2.0`) und `kopie.TRACK_TOLERANZ_S` (Box).

Szenario: Der Bau lässt eine Abweichung von 1,9996 s zu (gegen die ungerundete Dauer); `baue_stuecke` rundet die Dauern der Stücke und des Tracks auf drei Stellen, `pruefe_stuecke` rechnet mit den
gerundeten Werten und kann 2,0003 s sehen. Ergebnis: `UNPLAUSIBEL` erst nach dem vollen Bau. Praktisch sehr selten (Rundung höchstens `0,0005 × Stücke`).

Vorschlag: Beim Bau eine kleine Reserve (z. B. `BOXKOPIE_SUMME_TOLERANZ_S - 0.1`), oder `pruefe_stuecke` je Track direkt nach dem Messen. Nur zur Kenntnis.

### CP2-8 (niedrig): Doku und Entwurf sagen „Track unter 3 Minuten bleibt ein Stück“, der Code lässt Tracks bis 6 Minuten (außer dem ersten) ein Stück bleiben

Fundstelle: `boxkopie_plan.py:313-318` (`braucht_pausen_track`), `docs/betrieb/box-kopien.md` Abschnitt 1, `docs/designs/start-polster.md` 6.2 (Bau, erster Punkt).

Szenario: Bekannte, begründete Abweichung des Bauers (die erste Marke liegt bei 5 min, nur das erste Stück der ganzen Folge hat die 2-min-Marke). Für den Start harmlos (5,5 min bei 128 kbit/s sind
etwa 5,3 MB), aber die Betriebsanleitung und der Entwurf sagen etwas anderes.

Vorschlag: Doku und bei der nächsten Revision den Entwurf auf „ein Track bis etwa 6 Minuten bleibt ein Stück, nur der erste Track der Folge wird ab etwa 3 Minuten geteilt“ umstellen.

### CP2-9 (niedrig): Abbruch (`abbrechen`) greift nur zwischen Schritten; die Messschleife läuft ohne Prüfung

Fundstelle: `boxkopie.py:597-613` (Schleife `for name in sorted(erwartet)`: im Kodier-Zweig keine Prüfung von `halter["abgebrochen"]`).

Szenario: Beim Beenden der Integration läuft bei einem Track mit hunderten Stücken die Messschleife (je ein `ffprobe`, bis 30 s Zeitgrenze) zu Ende, bevor der Executor-Thread zurückkehrt. HA-Beenden
wartet darauf. Bei 100 Stücken Sekunden, nicht mehr.

Vorschlag: In der Schleife `if halter.get("abgebrochen"): rmtree; return WEG` ergänzen (eine Zeile, wie im Copy-Zweig).

### CP2-10 (niedrig): Serien-Sperre beim Ablegen hält die Serie so lange wie das Kopieren der ganzen Ordner-Kopie

Fundstelle: `boxkopie.py:1315-1337` (`_lege_ab` unter `hub.medien.sperren(serie_id)`), `boxkopie.py:640-675` (`lege_ab` kopiert alle Stücke und prüft jede Größe).

Szenario: Eine Ordner-Kopie hat hunderte Stücke (bis über 1 GB). Das Kopieren aufs NAS läuft unter der Serien-Sperre; Upload, Einsortieren, Umbenennen und „neu erzeugen“ in derselben Serie warten,
solange es dauert (bei einer Einzeldatei waren es zehn bis fünfzig Stücke). Die Auswahl und andere Serien sind nicht betroffen.

Vorschlag: Nur der Hinweis; falls P4 lange Sperrzeiten zeigt: in `.box/<folge>@<kennung>/` ohne Sperre kopieren und unter der Sperre nur die Fassung noch einmal lesen und umbenennen.

## Testlücken

- **Kontingent und `kein_speicher` mit einer Ordner-Folge** (Platz über die Summe, `boxkopie.py:549`, Kontingent `boxkopie.py:1284`): nur die Einzeldatei-Tests decken sie ab.
- **`NAME_ZU_LANG` und `ZU_LANG` über die Summe** (`boxkopie.py:525`, `:545`) mit einer Ordner-Folge.
- **Nummerierung über 1000 Stücke mit echtem ffmpeg**: nur auf Plan-Ebene (`test_nummerierung_vierstellig…`, `test_ffmpeg_befehl…`), nie ein Bau mit vierstelligen Namen samt `lege_ab` und `lese_kopie`.
- **Alle Tracks nur geschnitten** (`kbit` = `null` ohne Mischung) und **Summe je Track gegen `dauer_s`** (ein Track unplausibel, die übrigen gut).
- **`neu_erzeugen` für eine Ordner-Folge** (Befehl 45, `kopie = "box"`).
- **`_nach_pruefung` mit veralteter `info.platte`** und der Wettlauf „Prüfung läuft, Bau wird fertig“.
- **Abbruch des laufenden Baus** bei `folge_weg` und beim Beenden (CP2-2, CP2-9).
- **Fehler-Eintrag mit `tracks` und `_ist_endgueltig`** als Ablauf („kein_mp3“, Track später durch ein echtes mp3 ersetzt), nur die Fassungsfunktion ist getestet.
- **NaN und unendlich** in `pruefe_stuecke` (CP2-6).
- **Ordner-Folge mit genau einem Track** (≥ 10 MB) und **Track-Namen mit Umlauten (NFC und NFD)** im Bau und im Veraltet-Vergleich.


## Resolve (PL, 10.12.)

Behoben in 66e63f5: CP2-1 (feste Fehler nur bei geänderter Fassung; Nebenwirkung: alte Einträge `kodieren_fehlgeschlagen` mit echter Fassung gelten jetzt als fest, Neuversuch über „neu erzeugen“), CP2-2 und CP2-9 (Abbruch), CP2-3 (Entprellen 60 s, Pause 15 min), CP2-4, CP2-5, CP2-6, Testlücken. CP2-8: Doku und Design nachgezogen (514fbe8). Bleiben: CP2-7 (Toleranz, beobachten in P4), CP2-10 (Sperre beim Ablegen, niedrig).

**CP2-10 Behoben: 4d1ab07** (10.12.): `lege_ab` ist geteilt. `kopiere_vor` kopiert ohne Serien-Sperre in `.box/<folge>@<kennung>/` (`stuecke.json` als letzte Datei); unter der Sperre prüft `veroeffentliche` die Fassung noch einmal (`VERALTET`/`VERWORFEN`) und benennt um. `_raeume_auf` lässt eine Serie mit laufendem Ablegen aus (`_ablegend`). Verträge unverändert; der Satz „Ablegen unter der Serien-Sperre“ in `schneller-start.md` 4.2 Schritt 6 gilt jetzt nur noch für das Umbenennen. Nur HA einzuspielen.
