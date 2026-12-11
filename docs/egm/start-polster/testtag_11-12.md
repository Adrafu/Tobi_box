# Testtag 11.12. (nur Hotspot)

Stand 10.12. abends. Grundlage für die Tests mit Tobias am 11.12. Wir gehen sie wie immer **Schritt für Schritt im Chat** durch; diese Liste ist nur die Übersicht.

Umgebung: Kein Heim-WLAN. Box 1 und Mac hängen am Handy-Hotspot. SSH zur Box über ihren `.local`-Namen (Mac im selben Hotspot). HA über die HA-App am Handy. Über Nacht läuft zuhause der Bestandsbau weiter (HA baut Box-Kopien, Box 1 holt sie).

Hilfen am Pi (nach dem Einspielen in T0): `source ~/Tobi_box/box/tools/test_helfer.sh`, dann `hilfe`.

## T0 Einspielen (über den Hotspot)

- **Fester Stand `511b192`** (mit P4-B1, Hilfen und Ring-Treiber, **ohne** das neue Update-System U2): `cd ~/Tobi_box && git fetch && git checkout --detach 511b192 && sudo deploy/pi/install.sh && tobibox status`
- Nicht `git pull` auf den neuesten Stand: ab a28281b stellt `install.sh` die Box auf Stände unter `releases/` um (Umstieg U2); das kommt erst nach dem Code-Review, nicht über den Hotspot am Testtag (Projektleitung 10.12. nachts).
- Stand prüfen: `git -C ~/Tobi_box log -1 --oneline` zeigt `511b192`.
- In `/opt/tobibox/config/tobibox.toml` unter `[strom]` die Zeile `pisugar_einstellungen = false` setzen und `sudo systemctl restart tobiboxd`: Die PiSugar-Einstellungen beim Start haben in `511b192` noch Fehler (CR-R1 bis CR-R4, behoben erst in 7a30995, nach dem Update-Umbau).
- HA bleibt unverändert.

## Ergebnisse 11.12.

- **T0 bestanden** (08:20): Stand `511b192`, Dienst läuft, HA über Hotspot verbunden. Vor dem Eintrag `pisugar_einstellungen = false` setzte der Neustart durch `install.sh` die PiSugar-Einstellungen einmal (Antippen-Schutz aus, Einschalten bei Strom an: gewollt; `button_enable` kurz/lang: unschädlich). Meldung „Strom abgezogen“ war eine Powerbank, die abschaltete.
- **T1-B1 (Befund, B-210):** Hotspot 1 min aus und wieder an: Box kam nicht zurück, auch nicht nach zwei Neustarts der Box. Journal: Einbuchen klappt, WPA-Anmeldung läuft in die Frist („association took too long“), NetworkManager bricht mit `no-secrets` ab und versucht es danach nie mehr. Erst ein Neustart des iPhone-Hotspots half. T1 wird mit `nmcli connection down/up` an der Box wiederholt (ohne Hotspot-Neustart).
- **T1-B1, Eingrenzung (09:04 bis 09:10):** Auch `nmcli connection down`, 60 s warten, dann `nmcli connection up` scheitert mehrfach gleich (eingebucht, „Authentication timed out“ oder `ASSOC-REJECT status_code=16`); der 4. Versuch nach gut 5 min klappte ohne Eingriff am iPhone (Kennung des Hotspots unverändert). Der Mac war die ganze Zeit verbunden, ist also nicht die Ursache. Stromsparen im Profil auf aus (`802-11-wireless.powersave 2`) für den Test; Nutzen nicht belegt. Tobias: erst WLAN fixen, dann weitertesten → B-210 WLAN-Wächter.

- **WLAN-Wächter (B-210)** von Hand eingebaut (09:57, `docs/betrieb/wlan-waechter.md`). Nach Hotspot-Neustart kam die Box ohne eigenen Neustart zurück (10:09:20, 10:24:24).
- **T1 bestanden** (10:09): `netz_klasse` `hotspot` 09:09:08,531Z, `neu_verbinden` `sofort` 3 ms später, `ha` `verbunden` 09:09:09,747Z: **1,2 s** (vorher bis 34 s).
- **Ursache T1-B1 eingegrenzt (B-211):** Nach mehr als einigen Sekunden Trennung lässt das iPhone die Box nicht mehr herein, bis der Hotspot neu startet. Ohne Wirkung: Stromsparen aus, `brcmfmac feature_disable=0x82000` (nur bis Neustart geladen), zufällige MAC. Test-Einstellungen im Profil zurückgenommen.

- **T3 bestanden** (10:43 bis 10:48): Ordner-Kopie Elmer (`tracks`, 14 Stücke): Schnitt im Track (Stück 2→3) und Track-Wechsel (3→4) sauber. Kopie mit Abschnitten Madagascar (Einzeldatei, Original nicht auf der Box, Test-Karte): Schnitt 1→2 ohne Lücke, Tobias hört ein ganz leises Stocken (T3-B1, niedrig). Nebenbei: Zu keiner `abschnitte`-Kopie liegt das Original auf der Box; Madagascar liegt auf dem NAS doppelt (Ordner und Einzeldatei).

- **T2 bestanden** (10:55 bis 10:58): Safiras „Das traumhafte Tuch & Das grüne Zauberbonbon“ (Ordner, 6 Tracks, 157 MB, Kopie 15 Stücke), Test-Karte zugeordnet 10:55:44, erste Stücke ab 10:56:17. Aufgelegt 10:56:50,2 bei 6 von 15 Stücken (`teil_geladen` `fassung` `kopie`, `kopie_da` true, `original_lokal` false), spielt 10:56:54,5: **4,3 s**. Kopie vollständig 10:57:35 (45 s nach dem Auflegen, noch im ersten Stück), kein `polster_wartet`. Erster Versuch mit Disney „Buh machst du!“ verpasst: `stuecke_zaehlen` sucht nach dem **Serien**ordner, nicht nach der Folge (Muster „Buh machst“ fand nichts), die Folge kam in 1,5 min ganz.
- **T4 bestanden bis auf den letzten Teil** (11:01 bis 11:10): `touch` auf `Madagascar.MP3` im HA-Terminal 11:01:23, `medien/pruefen` 11:01:30; HA löscht `.box/Madagascar.MP3/` zwischen 11:02:00 und 11:02:13 und baut die neue Kopie bis 11:05:33 (etwa 3,5 min). Box (Sync von HA angestoßen 11:03:57) holt das Original (132 MB, Sync fertig 11:07:02), die alte Kopie vom 8.12. bleibt. Zweiter Sync 11:08:50 holt die neue Kopie noch nicht (`neu` 0): erwartet, weil HA neue Einträge in `kopien` ohne Tobie höchstens alle 15 min veröffentlicht (`schneller-start.md` 5.1, P9). **Befund T4-B1 (11:27):** Die Box hat um 11:27 noch die alte Kopie vom 8.12. HA hat seit dem Entfernen (Revision 1796983310, 11:01:50) keine neue Auswahl veröffentlicht, obwohl die neue Kopie seit 11:05:33 fertig ist (Bündelung höchstens 15 min). Die Box ist in Ordnung (Original da, alte Kopie bleibt bis 24 h). Ohne neue Kopie startet die Folge nach 24 h über den Hotspot wieder langsam. → B-214.
  **Untersuchung 11.12. (Agent):** Nicht reproduzierbar. Der Ablauf (veraltet, `folge_weg`, Löschen, Neubau, `_merke_ergebnis`, `serien_geaendert`, Bündeln mit Zeitgeber) führt im Test, auch mit echtem ffmpeg und mit dem Stand `e11c822`, nach der Bündelfrist wieder zu einer neuen Revision mit der Folge in `kopien` (Einzeldatei und Ordner-Folge); das Verhalten ist laut Design 5.1 (Bündeln nur fürs Hinzufügen) richtig. Regressionstest `test_t4_b1_neubau_nach_veraltet_kommt_nach_der_buendelfrist_wieder_in_kopien` (`homeassistant/tests/test_boxkopie_auswahl.py`). Noch offen, ob HA eine Revision berechnet, aber nicht gesendet hat (PUBACK-Fehler, kein Neuversuch ohne neue Änderung) oder der Store-Eintrag fehlte. Nötig: HA-Log 11:00 bis 11:30 ("Berechnung der Auswahl fehlgeschlagen", "Veröffentlichen auf tobibox/auswahl fehlgeschlagen", Box-Kopie-Warnungen), laufender Stand von HA, `auswahl.json` (Revision, `kopien`) und der Store-Eintrag `boxkopie` der Folge.

## T1 P4-B1: Nach dem Netzwechsel sofort mit HA verbinden

- Hotspot 1 min aus, dann wieder an.
- **Bestanden:** im Journal zwischen `netz_klasse` `hotspot` und `ha` `verbunden` höchstens etwa 5 s (vorher bis 34 s), mit dem neuen Grund für den sofortigen Versuch.

## T2 P4-B5: Auflegen bei halber Kopie (Bestätigung P4-B5c, Messlauf P4-B5a/b)

- Testfolge wählen: noch nicht auf der Box, kurzer erster Track, ein Track ab 10 MB, Kopie in HA fertig. (Liste vom NAS wie am 10.12. mit `messung_erste_tracks.py … --csv`, Filter im Chat.)
- In HA die Test-Karte (uid f1abc66d) dieser Folge zuordnen. Die Box beginnt sofort im Hintergrund, die Kopie zu holen.
- `stuecke_zaehlen <Muster>`: Wenn etwa die Hälfte der Stücke da ist, Karte auflegen.
- Zuhören bis über die ersten zwei Track-Wechsel; dann `journal_b5 10`.
- **Bestanden (P4-B5c):** Die Box spielt die Folge von selbst und bleibt nie stumm stecken. Kommt eine Lücke, geht es von selbst weiter, sobald ab der Stelle 45 s Polster da sind oder der Sync fertig ist (Tobias 10.12., CR-3).
- **Messung (P4-B5a/b):** Startzeit ab Auflegen; die Felder `stuecke_gueltig`, `stuecke_fehlend`, `erstes_fehlend`, `original_lokal`, `kopie_da` an `polster_wartet` und `teil_geladen` zeigen, ob Kandidat K-1 oder K-2 zutrifft (`analyse_p4_b4_b5.md` 2.3, 2.4). Ziel unter 30 s; wenn nicht, ist das der Befund für den nächsten Bau.

## T3 S3 Schritt 7: Übergänge anhören

- `grenzen <Muster>` für eine Ordner-Kopie (`tracks`) und, wenn vorhanden, eine Kopie mit Kapiteln oder Abschnitten.
- Drei Grenzen anhören mit `zu_grenze N`: ein „Schnitt im Track“, ein „Track-Wechsel“, ein Kapitel- oder Abschnittsschnitt.
- **Bestanden:** keine hörbare Lücke, kein Knacken, Lautstärke wie sonst (`schneller-start.md`, Abnahme 5).

## T4 S3 Schritt 10: Original ersetzen

- Ersetzen heißt für HA: `quelle` passt nicht mehr (Größe oder Änderungszeit, `schneller-start.md` 4.4). Statt eine neue Datei hochzuladen, ändern wir die Änderungszeit des Originals einer kleinen Testfolge mit Kopie (auf Box 1 vorhanden, Original dort schon gelöscht, Art `r`): im HA-Terminal über die App `touch` auf die Originaldatei in der Medienfreigabe, dann auf der Seite Technik „Medien neu einlesen“.
- **Bestanden (Abnahme 9):** HA nimmt die Folge sofort aus `kopien` und löscht nach 10 s `.box/<folge>/`; die Box holt das Original (über den Hotspot) und spielt es; die alte Kopie auf der Box bleibt bis 24 h; HA baut eine neue Kopie, die Box holt sie danach.

## Nicht am 11.12. (braucht Heim-WLAN)

- P4-B3 erledigt 10.12. abends (Rückkehr nach 20 s, kein Fehler).
- Messung Abschluss Bestandsbau (F3b am Ende des Laufs nachprüfen).

## Nachtrag B-211 (11.12., nachmittags, Box 2)

Box 2 kam nach einem Neustart nicht in den iPhone-Hotspot. Es half, am iPhone die Seite *Einstellungen → Persönlicher Hotspot* etwa eine Minute offen zu lassen; ein Neustart des Hotspots war nicht nötig. Der Hotspot schläft offenbar, solange kein Gerät verbunden ist, und nimmt dann keine neue Anmeldung an. Folge: eher ein Hinweis für Eltern als eine Änderung an der Box.
