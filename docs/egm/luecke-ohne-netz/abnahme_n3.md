# Lücke ohne Netz: Abnahme N3 an Box 1

Stand 10.12. (läuft) · Grundlage: `docs/designs/luecke-ohne-netz.md` Abschnitte 4 bis 6 · Code: N1 (HA), N2 (Box), Commits folgen.
Ablauf wie immer: ein Schritt im Chat, Tobias meldet, dann der nächste. Netz: Handy-Hotspot; „Netz weg“ heißt Hotspot aus.
Zuhause: vorher dem Heim-Profil das automatische Verbinden nehmen (`nmcli connection modify … connection.autoconnect no`), sonst springt die Box bei Hotspot aus ins Heim-WLAN; am Ende zurück auf `yes`.
Reihenfolge des Einspielens (E8): **zuerst HA** (HA-Terminal, von GitHub), dann Box 1.

Hilfsbefehl auf dem Pi (wie P1-A): `ende <s>` springt auf `<s>` Sekunden vor das Ende des laufenden Tracks.
Journal: `journalctl -u tobiboxd -f -o short-precise | grep -E "medien_warten|luecke|still|ring|ziel|folge_zu_ende|zeiger"`

| Nr. | Schritt | Erwartung | Ergebnis |
|---|---|---|---|
| 1 | HA einspielen, Neustart nach Tobias' Ja; Geräte-Seite ansehen | Karte Box 1 wie vorher, kein Fehler im HA-Protokoll | 10.12., e11c822 über das HA-Terminal, Neustart 08:57; Seite um 08:59 da, liefert die neuen Sätze; im Protokoll nur „custom integration“; Karte wie vorher (Tobias). **Bestanden** |
| 2 | Box 1 aktualisieren (`git pull`, `sudo deploy/pi/install.sh`) | Dienst `bereit`, kein ERROR | 10.12., `tobibox status`: läuft, Sitzung leer, HA verbunden, Leser ok, keine Fehler im Protokoll. **Bestanden** |
| 3 | Folgenende mit liegendem Tobie: kurze vollständige Folge bis zum Ende laufen lassen (`ende 5`), Tobie liegen lassen | HA: „Box 1: Die Folge ist zu Ende. Der Tobie liegt noch auf.“; nach Abheben: ~~„… Es liegt kein Tobie auf.“~~ „Box 1 ist pausiert bei „…“.“ (Abheben aus `beendet` führt nach `pausiert`, `session._abgehoben`; Satz Nr 5 „wie heute“; die Erwartung im Plan war falsch, N3-B2) | 10.12., Test-Karte, Serie d13d530e23ad, Einzeldatei #063 als Box-Kopie (3 Stücke): `folge_zu_ende` 09:46:15, Zeiger `folgenende`; HA zeigt den Satz `beendet_liegt` (Bild). Nach Abheben: Sitzung `pausiert`, HA „Box 1 ist pausiert bei „1Trim-…#063.mp3“.“ **Bestanden**; Nebenbefund N3-B1 (Zeiger in Stück-Zählung) |
| 4 | Track-Lücke ohne Netz (CUJ P1A-B2): Test-Karte auf neue Folge, nach dem Start `ende 30`, Hotspot aus, Track-Ende abwarten | 5 s still (Ring „spielt“), dann Ansage „Hier geht es gleich weiter.“, Ring `still`; Zeiger auf dem fehlenden Track. HA sieht die Box ohne Netz nicht (Satz Nr 2 „offline“, wie heute); den Satz „wartet auf den Rest“ zeigt HA erst, wenn die Box wieder verbunden ist und noch still wartet. Das Journal ohne Netz danach mit `journalctl --since` lesen | 10.12., Test-Karte auf Folge „Die drei ??? Kids – Radio Rocky Beach“, Hotspot; Netz trennte ein Warte-Skript am Pi 4 s nach dem Start (`nmcli device disconnect wlan0`, Rückkehr nach 8 min per `systemd-run`). Start 10:22:00 auf Track 1 (Lesezeichen aus P1-A), Ziel-Ende `netz_weg` (2 Dateien neu). `folge_zu_ende` 10:22:31 → `medien_warten` `am_ende` Track 2 `ohne_holen`, Sync `ignoriert` `zu_frueh` (gilt als „später“), sofort `luecke_still` `beginn`, Ring `still`; Zeiger Track 2 bei 0 s. Ansage gehört (Tobias). Die 5 s stille Frist entfiel, weil die Absage des Syncs gleich kam (Design 4.1 Punkt 4: `ZielHolen(ende)` „später“ beendet die Frist); Grund im Journal `zu_frueh` statt `offline` (idle prüft „zu früh“ vor dem Netz), ohne Folgen. HA ohne Netz nicht geprüft. **Bestanden** |
| 5 | Hauptknopf im stillen Warten | Ansage noch einmal, kein Sprung | 10.12.: in der ersten Runde ausgelassen (der Knopf ist am Board `tobibox sim key haupt`, ohne Netz kein SSH); folgt in der Runde mit Schritt 8 und 9 per `systemd-run` |
| 6 | Abheben, 3 min warten, wieder auflegen (Netz weiter aus) | kein Sprung über die Lücke; nach 5 s stilles Warten, Zeiger unverändert (GB-1) | 10.12.: abgehoben 10:24:11 (Ring `laden`), wieder aufgelegt 10:25:31 (80 s statt 3 min; die 2 min von K3 laufen ab dem Auflegen, nicht ab dem Abheben). Neuer Vorgang: `medien_warten` `am_ende` Track 2 `ohne_holen`, `luecke_still` Grund `offline`, Ring `still`, Ansage gehört, nichts gespielt. Kein neuer Zeiger. Bis zur Rückkehr des Netzes (5 min) kein Sprung über die Lücke (GB-1). **Bestanden** |
| 7 | Hotspot wieder an, Tobie liegt | Ton `holen`, Ring `laedt`; spielt von selbst am fehlenden Track weiter | 10.12.: Netz zurück 10:30:41 (`hotspot`), Sync `takt` mit Ziel, Ring `laedt`, Ton `holen` gehört; 10:31:07 spielt Track 2 von vorn, Zeiger läuft weiter (Track 2, 29,7 s). Der Satz in HA während des Holens wurde nicht angesehen. **Bestanden** |
| 8 | Folgen-Lücke (Serien-Tobie): Serie mit fehlender nächster Folge, letzte vorhandene Folge ans Ende (`ende 30`), Hotspot aus | stilles Warten an der fehlenden Folge, keine Folge übersprungen (L2) | |
| 9 | „Vor“ am letzten Track vor der fehlenden Folge (Netz aus) | hält an, stilles Warten (T2) | |
| 10 | Am Akku: stilles Warten 30 min liegen lassen (ohne Strom) | Box bleibt 30 min an, danach nach 10 min aus; Lesezeichen bleibt (T1). Kann über Nacht oder nebenher laufen | |
| 11 | Lautheit Stufe 1 (aus `docs/betrieb/lautheit.md` 4): eine getaggte und eine ungetaggte Datei spielen | MPD meldet den Tag (`replay_gain_status`), Pegelunterschied hörbar bzw. im Protokoll | |

Hinweise:
- Schritt 10 ist lang; er kann als letzter Schritt nebenher laufen.
- Schritt 11 gehört zur Lautheit (offen seit 08.12.) und nutzt dieselbe Sitzung am Pi.

## Befunde

| Nr. | Befund | Entscheidung |
|---|---|---|
| N3-B1 | Schritt 3: `zeiger_gespeichert` zeigte track 1 und 2 für die Folge „…#063.mp3“; Verdacht: Zeiger in der Zählung einer Box-Kopie. Am Pi geprüft: Es ist keine Box-Kopie, sondern ein Test-Ordner (Serie und Folge heißen wie die Datei) mit drei Tracks `1Trim…`, `2Trim…`, `3Trim…`. Die Zeiger stimmen. P3 läuft (e11c822, `im_original` da). | **Kein Fehler**, geschlossen 10.12. |
| N3-B2 | Schritt 3: Nach dem Abheben aus `beendet` meldet die Box `pausiert` (Vertrag `core-interface.md` 9 Punkt 3: `pausiert`, `beendet`, `gehalten` werden ohne Tobie zu `pausiert`), HA zeigt „pausiert bei „…““ statt „bereit“. So entworfen; die Erwartung in diesem Plan war falsch. | Tobias 10.12.: **Die Box meldet, ob die Folge vorher fertig war, und HA sagt dann „bereit“.** Vertragsänderung (`mqtt-v1.md` Status, `ha-oberflaeche.md` 5.1.1); kleiner Entwurf nach der Abnahme N3 |
