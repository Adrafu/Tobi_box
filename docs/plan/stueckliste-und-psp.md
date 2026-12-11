# Tobi Box — Stückliste & Projektstrukturplan

Rev. 3.24 · 11.12.2026 · Pi 3 Model A+ · eigene Box-Software auf MPD · zwei baugleiche, mobile Boxen

**Änderungen gegenüber Rev. 2**
- Software-Basis: Phoniebox V3 + eigene Plugins statt Eigenbau
- Mobil-Betrieb: Laden unterwegs per USB-C, Offline als Normalfall, RTC als Zeitquelle
- Akku-Fehler korrigiert: PiSugar 3 Plus ist für Pi 3B/4B gebaut, Passung an der Zero muss verifiziert werden
- Komplette Review eingearbeitet (Teil 0)
- **3.1:** Kopfhörer per Klinkenbuchse ergänzt, offene Entscheidungen getroffen
- **3.2:** Pi 3 Model A+ statt Pi Zero 2 W, weil die Zero ausverkauft ist. Passt ohne Umbau auf den PiSugar 3 Plus
- **3.3:** Tonie-Figuren als Schlüssel: Testset (PN5180 + ESP32-S3) und Weiche in 3.1.5, der RC522 bleibt Rückfallebene
- **3.4:** Review: Plan mit Bestellliste abgeglichen (Pololu-Ideal-Diode, 40-LED-Ring, USB-C-Breakout), fünf technische Lücken geschlossen (Teil 0, Punkte 26–30), Kosten neu
- **3.5:** Tonie-Test läuft: Karte und Tonie werden gelesen, eigenes Passwort entsperrt die Figur. Neu: Plugin Figuren-Zuordnung (5.10), neue Tonies mit einem Tipp am Handy einer Serie zuordnen
- **3.6:** Entscheidung 04.11.: Echte Tonies sind Pflicht, deshalb ist der **PN5180 gesetzt**. Der RC522 entfällt als Rückfallebene (kann kein ISO 15693). Der Deckel-Test entscheidet nur noch die Deckelstärke, nicht mehr den Leser. Stückliste, Pinplan und kritischer Pfad entsprechend bereinigt
- **3.7:** Deckel-Test Teil 1 (05.11.): **Test 5 bestanden** — durch 2 mm liest der PN5180 zentriert 100 % (58 ms, Feld nur 15,9 % an). MagSafe-Hülle als Gegenprobe liest ebenfalls 100 %, weil der Magnetring ein freies Zentrum hat. Drei Design-Regeln abgeleitet (Zentrierung über der Antenne, kein Vollmetall/Magnet über der Antennenmitte, UID-Entprellung in der Firmware). Offen bleiben Test 5b (Stahlscheibe mittig) und Test 6 (max. Distanz)
- **3.8:** Entscheidung 05.11.: Phoniebox V3 entfällt. Eigene schlanke Box-Software in Python direkt auf MPD (python-mpd2, pyserial, paho-mqtt), endgültige Bestätigung nach dem ersten Lauf am Pi. Der Leser spricht ein serielles Textprotokoll, die Firmware entscheidet „aufgelegt“ / „abgehoben“, keine USB-Tastatur mehr. Home Assistant ist die einzige Oberfläche und einziger Schreiber der Zuordnungen, Resume bleibt pro Box. Kein eigener Hotspot, NAS von unterwegs nur über Tailscale, Updates manuell als Paket mit Selbsttest und Rückfall. Grundlage: `docs/egm/software-prototyp/concepts_brief.md`.
- **3.10:** Entscheidung H (07.11.) aus `docs/designs/box-software.md`: Der Lernmodus wartet still. Legt Tobias im Lernmodus einen Tobie auf, kommt nur der Lernton; die Box spielt nichts (keine Überraschung, kein Ton „unbekannt“), bis HA die Zuordnung schickt. Lehnt HA ab oder kommt 10 s keine Antwort, verhält sich die Box wie bei einem normalen Auflegen. Verträge `core-interface.md` und `mqtt-v1.md` angepasst.
- **3.9:** Entscheidungen F (05.11.) und G (06.11.) aus `docs/designs/box-software.md`: Tonies und NFC-Karten heißen **Tobie** (Mehrzahl Tobies). Ein Tobie spielt eine einzelne Folge oder eine ganze Serie. Eine Folge ist eine Datei oder ein Ordner mit Tracks; die Pause kommt erst am Ende der ganzen Folge, ein Folgen-Tobie startet nach dem Ende von vorn. Nach einem Neustart des Dienstes startet ein liegender Tobie nie von selbst. Stufe 0 (Verträge) freigegeben. Stufe 1 (Software: Firmware `tobibox-reader`, Box-Dienst auf MPD, Mac-Anleitung, CI) gebaut und bereit für Tobias' Abnahme am Mac. Maßgeblich: `docs/designs/box-software.md` und `docs/betrieb/mac-prototyp.md`.
- **3.11:** Entscheidung I (09.11.) aus `docs/designs/box-software.md`: Ein kleiner Rest gilt als fertig gehört. Wird ein Tobie an einem gespeicherten Zeiger fortgesetzt (Auflegen, Einschalten, Hauptknopf in „pausiert“, nach Dienst-Neustart) und fehlen bis zum Ende der ganzen Folge weniger als 15 s, beginnt ein Folgen-Tobie die Folge von vorn und ein Serien-Tobie spielt die nächste Folge von vorn (nach der letzten Folge 1). Ausnahmen: Folgen unter 60 s und Folgen mit unbekannter Dauer. Anlass: Ein im Abspann abgehobener Tobie (122,0 s von 123,6 s) spielte wegen des 3-s-Rücksprungs nur Stille und erreichte das Ende nie. Verträge `core-interface.md` (Abschnitt 6.3, Punkt 30) und das Design angepasst; die Bibliothek liest die Dauer aus den Dateien.
- **3.12:** Entscheidung J (09.11.) aus `docs/designs/box-software.md`: Die Töne folgen der Lautstärke des Hörspiels. Anlass am Mac: Box-Töne viel lauter als das Hörspiel; Ursache war die Wiedergabe (fester Tonpegel 40 % linear gegen Hörspiel bei 20 % auf der exponentiellen Kennlinie von MPD, rund 25 dB Unterschied), nicht die Dateien. Ein Ton spielt jetzt mit der aktuellen Lautstärke der Sitzung nach allen Grenzen, mindestens 10; die Skalierung benutzt dieselbe Kennlinie wie MPD (Mac `mpd_software`, Pi `alsa_softvol`, in der Konfiguration). Der Hinweiston bleibt leiser, nie über der Lautstärke (Untergrenze 10 statt 5). Töne und gesprochene Testmedien liegen bei −18 LUFS (Zielwert von rsgain), die Testmedien tragen ReplayGain-Tags. Verträge `core-interface.md` (Abschnitt 8.1, Punkt 31) und das Design angepasst. `ton_pegel` hat keine Wirkung mehr; `data-model.md` ist noch nachzuziehen (erledigt in 3.13).
- **3.13:** Entscheidung L (09.11.) aus `docs/designs/box-software.md`: Es spielen nie zwei Sachen gleichzeitig. Anlass am Mac mit den Sprach-Tönen: „Lernmodus beendet.“ überlappte sich mit „Test-Serie, Folge drei.“, und „Diesen Tobie kenne ich noch nicht …“ mit der Überraschungs-Serie. Neu: Töne laufen einzeln über eine Spur; enthält eine Ausgabe Töne und einen Wiedergabestart, spielen erst die Töne bis zum Ende, dann startet das Hörspiel. Ein Ton während das Hörspiel läuft hält es kurz an und setzt es an derselben Stelle fort (kein Zeiger, kein Rücksprung, Status bleibt „spielt“). Abheben oder Pause während eines Tons verwirft den wartenden Start; der Ton läuft zu Ende. Ein Ton ist auf 10 s begrenzt. Beim normalen Auflegen eines bekannten Tobies ändert sich nichts (kein Ton, kein Verzug). Der Kern bleibt unverändert. Verträge `core-interface.md` (Abschnitt 6.5 Punkt 6, 8.1, Punkt 32), Design und `mac-prototyp.md` angepasst. `data-model.md` ist nachgezogen: `ton_pegel` ohne Wirkung (J), `hinweis_pegel` mit Untergrenze 10 statt 5.
- **3.14:** Entscheidung M (09.11.) aus `docs/designs/box-software.md`: **Einsortieren nach Metadaten, vollautomatisch mit Korrektur.** Tobias legt Hörbücher und Hörspiele in einen Eingangsordner auf dem NAS (`tobibox/eingang/`); die HA-Integration liest die Tags (Album, Album-Interpret, Serien-Tags, Track/Disc, Titel, Folgen-Nummer im Albumnamen), macht aus einem Album eine Folge (mehrere Dateien: Folgen-Ordner), bestimmt die Serie, führt Alben derselben Serie zusammen, ordnet nach Folgen-Nummer, Erscheinungsdatum oder Eingangsreihenfolge und legt `serie.json` samt Anzeigenamen an. Die Seite zeigt das Erkannte, Tobias korrigiert (Serie wechseln, Namen ändern, Reihenfolge, Serien zusammenführen); fehlende Tags heißen „bitte prüfen“. Kopiergeschütztes und Defektes bleibt im Eingang, Doppelte (Prüfsumme) kommen in den Papierkorb. Upload über die Seite geht ebenfalls in den Eingang. Die Box bleibt unverändert; `eingang/`, `_upload/` und `_papierkorb/` werden nicht gesynct. Dazu die **Vorgaben der Projektleitung zu Vertrag W** (Tabelle unten und `docs/protocol/ha-websocket-v1.md`, Überarbeitung nach Goldfisch-Report W-01 bis W-28): Seite nur für Administratoren, Tobie-Namen, Serie löschen mit Rückfrage, Upload-Grenze zunächst 500 MiB, Schutz gegen das Ausrollen einer leeren Liste und Rückholen aus dem Export. **Festgelegte Versionen:** Home Assistant **2026.11.x** (Tobias aktualisiert darauf; die genaue Patch-Version kommt beim Start von AP 3.1), Mosquitto-Add-on **7.1.3**, NAS **QNAP TS-464eU-8G** (Celeron N5095, **amd64**). Verträge `ha-websocket-v1.md` (Befehle 24 bis 32, Abschnitte 11 bis 13), `data-model.md` (Tobie-Name, `folgen_info`, `meta.json`, Eingang) und `mqtt-v1.md` (`name` im Beispiel; ACL-Korrektur `pattern read`) sowie das Design (AP 3.1, 3.2, 3.4, 3.5) angepasst.
- **3.15:** Entscheidung N (09.11.) aus `docs/designs/box-software.md`: **Lesezeichen je Tobie mit Ablauf.** Jeder Tobie (jeder Zeiger) behält seine eigene Stelle, auch wenn zwischendurch andere Tobies gespielt haben (wie bisher). Neu: Wurde ein Zeiger länger als `lesezeichen_tage` nicht benutzt (Vorgabe 14 Tage, in HA einstellbar, `0` = nie), beginnt beim Fortsetzen die Folge von vorn (Position 0, erster Track); bei einer Serie bleibt die Folge dieselbe, bei einem Folgen-Tobie beginnt dieselbe Folge von vorn. Die Regel gilt nur bei sicherer Uhr, nur für Zeiger mit Zeitstempel (`resume.json`: neues optionales Feld `benutzt_am`, ein alter Zeiger ohne Stempel läuft nie ab), an denselben Stellen wie die Restregel (Auflegen, Einschalten, Hauptknopf, nach Dienst-Neustart) und vor ihr. Protokoll `lesezeichen_abgelaufen` mit `alter_tage`. Das Feld `lesezeichen_tage` ist in `config.json` additiv (Version 2 bleibt) und im Vertrag W reserviert; die Seitenbedienung kommt mit den Einstellungen in Stufe 4. Dazu der Abgleich von `mqtt-v1.md` 5.1 mit Vertrag W, Abschnitt 13 (Zustände `ok`, `leer_neu`, `export_neuer`). Verträge: `core-interface.md` 6.3 und 9 Punkt 33, `data-model.md` Abschnitte 2 und 3, `mqtt-v1.md` 3.1 und 5.1, `ha-websocket-v1.md` Abschnitt 10.
- **3.16 (09.11., AP 4.8):** Änderungen der Projektleitung in Verträge und Design eingetragen: Bedienung an der Box setzt den Leerlauf-Zähler zurück (HA-Befehle nicht). Start am Lader: Bricht der Start-Sync mit `netz_weg` oder `regel` ab, wiederholt `idle` ihn alle 10 min, höchstens 6-mal, solange die Box am Lader hängt. Neuer Abbruchgrund `nicht_eingerichtet` (kein `[sync]`). `befehl_abgelehnt` mit `detail`-Texten. LED-Ring: Lernmodus, Gute Nacht und Stumm als **Vorschlag** zur Ansicht in der Simulation (5.5.2). Konfiguration `[kopfhoerer]` und `[tasten]`. Geändert: `core-interface.md` (3.5, 3.6, 5.2, 9 Punkt 9, 11, 12.1), `mqtt-v1.md` (3.4), `box-software.md` (Strom / Leerlauf, CUJ 16, CUJ 18, AP 4.8), dieser Plan (5.5.2, Entscheidungen).
- **3.17 (09.11., Befunde des Code-Reviews zu AP 3.7 und 4.8):** Zwei neue Entscheidungen von Tobias und die Auflösung des Reviews `docs/egm/software-prototyp/code_review_stufe3a_4.md`. **Entscheidung O:** Leerlauf zählt auch mit liegendem Tobie (20 min lang wird nichts gespielt; Ausnahmen Sync, Update, Lernmodus; Bedienung setzt zurück; beim Einschalten spielt ein liegender Tobie wie bisher sofort weiter). **Entscheidung P:** Ist der Kopfhörer-Kontakt nicht lesbar, gilt die Kopfhörer-Grenze (auch beim Start), HA bekommt `fehler` mit `code="kopfhoerer_unlesbar"`. Dazu: Ein fehlgeschlagenes Herunterfahren ist nicht endgültig (B1, `herunterfahren_fehlgeschlagen`, am Mac Rückkehr nach 10 s); Hauptknopf über den PiSugar hinter `[strom] taste_befehl` (B2, **am Pi zu prüfen**, 3.2.4); Kopfhörer-Kontakt mit gpiozero oder `gpioget --bias` (B4); Ton `akku_leer` (B12); `UpdateStarten` wird bis Stufe 3b abgelehnt (B16); `[sim] erlauben` (B9). Geändert: `core-interface.md` (Kopf, 3.5, 3.6, 4, 5.2, 8.1, 9 Punkte 9 und 15, 11), `mqtt-v1.md` (3.4), `box-software.md` (Entscheidungen O und P, Strom / Leerlauf, CUJ 16 und 17, Uhr und Zeitquelle), `docs/betrieb/pisugar-wecker.md`, `docs/betrieb/mac-prototyp.md`, dieser Plan (3.2.4, Entscheidungen).
- **3.18:** Ladestation (09.11. bis 10.11., EGM `docs/egm/ladestation/`, Brief, Draft, zwei Goldfisch-Reviews, Resolve): **zwei Einzelsockel statt Dual-Dock**, je Sockel ein eigenes Marken-USB-C-Netzteil 5 V/3 A. Die Box passt in **jeder Drehlage**: Kontaktscheibe unten (Plus Mitte, Masse Ring, Hartgold-Leiterplatte), gefederte Pins im Sockel, Verpolung durch die Form ausgeschlossen. Zentrierung über Fangmulde und konischen Zapfen. Schutz: **zwei Reeds in Reihe** und eine **eigene Sockel-Platine mit eFuse** (Stromgrenze, Übertemperatur, Softstart, vom Hersteller bestückt). Keine LED am Sockel. Design noch im Draft. **Sanity Check (09.11.):** Rev. 2 angehalten, zuerst wird induktives Laden (Qi) geprüft; R1–R4 gelten nur, falls es bei Kontakten bleibt. Stückliste wird danach neu gerechnet.
- **3.19 (10.11., EGM `docs/egm/ein-aus/`):** **Ein- und Ausschalten neu.** Drei Zustände: Spielt, Bereit (Pi läuft, Tobie spielt in unter 3 s), Aus (Pi aus, Leser wacht). Mit Strom am Eingang bleibt die Box immer bereit, auch nachts (Hauptknopf lang startet sie dort neu); ohne Strom geht sie 10 min nach dem letzten Hören oder dem Abnehmen aus. Ein neu aufgelegter Tobie (NFC-Lauschen, für Tonies zusätzlich ein Magnetsensor) oder der Hauptknopf weckt die ausgeschaltete Box. Der ESP32 bekommt Strom aus dem Akku, erkennt Strom am Eingang (`STROM_IN`), drückt den PiSugar-Einschalter und zeigt über eine Weiche sofort das Lauflicht (tags hell, nachts gedimmt), danach steuert der Pi den Ring wie bisher; MOSFET für den Ring. Eigener Lader-Ton beim Andocken einer laufenden Box (nicht nachts, nicht beim Hören). Früher Start-Ton über einen eigenen Dienst (unter „leiser“ leise). Ersetzt den 120-s-Kurz-Modus und die Wiederholung des Start-Syncs aus 3.16/3.18; EGM `start-am-lader` ruht und ist überholt. Umsetzung in zwei Schritten: Schritt 1 (Verträge A1–A19, am Mac testbar) freigegeben; Schritt 2 (Wecken, Schlafen, LPCD, Magnetsensor, Weiche) nach den Messungen am Breadboard, zuerst Leser-Reichweite 5 V gegen 3,3 V (M0). **Schritt 1 umgesetzt (10.11.):** inkl. Goldfisch-Befunde V1–V17 zu den Verträgen; Mac-Abnahme in `docs/betrieb/mac-prototyp.md` Abschnitt 14.
- **3.20 (10.11., Mac-Test mit HA):** **Entscheidung Q:** Ohne aufliegenden Tobie startet nichts. Hauptknopf kurz, Vor und Zurück setzen nach dem Abheben keine Wiedergabe fort (bisher Play/Pause wie ein normaler Player, Design „Ohne Tobie behält der Hauptknopf seine normale Funktion“); es kommt nur der Hinweiston (unter „stumm“ nichts). Lautstärke wirkt weiter. Anlass: Tobias hob am Mac den Tobie ab, der Hauptknopf setzte das Hörbuch fort. **Entscheidung R:** Beim Auflegen der Gute-Nacht-Karte kommt eine Durchsage (Vorschlag: „Gute Nacht! Ich spiele noch ein bisschen.“, neuer Ton `gute_nacht`), mit den Regeln aller Töne: unter „leiser“ leise, unter „stumm“ keine Durchsage (die Karte wirkt trotzdem). **Entscheidung T:** Der Hinweiston (`hinweis`, u. a. unter „stumm“ und bei Entscheidung Q) ist auch in der Sprachfassung **nur ein leiser Ton, keine Sprache** (bisher das Wort „Hinweis.“, nachts kaum verständlich). **Entscheidung U (Ring unter „stumm“):** Pausiert die Box wegen „stumm“ oder erkennt sie unter „stumm“ einen Tobie, leuchtet der Ring **ganz dunkel rot** (kleinste sichtbare Stufe) und geht nach **5 s aus**. Ersetzt den Vorschlag „Stumm dimmt auf ×0,4“ (3.16). **Entscheidung V (Ring):** Pause bernstein, nach 10 s aus; Lernmodus blau atmend und Gute Nacht warm-oranges Glimmen **bestätigt**; Leser unterbrochen **rot, langsam blinkend** (Magenta nur noch für den unbekannten Tobie).
- **3.21 (11.11., Hardware-Prüfung `docs/egm/hardware-pruefung/`):** Goldfisch-Prüfung des ganzen Hardware-Konzepts (28 Befunde) und Entscheidungen HW1–HW9 von Tobias (`resolve.md`): Ring beim Hören nach 10 s schwaches Glühen; kleine Träger-Platine vom Hersteller bestückt; **Magnet im Deckel wie bei der Toniebox, Hall-Schalter entfällt**; Sockel nur gerades Abheben (feste breite Auflage); Einschalten mit einem kurzen Druck; Ladegrenze 80 %; Spannungswächter gegen Tiefentladung; **Start durch Strom: liegender Tobie spielt nicht** (ändert 3.20); Stereo am Kopfhörer. Stückliste, Pinplan und veraltete Teile (Pololu, Pogo, Reeds) werden mit dem Schaltplan bereinigt.
- **3.22 (12.11., EGM `docs/egm/ha-ui/`, Design `docs/designs/ha-oberflaeche.md`):** **Neue HA-Oberfläche** für alle HA-Benutzer (die Partnerin erledigt den Alltag selbst), Bereich „Technik“ nur für Administratoren. Bibliothek wie eine Hörbuch-App (Arten, Suche, Serienseite, Einzeltitel, Kapitel), Hochladen mit klarer Wahl („Was lädst du hoch?“, bis 2 GiB), Tobie-Name gleich beim Zuordnen, Cover per Handy-Foto, **Reinhören im Browser** mit Weiterhören je HA-Benutzer (Abspiel-Link 24 h), Hörkopien für Formate, die nicht jeder Browser spielt. Stufe A in drei Teilen mit je eigener Abnahme: **A-1 Alltag, A-2 Reinhören, A-3 Hörkopien und Kapitel**, davor **A0** (Verträge, Freigabe Tobias) und A0b (Testpanel, Messungen). **Stufe B** (geplant): Reiter „Gehört“ mit Auswahl „Wer?“ (Boxen und HA-Benutzer), welche Box welches Hörspiel wie oft gehört hat, Daten unbegrenzt. **Stufe C** (Idee): eigene Playlists. Sicherheitsfix vorab: alle HA-Aktionen nur für Administratoren (U1). Keine echten Namen im Repo (CLAUDE.md). **A0 freigegeben (12.11.):** Vertrag W und Datenmodell geändert (drei Rechtestufen lesen/alltag/admin, 2 GiB Upload, 10 neue Befehle, Store `tobibox.medieninfo`, `hoerkopien/`, Cover nicht auf die Boxen); bestehende Tests dürfen im jeweiligen Paket sichtbar angepasst werden. **Gebaut (12.11.):** A1 Rechte und Schutz (Panel bleibt nur Admin), A0b Testpanel `/tobibox-neu` mit Audio-Ansicht und Messungen (`docs/betrieb/ha-testpanel-messungen.md`). Offen für A-2: `audio/bereit` heißt im Code `folge_id`, im Vertrag `folge` (Code folgt dem Vertrag); Attrappe ohne `wird_vorbereitet`/`fehlt`/Mengengrenze. Gefunden: `papierkorb/empty` ohne Papierkorb-Ordner meldet `medien_schreibfehler`; Papierkorb-Mitteilung ist in HA für alle Benutzer sichtbar (HA kennt keine Empfänger). **A4b** (Cover nicht auf die Boxen) und **A2+A3** (Box-Anzeigenamen, Bibliothek-Backend mit Art, Suche, Filter, Einzeltiteln) gebaut. Festlegungen PL: `serien/list` ohne `limit` liefert wie bisher alles (Vertragssatz „höchstens 200“ wird bei Gelegenheit berichtigt); `angelegt_am` wird beim Anlegen einer Zuordnung gesetzt (Tests in `test_lernmodus.py`/`test_mqtt.py` werden dafür sichtbar angepasst, nächstes Paket). Art-Regeln an echten Dateien prüft Tobias bei der Abnahme A-1. **A3d** (Hochladen mit Wunsch, Gruppen, Einzeltitel, 2 GiB) und **A4** (Cover-Backend) gebaut. Festlegung PL: Cover aus Tags oder mitgelieferten Dateien, die größer als erlaubt oder nicht quadratisch sind, werden verkleinert und mittig quadratisch zugeschnitten statt verworfen (Pixel-Obergrenze gegen Bildbomben bleibt); wer es anders will, ersetzt es mit einem eigenen Foto. **13.11.:** Design der Seite abgeschlossen (Runden 12–17, Prototyp v9); Warteschlange (A9c), K6–K8, Gerüst (A6) und alle Seiten von **A-1a** gebaut (Start, Bibliothek, Suche, Serienseite, Geräte mit Abends, Technik), Browser-Prüfskript A14-1a ohne Befund, Doku A15-1a. Neue Seite unter `/tobibox` (nur Admin bis zur Abnahme), Testpanel `/tobibox-test`. **14.11.: Abnahme A-1a angenommen** (Befunde AB1–AB7 behoben: Reiterleiste, Seitenwechsel in HA, Desktop-Gestaltung, Reihen wie Spotify, Cache, Gute Nacht). Weiter mit A-1b (Tobies). **13.11. (lokale Bau-Sitzung auf Tobias’ Mac): A9/A10 fertig** (Tobies-Regal, Seite des Tobies mit Zielwahl, „Vorher · Zurückstellen“, Neuer Tobie Weg 1 und 2, Warteschlange, „Gespielt von“, „Einem Tobie geben …“, Karten und Meldung auf „Geräte“); neue Tests `tobies.test.mjs` (jsdom 624/624), Browser-Prüfung um die Abläufe von A16-1b erweitert (zugleich A14-1b). Eingespielt (nur `frontend/`, kein Neustart) und im echten HA am Desktop und in Handy-Breite durchgeklickt. Befund dort: Fokus mit `scrollIntoView` verschob den äußeren Behälter `.app`, die Reiterleiste rutschte nach oben → `.app` mit `overflow: clip`, Prüfskript prüft das künftig. **Festlegungen PL (13.11.):** (1) Testumgebung auf dem Mac liegt außerhalb des Repos unter `~/.local/share/tobibox-test/` (`venv-ha` mit pytest und Playwright, `node/` mit jsdom; Aufruf jsdom mit `TOBIBOX_JSDOM_DIR=~/.local/share/tobibox-test/node`). (2) Neue Tobies im echten HA ohne Box simulieren: Meldung auf `tobibox/box1/unknown/<kennung>` (retained, Nutzlast nach `mqtt-v1.md` 3.5) über HAs Aktion `mqtt.publish`; nur Test-Kennungen `ffee…`, nur bei ausgeschalteter Box, danach Tobie vergessen bzw. „nicht merken“ und die Meldung mit leerer Nutzlast löschen. (3) pytest am Mac: zwei Fehler, die nichts mit der Seite zu tun haben und auch ohne A9/A10 auftreten: `test_ffprobe.py::test_tags_ogg_stehen_im_strom` (Homebrew-ffmpeg ohne `libvorbis`, Umgebung) und `test_rechte_schutz.py::test_aus_stand_wiederherstellen` (`konfig/aus_export` übernimmt 0 statt 1 Zuordnung; noch nicht geklärt). A15-1b (Doku) fertig. **13.11.: Abnahme A-1b angenommen** (alle neun Schritte, Auflegen simuliert; AB8: Uhrzeit in der Karte mehrerer unbekannter Tobies, `resolve.md`). Der Testfehler `test_aus_stand_wiederherstellen` lag im Test (las `config.json` vor dem Ende des Hintergrund-Exports), Korrektur auf eigenem Branch. Weiter mit A-1c (A8f, A11a, A11b, A14-1c, A15-1c). **13./14.11. (Nacht): A-1c gebaut** – A8f Cover ändern (im echten HA an der Test-Serie geprüft: hochladen, Anzeige, zurück zum automatischen), A11a Hinzufügen (Wahl, Vorschau, Upload mit Fortschritt per XHR und Token aus `hass.auth`, Wake Lock), A11b Band und Punkt in der Bibliothek, Liste „Zuletzt hinzugefügt“ aus `eingang/list` mit Wiederaufnahme, A14-1c (Abläufe Hinzufügen, Eingang, Papierkorb), A15-1c Doku; jsdom 766/766, Browser-Prüfung ohne Befund; eingespielt ohne Neustart. **Noch nicht im echten HA geprüft:** echter Upload und die Eingang-Liste (Prüfung im eingebauten Browser über die Nabu-Casa-Adresse, dort ist eine Anmeldung durch Tobias nötig; auf `homeassistant.local` fragt die App bei jeder Aktion). **Festlegungen PL (vorläufig, Tobias bestätigt bei A16-1c):** Cover: zu großes Bild zeigt einen eigenen Text statt des 2-GB-Textes; Band „Alles hinzugefügt.“ 15 Minuten nach `fertig_am`; Vorrang im Band: läuft → bitte ansehen → geht nicht → alles hinzugefügt; Band unter dem Seitenkopf über der Arten-Zeile; „Jetzt prüfen“ nicht auf der Seite „Hinzufügen“ (5.6 „sonst nichts“), sondern später in „Technik“; Tags liest die Seite nur aus MP3 (sonst Dateiname). **Offen für Tobias:** (1) Papierkorb-Mitteilung ist in HA für alle Benutzer sichtbar, mit Namen – nur für Administratoren? (Python, Neustart); (2) Notschalter „Alltagsseite für alle“ (Design 5.9, G19) fehlt im Code und in der Zeile A17 – gehört er zu A17?; (3) Vertragslücke: `einsortierung/bestaetigen` setzt `pruefen` im Eingangsprotokoll nicht zurück (Seite gleicht über `serien/list` ab), `eingang/list` nennt keine Dateinamen und Zahlen einer Gruppe. **14.11.: Sammelordner nach der neuen Regel (AC1) einsortiert:** Status `teilweise`, 168 Bücher in der Bibliothek, im Eingang bleiben 2 kaputte Dateien und 3 doppelte Lieder. **Bibliothek aufgeräumt (Freigabe Tobias „Jetzt anwenden“, nur Vorschläge mit hoher Sicherheit):** Vorschlagsliste der Projektleitung aus der iTunes-Suche (1097 Vorschläge, davon 679 „hoch“) per Skript über die Seitenbefehle angewendet: 422 Folgen und 49 Serien umbenannt, 80 Serien zusammengeführt (Quellen im Papierkorb), 18 Folgen verschoben (2 neue Serien), 28 Arten gesetzt, 78 Cover als eigenes Bild; 0 Fehler, keine Tobies betroffen, 445 → 367 Einträge, 822 Folgen unverändert. Sicherung des Stands davor und Protokoll jeder Änderung liegen lokal (nicht im Repo). Mittel/niedrig offen, Tobias sieht sie in der Bibliothek an. Zweiter Lauf (Freigabe Tobias „Mach die auch alle“, mittel/niedrig): 437 Änderungen, 0 Fehler, Bibliothek 341 Einträge. **Befund (Python, offen, mit dem nächsten Neustart):** `Medien.pruefen()` ersetzt am Ende den ganzen Zwischenspeicher (`media.py`, `self.serien = …`); eine während der Prüfung mit `serie/create` angelegte Serie fehlt danach bis zur nächsten Prüfung (≤10 min) in `serie/get` und `serien/list` (Ordner und `serie.json` bleiben). Korrektur: währenddessen hinzugekommene Serien übernehmen, wenn ihr Ordner noch da ist; Test in `test_media.py` (rot nachgestellt). Danach Abgleich mit der Tonie-Liste der Gemeinschaft (GitHub `tonies-json`) über Namen und Track-Zahl: 606 von 822 Folgen mit Tonie, 310 Vorschläge, liegt Tobias vor. Tonie-Abgleich: Tobias hat 71 der 310 Vorschläge auf einer Auswahlseite angehakt; angewendet (75 Befehle, 0 Fehler, 4 neue Serien), die leeren Sammelserien „_UNPACK_Tonie-Sammlung…“, „Hörspiel Welt“ und „Tonies“ liegen im Papierkorb.
- **3.23 (23.11., Deckel-Test Teil 2 mit Tobias am Mac, Firmware `tobibox-reader` 1.0.0, ohne Deckel, Tonie mittig):** Bezug 100 % Treffer (65 ms je Abfrage). **Test 5b:** nicht magnetische Metallscheibe (etwa M8) mittig unter dem Tonie: weiter 100 %, kein Verlust. Eine magnetische Stahlscheibe ist noch nicht geprüft. **Test 6** mit Filzlagen je 3 mm: 3 und 6 mm 100 %; 9 mm im ersten Lauf etwa 50 % mit Lesefehlern, im Gegentest 97 %; 12 mm etwa 45 % (erkannt, aber am Rand); 15 mm nicht erkannt; 18 mm nichts. **Festlegung PL (Deckelstärke fürs CAD):** über der Antenne höchstens **3 mm** Deckel, die Antenne liegt mit höchstens 1 mm Luft direkt darunter; zusammen etwa 4 mm, sicher unter der 6-mm-Grenze. **Test 7** (Strom) entfällt vorerst, kein USB-Messgerät da; die Laufzeit wird am Breadboard mit dem PiSugar gemessen.
- **Nachtrag zu Rev. 3.15 (09.11., Befund AP 3.1; keine neue Revisionsnummer):** Test-Pin von Home Assistant. Die HA-Tests laufen vorerst gegen **2026.10.4**, weil `pytest-homeassistant-custom-component` für 2026.11 noch nicht erschienen ist. Die Integration ist statisch gegen 2026.11.0 geprüft. Die Pins (`homeassistant/requirements-test.txt`, CI) werden nachgezogen, sobald das Plugin da ist.

---
- **3.24 (11.12., Stand nachgezogen):** Ring am Pi auf SPI0 (GPIO 10 und 11) über den Pegelwandler SN74AHCT125N, Treiber gebaut (0131df6), an Box 1 bestätigt (B-063). RC522 aus dem Pinplan gestrichen. Entfallen laut R9/R10 und B-039: Pololu #5398, Pogo-Pins, Magnete 8×3, Reeds, Load-Switches (durchgestrichen). Laufzeit (1.5) und Preise (1.1 bis 1.3) sind seit 11.12. neu gerechnet (B-071); die Messung 3.1.3 bleibt offen (B-107).

# Teil 0 — Review

## Kritisch

**1. PiSugar-Passung** — erledigt in 3.2: Pi 3 Model A+ statt Zero 2 W, der PiSugar 3 Plus
passt mit allen vier Löchern. Preis: höherer Ruheverbrauch, siehe 1.5.

**2. Resume** — Phoniebox V3 hat keines, wird eigenes Plugin nach Toniebox-Logik (5.4).

**3. Andocken darf nicht wecken** — Auto-Power-On aus (5.6.5), Test in 8.2.4. **Überholt (R8, 10.11.):** Andocken weckt kurz für Ton und Ladestand, siehe Entscheidungen.

## Hardware

**4. Hauptknopf braucht keinen GPIO.** Der PiSugar führt bei Einfach-, Doppel-
und Langdruck frei wählbare Shell-Befehle aus. Damit: Einfach = Play/Pause per
Phoniebox-RPC, Lang = Position sichern + Herunterfahren (`soft_poweroff_shell`).
Der Arcade-Knopf wird parallel zum Bordtaster des PiSugar gelötet.

**5. Pop-Unterdrückung macht der Kernel.** Das Overlay `max98357a` steuert
SD_MODE selbst (Default GPIO 4) und schaltet den Verstärker stumm, solange kein
Stream läuft. Eigener Open-Drain-Code entfällt. Haken: Der Treiber zieht SD_MODE
hart auf High = nur linker Kanal → **Downmix auf Mono in Software**, sonst geht
bei Stereo-Hörspielen der rechte Kanal verloren.

**6. APA102 brauchen einen Pegelwandler.** Bei 5 V Versorgung liegt die
High-Schwelle bei ~3,5 V, der Pi liefert 3,3 V. Funktioniert oft, aber nicht
zuverlässig. 74AHCT125 dazwischen, ~1 €.

**7. Zwei Ladeeingänge brauchen Entkopplung.** Pogo und USB-C hängen am selben
Ladeeingang. Ohne Diode liegen beim USB-C-Laden 5 V an den offenen
Pogo-Kontakten **der Box** — dieselbe Kurzschlussgefahr, die wir im Dock gerade
beseitigt haben. Lösung: Pololu Power-ORing-Modul #5398 mit zwei Ideal-Dioden,
beide Eingänge entkoppelt, ein Ausgang zum PiSugar. (Rev. 3.3 nannte den
LM66100, ein SMD-Chip ohne Platine; der Pololu ist die praktikable Form.)

**8. Stromspitzen.** Der bestellte LuMini-Ring hat **40** APA102, auf Vollweiß
~2,4 A. Deshalb drei Maßnahmen: Helligkeit im Plugin fest auf ~25 % deckeln
(~0,6 A), rückstellbare Sicherung 1,1 A im 5-V-Pfad des Rings, 470–1000 µF
Pufferelko am Verstärker (Bass-Spitzen ~1 A).

**9. I²C-Konflikt aus Rev. 1 ist erledigt.** Am I²C sitzt nur noch der PiSugar.
Der Leser (PN5180) hängt über den ESP32-S3 am USB.

**10. Metall weg vom Kartenfeld.** Lautsprecherkorb und Schrauben verstimmen die
NFC-Antenne, Mindestabstand ~2–3 cm. Ausnahme ist der Halt für Tonie-Figuren
(4.2.9): Der Tonie bringt seinen Magneten im Sockel ohnehin direkt an die
Antenne. **Stand 3.23:** Eine nicht magnetische Metallscheibe (etwa M8) mittig
unter dem Tonie stört nicht (100 %). Eine magnetische Stahlscheibe oder der
Magnet im Deckel (HW-Entscheidung 3.21) wird noch einmal am Breadboard geprüft,
bevor das CAD festgelegt wird. Stört er, hält die Figur nur über die Mulde im Deckel.

**11. Dock-Erkennung ohne dritten Pin.** Reed-Kontakt im Dock, ausgelöst vom
Zentriermagnet der Box. Spart einen Pogo-Pin. **Stand 3.18:** zwei Reeds in
Reihe im Sockel; zentriert wird über Mulde und Zapfen, die Magnete der Box
lösen nur noch die Reeds aus.

**12. UART freihalten.** GPIO 14/15 als serielle Konsole — bei einem Gerät ohne
Bildschirm der einzige Weg, Bootprobleme zu sehen.

## Kindersicherheit (neu)

**13. Neodym-Magnete sind verschluckt lebensgefährlich** — zwei Magnete ziehen
sich durch die Darmwand an. Vollständig eingeschlossen und eingeklebt, auch
nach einem Sturz nicht zugänglich.

**14. Abziehbare Kleinteile:** Encoderknopf mit Madenschraube + Kleber,
Tastenkappen eingeklebt, USB-C-Abdeckung als angedruckte TPU-Lasche statt
loser Stöpsel.

**15. Akku und Gehäuse:** Zelle mechanisch geschützt, kein Druck von außen.
Gehäuse nur mit Werkzeug zu öffnen (Torx statt Clips).

## Software

**16. Betriebssystem:** Phoniebox empfiehlt Pi OS **Legacy 32-bit Lite** — nicht
64-bit wie in meinem früheren Stack. Folgen, sonst kämpfst du gegen die
Installationsskripte.

**17. Was V3 fertig mitbringt** — wird Konfiguration statt Code: USB-NFC-Leser,
Place-not-Swipe mit Aktion beim Abheben, GPIO-Tasten und Encoder, Max- und
Startlautstärke, Idle-Shutdown, Sleep-Timer mit Lautstärkeabsenkung (= die
Gute-Nacht-Karte), MQTT, Karten anlernen in der Web-UI.

**Überholt in 3.8:** Phoniebox V3 entfällt. Die genannten Funktionen werden nur nachgebaut, wenn eine Stufe sie braucht (feste Liste im Design).

**18. Was V3 nicht hat:** Resume, Upload über die Web-UI, Akku-Anbindung an den
PiSugar, LED-Ringe. Upload übernimmt unser Sync-Ordner, der Rest wird Plugin.

**Überholt in 3.8:** Resume ist Kern des eigenen Dienstes (2.3, 5.4). Medien kommen weiter über den Sync vom NAS; eine eigene Web-Oberfläche gibt es nicht.

**19. WLAN-Powersave:** V3 schaltet beim Start den WLAN-Stromsparmodus ab
(Reaktionszeit). Rev. 2 wollte ihn einschalten → messen statt annehmen.

**Überholt in 3.8:** V3 entfällt. Die Messung gilt weiter für den eigenen Dienst (5.6.6).

**20. Auto-Hotspot:** V3 öffnet ohne bekanntes WLAN einen eigenen Hotspot.
Unterwegs heißt das Dauerfunk. Standard aus, per Admin-Karte einschaltbar.

**Überholt in 3.8:** Kein eigener Hotspot. Bekannte Netze sind Heim-WLAN und Handy-Hotspot (5.6.7).

**21. Bibliotheks-Scan beim Start:** V3 aktualisiert die MPD-Bibliothek beim
Booten. Bei großer Sammlung verlängert das die Zeit bis zum ersten Ton →
messen; falls nötig nur nach dem Sync scannen.

**Überholt in 3.8:** Die Bibliothek wird nur nach dem Sync neu eingelesen, nie beim Start (6.2.2).

**22. Read-only Root zurückgestellt.** Mit dem PiSugar (sauberes Herunterfahren
bei Tiefstand und Langdruck) fällt der Hauptgrund weg. Basis: High-Endurance-SD,
Logs auf tmpfs, atomares Schreiben im Resume-Plugin, SD-Image als Backup.
Overlay erst, wenn in der Praxis Probleme auftreten.

**23. Kopfhörer brauchen eigene Hardware.** Standen im PSP ohne Buchse und ohne
Ausgang. Entschieden in 3.1: Klinkenbuchse mit zweitem DAC, siehe 1.4.

## Planung

**24. Akkus nicht auf Vorrat kaufen.** LiPos altern auch im Regal. Charge 1 nur
Muster für den kritischen Pfad, Akkus für Box 2 erst kurz vor deren Bau.
**Geändert 24.11. (Tobias):** Der PiSugar 3 Plus für Box 2 wird mit Charge 1
bestellt (ein Versand) und bei etwa 50 % Ladung gelagert; ein Jahr Lagerung
so ist unkritisch.

**25. Phase 6 schrumpft deutlich.** Die eigene Web-UI entfällt, V3 deckt
Kartenverwaltung und Wiedergabe ab.

**Überholt in 3.8:** Die Oberfläche ist Home Assistant (6.1). Eine eigene Web-UI gibt es nicht, Phase 6 bleibt schlank.

## Neu in Rev. 3.4 — Lücken aus der Review

**26. Abheben erkennen über den USB-Leser.** Ein USB-Leser tippt die Kennung einmal
und schweigt dann. Phoniebox weiß so nicht, wann die Figur weg ist, und genau das
brauchen „Abheben = Pause" und das Resume-Plugin. Lösung in der ESP32-Firmware:
Solange die Figur liegt, wird die Kennung alle ~500 ms wiederholt, beim Abheben
tippt der Leser einen eigenen Abhebe-Code, den Phoniebox auf „Pause" legt. Das
Testprogramm macht das seit 3.4. Zu prüfen in 5.3.5: V3 muss wiederholte gleiche
Kennungen vom USB-Leser so behandeln wie vom RC522.

**Überholt in 3.8:** Keine USB-Tastatur mehr. Der ESP32-S3 sendet ein serielles Textprotokoll, die Firmware entprellt und meldet „abgehoben“ direkt. Wiederholung und Abhebe-Code entfallen (5.3).

**27. Zwei DACs am I²S, nur ein Overlay.** Das Overlay `max98357a` meldet die
Soundkarte an. Der PCM5102A bekommt **kein** eigenes Overlay, sonst streiten zwei
Treiber um dieselbe I²S-Schnittstelle. Er läuft passiv mit: BCLK, LRCLK und DATA
parallel, SCK auf GND (interne PLL), FMT auf I²S. → 3.2.6

**28. Lautsprecher stummschalten bei Kopfhörern.** Den Buchsenkontakt direkt an
SD_MODE zu hängen wäre ein Kurzschluss gegen den Treiber-GPIO. Sauber: 1 kΩ in
Serie zwischen GPIO 4 und SD_MODE, der Buchsenkontakt zieht SD_MODE auf GND. Den
Lautsprecherstrom über den Buchsenkontakt zu führen geht nicht, dafür ist der
Kontakt nicht gebaut. → 3.2.6

**29. Magnet im Kartenfeld vs. Punkt 10.** Widerspruch benannt und auf Test 5b
verschoben, siehe Punkt 10.

**30. PiSugar-Knopf doppelt belegt.** „Lang drücken = herunterfahren" gibt es
zweimal: als Tastenereignis in pisugar-server und als Soft-Poweroff der Firmware.
Welche Dauer was auslöst und ob der PiSugar 3 Plus Lötpunkte für einen externen
Taster hat, ließ sich in der Doku nicht nachlesen. → 3.2.4 am Muster klären.

## Tonie-Figuren (Rev. 3.3, Stand 3.4)

Ziel: Original-Tonies als Schlüssel für eigene Inhalte nutzen. Die Tonie-Inhalte
selbst spielen keine Rolle.

- **Chip:** NXP ICODE SLIX-L nach ISO 15693. Der RC522 kann das nicht, der PN5180
  schon, und er liest auch unsere NTAG215-Karten.
- **Privacy-Modus:** Eine Toniebox setzt den Chip in den Privacy-Modus. Danach
  antwortet er nur noch auf die Zufallszahl-Abfrage (= „ein Tonie liegt auf")
  und gibt seine Kennung erst nach dem Passwort frei. Das Passwort ist für alle
  Tonies gleich, sonst könnte keine Toniebox fremde Figuren erkennen; es ist
  nicht offiziell veröffentlicht. Handy-Vortest 15.10.: gebrauchter Tonie
  antwortet dem iPhone nicht, Privacy-Modus bestätigt.
- **Ohne Passwort:** Box erkennt „irgendein Tonie" und spielt ein
  Überraschungs-Hörspiel. **Mit Passwort:** jede Figur einzeln, auch geborgte.
- **Reichweite:** Der Chip sitzt etwa 2 cm über dem Sockel. Der Leser muss rund
  2,5 cm durch den Deckel reichen.
- **Anbindung:** PN5180 an einem ESP32-S3 SuperMini, der sich am Pi als
  USB-Tastatur ausgibt. Phoniebox V3 unterstützt USB-Leser bereits, ein eigenes
  Plugin entfällt. Die PN5180-Bibliothek von tueddy ist auf ESP32 und ESP32-S3
  erprobt (ESPuino).
  **Überholt in 3.8:** Kein Tastatur-Weg mehr, der ESP32-S3 sendet ein serielles Textprotokoll an den Pi (5.3). Phoniebox V3 entfällt, das Leser-Modul gehört zum eigenen Dienst.
- **Strom:** ~0,1–0,2 W mehr mit Abfrage in Intervallen, also 30–60 min weniger
  Laufzeit. Dauerhaft eingeschaltetes Feld wäre fast 1 W und ist tabu.
- **Kosten bei Erfolg:** praktisch null. Das Testset wurde gleich doppelt bestellt
  und reicht für beide Boxen; je Box kommt nur ein USB-Kabel (3 €) dazu, der
  RC522 (3 €) entfällt.
- **Leser gesetzt (04.11.):** Echte Tonies sind Pflicht, nur der PN5180 kann
  ISO 15693. Damit ist der Leser für beide Boxen entschieden, der RC522 entfällt.
  Der Deckel-Test (5/5b/6) entscheidet nicht mehr *ob* PN5180, sondern nur noch
  die Deckelstärke über der Antenne. Scheitert die Reichweite, wird der Deckel
  dünner oder der Chip näher an den Leser gesetzt — kein Leserwechsel.
- **Stand 04.11.:** NTAG-Karte 176 ms, gesperrter Tonie ohne Passwort erkannt,
  mit eigenem Passwort entsperrt (UID beginnt mit E0 04 03), ohne Deckel 100 %
  Treffer. Einmal entsperrt bleibt der Tonie offen, bis eine Toniebox ihn wieder
  sperrt.
- **Stand 05.11. (Test 5 bestanden):** Durch 2 mm (Schaumstoff als PETG-Ersatz,
  RF-technisch gleichwertig) liest der PN5180 zentriert 100 %, 58 ms Lesezeit,
  Feld nur 15,9 % an. Gegenprobe durch eine MagSafe-Handyhülle: ebenfalls 100 %
  ohne messbaren Verlust, weil der Magnetring ein freies Zentrum hat und die
  Kopplung durch die Mitte läuft. Firmware-Fixes bestätigt (doppeltes RF_ON
  entfernt → Feld-an von 73 auf 53 % gesenkt; sameCard vergleicht per UID, kein
  doppeltes AUFGELEGT beim Übergang entsperrt→offen). Offen: Test 5b
  (Stahlscheibe mittig), Test 6 (max. Distanz) und Strom (Test 7).
- **Stand 23.11. (Test 5b und 6, Rev. 3.23):** Nicht magnetische Scheibe mittig:
  100 %. Filz je 3 mm: bis 6 mm 100 %, 9 mm schwankend (50 bis 97 %), 12 mm
  etwa 45 %, ab 15 mm kein Lesen. **Deckel über der Antenne höchstens 3 mm,
  Antenne mit höchstens 1 mm Luft darunter (Festlegung PL).** Offen: magnetische
  Scheibe beziehungsweise Deckel-Magnet, Strom (Test 7, kein Messgerät).
- **Drei Design-Regeln aus Test 5:**
  1. Figur muss **mittig über der Antenne** sitzen — der Sweet Spot ist schmal,
     daneben gab es 0 % Treffer. CAD: Auflagefläche exakt über die Antennenmitte.
  2. **Kein Vollmetall und kein Magnet direkt über der Antennenmitte** (killt das
     Feld). Ein Magnetring mit freiem Zentrum wäre ok, falls magnetische
     Zentrierung der Figur gewünscht ist.
  3. **UID-Entprellung in der Firmware:** Eine UID erst als Auslöser akzeptieren,
     wenn sie 2–3× identisch gelesen wurde (CRC prüfen, falls die Lib das Flag
     liefert). Am äußersten Rand kippte einmal ein Byte der UID; zentriert ist
     sie stabil. Verhindert, dass ein Randfehler die falsche Folge startet.
- **Keine automatische Erkennung der Figur:** Die Kennung ist eine Seriennummer
  pro Exemplar. Welche Figur das ist, steht nicht auf dem Chip, und eine
  öffentliche Liste „Kennung → Figur" gibt es nicht. Zuordnung deshalb einmal
  pro Exemplar, so einfach wie möglich (siehe unten).

## Figuren zuordnen (Rev. 3.5)

Ziel: Eine neue Figur ist nach einem Tipp am Handy einer Serie zugeordnet,
ohne Weboberfläche und ohne Codes. Die Kinder müssen nie warten.

**Weg A — erst auflegen, dann tippen**
1. Unbekannte Figur liegt auf → Überraschungs-Ordner spielt sofort, LED-Ring
   zeigt „neue Figur".
2. Handy-Seite der Box zeigt „Neue Figur erkannt" und die Serien-Ordner.
3. Ein Tipp auf die Serie → Zuordnung gespeichert, Box wechselt sofort auf die
   Serie.

**Weg B — erst tippen, dann auflegen**
1. Auf der Handy-Seite „Jetzt kommt ein neuer Tonie" tippen und die Serie wählen.
2. Die Box wartet 2 min im Lernmodus, LED-Ring zeigt das an.
3. Die nächste aufgelegte Figur wird dieser Serie zugeordnet und spielt sofort.
   Auch eine schon bekannte Figur wird dabei neu belegt, so lassen sich Fehler
   korrigieren. Abbrechen jederzeit auf der Handy-Seite.

**Regeln**
- Serie = Ordner mit Folgen. Die Box spielt bei jeder Figur der Serie die
  nächste noch nicht gehörte Folge, Resume (5.4) gilt wie bei Karten.
- Gesperrter Tonie ohne Kennung (Passwort fehlt): nicht zuordenbar, immer
  Überraschungs-Ordner.
- Zuordnungen werden zwischen beiden Boxen abgeglichen (6.3), eine geborgte
  Figur muss nur einmal angelernt werden.
- Handy-Seite nur im lokalen Netz (6.6). Unterwegs ohne WLAN gilt Weg A mit
  Überraschungs-Ordner, die Zuordnung folgt zu Hause.
- Funktioniert genauso für neue NFC-Karten.

---

# Teil 1 — Stückliste

Preise sind Richtwerte (AT/DE) und vor dem Bestellen zu prüfen. **Stand 11.12. (B-071):** Bestellte Teile tragen den bezahlten Preis aus `bestellliste-charge1.md` (brutto; Mouser netto plus 20 % MwSt.). Alle anderen Werte sind alte Richtwerte (Richtwert) oder „offen“. Gestrichene Teile (B-039, Rev. 3.24) sind nicht mehr gerechnet.

## 1.1 Pro Box

| Gruppe | Bauteil | Stk | € (Stand 11.12.) |
|---|---|---|---|
| Rechner | Raspberry Pi 3 Model A+ (Header vorbestückt) | 1 | 31 (Richtwert; Pi von LToys geliefert, Preis im Repo offen) |
| Rechner | Kühlkörper, selbstklebend | 1 | 1,16 (bestellt, Reichelt 2,32 für 2) |
| Speicher | microSD 64 GB, A1 High Endurance | 1 | 12 (Richtwert; bei Tobias vorhanden) |
| Audio | MAX98357A I²S-Verstärker, 3 W mono | 1 | 6,34 (bestellt, Mouser 5,28 netto + MwSt.) |
| Audio | Visaton FRS 8, 4 Ω, 80 mm Breitbänder | 1 | 13,73 (bestellt, Reichelt 27,45 für 2) |
| Audio | Akustikgewebe | — | 4 (Richtwert) |
| Audio | Dichtband + Dichtmasse Audiokammer | — | 3 (Richtwert) |
| NFC | USB-Kabel ESP32-S3 → Pi | 1 | 3 (Richtwert; ein vorhandenes Datenkabel reicht laut Bestellliste) |
| Strom | PiSugar 3 Plus, 5000 mAh | 1 | 51 (bestellt, Tinytronics 102 für 2; Versand 11,50 € für beide nicht eingerechnet) |
| Strom | Pufferelko 1000 µF am Verstärker | 1 | 0,58 (bestellt, Reichelt 1,15 für 2) |
| Strom | USB-C-Breakout-Buchse mit 5,1 kΩ an CC + USB-C-Pigtail | 1 Satz | 4 (Richtwert; noch nicht bestellt, „nach Breadboard“) |
| Bedienung | Arcade-Taster 27,1 mm (Haupt, Vor, Zurück) | 3 | 5,65 (bestellt: weiß, gelb, grün je 3,73 bzw. 3,83 für 2). Plan nennt 24 mm, bestellt sind 27,1 mm: im CAD prüfen |
| Bedienung | Rotary Encoder KY-040 + Alu-Knopf | 1 | 2,17 (Encoder bestellt; Alu-Knopf offen) |
| Anzeige | SparkFun LuMini LED-Ring 2″, 40× APA102-2020 | 1 | 21,58 (bestellt, Mouser 17,98 netto + MwSt.; 1 von 3 geliefert) |
| Anzeige | Rückstellbare Sicherung (PTC) 1,1 A für den Ring | 1 | 0,90 (bestellt, Reichelt 1,79 für 2) |
| Anzeige | Pegelwandler SN74AHCT125N (Ring, SPI0 MOSI und SCLK) | 1 | 1,04 (bestellt, Mouser 0,87 netto + MwSt.) |
| Kopfhörer | PCM5102A-DAC + 3,5-mm-Buchse mit Schaltkontakt + Widerstände | 1 Satz | 7 (Richtwert; nicht bestellt, Charge 2, DAC bisher nicht lieferbar gefunden) |
| Gehäuse | PETG-Filament (anteilig) | — | 10 (Richtwert) |
| Gehäuse | TPU-Ecken + USB-C-Lasche (Druck) | — | 3 (Richtwert) |
| Gehäuse | M2.5 Gewindeeinsätze + Torx-Schrauben | — | 8 (Richtwert) |
| Verkabelung | JST-Kabel, Litze, Schrumpfschlauch | — | 10 (Richtwert) |

~~Pololu Power-ORing Ideal-Dioden-Paar #5398~~ (7 €), ~~Pogo-Pins~~ (5 €), ~~Neodym-Magnete 8×3 mm~~ (4 €) sind gestrichen (3.24, B-039) und nicht mehr in der Summe.

**Summe pro Box: 199 €.** Davon 104 € bestellt (Charge 1: Kühlkörper, Verstärker, Lautsprecher, PiSugar, Elko, Taster, Encoder, Ring, PTC, Pegelwandler), 95 € Richtwert oder offen. Die alte Summe 214 € enthielt die gestrichenen Teile (16 €).

## 1.2 Gemeinsam / einmalig

| Posten | € (Stand 11.12.) |
|---|---|
| NTAG215 Karten, 50 Stk. | 20 (Richtwert alt; Charge 1 kostet 10 Stk. 4,99 €, 50 Stk. wären etwa 25 €, nicht bestellt) |
| Ladestation: zwei Einzelsockel, je ein USB-C-Netzteil 5 V/3 A (3.18) | offen (alter Richtwert 22 für die Dual-Ladestation, nicht neu gerechnet) |
| NFC-Leser beide Boxen: 2× PN5180 + 2× ESP32-S3 SuperMini (bestellt 12.10.) | 26 (Richtwert alt; bezahlter Betrag im Repo nicht belegt) |
| Reserveteile (Pi 3A+, SD, PN5180, ESP32-S3, MAX98357A) | 55 (Richtwert alt; Charge 1 enthält schon Reserve-Verstärker und -Pegelwandler) |
| Verbrauchsmaterial (Lötzinn, Flussmittel, Kleber) | 15 (Richtwert) |

~~Load-Switch + Reed-Kontakt je Ladeplatz~~ (8 €) entfällt (3.24, R9/R10).

**Summe 1.2: 138 €** mit den alten Richtwerten; die Ladestation ist offen. Probelauf- und Breadboard-Teile der Charge 1 (Breadboard, Pi-Netzteil, Testkarten) stehen hier nicht; die ganze Charge 1 liegt laut `bestellliste-charge1.md` bei ca. 300 €.

## 1.3 Gesamt

| Posten | € (Stand 11.12.) |
|---|---|
| 2× Box (2 × 199) | 398 |
| Gemeinsam (1.2, Ladestation offen) | 138 |
| **Gesamtprojekt (Richtwert)** | **536** |

Preis-Stand 11.12.: **536 € mit alten Richtwerten**, ohne die offene Ladestation. Bereits bestellt oder bezahlt sind die Box-Teile mit je 104 € (für beide Boxen ca. 208 €) und der Leser (26 €, Betrag offen). Nicht in der Summe: die Conrad-Bestellung über 2× Pi 3 Model B+ bzw. 3 A+ (2 × 31,99 €, Lieferung April 2027; laut Bestellliste ist die Stornierung noch offen), der Versand Tinytronics (11,50 €) und Versand und Zoll der Mouser-Bestellung (DDP, verzollt, schon im Preis). Die Pi-3-A+-Preise von LToys stehen nicht im Repo.

## 1.4 Begründungen

**PiSugar 3 Plus statt PiSugar 3.** Die Zero-Variante hat 1200 mAh: ~4,4 Wh,
nach Wandlerverlusten ~3,8 Wh. Bei ~1,2 W im Betrieb sind das ~3 h. Der 3 Plus
mit 5000 mAh liefert ~15 Wh nutzbar (ohne Ladeschutz), mit 80-%-Ladeschutz ~12 Wh; die Laufzeiten stehen in 1.5. Seit 3.2 sitzt er mit
allen vier Löchern auf dem Pi 3A+.

**Pi 3 Model A+ statt Pi Zero 2 W.** Die Zero 2 W ist wegen eines Engpasses bei
Chip-Substraten bis auf Weiteres ausverkauft. Der 3A+ nutzt dieselbe
Chipfamilie, Raspberry Pi OS, Phoniebox, Overlays und Pinbelegung bleiben
gleich. Er braucht im Leerlauf etwa doppelt so viel Strom und kostet ~31 €
statt ~21 €. Kommt die Zero 2 W zurück, läuft dasselbe SD-Image darauf.

**PN5180 als Leser (statt RC522/PN532).** Einziger der drei, der ISO 15693 und
damit echte Tonies liest, und er liest die NTAG215-Karten mit. Er hängt über
einen ESP32-S3 am USB und sendet seit 3.8 ein serielles Textprotokoll (keine
Tastatur mehr). Deckel über der Antenne höchstens 3 mm, Antenne mit höchstens
1 mm Luft darunter (Test 6, Rev. 3.23: bis 6 mm 100 %).

**APA102 statt WS2812.** WS2812 brauchen exaktes Timing über PWM, PCM oder SPI.
PWM und PCM kollidieren mit I²S. APA102 laufen per Bit-Bang auf beliebigen
GPIOs oder über SPI0. **Stand 3.24: auf SPI0** (GPIO 10 und 11, `treiber = "spi"`, Treiber gebaut 0131df6, am Pi an Box 1 bestätigt 11.12.). Die frühere Begründung „nicht auf SPI0“ gilt nicht mehr: Der Leser hängt am USB, nicht an SPI0.

**Load-Switch im Dock, Ideal-Diode in der Box.** Beide Seiten der Ladekontakte
sind nur dann spannungsführend, wenn die Box tatsächlich aufsitzt.

**Kein DIY-Laderegler.** Spart ~45 €, kostet aber sauberes Herunterfahren, RTC
und Akkustand.

**Mono ist Absicht.** Ein Würfel im Raum profitiert nicht von Stereo. Durch das
SD_MODE-Verhalten des Treibers ist Mono-Downmix ohnehin Pflicht.

**Kopfhörer über einen zweiten DAC.** Der PCM5102A hängt parallel an denselben
I²S-Leitungen wie der Verstärker, beide empfangen dasselbe Signal. Der
Schaltkontakt der Buchse schaltet den Lautsprecher in Hardware stumm und meldet
„Stecker drin" an einen GPIO. Weil die Lautstärke für beide Ausgänge dieselbe
digitale Größe ist, wird doppelt begrenzt: ein Widerstandsteiler an der Buchse
als fester Hardware-Deckel, darunter ein eigenes Software-Limit. Hält das
Plugin nicht, bleibt der Deckel. Ob der PCM5102A 32-Ω-Kopfhörer sauber treibt,
wird am Breadboard geprüft (3.2.6).

## 1.5 Laufzeit

**Stand 11.12. (B-071): rechnerisch neu gerechnet, nicht gemessen.** Die Messung 3.1.3 (Strom und Laufzeit am Pi) fehlt weiter: kein USB-Messgerät (B-024, B-107).

**Annahmen:**
- Akku: PiSugar 3 Plus, 5000 mAh bei 3,7 V = **18,5 Wh** nominal.
- Nutzbar bis zur Abschaltung des Pi bei 5 % Akkustand (Review H1): 95 % der Kapazität; Wandlerverluste 15 % (Faktor 0,85, wie in 1.4). Ohne Ladeschutz: 18,5 × 0,95 × 0,85 = **ca. 15 Wh** (wie bisher).
- **Mit Ladeschutz** (PiSugar lädt nur bis etwa 80 %, Design `akku-ladeschutz.md`, M2 laut Design bestanden 02.12.): 18,5 × (0,80 − 0,05) × 0,85 = **ca. 11,8 Wh**. Der Ladeschutz kostet also etwa ein Fünftel der Laufzeit.
- Leistung (Plan-Werte, Annahme): Wiedergabe 1,6 bis 1,9 W und Leerlauf mit WLAN 1,1 bis 1,3 W, Leser und Verstärker in den Plan-Werten enthalten (wie in der Review-Rechnung H4 gelesen).
- LED-Ring beim Hören (Review H4, Rechnung, **nicht gemessen**): 40 LEDs bei 12 bis 25 % Helligkeit, 0,6 bis 1,1 W zusätzlich. Wiedergabe mit Ring also 2,2 bis 3,0 W. Die Entscheidung zum Ring beim Hören ist offen (H4).
- Formel: Laufzeit = nutzbare Energie ÷ Leistung.

| Zustand | Leistung | ohne Ladeschutz (15 Wh) | mit Ladeschutz 80 % (11,8 Wh) |
|---|---|---|---|
| Wiedergabe, Plan-Wert (ohne Ring) | 1,6–1,9 W | 8–9 h | 6–7 h |
| Wiedergabe mit LED-Ring beim Hören | 2,2–3,0 W | 5–7 h | 4–5 h |
| Leerlauf mit WLAN | 1,1–1,3 W | 11–14 h | 9–11 h |
| Aus (PiSugar-Ruhestrom, Wächter) | 1–1,8 mA | Monate (Rechnung) | Monate (Rechnung) |

**Ergebnis:** Mit 80-%-Ladeschutz und ohne Ring beim Hören kommt die Box rechnerisch auf 6 bis 7 h Wiedergabe, mit Ring auf 4 bis 5 h. Ohne Ladeschutz sind es 8 bis 9 h (ohne Ring), das 8-h-Ziel (8.2.1) ist dann knapp erreichbar, mit Ring nicht.

**Hauptannahmen (unsicher):** Akku 18,5 Wh nominal, 85 % Wirkungsgrad, Abschaltung bei 5 %, Ladeschutz bei 80 %, Plan-Leistungswerte, Ring-Leistung ungemessen. Heruntertakten bringt etwas, ist aber nicht gerechnet. Liegt der Leser nicht in den Plan-Werten, kommen 0,1 bis 0,35 W dazu (bis etwa 1 h weniger).

Auto-Shutdown nach ~20 min Inaktivität bleibt Pflicht (eine über Nacht laufende Box ist morgens leer). Die Werte gelten für den Pi 3A+ und sind Schätzungen; 3.1.3 misst sie (B-107).

---

# Teil 2 — Pinbelegung (Entwurf)

Am Breadboard verifizieren, bevor gelötet wird (3.1.4).

| Funktion | GPIO | Pin |
|---|---|---|
| PiSugar 5 V / GND (Pogo von unten) | — | 2, 4, 6, 9 |
| PiSugar I²C SDA | 2 | 3 |
| PiSugar I²C SCL | 3 | 5 |
| Verstärker SD_MODE (Overlay-Default) | 4 | 7 |
| Taste Vor | 5 | 29 |
| Taste Zurück | 6 | 31 |
| ~~RC522 SDA/CS (SPI0 CE0)~~ entfällt (3.24) | ~~8~~ | ~~24~~ |
| ~~RC522 MISO~~ entfällt (3.24) | ~~9~~ | ~~21~~ |
| APA102 Daten (MOSI, SPI0, über SN74AHCT125N) | 10 | 19 |
| APA102 Takt (SCLK, SPI0, über SN74AHCT125N) | 11 | 23 |
| UART TX / RX — Debug, frei halten | 14 / 15 | 8 / 10 |
| Encoder A | 17 | 11 |
| I²S BCLK | 18 | 12 |
| I²S LRCLK | 19 | 35 |
| I²S DOUT | 21 | 40 |
| Encoder Taster | 22 | 15 |
| ~~APA102 Daten (über 74AHCT125)~~ durch SPI0 ersetzt (3.24) | ~~23~~ | ~~16~~ |
| ~~APA102 Takt (über 74AHCT125)~~ durch SPI0 ersetzt (3.24) | ~~24~~ | ~~18~~ |
| ~~RC522 RST~~ entfällt (3.24) | ~~25~~ | ~~22~~ |
| Kopfhörer: Stecker erkannt | 26 | 37 |
| Encoder B | 27 | 13 |
| Hauptknopf | — | am PiSugar-Taster, nicht am Pi |

Der PCM5102A hängt parallel an GPIO 18 / 19 / 21.
Frei: GPIO 7, 8, 9, 12, 13, 16, 23, 24, 25. GPIO 20 (I²S DIN) bewusst ungenutzt lassen.
Entschieden: Der Leser (PN5180) hängt am USB. Die RC522-Pins entfallen (3.24). Seit 3.24 liegt der APA102-Ring auf SPI0 (GPIO 10 und 11), nicht mehr auf GPIO 23/24.

---

# Teil 3 — Software-Aufteilung

Stand 3.8: Aufteilung neu. V3 entfällt, die Firmware macht den Leser, Home Assistant die Oberfläche. **NEU 3.8**

| Funktion | Quelle |
|---|---|
| Kennung lesen, entprellen, „aufgelegt“ / „abgehoben“ | Firmware ESP32-S3 + PN5180 |
| Serielles Protokoll, Versionszeile, Herzschlag, Fehlerzeilen | Firmware; Leser-Modul im eigenen Dienst |
| Figur auflegen → Serie spielt, Abheben → Pause | Eigener Dienst, Steuerung über python-mpd2 |
| Wiedergabe, Playlists, Dateien | MPD |
| Resume, nächste ungehörte Folge, Serienlogik | Eigener Dienst (pro Box, atomar lokal) |
| Zuordnung Kennung → Serie | Home Assistant (einziger Schreiber), Box holt |
| Figuren zuordnen (Weg A und B) | Home Assistant |
| Max- und Startlautstärke, Idle-Shutdown, Sleep-Timer | Eigener Dienst, nur wenn eine Stufe sie braucht |
| Kopfhörer-Limit, Leise-Zeiten | Eigener Dienst + Hardware-Deckel |
| Vor / Zurück / Lautstärke-Encoder | Eigener Dienst (GPIO), nur wenn eine Stufe sie braucht |
| LED-Ring APA102 | Eigener Dienst (Bit-Bang) |
| PiSugar: Akkustand, Tasten, Shutdown | Eigener Dienst + pisugar-server |
| Uhrzeit offline | pisugar-server (`rtc_rtc2pi`) |
| Pop-Unterdrückung | Kernel-Overlay `max98357a` |
| Status, Ereignisprotokoll mit Puffer | Eigener Dienst, an HA wenn erreichbar |
| Oberfläche | Home Assistant über Nabu Casa |
| Notweg ohne HA | SSH `tobibox status`, Status-Admin-Karte, myMPD optional |
| Medien-Sync vom NAS | rsync, systemd-Timer; Heimnetz und Handy-Hotspot |
| Bibliotheks-Scan | MPD, nur nach dem Sync |
| Zugriff aufs NAS von unterwegs | Tailscale (ACL nur Medienordner) |
| Dienste, Timer, Update-Wächter | systemd |
| Update-Paket, Symlink `current`, Selbsttest | Eigene Update-Funktion, aus HA angestoßen |

---

# Teil 4 — Projektstrukturplan

▲ = kritischer Pfad · **NEU** = seit Rev. 2 hinzugekommen · **NEU 3.8** = in Rev. 3.8 geändert · **NEU 3.9** = in Rev. 3.9 geändert

## 1 Projektsteuerung

- **1.1 Plan & Meilensteine**
  - 1.1.1 Phasenplan mit Abnahmekriterien
  - 1.1.2 Meilensteine: Muster verifiziert / Box 1 abgenommen / Box 2 fertig
- **1.2 Beschaffung**
  - 1.2.1 Charge 1: nur Muster für den kritischen Pfad (PN5180 + ESP32-S3, PiSugar 3 Plus, Pi 3A+, LED-Ring)
  - 1.2.2 Charge 2: Rest Box 1 + Reserve
  - 1.2.3 Charge 3: Box 2 — Akku erst kurz vor dem Bau **NEU**
  - 1.2.4 Wareneingang & Bauteilprüfung
- **1.3 Dokumentation**
  - 1.3.1 Schaltplan & Pinbelegung
  - 1.3.2 Aufbauanleitung mit Fotos
  - 1.3.3 Wartungsanleitung
- **1.4 Risikoliste & offene Entscheidungen**

## 2 Anforderungen & Konzept

- **2.1 Feature-Freeze**
- **2.2 Bedienkonzept Kind**
  - 2.2.1 Tastenbelegung inkl. PiSugar-Ereignisse (einfach / lang)
  - 2.2.2 LED-Sprache: Farben und Muster
  - 2.2.3 Audio-Feedback: Start, Fehler, unbekannte Karte, Akku leer
  - 2.2.4 Aufwachsound
- **2.3 Datenmodell** ▲
  - 2.3.1 Kartenmapping im V3-Format, für beide Boxen identisch
  - 2.3.2 Resume-Zustand nach Toniebox-Logik
  - 2.3.3 Profil & Limits je Box
- **2.4 Identität je Kind** — Farbe, Name, Startsound
- **2.5 Kindersicherheit** **NEU**
  - 2.5.1 Kleinteile und Magnete unzugänglich
  - 2.5.2 Akku mechanisch geschützt
  - 2.5.3 Gehäuse nur mit Werkzeug zu öffnen

## 3 Hardware

- **3.1 Bauteilverifikation** ▲
  - 3.1.1 Pi 3A+ auf dem PiSugar 3 Plus: Start vom Akku, I²C-Verbindung **NEU**
  - 3.1.2 Leser-Reichweite (PN5180) durch Materialstärke, bestimmt die Deckelstärke
  - 3.1.3 Laufzeit unter Nutzung und Leerlauf messen, bei Bedarf heruntertakten
  - 3.1.4 Pinbelegung final (Entwurf Teil 2)
  - 3.1.5 Tonie-Test: PN5180 + ESP32-S3, Privacy-Modus, Reichweite 2,5 cm **NEU**
- **3.2 Breadboard-Aufbau**
  - 3.2.1 Audiokette mit Overlay `max98357a`, Boot-Pop prüfen
  - 3.2.2 Leser: PN5180 + ESP32-S3 am USB
  - 3.2.3 Taster, Encoder, APA102 über Pegelwandler (3.24: SPI0, GPIO 10 und 11)
  - 3.2.4 Hauptknopf parallel zum PiSugar-Taster; Lötpunkte, Ereignisse kurz/lang und Soft-Poweroff am Muster klären **NEU**. **Offen (Review B2, 09.11.):** Wie meldet der `pisugar-server` die Taste an die Box? In der Dokumentation ist kein Befehl belegt. Am Pi prüfen (`docs/betrieb/pisugar-wecker.md`, „Hauptknopf“), dann `[strom] taste_befehl` setzen; sonst `[tasten] pin_haupt`. **Befund am Pi (01.12.):** BTN meldet `single`/`double`/`long` über den offenen TCP-Strom (abonnieren statt abfragen), Power meldet nichts und schaltet lang hart ab; mit Soft-Poweroff ruft der Server einen Befehl etwa zweimal pro Sekunde auf, statt abzuschalten. **Tobias (01.12.): Weg B**, Arcade-Hauptknopf parallel zu **BTN**, der ESP32 liest dieselbe Leitung als Weckquelle und drückt zum Einschalten den Power-Taster; Details `docs/betrieb/pisugar-wecker.md` 3a
  - ~~3.2.5 Power-Path: Pololu-Modul, Pogo und USB-C auf getrennte Eingänge **NEU**~~ entfällt (3.24, R10)
  - 3.2.6 Kopfhörerpfad: PCM5102A passiv ohne Overlay (SCK auf GND), SD_MODE über 1 kΩ, Pegel-Deckel **NEU**
- **3.3 Verdrahtungsplan & Kabelbaum** — inkl. Pufferelko am Verstärker
- **3.4 Löten & Endmontage**
- **3.5 Ladekontakte & Dock**
  - 3.5.1 Verpolschutz — **3.18:** durch die Form (Plus Mitte, Masse Ring)
  - ~~3.5.2 Load-Switch mit Reed-Erkennung~~ entfällt (3.24, R9/R10)
  - 3.5.3 Kontakte 3–4 mm versenkt
  - 3.5.4 Kurzschlusstest mit Münze und Löffel — an Dock **und** Box
- **3.6 Laden unterwegs: USB-C nach außen** **NEU**

## 4 Gehäuse & Mechanik

- **4.1 Maßkonzept**
  - 4.1.1 Innenraumaufteilung
  - 4.1.2 Mindestabstand Metall ↔ NFC-Antenne **NEU**
- **4.2 CAD-Konstruktion**
  - 4.2.1 Unterteil mit Träger: Pi 3A+ auf PiSugar 3 Plus
  - 4.2.2 Oberteil mit Kartenfeld
  - 4.2.3 Lautsprechergitter
  - 4.2.4 Bedienfeld
  - 4.2.5 LED-Diffusor
  - 4.2.6 Trennwand Audio- / Elektronikkammer
  - 4.2.7 USB-C-Durchführung mit TPU-Lasche **NEU**
  - 4.2.8 Klinkenbuchse versenkt, geschützt vor Krümeln **NEU**
  - 4.2.9 Bei Tonie-Unterstützung: Magnet oder Stahlscheibe für die Tobies **NEU**
- **4.3 Druck & Iterationen**
  - 4.3.1 Passung Gewindeeinsätze
  - 4.3.2 Sturztest mit TPU-Ecken
- **4.4 Ladesockel (2×)** — **3.18:** zwei Einzelsockel statt Dual-Station, Design `docs/egm/ladestation/`
- **4.5 Audiokammer abdichten**
  - 4.5.1 Volumen 0,5–0,8 l festlegen
  - 4.5.2 Treiber mit Dichtband
  - 4.5.3 Kabeldurchführung verkleben
  - 4.5.4 Dämmung & Klangprobe
- **4.6 Wärmeabfuhr Elektronikkammer**
  - 4.6.1 Kühlkörper auf dem Pi
  - 4.6.2 Konvektionsspalte an Tastern
  - 4.6.3 Temperatur unter Last messen
- **4.7 Kleinteile sichern** **NEU**
  - 4.7.1 Magnete verkapselt und eingeklebt
  - 4.7.2 Encoderknopf verschraubt, Kappen eingeklebt

## 5 Software Box — eigener Dienst auf MPD **NEU 3.8**

- **5.1 Basissystem**
  - 5.1.1 Pi OS Lite + MPD + eigener Dienst **NEU 3.8**
  - 5.1.2 WLAN, SSH, Hostname je Box
  - 5.1.3 Warten auf Netzwerk beim Boot deaktivieren **NEU**
  - 5.1.4 Uhrzeit: RTC beim Boot, NTP bei Netz **NEU**
  - 5.1.5 Schreiblast: Logs auf tmpfs, noatime, kein Swap
- **5.2 Audio**
  - 5.2.1 Overlay `max98357a` mit SD_MODE-Steuerung
  - 5.2.2 Downmix auf Mono **NEU**
  - 5.2.3 Max- und Startlautstärke
  - 5.2.4 ReplayGain
  - 5.2.5 Kopfhörer-Limit bei eingestecktem Stecker **NEU**
- **5.3 NFC über serielles Protokoll** **NEU 3.8**
  - 5.3.1 Leser-Modul: PN5180 am ESP32-S3, Protokoll über USB-Seriell **NEU 3.8**
  - 5.3.2 Firmware entprellt, meldet „aufgelegt" / „abgehoben", Pause bei Abheben **NEU 3.8**
  - 5.3.3 Admin-Karten (Status, Akkustand; kein Hotspot) **NEU 3.8**
  - 5.3.4 Tonie-Kennungen über HA zuordnen (5.10) **NEU 3.8**
  - 5.3.5 Protokoll-Vertrag: Zeilenformat, Versionszeile, Herzschlag, Fehlerzeilen, gemeinsame Testdatei **NEU 3.8**
- **5.4 Resume (eigener Kern)** ▲ **NEU 3.8** **NEU 3.9**
  - 5.4.1 Zeiger je Ziel (Serie bzw. Folge): Folge, Track, Sekunden **NEU 3.9**
  - 5.4.2 Verwerfen bei Kartenwechsel
  - 5.4.3 Karenzzeit ~10 s beim Abheben
  - 5.4.4 Atomar schreiben, übersteht Neustart
- **5.5 Plugin LED-Ring**
  - 5.5.1 APA102-Treiber per Bit-Bang
  - 5.5.2 Zustände: läuft, Pause, Akku, unbekannte Karte, Aufwachen
    - **Festgelegt (10.11., Entscheidungen U und V):**
      - Läuft: beim Auflegen, bei einer neuen Folge und beim Fortsetzen nach Pause (geändert 09.12., Tobias: nicht mehr bei Track-, Kapitel- oder Stückwechsel in derselben Folge) grünes Atmen, 6 s, 12 bis 25 %, nach 10 s schwaches Glühen (ca. 3 %, langsam atmend) (HW1, 11.11.)
      - Pause: bernstein, 10 %, nach 10 s aus
      - Unbekannter Tobie: magenta, zwei Blinker in 1 s, danach wie „läuft“
      - Leser unterbrochen: gelb, langsam blinkend (11.11.)
      - Aufwachen: weißes Lauflicht, 2 Runden (ab Schritt 2 vom ESP32 sofort beim Wecken; tags normal, nachts gedimmt)
      - Akku: Füllstand grün über 50 %, gelb über 20 %, rot darunter, blau beim Laden; 15 %, abends 5 %, nachts 3 %; 5 s; fast leer rot pulsierend, ca. 1,5 s (11.11.)
      - Alle Wechsel werden weich überblendet (ca. 0,5 s, 11.11.)
      - Laden (Entscheidung X, 11.11.): solange Strom anliegt und der Akku nicht voll ist, dauerhaft blauer Füllstand, wenn sonst nichts angezeigt wird; tags 5 %, in Leise-Zeiten 3 %; voll → aus. Ergänzung 11.11.: Anstecken = zweimal schnell und etwas heller blau pulsieren (kein hartes Blinken), dann weich übergehen in langsames, dunkleres Pulsieren; voll → langsam ausblenden (~2 s); Laden beginnt wieder → langsam einblenden; nachts ruhig auf kleinster Stufe
      - Lernmodus: blaues Atmen, 3 s, 8 bis 25 %
      - Gute Nacht, nur während der Wiedergabe: warm-oranges Glimmen, 4 s, 3 bis 8 %, dunkler beim Ausblenden
      - Unter „stumm“ (Pause wegen stumm oder Tobie unter stumm): ganz dunkel rot, nach 5 s aus
      - Farben und Muster sind benannte Konstanten oben in `box/src/tobibox/led.py`
  - 5.5.3 Helligkeitsdeckel fest ~25 % (40 LEDs)
- **5.6 Plugin PiSugar & Energie**
  - 5.6.1 Akkustand an V3 und LED-Ring
  - 5.6.2 Tastenereignisse → Phoniebox-RPC
  - 5.6.3 Idle-Shutdown nach ~20 min (V3)
  - 5.6.4 Shutdown bei Tiefstand
  - 5.6.5 Auto-Power-On aus, Anti-Mistouch aus **NEU** — **3.18 (R8):** Einschalten bei Strom am Eingang **an**; Ablauf „Start am Lader“ siehe 5.6.8
  - 5.6.8 Start am Lader: Rückmeldung (Ton, Ring), Sync prüfen (auch über Hotspot, S7), 120 s Kurz-Zähler statt 20 min, Leise-Zeiten **NEU 3.18** — Entscheidungen S1–S11 gefallen, Design-Änderung im EGM `docs/egm/start-am-lader/`
  - 5.6.6 WLAN-Powersave messen und entscheiden
  - 5.6.7 Kein eigener Hotspot; Handy-Hotspot als bekanntes Netz **NEU 3.8**
- **5.7 Plugin Leise-Zeiten**
- **5.8 Gute-Nacht-Karte** — V3-Timer mit Ausblenden
- **5.9 HA-Anbindung**
  - 5.9.1 MQTT vom eigenen Dienst (paho-mqtt) **NEU 3.8**
  - 5.9.2 Status und Protokoll offline puffern **NEU**
- **5.10 Tobie-Zuordnung über Home Assistant** **NEU 3.5** · **NEU 3.8** · **NEU 3.9** (HA einziger Schreiber)
  - 5.10.1 Unbekannte Kennung → Überraschungs-Ordner + Meldung „neuer Tobie"
  - 5.10.2 HA-Oberfläche: Serienliste, Zuordnen mit einem Tipp (Weg A), Ziel Serie oder Folge **NEU 3.8** **NEU 3.9**
  - 5.10.3 Lernmodus „Jetzt kommt ein neuer Tonie", 2 min, auch Umbelegen (Weg B), mit Ziel **NEU 3.9**; die Box wartet beim Auflegen still auf HA (10 s) **NEU 3.10**
  - 5.10.4 Ziel Serie → nächste ungehörte Folge, Ziel Folge → diese Folge; Zusammenspiel mit Resume **NEU 3.9**
  - 5.10.5 LED-Zustände „neuer Tobie" und „Lernmodus"
  - 5.10.6 Zuordnungen mit Ziel in HA gespeichert, Boxen holen sie (6.3) **NEU 3.8** **NEU 3.9**

## 6 Verwaltung & Sync

- **6.1 Home Assistant statt V3-Web-UI** — Karten, Zuordnung, Status, Wiedergabe **NEU 3.8**
- **6.2 Medien-Sync vom Server**
  - 6.2.1 rsync im Heim-WLAN; über Handy-Hotspot voller Abgleich, Medien nur am Lader oder Akku über ~50 % **NEU 3.8**
  - 6.2.2 Bibliotheks-Scan nach dem Sync statt bei jedem Boot
  - 6.2.3 Zugriff aufs NAS von unterwegs: Tailscale, ACL nur Medienordner, NAS-Konto nur lesend, Schlüssel pro Box widerrufbar **NEU 3.8**
- **6.3 Zuordnungen zwischen beiden Boxen abgleichen** — HA einziger Schreiber, Boxen holen; inkl. Tobies aus 5.10. Resume und Hörstand bleiben pro Box **NEU 3.8**
- **6.4 Hörprotokoll & Statistik** — in HA
- **6.5 Backup** — SD-Image + Konfiguration
- **6.6 Zugriffsschutz** — HA über Nabu Casa, NAS über Tailscale, keine offenen Ports, kein myQNAPcloud **NEU 3.8**
- **6.7 Eingang und Einsortieren nach Metadaten** — Eingangsordner auf dem NAS, Tags lesen, Serien und Folgen anlegen, Korrektur auf der HA-Seite, nicht gesynct **NEU 3.14**

## 7 Inhalte & Karten

- **7.1 Bibliothek aufbauen, sortieren**
- **7.2 Lautheitsangleich über alle Titel**
- **7.3 Kartendesign**
  - 7.3.1 Motive & Bebilderung
  - 7.3.2 Druck & Laminierung
  - 7.3.3 Haltbarkeit: Speichel, Biegung, Sonne
- **7.4 Sonderkarten**
  - 7.4.1 Shuffle, Gute Nacht
  - 7.4.2 Oma-Karte über Sync-Ordner
  - 7.4.3 Admin-Karten für Eltern **NEU**
- **7.5 Kartenaufbewahrung**

## 8 Integration & Test

- **8.1 Funktionstest gegen die Anforderungsliste**
- **8.2 Energie**
  - 8.2.1 Dauertest unter Nutzung, Ziel 8 h
  - 8.2.2 Leerlauf und Auto-Shutdown
  - 8.2.3 Zeit vom Knopfdruck bis zum ersten Ton
  - 8.2.4 Andocken weckt die Box nicht **NEU**
- **8.3 Kindertauglichkeit**
  - 8.3.1 Sturztest
  - 8.3.2 Flüssigkeiten & Krümel
  - 8.3.3 Lautstärke in dB
  - 8.3.4 Ladekontakte kurzschlussfest
  - 8.3.5 Zugtest an Knopf und Kappen **NEU**
  - 8.3.6 Kopfhörerpegel in dB, auch bei abgestürztem Plugin **NEU**
- **8.4 Fehlerfälle**
  - 8.4.1 Unterwegs ohne WLAN: Start, Wiedergabe, Uhrzeit
  - 8.4.2 Stromverlust beim Schreiben
  - 8.4.3 Unbekannte oder defekte Karte
  - 8.4.4 LED-Flackern bei NFC-Abfrage
  - ~~8.4.5 Laden über USB-C und Pogo gleichzeitig **NEU**~~ entfällt (3.24, R10)
  - 8.4.6 Lernmodus: Kind legt währenddessen eigenen Tobie auf, Zeitablauf, Abbruch **NEU 3.5**
- **8.5 Abnahme Box 1**

## 9 Serie & Betrieb

- **9.1 Box 2 bauen** — mit Erkenntnissen aus Box 1
- **9.2 Image klonen, individualisieren**
- **9.3 Einführung bei den Kindern**
- **9.4 Wartung**
  - 9.4.1 SD-Backup
  - 9.4.2 Akkutausch
  - 9.4.3 Box-Update als Paket mit Selbsttest und Rückfall, nur manuell aus HA am Lader **NEU 3.8**
- **9.5 Ersatzteillager**

---

## Kritischer Pfad

1. **3.1.5 Tonie-Test** — Leser ist entschieden (PN5180). Reichweite geklärt
   (Rev. 3.23): Deckel höchstens 3 mm über der Antenne. Offen bleiben der
   Deckel-Magnet (Nachtest am Breadboard) und der Strom (Test 7, kein
   Messgerät; Laufzeit am Breadboard). Läuft parallel zu 3.1.1 und 3.1.3.
2. **3.1.3 Laufzeit** — rechnerisch (1.5) nur 6 bis 7 h mit 80-%-Ladeschutz, 4 bis 5 h mit Ring beim Hören; das 8-h-Ziel braucht die Messung. Reicht es nicht:
   heruntertakten, Ladeschutz oder Ring prüfen, sonst für Box 2 auf die Zero 2 W warten.
3. **3.1.2 Leser-Reichweite** — bestimmt die Wandstärke im Kartenfeld.
4. **3.1.4 Pinbelegung** — vor dem Löten kollisionsfrei festlegen.
5. **2.3 / 5.4 Resume-Datenmodell** — das größte eigene Software-Stück. Seit 3.8 Kern des eigenen Dienstes, nicht eines V3-Plugins. **NEU 3.8**
6. **Software-Prototyp am Mac, dann Pi-Probelauf** — Logik (Abläufe 1–8, Szenario-Tests) am Mac beweisen, Umgebung (Serielle, Audio, WLAN, RAM) am Pi. Pi 3A+ jetzt bestellen (Charge 1). **NEU 3.8**
7. **Abnahme Stufe 1 am Mac (Tobias), dann Pi 3A+ bestellen und Pi-Probelauf.** **NEU 3.9**

CAD (4.2) startet erst, wenn 3.2 auf dem Breadboard läuft.

## Entscheidungen (12.10.2026, ergänzt 17.10., 04.11., 05.11. für Rev. 3.8, 06.11. für Rev. 3.9, 07.11. für Rev. 3.10, 09.11. für Rev. 3.11, 3.12, 3.13, 3.14, 3.15, 3.16, 3.17, 10.11. für Rev. 3.18, 3.19 und 3.20, 11.11. für Rev. 3.21)

| Frage | Entscheidung |
|---|---|
| Kopfhörer | Klinkenbuchse mit zweitem DAC |
| Einschalten | Ein Druck, Anti-Mistouch aus |
| Read-only Root | Zurückgestellt, erst bei Problemen |
| ~~Ohne bekanntes WLAN~~ | ~~Kein Hotspot, per Admin-Karte einschaltbar~~ **überholt in 3.8:** kein eigener Hotspot, Handy-Hotspot als bekanntes Netz |
| Tonie-Figuren | Pflicht. PN5180 gesetzt (04.11.), RC522 entfällt |
| ~~Abheben am USB-Leser~~ | ~~Firmware wiederholt die Kennung, Abhebe-Code → Pause~~ **überholt in 3.8:** keine USB-Tastatur, Firmware meldet „abgehoben“ direkt |
| Zweiter DAC | Passiv am I²S, kein eigenes Overlay |
| Neue Figuren zuordnen (04.11.) | Einmal pro Exemplar per Handy, Weg A und B, keine automatische Erkennung |
| **Box-Software (05.11., 3.8)** | Phoniebox V3 entfällt. Eigener schlanker Dienst in Python direkt auf MPD (python-mpd2, pyserial, paho-mqtt). Endgültige Bestätigung nach dem ersten Lauf am Pi |
| **Leser-Anbindung (3.8)** | Serielles Textprotokoll, keine USB-Tastatur. Firmware entprellt und entscheidet „aufgelegt“ / „abgehoben“ |
| **Oberfläche (3.8)** | Home Assistant einzige UI über Nabu Casa. HA einziger Schreiber der Zuordnungen, Boxen holen. Notweg ohne HA: SSH `tobibox status` + Status-Admin-Karte, myMPD optional |
| **Resume (3.8)** | Pro Box, lokal atomar. Nie synchronisiert, nur angezeigt |
| **Netz (3.8)** | Bekannte Netze: Heim-WLAN und Handy-Hotspot. Kein eigener Hotspot. Hotspot: voller Abgleich inkl. neuer Folgen, Medien nur am Lader oder über ~50 % Akku |
| **NAS von unterwegs (3.8)** | Tailscale (QNAP-App + Boxen), ACL nur auf den Medienordner, NAS-Konto nur lesend, Schlüssel pro Box widerrufbar. Kein myQNAPcloud, keine offenen Ports |
| **Update (3.8)** | Nur manuell aus HA, nur zu Hause am Lader. Paket in `releases/<version>/`, Symlink `current`, Selbsttest, Wächter. Betriebssystem nur per neuem SD-Image |
| **Logs (3.8)** | tmpfs plus kleiner dauerhafter Ereignispuffer (nur Zustandswechsel und Fehler) |
| **Serie durchgehört (3.8)** | Start wieder bei Folge 1 |
| **Prototyp (3.8)** | Zuerst am Mac (nativ, kein Docker, keine Brücke), dann am Pi. Der Mac beweist die Logik, der Pi die Umgebung. Pi 3A+ jetzt bestellen |
| **ESPuino (3.8)** | Verworfen: Medien-Sync, Update mit Rückfall und HA-Abgleich wären auf dem ESP32 zu mühsam und schlechter testbar |
| **Tobie → Folge oder Serie (3.9, F, 05.11.)** | Tonies und NFC-Karten heißen Tobie. Ein Tobie spielt eine einzelne Folge oder eine ganze Serie. Eine Folge ist eine Datei oder ein Ordner mit Tracks |
| **Pause erst am Ende der ganzen Folge (3.9)** | Die Tracks einer Folge laufen ohne Pause durch. Die Pause kommt nach dem letzten Track. Ein Folgen-Tobie startet nach dem Ende von vorn |
| **Dienst-Neustart (3.9, G, 06.11.)** | Nach einem Neustart des Dienstes (ohne Ausschalten) startet ein liegender Tobie nie von selbst. Hauptknopf kurz oder Abheben und Auflegen spielt am Zeiger. Nach Ein- oder Ausschalten der Box wirkt er wie ein frisches Auflegen |
| **Lernmodus wartet still (3.10, H, 07.11.)** | Im Lernmodus startet ein aufgelegter Tobie (bekannt oder unbekannt) nichts, es kommt nur der Lernton. Die Zuordnung startet das Ziel sofort. Lehnt HA ab oder kommt 10 s keine Antwort: wie ein normales Auflegen (bekannt → sein Ziel, unbekannt → Überraschung mit Ton). Abheben beendet das Warten. Lautstärke wirkt, Hauptknopf, Vor und Zurück bewirken nichts. Nachbesserung nach Review (07.11.): Nur ein **anderes** Ziel für diesen Tobie beendet das Warten (eine fremde oder unveränderte Konfiguration nicht); nach „abgelehnt“ wird ein unbekannter Tobie erneut gemeldet; nach der Frist löst eine Aktionskarte ihre Aktion aus; dauert die Rückfrage von HA beim Überschreiben länger als 10 s, spielt ein bekannter Tobie zuerst sein altes Ziel und wechselt mit der Zuordnung (gewollt, Tobias kann es ändern); HA schickt erst die Konfiguration, dann das `ack`. Details: `docs/designs/box-software.md` (Entscheidung H) und `docs/protocol/core-interface.md` (9.8) |
| **Kleiner Rest gilt als fertig gehört (3.11, I, 09.11.)** | Fehlen beim Fortsetzen am gespeicherten Zeiger bis zum Ende der ganzen Folge weniger als 15 s, gilt die Folge als fertig gehört: Folgen-Tobie von vorn, Serien-Tobie nächste Folge von vorn (nach der letzten Folge 1). Nicht bei Folgen unter 60 s oder unbekannter Dauer. Zeiger-Speichern, Pause nach jeder Folge (A), Dienst-Neustart (G) und Lernmodus (H) bleiben |
| **Lesezeichen je Tobie mit Ablauf (3.15, N, 09.11.)** | Jeder Zeiger behält seine Stelle. Länger als `lesezeichen_tage` (Vorgabe 14, `0` = nie, einstellbar in HA) nicht benutzt: beim Fortsetzen beginnt dieselbe Folge von vorn (Serie bleibt in der Folge, Folgen-Tobie dieselbe Folge). Nur bei sicherer Uhr, nur mit Zeitstempel (`benutzt_am`, optional; ohne Stempel nie), vor der Restregel, an allen Wegen des Fortsetzens. Protokoll `lesezeichen_abgelaufen` mit `alter_tage`. Feld additiv in `config.json`, im Vertrag W reserviert, Bedienung in Stufe 4 |
| **Töne folgen der Lautstärke (3.12, J, 09.11.)** | Ein Ton spielt mit der aktuellen Lautstärke der Sitzung nach allen Grenzen, mindestens 10, auf derselben Kennlinie wie das Hörspiel (Mac: Software-Mixer von MPD, Pi: ALSA-softvol; in der Konfiguration). Hinweiston leiser, nie über der Lautstärke. Töne und gesprochene Testmedien bei −18 LUFS wie die Hörspiele (rsgain), Testmedien mit ReplayGain-Tags. Am Pi: zweites softvol-Gerät mit gleichem max_dB für die Töne |
| **Leser verwirft schlechte Antworten, Wechsel braucht 3 Lesungen (K, 09.11.)** | Befund am Gerät: Ein Tonie am Rand der Lesefläche wurde mit falschem letztem Byte der Kennung gemeldet (`...7e0e` statt `...7e42`), der gleiche falsche Wert in zwei Zyklen nacheinander. Ursache: Die PN5180-Bibliothek wertet bei der Kennungsabfrage weder die Fehlerbits in `RX_STATUS` noch die Länge aus. Behebung (Firmware): eigene Kennungsabfrage mit Prüfung von Fehlerbits, Länge und CRC, eigener Puffer; schlechte Antwort = `fehler(bad_response)`. Entpreller: Wechsel bei liegendem Tobie nach `CHANGE_CONFIRM_READS` = 3 gleichen Lesungen; Auflegen aus leerem Zustand bleibt bei 2 (Zeitbudget 1 s). Protokollzeilen und Version unverändert. Details: `docs/protocol/reader-v1.md` (Abschnitt 9, 10) |
| **Nie zwei Sachen gleichzeitig (3.13, L, 09.11.)** | Töne laufen einzeln über eine Spur und nie neben dem Hörspiel. Ton und Wiedergabestart in einer Ausgabe: erst der Ton bis zum Ende, dann das Hörspiel. Ein Ton während des Hörspiels hält es kurz an und setzt es an derselben Stelle fort (kein Zeiger, kein Rücksprung). Abheben oder Pause im Ton verwirft den wartenden Start, der Ton läuft zu Ende. Zeitlimit 10 s je Ton. Normales Auflegen ohne Ton ohne Verzug |
| **Einsortieren nach Metadaten (3.14, M, 09.11.)** | Tobias legt Ordner in den Eingang `tobibox/eingang/` (auch der Upload der Seite). HA liest die Tags und sortiert vollautomatisch ein: Album = Folge (mehrere Dateien: Folgen-Ordner), Serie aus Serien-Tag, sonst Album-Interpret; Alben derselben Serie werden zusammengeführt; Folgen nach Nummer, sonst Datum, sonst Eingangsreihenfolge; Tracks nach Disc und Track, sonst Dateiname. Fehlende Tags: Ordner- und Dateinamen, „bitte prüfen“. Korrigieren auf der Seite (Serie wechseln, Namen, Reihenfolge, Serien zusammenführen). Kopierschutz und Defekte bleiben im Eingang, Doppelte (Prüfsumme) in den Papierkorb, gleicher Name mit anderem Inhalt bekommt ein Suffix. Medienstruktur der Boxen unverändert; `eingang/`, `_upload/`, `_papierkorb/` nicht im Sync. Regeln testbar in `ha-websocket-v1.md`, Abschnitt 11 |
| **Seite nur für Administratoren (3.14)** | `panel_custom` mit `require_admin=True`; die Befehle prüfen unabhängig davon |
| **„Bestätigen“ (3.14)** | heißt zuordnen; das `ack` geht automatisch an die Box |
| **Umbenennen (3.14)** | ändert nur Anzeigenamen von Serie und Folge (aus den Tags vorbelegt); Dateinamen bleiben, Zeiger gehen nie verloren |
| **Serie löschen, Löschen mit Zuordnung (3.14)** | Serie über den Papierkorb mit Rückfrage (Befehl `serie/delete`). Zeigen Tobies auf eine Folge oder Serie: Rückfrage mit Anzahl und Namen, danach Papierkorb; die Zuordnung bleibt, die Box spielt bis dahin die Überraschung |
| **Upload-Grenze (3.14)** | zunächst 500 MiB, einstellbar. Die Abnahme misst am Handy über Nabu Casa mit 20, 150 und 500 MiB |
| **Doppelte, Kopierschutz im Eingang (3.14)** | Gleicher Inhalt (Prüfsumme): erkannt und verworfen mit Hinweis; gleicher Name, anderer Inhalt: automatisches Suffix; kopiergeschützt oder defekt: bleibt im Eingang mit Warnung |
| **Tobie-Namen (3.14)** | optionales Feld `name` je Zuordnung (`data-model.md`, `mqtt-v1.md`, rückwärtskompatibel); die Box ignoriert es |
| **Rückfrage im Lernmodus, zweiter Lernmodus, Überraschungs-Serie (3.14)** | Frist 180 s (mindestens 60 s ab Meldung), ohne offene Seite eine HA-Benachrichtigung; zweiter Lernmodus: `lernmodus_laeuft`, erst abbrechen; Überraschungs-Serie von der Seite anlegbar, als Ziel einer Zuordnung verboten |
| **Papierkorb-Metadaten, Listen, Box-Meldungen, Leise-Zeiten (3.14)** | Ordner `_papierkorb/<id>/` mit `meta.json`; `limit`/`offset` schon in v1; die letzten 20 Box-Meldungen je Box im HA-Speicher; Leise-Zeiten bleiben in Stufe 4 |
| **Schutz der Konfiguration (3.14, W-01/W-02/W-06)** | Ist der HA-Speicher leer oder der Export neuer, veröffentlicht die Integration nichts, bis Tobias entscheidet (aus dem Export holen oder neu ausrollen); erst veröffentlichen, dann exportieren; Boxen mit neuerem Stand (`voraus`) werden gemeldet, die Revision wird nie von selbst erhöht |
| **Feste Versionen (3.14)** | Home Assistant **2026.11.x** (Patch-Version beim Start von AP 3.1), Mosquitto-Add-on **7.1.3**, NAS **QNAP TS-464eU-8G** (Celeron N5095, amd64) |
| **Ladestation: Form (3.18, D1–D6)** | Zwei Einzelsockel, je Sockel ein USB-C-Netzteil. Kinder docken selbst und blind an, in jeder der vier Drehlagen. Gefederte Pins im Sockel, flache Kontaktscheibe in der Box (Plus Mitte, Masse Ring). Keine LED am Sockel. Details: `docs/egm/ladestation/concepts_brief.md` |
| **Ladestation: Kurzschlussschutz (3.18, R1)** | Eigene Sockel-Platine mit eFuse (Stromgrenze ~2,7 A, Übertemperatur, Softstart), vom Hersteller bestückt, Pins direkt auf der Platine. Zwei Reeds in Reihe an gegenüberliegenden Ecken. Ersetzt die fertigen Module (D7) |
| **Ladestation: Kontakte (3.18, R2)** | Kontaktscheibe als Leiterplatte mit Hartgold, Zyklentest |
| **Ladestation: Netzteile (3.18, R3)** | Zwei neue Markennetzteile USB-C 5 V/3 A, CE, Schutzklasse II, C-auf-C-Kabel. Kurzschlusstest mit genau diesen |
| **Ladestation billiger (3.18, R5/R6, 09.11.)** | Feste Einsteckrichtung mit fertigen Magnet-Pogo-Steckern, 2 Magnete in der Box. Fertige Module (Pololu #2810, PTC) statt eFuse-Platine, zwei Reeds in Reihe bleiben. Restrisiko „zwei Fremdmagnete plus Metallteil“ bewusst akzeptiert. Ersetzt D2, R1, R2. Qi verworfen (Wärme am Akku, Aufwachen; Berichte in `research_qi.md`) |
| **Ladestation: Andocken weckt kurz (3.18, R8, 10.11.)** | **Ersetzt Punkt 3 und PSP 5.6.5/8.2.4:** Andocken startet die Box. Sie zeigt mit Ton und LED-Ring einige Sekunden Laden und Ladestand, prüft den Sync und fährt ohne Wiedergabe zügig wieder herunter. Nachts kein Ton (Leise-Zeiten). Details im Box-Software-Design nachzuziehen |
| **Ladestation: Kontakte (3.18, R7, 10.11.)** | Magnet-Pogo-Stecker (R5) verworfen: Seine Magnete ziehen Münzen und Klammern auf die Pins (Review G1). Nächster Schritt: fertige Lösungen recherchieren (Erkennung über dritten Kontakt, versenkte Kontakte) |
| **Ladestation: USB-C-Stecker im Sockel (3.18, R9, 10.11.)** | Wie ein Handy-Dock: Stecker des Netzteils steht schwimmend gelagert in der Mulde, Box hat unten eine USB-C-Buchse (am #5398). Keine Elektronik, keine Reeds im Sockel, keine Magnete in der Box. Kontakte im Stecker geschützt (Münze, Löffel). Risiko Hebeln durch Kinder: Druckmuster und Hebeltest entscheiden, Rückfall versenkte Federkontakte. Ersetzt R5/R6. Design: `docs/egm/ladestation/design_draft.md` Rev. 4 |
| **Eine USB-C-Buchse, im Boden (3.18, R10, 10.11.)** | Die Box hat nur noch eine USB-C-Buchse, unten. Sie dient für den Sockel und unterwegs (gewinkeltes Kabel in einer Kabelrinne im Boden). **Ersetzt Punkt 7, PSP 3.2.5, 3.6 und 4.2.7:** Pololu #5398, seitliche Buchse und TPU-Lasche entfallen. Stückliste wird nach Annahme der Rev. 4 neu gerechnet |
| **Start am Lader, Software (3.18, S1–S11, 10.11.)** | Jeder Start mit Strom gilt als Start am Lader. Rückmeldung (Ton, Ring; nachts ohne Ton, gedimmt; bei spielendem Hörspiel nur Ring), Sync prüfen (auch über Hotspot, auch beim Andocken der laufenden Box), danach 120 s Kurz-Zähler; Tobie, Hauptknopf oder HA-Befehl halten wach. Liegender Tobie spielt wie bisher. Update aus HA wird vorgemerkt und beim nächsten Andocken geholt (Vertragsänderung nötig). Kein Taster für Sockel/Kabel. Frühstart-Ring erst nach Messung. Details: `docs/egm/ladestation/software_folgen.md`, Abschnitt 10 |
| **Ladestation: Tests (3.18, R4)** | Tobias testet allein, mit den verschärften Vorgaben aus dem Review. Kein Kindertest vor der Abnahme |
| **Ein- und Ausschalten (3.19, R1–R11, 10.11.)** | Spielt / Bereit / Aus. Am Strom immer bereit, ohne Strom 10 min (ab letztem Hören oder Abnehmen), dann aus. Neu aufgelegter Tobie oder Hauptknopf weckt; liegender Tobie weckt nie. Ring-Weiche: ESP32 zeigt beim Wecken das Lauflicht (tags hell, nachts gedimmt), dann der Pi. Magnetsensor für Tonies, `STROM_IN` Pflicht, Lader-Ton, früher Start-Ton (unter „leiser“ leise). LPCD nur im Zustand Aus. Löten an der SuperMini erlaubt. Details: `docs/egm/ein-aus/resolve.md` |
| **Ohne Tobie startet nichts (3.20, Entscheidung Q, 10.11.)** | Hauptknopf kurz, Vor und Zurück starten ohne aufliegenden Tobie keine Wiedergabe, nur Hinweiston (unter „stumm“ nichts). Abheben pausiert wie bisher |
| **Gute-Nacht-Durchsage (3.20, Entscheidung R, 10.11.)** | Beim Auflegen der Gute-Nacht-Karte Durchsage „Gute Nacht! …“ (Ton `gute_nacht`); unter „leiser“ leise, unter „stumm“ keine |
| **Hinweiston ohne Sprache (3.20, Entscheidung T, 10.11.)** | `hinweis` ist auch in der Sprachfassung ein kurzer, leiser Klang statt „Hinweis.“ |
| **Ring unter „stumm“ (3.20, Entscheidung U, 10.11.)** | Ganz dunkel rot, nach 5 s aus; ersetzt „Stumm dimmt auf ×0,4“ |
| **Ring-Zustände festgelegt (3.20, Entscheidung V, 10.11.)** | Pause bernstein, nach 10 s aus; Lernmodus blau atmend; Gute Nacht warm-oranges Glimmen; Leser unterbrochen rot langsam blinkend; unbekannter Tobie magenta 1 s. Ersetzt den Vorschlag aus 3.16 |
| **Ring: Akku leer und Leser-Fehler (3.20, Ergänzung V, 11.11.)** | Akku fast leer rot pulsierend (weich, ca. 1,5 s) statt schnell blinkend; Leser unterbrochen gelb, langsam blinkend. Rot heißt nur noch „Akku leer“ und „stumm“ |
| **Töne im Echtbetrieb (3.20, 10.11.)** | Die gesprochenen Töne bleiben für Tests. Für den Echtbetrieb ersetzt Tobias alle Töne durch eigene MP3s; die Liste `docs/betrieb/toene-liste.md` füllt er **vor dem Abschluss**, dann bauen wir einen Weg für eigene Töne ein (Ordner, Angleichen auf −18 LUFS, Umschalter) |
| **Ladestand beim Laden (3.20, Entscheidung X, 11.11.)** | Liegt Strom am Eingang und ist der Akku nicht voll, zeigt der Ring dauerhaft den Füllstand (blau), wenn sonst nichts angezeigt wird; tags 5 %, in Leise-Zeiten kleinste Stufe (3 %). Ist der Akku voll, geht er aus. Spielen, Pause, Lernmodus usw. haben Vorrang |
| **Ladestand: Anstecken und Übergänge (3.20, Ergänzung X, 11.11.)** | Anstecken: zweimal schnell und etwas heller blau pulsieren (kein hartes Blinken), dann weich in langsames, dunkleres Pulsieren des Füllstands. Voll: langsam ausblenden (~2 s). Laden beginnt wieder: langsam einblenden, dann pulsierend. Nachts ruhig auf kleinster Stufe |
| **Weiche Übergänge am Ring (3.20, 11.11.)** | Jeder Wechsel zwischen Ring-Zuständen und Farben wird überblendet (ca. 0,5 s), auch an → aus und aus → an. Die Blink-Muster selbst bleiben |
| **Mac-Abnahme Stufe 3a, 4 und Ein/Aus Schritt 1 (11.11.)** | Mit echtem Home Assistant 2026.11.1, Mosquitto-Add-on 7.1.3 und NAS-Freigabe `tobibox` (in HA unter `/media/tobibox`) durchgespielt: Zuordnung über HA, Gute Nacht, Leise-Zeiten, Tasten, Drehregler, Kopfhörer, Lesezeichen-Ablauf, Netz und Akku, Herunterfahren, Leerlauf, Lernmodus, früher Start-Ton, Andocken, zwei Strom-Quellen. Daraus Entscheidungen Q bis Z und Ring-Ergänzungen. **Abgenommen.** Offen am Mac: Sync (rsync am QNAP noch nicht eingerichtet). Offen am Pi: Zeitmessung, PiSugar-Taste, Kopfhörer-Pin, Herunterfahren, Zeitserver, Akku-Schwellen gegen die echte Kurve, Ring-Helligkeit am echten Ring |
| **Sync über den rsync-Server des QNAP (11.11., Tobias)** | Statt eigenem rsync-Dienst mit Konto je Box und Nur-Lesen-Modul nutzt die Box den eingebauten Rsync-Server des QNAP (HBS 3) mit **einem gemeinsamen Konto**; Modul = Freigabe `tobibox`, Unterordner `medien`. **Bewusst in Kauf genommen:** Das Konto kann per rsync alle Freigaben lesen und schreiben; eine verlorene Box ist damit ein Schlüssel zum NAS. Ausgleich: nur im Heimnetz bzw. über Tailscale erreichbar, Passwort nur auf den Boxen (Rechte 600), bei Verlust Passwort sofort am QNAP ändern. Rückweg: rsync-Container mit Nur-Lesen-Modul (`deploy/nas/rsyncd.example.conf`). Weicht ab von `docs/betrieb/tailscale-nas.md` Abschnitt 4 |
| **Hardware-Prüfung (3.21, HW1–HW9, 11.11.)** | Ring beim Hören nach 10 s schwach; Träger-Platine bestückt bestellt; Magnet im Deckel, kein Hall-Schalter; Sockel nur gerades Abheben; Einschalten ein Druck; Ladegrenze 80 %; Wächter-Abschaltung bei ~3,2 V; Start durch Strom ohne Abspielen; Stereo-Kopfhörer. Details `docs/egm/hardware-pruefung/resolve.md` |
| **Tailscale und Sync am Mac (12.11.)** | Tailnet mit Mac, QNAP (`bigchonkanas`) und HA (`homeassistant`, Add-on); Schlüsselablauf für QNAP und HA aus; ACL vorerst Vorgabe (Box-Regeln mit `tag:box` folgen mit den Boxen). Mac-Box über Tailscale: MQTT an `homeassistant`, Sync per QNAP-rsync (`modul = tobibox`, `pfad = medien`) in einen eigenen Medienordner außerhalb des Repos; erster Sync 33 Dateien, `_upload` und `.DS_Store` nicht mitgekommen, neue Serie spielt. **Abgenommen**, auch über den Handy-Hotspot (12.11.) |
| **Automatischer Sync bei neuen Medien (12.11.)** | Zeigt eine neue Zuordnung aus HA auf Medien, die die Box nicht hat, startet sie sofort einen Sync (`konfig_neu`); ein aufgelegter Tobie mit fehlendem Ziel ebenso (`ziel_fehlt`, höchstens alle 60 s). Regeln wie jeder Sync. Am Mac abgenommen: Upload in HA → Zuordnung → Sync von selbst → Titel spielt. Die Simulation merkt sich Strom, Akku und Netz über Neustarts. Offen: HA schickt nach dem Einsortieren neuer Medien auch ohne neue Zuordnung ein „Sync“ |
| **Stille vor jedem Ton (3.20, 11.11., Projektleitung)** | Vor jedem Ton ca. 0,15 s Stille, damit die Tonausgabe den Anfang nicht verschluckt (Mac-Abnahme: „S“ von „Strom“ fehlte) |
| **Ausblenden beim Ausschalten (3.20, Entscheidung Y, 11.11.)** | Hauptknopf lang: Läuft ein Hörspiel, wird es 2 s ausgeblendet, dann Zeiger speichern und herunterfahren. Nicht beim Leerlauf; beim Akku-Tiefstand seit Entscheidung Z ebenfalls 2 s. Die Simulation am Mac kehrt nach 10 s weiter still zurück (kein Aufwachen-Ton) |
| **Akku in zwei Stufen (3.20, Entscheidung Z, 11.11.)** | Bei 10 % (ohne Strom) einmal kurze Warnung „Mein Akku wird leer. Bitte bald laden.“ (neuer Ton `akku_warnung`, Regeln aller Töne), das Hörspiel läuft weiter, der Ring zeigt kurz Rot. Bei 5 %: Durchsage `akku_leer`, 2 s ausblenden, Stelle speichern, ausschalten (wie Y). Schwellen in `[strom]` einstellbar; am Pi messen |
| **Liegender Tobie beim Einschalten (3.20, 11.11., bestätigt; geändert 3.21)** | **Geändert 3.21 (HW8):** Startet die Box durch Strom (Sockel, Kabel, Auto), bleibt ein liegender Tobie still; nur beim Einschalten per Knopf spielt er sofort. Bisher: Bei **jedem** Einschalten (Knopf, Andocken, später Wecken) spielt ein liegender Tobie sofort (CUJ 20, S4), auch beim Andocken; unter „stumm“ nicht, unter „leiser“ leise. Klärt die offene Frage Q2 aus `docs/egm/start-am-lader/resolve_teil1.md` |
| **Mosquitto-ACL (3.14)** | In der `pattern`-Form müssen auch `tobibox/config` und `homeassistant/status` `pattern read` heißen (Test gegen Mosquitto 2.0.18); `mqtt-v1.md`, Abschnitt 7 korrigiert |
| **Leerlauf-Zähler (3.16, 09.11., AP 4.8)** | Bedienung an der Box (Hauptknopf kurz, Vor, Zurück, Drehregler, Kopfhörer) setzt den Leerlauf-Zähler neu. HA-Befehle (Sync, Update) setzen ihn nicht zurück. Wer an der Box spielt, will nicht, dass sie ausgeht. `core-interface.md`, Abschnitt 9 Punkt 9; Design „Strom / Leerlauf“ |
| **Start am Lader (3.16, 09.11., AP 4.8)** | Bricht der Start-Sync mit `netz_weg` oder `regel` ab, wiederholt `idle` ihn alle 10 min, höchstens 6-mal, solange die Box am Lader hängt; währenddessen keine Abschaltung. Ohne Lader, bei anderem Abbruch oder Erfolg gilt die 20-min-Regel. Fehlt `[sync]`: Grund `nicht_eingerichtet`, keine Wiederholung |
| **LED-Ring-Zustände (3.16, 09.11., AP 4.8)** | Vorschlag, Tobias entscheidet nach Ansicht in der Simulation: Lernmodus blau atmend, Gute Nacht warm-oranges Glimmen (nur bei Wiedergabe), Stumm dimmt auf ×0,4. Werte in `led.py` (benannte Konstanten), Plan 5.5.2 |
| **Konfiguration Tasten und Kopfhörer (3.16, 09.11., AP 4.8)** | `[kopfhoerer]` und `[tasten]` in `tobibox.toml`; `pin_haupt` ist optional (am Pi kommt der Hauptknopf über den PiSugar) |
| **O — Leerlauf zählt auch mit liegendem Tobie (3.17, 09.11., Tobias)** | Leerlauf heißt: 20 min lang wird nichts gespielt, egal ob ein Tobie liegt (Befund B5: Nach Gute Nacht oder „stumm“ blieb die Box sonst die ganze Nacht an). Ausnahmen Sync, Update, Lernmodus bleiben; Bedienung setzt den Zähler zurück. Beim Einschalten spielt ein liegender Tobie wie bisher sofort weiter (Entscheidung G). `core-interface.md`, Abschnitt 9 Punkt 9; Design „Entscheidung O“ |
| **P — Nicht lesbarer Kopfhörer-Kontakt (3.17, 09.11., Tobias)** | Ist der Kontakt nicht lesbar, gilt die Kopfhörer-Grenze (schützt die Ohren), bis er wieder lesbar ist, auch beim Start. HA bekommt `fehler` mit `code="kopfhoerer_unlesbar"`. Der Ausgang bleibt. `core-interface.md`, Abschnitt 9 Punkt 15; `mqtt-v1.md` 3.4 |
| **Herunterfahren nicht endgültig (3.17, 09.11., Projektleitung, B1)** | `power` prüft Rückgabecode und Frist (60 s) von `systemctl poweroff`; bei Fehler verlässt `idle` `herunterfahren`, zählt neu und meldet HA `herunterfahren_fehlgeschlagen`. Am Mac (Simulation) nur protokolliert, Rückkehr nach 10 s. Tiefstand: einmal der Ton `akku_leer` (B12), der Dienst wartet vor dem Poweroff bis zu 5 s darauf |
| **Hauptknopf am Pi (3.17, 09.11., Projektleitung, B2)** | Kein belegter Befehl des `pisugar-server` für Tastenereignisse: Abfrage hinter `[strom] taste_befehl` (Vorgabe aus, **am Pi prüfen**) oder `[tasten] pin_haupt`; ohne beides Warnung beim Start |
| **Hauptknopf über BTN und ESP32 (01.12., Tobias, Befund am Pi)** | Der PiSugar 3 Plus hat zwei Taster: BTN meldet `single`/`double`/`long` über den offenen TCP-Strom von `pisugar-server` (8423), kann aber nicht einschalten; Power meldet nichts, schaltet ein (kurz, dann lang) und lang hart aus. **Weg B:** Arcade-Hauptknopf parallel zu **BTN** (kurz = Play/Pause, lang = sauber herunterfahren); der ESP32 liest die BTN-Leitung als Weckquelle und drückt im Zustand Aus den Power-Taster (Ein/Aus Schritt 2). Power bleibt im Alltag unberührt, Soft-Poweroff bleibt aus. Verworfen: Weg A (Arcade über zwei Dioden an Power und BTN, Soft-Poweroff an). **Folgen:** Die Box abonniert den TCP-Strom statt `[strom] taste_befehl` abzufragen (Änderung an Konfiguration und Vertrag, noch nicht umgesetzt); am Breadboard die Spannung der BTN-Leitung bei PiSugar an und aus messen und den Power-Taster-Ausgang des ESP32 festlegen. Bis dahin Einschalten von Hand mit Power. **Umgesetzt (01.12., Sonnet, geprüft PL):** `power.taste_lauf` abonniert den TCP-Strom (Wiederverbindung 1 s bis 30 s), `[strom] taste_pisugar` (Vorgabe an bei `quelle = "pisugar"`), alte Schlüssel mit Warnung ignoriert; Vertrag `core-interface.md` 3.5, Design B2, `pisugar-wecker.md` 3a nachgezogen. Tests: 3458 bestanden, 3 fehlgeschlagen, die schon vorher scheiterten (`test_cuj07_ha` … `kennung_sobald_ha_erreichbar`, `test_reader_pty` … `haengt_und_kommt_nach_neustart_zurueck`, `test_fruehton` … `unsichere_uhr_kleinste_leiser_grenze_nie_stumm`), nicht Teil dieser Änderung. Am Pi zu prüfen mit P.1. |
| **Pi-Software: Reihenfolge und Startzeit (01.12., Tobias)** | AP P.1 (Pi-Installation, Sonnet) startet, sobald die Umstellung des Hauptknopfs auf das Abonnement geprüft und committet ist. Für die Prüfliste P.2 gilt beim Messpunkt „Start bis bereit“ **8,5 s ab 5 V am Pi, Rückfall 15 s** (`docs/timing.md`), nicht die ≤ 40 s aus dem Abschnitt „Pi-Probelauf“ in `docs/designs/box-software.md` (älter, vor Ein/Aus). Ausgabe im ersten Lauf über die Klinkenbuchse des Pi 3 A+, bis der MAX98357A am Breadboard hängt. **Dauerlauf (Tobias, 01.12.) als Messpunkt in P.2:** Akku voll laden, Hörspiel in Schleife ohne Netzteil, Akkustand und Spannung (`get battery`, `get battery_v`) jede Minute mit Zeit mitschreiben, bis die Box wegen Akku-Tiefstand herunterfährt; Ergebnis: echte Laufzeit beim Abspielen (Schätzung 8–9 h). Erster grober Wert ohne Ton: 72,3 % → 68,3 % in etwa 30 min (13:10–13:40, mit kurzem Laden dazwischen); der PiSugar 3 misst keinen Strom (`battery_i: 0`). **Befund (01.12.):** Nach `sudo poweroff` ging der PiSugar von selbst aus, ohne Druck auf Power. Vermutlich durch den Dienst `pisugar-poweroff`, den das Hersteller-Skript mitinstalliert; am Pi noch bestätigen (`systemctl status pisugar-poweroff`). Passt zu Z08 im Ein/Aus-Entwurf (Herunterfahren → Aus). |
| **AP P.1 gebaut (01.12., Sonnet, geprüft PL)** | `deploy/pi/install.sh` (idempotent, `--ausgabe klinke\|i2s`, Vorgabe Klinke), `tobiboxd.service` (`Type=notify`, nach `local-fs`, `sound.target`, MPD; kein `network-online`), MPD-Drop-in, `mpd.conf`, `asound.conf` (dmix + zwei softvol), Journal dauerhaft, udev-Regel für den Leser, `tobibox.pi.example.toml`, Anleitung `docs/betrieb/pi-installation.md`; 32 Tests in `test_deploy_configs.py` grün, Unit-Suite grün bis auf den bekannten Frühton-Test. **Festlegungen PL** zu den Abweichungen des Agents: venv unter `/opt/tobibox/venv` statt `pip --target` (passt zur Vorlage des Frühdienstes); zusätzlich `tobibox-audio.service` (legt die softvol-Regler beim Start an, sonst wäre der Frühton still) und `/etc/sudoers.d/tobibox` (nur `systemctl poweroff`, damit der Dienst herunterfahren darf); Zustand und Medien unter `/var/lib/tobibox` wie im Design; `buffer_before_play` nicht gesetzt (`docs/timing.md`). **Offen für P.2:** `max_dB` (Platzhalter −12 dB, am Pi mit Ohr festlegen), Kartenname bei I²S (Overlay `max98357a`), dmix und Latenz, ob MPD am Pi auf `network.target` wartet. **Erster Lauf am Pi (01.12.):** `install.sh` durch, `tobiboxd` „bereit“, RTC als Zeitquelle übernommen, keine Tastenwarnung; **Ton ging nicht**: dmix hängt bzw. scheitert (-22) an der Klinke (bcm2835), auch das eingebaute `dmix:CARD=Headphones`, während `hw` mit und ohne mmap spielt; `tobibox-audio` lief in den Timeout (44,1 kHz ohne `plug` in eine 48-kHz-Kette); MPD lief als root; dmix-Speicherreste von root blieben liegen. **Behoben (Sonnet, geprüft PL):** `plug` vor beiden softvol-Reglern; **Klinke ohne dmix** (Übergang, Gleichzeitigkeit über die 8 Unterkanäle der Karte am Pi zu prüfen), I²S mit dmix (`asound.ausgang-*.conf`); Init-Skript mit `timeout` und immer `exit 0`; MPD als `mpd:audio`; `install.sh` räumt verwaiste dmix-Reste auf. Ursache des dmix-Hängens an der Klinke unbelegt (eine Quelle: bash102/daily-panel PR 2). **Befund (01.12., geklärt):** Leerlauf-Abschaltung am echten Gerät bestätigt: Ohne Netzteil fuhr die Box genau 10 min nach dem Start (15:15:19 → 15:25:19) sauber herunter („The system will power off now!“), danach schaltete der PiSugar ab. Ein vermeintlich plötzliches Ausgehen um 15:52:43 war Tobias’ Aus- und Einschalten per Power (hart, deshalb endet das Protokoll abrupt). Das Protokoll des Laufs ab 15:15 wurde nicht gespeichert (dauerhaftes Journal griff erst ab dem nächsten Start); am Pi prüfen, dass es künftig über Neustarts erhalten bleibt. **Zweiter Lauf am Pi (01.12., ce61371):** `install.sh` durch, 3 dmix-Reste aufgeräumt, MPD als `mpd` (Debian-Unit ohne `User=`, `ProtectSystem=yes`), `tobibox-audio`, `mpd`, `tobiboxd` aktiv; **erster Ton am Pi:** Ansage „Tobibox ist bereit“ beim Start über die Klinke, `aplay -D tobi_ton` spielt, kein `kommando_fehler` mehr. **Hauptknopf am Pi geprüft:** BTN kurz ohne Tobie → Hinweiston; BTN lang → `idle herunterfahren grund=hauptknopf` → `sudo systemctl poweroff` → PiSugar aus. Protokoll bleibt über Neustarts erhalten. Zeit Einschalten bis Ansage „bereit“: **18 s** (gestoppt von Tobias, 01.12., ab Druck auf Power), über Ziel 8,5 s und Rückfall 15 s; Arbeitspaket „Startzeit straffen“ folgt nach der Aufteilung. **WLAN:** NetworkManager gab nach 4 gescheiterten Anmeldungen am Hotspot auf (`no-secrets`) und blieb minutenlang offline; am Pi `connection.autoconnect-retries 0` gesetzt (in `install.sh` aufgenommen: alle WLAN-Profile `autoconnect-retries 0`, dazu `[main] autoconnect-retries-default=0` in `/etc/NetworkManager/conf.d/tobibox.conf`, belegt für NetworkManager 1.42). Stromsparfunktion des WLAN bleibt bewusst an (Tobias, 01.12.: Verbrauch), Mehrverbrauch ohne sie bei Bedarf im Dauerlauf messen. Außerdem: Der iPhone-Hotspot ist für den Pi nur sichtbar, solange seine Einstellungsseite offen ist. |
| **Go Stufe 3a am Pi (01.12., Tobias)** | Pi jetzt an HA anbinden (Tailscale auf dem Pi, MQTT-Konto `box1`, `[mqtt]`/`[sync]`/`[netz]` in der Pi-Konfiguration, erster Sync). Der Pi-Probelauf ist **bewusst teilweise verschoben** (Go/No-Go-Regel im Design, Punkt 2): erledigt sind Start vom Akku, PiSugar, Hauptknopf, Leerlauf, Protokoll, Ton über die Klinke; der Rest von P.2 (Leser, I²S, Startzeit, Dauerlauf, Speicher, Stromausfall, Kappung) folgt am 02.12. Zugangsdaten trägt Tobias selbst auf dem Pi ein; das MQTT-Konto legt Tobias im Mosquitto-Add-on an. **Stand 01.12.:** Tailscale 1.104.7 auf dem Pi, angemeldet als `box1` mit `tag:box` (Tag in der Richtlinie neu angelegt, Besitzer `autogroup:owner`; Richtlinie sonst weiter „alle erreichen alles“, Absichern nach `deploy/tailscale/acl.example.json` später, sobald HA und NAS getaggt sind). Vom Pi erreichbar: MQTT bei HA (1883) und rsync am QNAP (873). Das MQTT-Konto `box1` gibt es schon (Mac-Box); Mac-Box und Pi nie gleichzeitig als `box1` betreiben. **Konfiguration (01.12.):** `[mqtt]` (`box1`, `homeassistant`, `passwort_datei`), `[sync]` (QNAP-rsync, `passwort_datei`), `[netz]` (`networkmanager`, Heim und Hotspot; Sync über Hotspot erlaubt, Tobias: Daten unbegrenzt), Wartungsmodus an; Passwörter nur in `/opt/tobibox/config/*.pw` (600, `tobibox`); Heim-WLAN als NetworkManager-Profil `heim`. Box bekommt die Konfiguration aus HA (`konfig_neu`). **Befund:** Erster Sync bricht mit `kein_platz` ab: Bibliothek braucht rund **94,7 GB**, die SD-Karte hat 59 GB (53 GB frei). Die ganze Bibliothek passt nicht auf die Box; **Tobias (01.12.): Auswahl je Box** statt größerer SD-Karte; EGM `docs/egm/auswahl-je-box/` gestartet, Brainstorm mit Entscheidungen S1–S8 im `concepts_brief.md` (vier Regeln mit „oder“: Tobie, Häkchen in HA, gemeinsame Altersgrenze, neu 30 Tage; beide Boxen gleich; Vorrang Tobie > Häkchen > Alter > Neu; Abwählen löscht, Lesezeichen und „Gehört“ bleiben). Nächster Schritt: Entwurf. Nebenbefund: `konfig_neu` löst mehrere Sync-Anfragen in 0,1 s aus (`laeuft_schon`, harmlos, Protokoll unruhig). |
| **Wartungsmodus (01.12., Tobias)** | Neue Einstellung `[strom] leerlauf_abschalten` (Vorgabe `true`). Mit `false` schaltet die Box im Leerlauf nie ab (zum Einrichten ohne Netzteil); Hauptknopf lang, Akku-Tiefstand und Akku-Warnung gelten weiter; beim Start eine WARNUNG im Protokoll. Vertrag `core-interface.md` Abschnitt 9 Punkt 9 um die Ausnahme ergänzt; HA sieht den Modus nicht (offen, bräuchte `mqtt-v1.md`). Umgesetzt (Sonnet, geprüft PL), Unit- und CUJ-Tests grün (3386 bestanden). |
| **Auswahl je Box: Design angenommen (01.12., Tobias)** | Anlass: Bibliothek 94,7 GB, SD-Karte 59 GB (`kein_platz`). EGM `docs/egm/auswahl-je-box/`: Brainstorm S1–S8, Entwurf Rev. 1, zwei Goldfische (Box 22, HA 20 Befunde), Resolve R1–R4 und O1–O7 (Tobias), Rev. 2, zweite Goldfisch-Prüfung der neuen Teile (14 Befunde, 2 blockierend: Platzprüfung gegen „erst löschen, dann holen“, Revisionszähler), Resolve Runde 3 (PL, dazu **O5 neu, Tobias:** beim Warten auf Löschbestätigung holt die Box Tobie-Ziele, die ohne Löschen passen), Rev. 3. **Design angenommen** `docs/designs/auswahl-je-box.md` (Rev. 3). Kern: HA rechnet eine gemeinsame Auswahl (Tobie > Häkchen > Alter > Neu 30 Tage), eigenes retained Thema `tobibox/auswahl` (Revision = Unix-Zeit), die Box rechnet mit echten Größen, holt per Filterdatei und löscht Abgewähltes; über 25 % je Lauf bzw. je 24 h nur nach Bestätigung durch einen Admin in HA. Bau: **AW1** Verträge (braucht Zustimmung Tobias), dann AW2 HA und AW3 Box parallel, AW4 Seite, AW5 Abnahme. Vor dem ersten Sync die Verteilung von `angelegt_am` am NAS prüfen (O3). Bis dahin synchronisiert der Pi nichts. **AW1 freigegeben (Tobias, 01.12., „Freigeben“):** Vertragsänderungen laut Design Abschnitt 7. AW2/AW3 gebaut, Code-Reviews (Runde 4) behoben (2e3224a). **Vier Vertragsklärungen aus Runde 4 freigegeben (Tobias, 02.12., „Ja“):** Felder von `var/auswahl.json` und Schreibbudget, Nr. 68 antwortet nach PUBACK, `SyncBedarf.ziel`, neues Feld `auswahl.gesperrt`. Eingetragen und gebaut 24c9e66. **AW4 Seite gebaut (02.12.):** Häkchen „Auf die Boxen“ (Serien-Seite), Filter „Auf den Boxen“/„Weggelassen“ mit Plakette (Bibliothek), Altersgrenze mit Vorschau, Summenzeile, Sperre, Hinweise und „Bestätigen“ (Geräte); Code-Review `review_code_seite.md` AS-1 bis AS-5, Entscheidungen `resolve.md` Runde 5, behoben; jsdom 990 grün (b6e11fe). **AW5 Abnahme begonnen (02.12.):** Plan `docs/egm/auswahl-je-box/abnahme_aw5.md`; HA eingespielt (a8b7658), Pi aktualisiert, Schritte 1–8 bestanden. **Vertragsänderung freigegeben (Tobias, 02.12., B7):** optionales Feld `sync.prozent` im Box-Status (`mqtt-v1.md` 3.3); Box-Zeile in HA mit „übernimmt die neue Auswahl“, „Sync läuft, N %“, „alles auf der Box“. Wunsch W1 „Spielen während des Syncs“ notiert. |
| **Ladeschutz für den Akku: Design angenommen (02.12., Tobias)** | Anlass: Die Boxen stehen am Lader dauernd bei 100 %. Die Ladegrenze des `pisugar-server` wirkt beim PiSugar 3 nicht; dafür hat die Firmware einen Ladeschutz (etwa 80 %, nur an/aus, nach Neustart aus). EGM `docs/egm/akku-grenze/`: Brainstorm L1–L6, Entwurf, zwei Goldfische (G1–G16, H1–H9), Resolve R1–R5. Messung an Box 1 (02.12., Ladeschutz von Hand an): Akku fällt am Strom von 100 % auf etwa 80 % (etwa 3,83 V) und hält dort mit schnellen, flachen Zyklen; der Pi zieht bei gesperrtem Laden aus dem Akku. **M2 bestanden (Tobias)**, eigene Grenze (Stufe S) entfällt. Design `docs/designs/akku-ladeschutz.md` Rev. 2.2: Box setzt den Schutz bei jedem Start und prüft ihn, je Box in HA An / 24 Stunden aus / Aus (Seite Geräte und `select`-Entität), „lädt“ nur bei wirklichem Laden sonst „am Strom“, Notregel unter 30 % am Strom. **Vertragsliste freigegeben (Tobias):** Thema `tobibox/<box>/vorgaben`, Status `ladeschutz`/`laedt`, Fehler `akku_faellt_am_strom`, WS-Befehl 69, Store `tobibox.vorgaben`, `var/vorgaben.json`, Mosquitto-Leserecht (Add-on-Neustart erst bei der Einführung mit eigenem Ja). Pakete LS0 (Verträge), LS1 (Box) und LS2 (Integration) parallel, LS3 (Seite), LS4 (Doku, Einführung, Abnahme mit M1 von unten und M3). Bau beginnt nach Absprache mit Tobias. |
| **LS0 Ladeschutz: Verträge geschrieben (02.12.)** | Freigabe Tobias („Ja, LS0 starten“). Vier Haiku-Agents, je Datei getrennt: `mqtt-v1.md` (Thema `tobibox/<box>/vorgaben` 3.10, Status `ladeschutz`/`laedt` 3.3, Fehler `akku_faellt_am_strom` 3.4, `ui/ladeschutz` 3.8, Discovery `select` durch die Integration 6.3, Rechte 7) mit `accesscontrollist.example` und `mqtt-konten.md`; `ha-websocket-v1.md` (Befehl 69 `tobibox/box/ladeschutz_setzen`, `ladeschutz_soll` in `boxen/list`, `boxen.geaendert`, Fähigkeit `ladeschutz`); `core-interface.md` (`ladeschutz.py`, `power`, `[strom] ladeschutz`, Konstanten, `AkkuWarnung`/`AkkuTiefstand` mit `notregel`) und `data-model.md` (`var/vorgaben.json`, Store `tobibox.vorgaben`, Ereignisprotokoll); `ha-oberflaeche.md` 5.1.1/5.1.2. Prüfung durch einen Sonnet-Agent (15 Befunde, keine kaputten Tabellen), 14 Festlegungen der PL eingearbeitet (u. a. Status `bis` immer da, Statusversand nach jeder Messung bei Änderung, Fehler `invalid_format` statt eigenem Code, Meldung je Auslösen der Notregel). **Tobias (02.12.):** zweite Regel für „lädt“: Schutz aus und Akku ≥ 97 % → „am Strom“ (R6). Nicht committet. Nächster Schritt: LS1 (Box) und LS2 (Integration) parallel. |
| **LS1 und LS2 Ladeschutz gebaut (02.12.)** | Freigabe Tobias („Ja, LS1 und LS2“). Zwei Sonnet-Agents parallel. **LS1 Box:** neu `ladeschutz.py` (Soll, `var/vorgaben.json`, Schätzung „lädt“ mit 77-/97-%-Regel, Notregel), `power.py` (Setzen/Prüfen mit Rückzug, Notbremse, Rückruf für den Status), `events.py`/`idle.py` (`notregel`), `config.py`, `ha.py`, `app.py`, Sim `--ladeschutz`; echter 10-s-Mitschrieb als Prüfdaten. **LS2 Integration:** neu `vorgaben.py` (Store, 24-h-Rückfall, Veröffentlichen mit Nachholen, `select`-Discovery, `ui/ladeschutz`), Befehl 69, `ladeschutz_soll`, Fähigkeit. Code-Review (Sonnet): kein hoher Befund; nachgearbeitet: Notbremse schaltet die Notregel ab (auch in Design und Vertrag), Rückzug endet erst nach 3 passenden Messungen, neues Soll umgeht den Rückzug, Stromzustand ohne Akkuwert, Meldung `akku_faellt_am_strom` geht nicht verloren, HA wiederholt gescheitertes Senden nach 30 s, Start wartet nicht auf den Broker. Tests: Box 3867 grün (47 übersprungen: Mosquitto, MPD, rsync fehlen am Mac), Integration 2704 grün (1 rot: ogg-Test, ffmpeg ohne libvorbis am Mac). Nicht committet. Offen: Broker-Tests mit Mosquitto vor der Abnahme; LS3 (Seite), LS4 (Doku, Einführung, Abnahme). |
| **LS3 Ladeschutz: Seite gebaut (02.12.)** | Freigabe Tobias („Ja, LS3 starten“). Sonnet: `texte.js` (`akkuArt`: „lädt“ nur bei `laedt = true`, „am Strom“ bei Strom und `false`/`null`, alte Box ohne `laedt` wie bisher), `seiten/geraete.js` und `seiten/box.js` (Zeile „Ladeschutz (lädt nur bis etwa 80 %)“ mit An · 24 Stunden aus · Aus, Befehl 69, „Aus bis heute/morgen …“, vier Hinweise, nur mit Fähigkeit `ladeschutz`). Bedienbar für alle angemeldeten Benutzer (Recht `alltag`, das Backend prüft). Start zeigt keinen Akku, dort nichts geändert. JS-Tests 1010 grün (17 neu, `ladeschutz.test.mjs`). Offen: Browserlauf (Playwright nicht eingerichtet), wird in LS4 am echten HA nachgeholt. Nicht committet. |
| **LS4 Ladeschutz: eingespielt und an Box 1 abgenommen (03.12.)** | Freigabe Tobias („Ja, committen und LS4“). Commit `94b450b`, eingespielt gemeinsam mit AW5 im Stand `49c1bd8` (02.12., ca. 22:40; HA über das HA-Terminal mit Sicherung und Neustart, Pi `git pull` und `install.sh`). Kein Schritt im Broker (Mosquitto ohne Zugriffsliste, AW5 B1). Abnahme Schritt für Schritt mit Tobias (`docs/egm/akku-grenze/abnahme_ls4.md`): Box läuft neu ohne Fehler, „24 Stunden aus“ / „An“ über die Seite und „Aus“ / „An“ über die Auswahl-Entität jeweils in 2 bis 5 s am PiSugar wirksam, Seite zeigt „Aus bis morgen, HH:MM Uhr“, „lädt“ und „am Strom“ wie geplant, Schutz bleibt über `sudo reboot` an (M3). Ablauf nach 24 h ausgelassen (Tobias, durch Tests abgedeckt). Keine Befunde. Betriebsdoku `docs/betrieb/pisugar-wecker.md` um den Abschnitt Ladeschutz ergänzt. Offen: M1 von unten (entladener Akku) und Box 2 (Schwelle prüfen), je eigener Termin. |
| **Temperatur im Gehäuse messen (02.12., Tobias)** | Anlass: großer AW5-Sync auf Akku in einer Tasche, 72 °C, Pi drosselte sich selbst (`throttled=0x80008`). Neuer Messpunkt in P.2 (`docs/betrieb/pi-probelauf.md` 5.2): **schlimmster Fall** im fertigen Gehäuse, Deckel zu, am Lader, großer Sync; Pi-Temperatur, `throttled` und Temperatur neben der Akkuzelle alle 5 min. Grenzen zum Beurteilen: LiPo beim Laden bis etwa 45 °C, PETG nicht weich. Entscheidet über Lüftungsschlitze, Kühlkörper (Stückliste) und Abstand Zelle–Pi. Idee für später: Box meldet die Temperatur an HA und schiebt den Sync bei Hitze auf. |
| **AW5 Auswahl je Box: abgenommen (04.12.)** | Abnahme Schritt für Schritt mit Tobias an Box 1 (`docs/egm/auswahl-je-box/abnahme_aw5.md`), Schritte 0 bis 12 bestanden, 02.12. bis 04.12. Unterwegs gebaut und eingespielt: B7/B3/B4/B6 (Nachpaket), B8 und B10 (Fortschritt, B10 mit Vertragssatz `mqtt-v1.md` 3.3, Tobias), B9 (neue Auswahl bricht das Holen nach 60 s Ruhe ab, Design 5.5 geändert, Tobias: „abbrechen lassen“), B11 (`emit_gebuendelt` gehärtet). Zuhause 73 Einträge, 32,4 GB in rund 83 min neu geholt (direkt, etwa 6 MB/s), Fortschritt gleichmäßig. Schritt 12: Lautstärke wieder Platzhalter (40/20/30), Wartungsmodus aus. **B14 behoben (04.12., Tobias: „Ja, mit Speicher“):** Start mit 3438 Dateien brauchte 85 s bis „bereit“ (Dauern jeder MP3 von der SD gelesen); neuer Dauer-Zwischenspeicher `var/dauern.json` (Vertrag `data-model.md`), Beenden während des Starts, MP3 kürzer lesen; am Pi Neustart 3,3 s, `tobibox status` 1,9 s (B13), Commit `e0f07d5`. **Offen:** B1 Zugriffsliste im Broker, B9 am echten System noch nicht gesehen, B11 Ursache, B12/B13 und B3–B6-Reste niedrig, Wünsche W1/W2. |
| **W1 Spielen während des Syncs: Resolve (04.12.)** | EGM `docs/egm/spielen-waehrend-sync/`: Brainstorm S1–S8 (Tobias), Entwurf Rev. 1, zwei Goldfisch-Reviews (G1–G14 Sync-Seite, K1–K22 Kern). Tobias: **K3** „Warten, sonst nächste Folge“ (Serie da, nur Lesezeichen-Folge fehlt: kein Überraschungs-Rückfall), **K14** „Erster Track reicht“ (Ordner-Folgen spielen ab dem ersten fertigen Track; Soll-Trackliste `var/teilfolgen.json`). Übrige Befunde PL (`resolve.md`). Entwurf Rev. 2. K9/K18/K7-Vorschläge von Tobias bestätigt („Ja, alle drei“). Zweiter Goldfisch-Blick (R2-1 bis R2-17, PL), Entwurf Rev. 3. **Angenommen mit Vertragsänderungen (Tobias, 04.12., „Ja, freigeben“)**, Design `docs/designs/spielen-waehrend-sync.md`; Bau W1-0 bis W1-4 |
| **W1 Spielen während des Syncs: gebaut (04.12.)** | W1-0 Verträge (25e27c9), W1-2 Kern (ff4ea1c), Ring `laedt` (652bf67), W1-1 Sync mit Ziel-Phase (e805aa4, 1f0be83), W1-3 `app`-Vermittlung und Teilladen der Bibliothek (e8946f1), Nacharbeit aus unabhängigem Review (03aa868). Volle Testreihe 4208 grün. HA unverändert (S8). **Nächster Schritt:** Abnahme W1-4 am Pi mit Tobias, Plan `docs/egm/spielen-waehrend-sync/abnahme_w1.md` (Test-Tobie auf fehlende Serie, zuhause und über den Hotspot messen). Offen bekannt: Wechsel A→B→A während eines laufenden Abbruchs gibt für A kurz einen Rückfall. |
| **Ohne Überraschung: Entwurf Rev. 3 (04.12.)** | Anlass: Abnahme W1-4, Befund B3 (neuer Tobie hört zuerst die Überraschung, nach dem Zuordnen plötzlich sein Hörspiel). Tobias: „Die Überraschung ganz wegnehmen, die ist verwirrend.“ EGM `docs/egm/ohne-ueberraschung/`: Fakten, Brainstorm, Entwurf Rev. 1, zwei Goldfische (OB1–OB16 Box, OH1–OH15 HA), Rev. 2, zweiter Goldfisch-Blick (R2-1 bis R2-16), Rev. 3. **Entscheidungen Tobias:** **Ü1** unbekannter Tobie: Ansage „Diesen Tobie kenne ich noch nicht.“, Meldung an HA, dann still; zugeordnet, während er liegt: wie neu aufgelegt. **Ü2** Warten, solange geholt wird (keine 2-Minuten-Grenze); geht Holen nicht: Ansage „Dieses Hörspiel ist noch nicht auf der Box.“, still, startet von selbst, wenn es kommt. **Ü3** Überraschungs-Serie wird nach dem Bau von Tobias in HA gelöscht. **Ü4** Ring im Stillsein blau pulsierend. **Ü5** gesperrter Tonie: „Diesen Tobie kann ich nicht lesen.“, keine Meldung. **Ü6** Selbststart auch unter „leiser“, nie unter „stumm“, im Lernmodus, nach Neustart oder Start durch Strom. **Ü7** Gute Nacht wie „leiser“. **PL:** P2 K3 bleibt (2 Minuten ab Wechsel der Art), P3 Hauptknopf wiederholt die Ansage und fragt neu an, P5 Warten auf Konfiguration und Bibliothek, P6 Zuordnung entfernt beim Spielen: spielt weiter, P7 Übergang (`typ ueberraschung` wie `normal`, Grund `immer` wie `tobie`; erst Boxen, dann HA), P8 `selbststart_erlaubt`, P9 Ton `fehlt` einmal je Auflegen, P10 Neustart-Schutz vor dem Warten auf Daten, Hörspiel wird geholt, gespielt erst auf Tastendruck. Vertragsänderungen laut Entwurf Abschnitt 7 (`ha-websocket-v1.md` nicht additiv). **Angenommen mit Vertragsänderungen (Tobias, 04.12., „Ja, freigeben“)**, Design `docs/designs/ohne-ueberraschung.md`; Bau Ü-0 (Verträge), Ü-1 (Box), Ü-2 (HA), Ü-3 (Abnahme mit dem Rest von W1-4). W1-4 ruht bis dahin für die Schritte zum Rückfall. **Ü-0 Verträge geschrieben (04.12.):** `core-interface.md`, `data-model.md`, `mqtt-v1.md`, `ha-websocket-v1.md` (nicht additiv), `reader-v1.md`, Designs W1 Rev. 4, Box-Software, Auswahl je Box, HA-Oberfläche; Prüfung `review_vertraege_ue0.md` eingearbeitet; Fundstellen für den Bau `docs/egm/ohne-ueberraschung/fundstellen.md` (455). **Ü-1 und Ü-2 gebaut (04./05.12., Tobias: „alle offenen Punkte bis morgen“):** Ü-2 HA (`998e244`): Auswahl ohne `immer`, `typ` nur `normal`, P7-Lesen der alten Serie, Statuszeile `still`, Seite; Code-Review `review_code_ha.md` (0 hoch, 0 mittel, 6 niedrig) behoben; Python 2730 grün (1 rot: ogg, Umgebung), jsdom 1017 grün. Ü-1 Box (`0c2eef4`): Sitzung mit Stillsein und allen Zeilen OÜ-A1 bis OÜ-S18, Neustart-Schutz vor dem Warten auf Daten, Ring `still`, Töne `gesperrt`/`fehlt`; Code-Review `review_code_box.md` (1 hoch: Neustart plus Lernmodus spielte ohne Tastendruck; 3 mittel; 6 niedrig) behoben; volle Reihe 4338 grün. Dazu B1 behoben (Starter `/usr/local/bin/tobibox` aus `install.sh`) und Betriebsdoku angepasst. Gesprochene Ansagen `unbekannt`/`gesperrt`/`fehlt` mit Piper (Thorsten) erzeugt (05.12., Download mit Ja von Tobias). Nächster Schritt: Abnahme Ü-3 mit Tobias, Plan `docs/egm/ohne-ueberraschung/abnahme_ue3.md` |
| **Ohne Überraschung und W1: Abnahme Ü-3 (07.12.)** | An Box 1 und im echten HA mit Tobias, `docs/egm/ohne-ueberraschung/abnahme_ue3.md`; schließt auch W1-4 ab. Gefunden und behoben: Ü3-B4 (Ziel wartet bis 10 s auf eine neuere Auswahl, `7665a48`), Ü3-B9 (von `idle` abgelehntes Ziel bleibt offen, Netz zurück startet mit Ziel-Phase, `43ff98d`), Ü3-B10 (Tobias, A: Ton `holen` beim Beginn des Holens, auch aus dem Stillsein, `9eddcdc`); Designs W1 Rev. 5 und Ohne Überraschung Rev. 3.2 (`9ff7ace`). Messungen: zuhause Hörspiel 3 bis 10 s nach Zuordnen oder Auflegen, Hotspot eine Datei 72 s. HA eingespielt (`af033ac`), Überraschungs-Serie von Tobias entfernt. Lautstärke bleibt bis zur echten Box laut (Tobias). Offen, niedrig: Ü3-B1, B2, B7, B11, B12; Idee Ü3-B8 (schneller Start bei einer Datei) entscheidet Tobias |
| **Schneller Start bei langen Einzeldateien: Design angenommen (07.12., Tobias)** | Idee Ü3-B8. Problem: lange Einzeldateien (89 Folgen ab etwa 8 min, bis 171 MB) spielen erst nach dem ganzen Holen; über den Hotspot (Relais etwa 0,75 MiB/s) dauerte eine Datei 72 s. EGM `docs/egm/schneller-start/`: Brainstorm (Tobias 1 bis 12: unterwegs und zuhause gleich oft, Ziel unter 30 s, kein Router, Kopien in HA erlaubt, ab etwa 20 MB, Kapitel sonst Pausen etwa alle 5 min, 128 kbit/s, „vor“ bei Abschnitten = nächste Folge außer bei nur einer Folge oder Folgen-Tobie), Fakten F1 bis F3, Entwurf Rev. 1, zwei Goldfische (BX1 bis BX18, HA1 bis HA15), Resolve (Tobias R1 bis R5, PL P1 bis P19), Rev. 2, dritter Goldfisch (R2-1 bis R2-18), Resolve (Tobias R6: Sperre je Box, es gibt nur eine Box; PL P20 bis P34), Rev. 3. **Angenommen (Tobias, 07.12., „Ja, annehmen“)**, Design `docs/designs/schneller-start.md`. Kern: HA baut je langer Folge `medien/<serie>/.box/<folge>/` mit Stücken (erstes etwa 2 min, dann etwa 5 min, `stuecke.json`), die Auswahl meldet `kopien`, die Box holt statt des Originals die Stücke und spielt ab dem ersten. **F4 gemessen (07.12.):** Hotspot 1,6 s je Aufruf, 0,70 MiB/s, Fall A 4,6 s, Fall B 9,5 s (nur rsync); zuhause 0,7 und 1,4 s; Budget hält (`fakten.md` F4). **Vertragsänderungen aus Abschnitt 7 freigegeben (Tobias, 07.12., „Ja, freigeben“).** **Gebaut (07.12.):** S0 Verträge, Fundstellen, `box/tools/testkopie.py` (`eca5733`, Vertragsprüfung `review_vertraege_s0.md`, P46 bis P54, `8b19f94`); S2 HA (`92c6033`, Code-Review `review_code_ha.md` CH-1 bis CH-11, P55 nur CBR kopieren, P56); S1 Box (`1d60754`, Code-Review `review_code_box.md` CB-1 bis CB-10). Tobias R7: Commits ab jetzt mit GitHub-noreply-Adresse. Nächster Schritt: Abnahme S3 an Box 1, Plan `docs/egm/schneller-start/abnahme_s3.md` Verträge und Testkopien-Skript, S1 Box und S2 HA, S3 Abnahme an Box 1 |
| **Schneller Start: Abnahme S3 begonnen, P57 (07.12., Tobias: „Sofort“)** | `docs/egm/schneller-start/abnahme_s3.md`. Schritte 1 bis 3 an Box 1 und im echten HA bestanden (Kopien entstehen, 9 Stücke für 40 min, Tags leer). Befund S3-B1: Keines der rund 1425 langen mp3-Originale trägt ReplayGain-Tags, weil der `rsgain`-Lauf (7.2, AP 3.9 in Stufe 3b) nie gebaut wurde; alle Kopien warteten auf Lautheit. **P57:** HA baut sofort ohne Tags (Kopie und Original spielen dann beide mit −6 dB), Design Rev. 3.2, gebaut und eingespielt (`fe52c95`). Tobias: 7.2 jetzt nachholen, EGM `docs/egm/lautheit/`. Weiter mit Schritt 4 |
| **Start mit Polster: Design angenommen (09.12., Tobias: „Ja, P0 und P1 starten“)** | Aus S3-B10 (Ordner-Folgen mit großem Track starten über den Hotspot zu langsam) und S3-B11 (Box startet nach dem ersten kurzen Track und wartet gleich wieder). EGM `docs/egm/start-polster/`: Brief (Tobias A und C, Q1 45 s Polster, Q2 nach langer Lücke wieder mit Polster, Q3 Box-Kopie auch für Ordner-Folgen, Q4 Grenze an PL, Q5 stille Frist 5 s), Messungen F1 und F1b (403 Ordner-Folgen mit einem Track ab 10 MB), Fakten, Entwurf Rev. 1, Goldfische Box (GB-1 bis GB-19) und HA (GH-1 bis GH-14), Resolve (Tobias T1 Ring „spielt“ in der stillen Frist, T2 „Vor“ sofort mit Ton, T3 Zeiger immer im Original; PL E1 Grenze 10 MB), Rev. 2. Design `docs/designs/start-polster.md`. **Vertragsänderungen aus Abschnitt 8 freigegeben.** Pakete: P0 Verträge, P1 Kern und App (stille Frist, Polster), Abnahme P1-A, Messung F3, P3 Box Ordner-Kopie, P2 HA Ordner-Kopie, P4 Abnahme. Gestartet: P0 und P1 |
| **Start mit Polster: Abnahme P1-A bestanden (09.12.)** | Box 1 über den Hotspot, `docs/egm/start-polster/abnahme_p1a.md`: Ring-Regel, Start mit Polster (17,8 s und 22,6 s), laute Lücke (Ton nach 5,1 s), stille Lücke (4,0 s ohne Ton), „Vor“ auf fehlenden Track (Ton sofort), Datei bis Neulesen 0,55 bis 1,91 s, halbe Folge ohne Netz startet sofort. Befunde: P1A-B2 (Lücke ohne Netz endet wie Folgenende, Lesezeichen auf Anfang, kein Weiterspielen nach Netz) und P1A-B3 (HA „kein Tobie auf“ bei liegendem Tobie) → neues EGM-Thema `docs/egm/luecke-ohne-netz/` (Tobias L1 bis L3). Weiter bei Start mit Polster: Messung F3, P3, P2, P4 |
| **Vorrang Software (09.12., Tobias)** | Erst die Software fertig machen; die Hardware (Breadboard, Ring, Taster, Gehäuse, Charge 2) bleibt im Backlog, bis softwareseitig alles passt. Genauer (Tobias): Hardware kommt erst dran, wenn alle offenen Software-Themen nur noch an der fehlenden Hardware hängen. Teile von Charge 1 sind fast alle da (Bestellliste, Lieferstand 09.12.). |
| **Lücke ohne Netz: Design angenommen (09.12., Tobias: „Gebe ich frei“)** | Aus P1A-B2 und P1A-B3. EGM `docs/egm/luecke-ohne-netz/`: Brief (L1 bis L3), Fakten, Entwurf Rev. 1, Goldfische Box (GB-1 bis GB-22) und HA (GH-1 bis GH-16), Resolve (Tobias F1 Ansage „Hier geht es gleich weiter.“, F2 Vor über fehlenden Track, F3 Ton holen, T1 30 min wach, T2 Vor an fehlender Folge wartet), Rev. 2. Design `docs/designs/luecke-ohne-netz.md`. **Vertragsänderungen aus Abschnitt 7 freigegeben.** Pakete: N0 Verträge, N1 HA (zuerst einspielen), N2 Box, N3 Abnahme |
| **Kopfhörer-Kontakt lesen (3.17, 09.11., Projektleitung, B4)** | gpiozero (`DigitalInputDevice`, Pull-up ausdrücklich, kein Prozess je Messung, unabhängig von libgpiod); Rückfall `gpioget --bias=pull-up` mit erkannter Version (1.x oder 2.x), dann höchstens 1 Messung je Sekunde |
| **Sim-Eingänge nur mit Quelle `sim` (3.17, 09.11., Projektleitung, B9)** | `sim time`, `key`, `headphones` usw. wirken nur, wenn die Quelle `sim` ist oder `[sim] erlauben = true` gilt (am Pi Vorgabe aus). Antwort `quelle_nicht_sim`, die Oberfläche graut den Knopf aus |
| **Systemuhr am Pi ohne `[netz]`/`[strom]` (3.17, 09.11., Projektleitung, B15)** | Gilt nur mit NTP-Synchronisierung als sicher (`timedatectl`, `/run/systemd/timesync/synchronized`); am Mac weiter sicher |
| **Update bis Stufe 3b (3.17, 09.11., Projektleitung, B16)** | `UpdateStarten` wird an HA mit `befehl_abgelehnt` (`detail` „Update kommt mit Stufe 3b.“) beantwortet statt still verworfen |
| **Simulations-Ring (3.17, 09.11., Projektleitung)** | In `gui/seite.html` zeigt der Ring die Farben normiert (volle Deckkraft); die echte Helligkeit steht als Zahl und im Helligkeitsbalken daneben. Der 25-%-Deckel der Box bleibt |
| **A17 als kleine Korrektur (3.22, 14.11., Projektleitung)** | A17 bestand nach R17-9 (Adressen schon getauscht) und AC4 (kein Notschalter) nur noch aus `require_admin=False` für `/tobibox` und den Tests; die Projektleitung hat das selbst gemacht statt über einen Agenten (Commit `4f27760`). Das Testpanel `/tobibox-test` bleibt nur für Administratoren. Abnahme A-1c am 14.11. angenommen |
| **Schnellerer Bau ab A6m (3.22, 14.11., Tobias: „Ja“)** | Pakete laufen parallel, wo sich die Dateien nicht überschneiden: Python-Teil von A-2 (A3b, A4c, A4d) neben A6m. Der Player (A8b, A8e, A7c) kommt danach in **einem** Auftrag, Markup und Stil aus `docs/egm/ha-ui/prototyp.html`. Der volle Prüflauf (pytest, jsdom, Browser) läuft einmal am Ende eines Bündels, nicht nach jedem Paket. Abnahmen A16-m und A16-2 werden zusammengelegt (A8m kommt vor diese gemeinsame Abnahme) |
| **Player gebaut (15.11.): A8b, A8e, A7c, A8m und AM1 bis AM3** | `frontend/player.js` neu. Cover-Flüge laufen als Klon in der obersten Ebene (`flipKlon`), navigierende Zeilen ohne Druckfarbe, Seitenwechsel blenden ab 0,6 statt 0. Prüfläufe grün (jsdom 695, Browser 69 Läufe). Nicht gebaut, weil A8d: Kapitelzeile, Kapitelblatt, Karte „Hörprobe wird vorbereitet“. **Offen:** (1) `serie/get` liefert die Hörstelle je Folge ohne `track`, deshalb ist der Fortschrittsbalken einer Ordner-Folge ungenau. Das ist ein Vertragspunkt, er geht in die nächste Resolve-Runde. (2) Die Browserprüfung toleriert abgebrochene Audio-Abrufe (`ERR_ABORTED`) in allen Läufen, nicht nur beim Neuladen. Ein doppeltes Laden fiele damit nicht auf. Später durch eine eigene Prüfung ersetzen (höchstens ein Abruf je neuer Signatur) |
| **AM4 bis AM7 gebaut (15.11.)** | AM4: `track` in der Hörstelle bei Ordner-Folgen, damit ist Punkt (1) oben erledigt. AM5: Die Zeilen der Bibliothek hatten eine zu große geschätzte Höhe (`contain-intrinsic-size`), dadurch landete der Rückflug 10 px zu tief. Behoben: Der Rückflug misst das Ziel erst, wenn es in drei Bildern hintereinander gleich steht, und führt das Ende der Bahn während des Flugs nach. AM6: Die Seite merkt sich die Herkunft mit einem Stapel und hält den Scrollstand 600 ms. AM7: Das kleine Cover dient als Platzhalter, das große wird schon beim Antippen geladen und blendet über. Neue Browserprüfung `ablauf_flug_ruhe`. **Offen:** (1) Alles ist nur in Chromium geprüft, WebKit ist auf dem Mac nicht installiert. Das Wischen zurück am iPhone prüft Tobias in der Abnahme. (2) Der Rückflug startet zwei bis drei Bilder (rund 50 ms) später als der Hinflug. (3) Das große Cover hat schon `Cache-Control: private, max-age=86400`, deshalb keine Änderung an Python |
| **Ring am Pi auf SPI0 (3.24, 11.12.)** | APA102-Ring über SPI0 (GPIO 10 MOSI, GPIO 11 SCLK), Pegelwandler SN74AHCT125N; `treiber = "spi"` (0131df6), an Box 1 bestätigt (B-063). Pinplan Teil 2 nachgezogen; RC522 gestrichen. Entfallen (R10, B-039): Pololu #5398, Pogo-Pins, Magnete 8×3, Reeds, Load-Switches. |

## Bewusst nicht enthalten

Mikrofon · Sync zwischen zwei Boxen · TV-Steuerung (eigenes Projekt) ·
Streaming-Dienste (in V3 ohnehin noch nicht vorhanden)
| **AM12 bis AM19 gebaut (15.11.)** | Aus der Abnahme A16-2 am iPhone: Tipp auf die geladene Folge öffnet den Player (AM13), Player-Cover im Flug mit Bild (AM14), Play/Pause verschiebt nichts (AM15), Kopfzeile und Hinweis weg (AM16), Erklärsätze nach Liste `docs/egm/ha-ui/erklaersaetze.md` (AM17), Speichern bei offener Tastatur (AM18), Wechsel in die Serienseite ohne Überblenden, mit Vorladen beim Antippen und Speicher von 20 Serien (AM19). Kapitel (AM12) kommen mit A-3, nur im Player. Prüfläufe grün (jsdom 709, Browser alles in Ordnung). **Am iPhone abgenommen (Tobias, 16.11.):** AM14, AM15, AM18, AM19. **Offen:** Vorladen holt auch beim Scrollen `serie/get`; beim zweiten Öffnen steht kurz der gemerkte Stand |
| **A16-2 Hören am iPhone (16.11.)** | Abgenommen von Tobias: Abspielen bei gesperrtem Handy über Dateiwechsel, Weiterhören am anderen Gerät (Handy → Mac), Spulen (±30 s und Regler), Folge wechseln (nächste, vorige, nach 5 s an den Anfang). HA-Protokoll am 16.11. 06:50 gelesen (es reicht nur bis zum Start von HA um 03:09): kein „Login attempt failed“, keine Meldung der Tobi Box außer einer. **Offen:** (1) später mit A-3 (Tobias, 16.11.): Bricht der Browser eine Audio-Anfrage über HTTPS ab (Spulen, Folgenwechsel), schreibt aiohttp aus `audio.py` `prepare` einen ERROR „Unhandled exception … `_set_app_protocol`“ (Fehler in asyncio `sendfile` über SSL). Wiedergabe nicht betroffen. **A16-m am Mac (16.11.):** Esc schließt das Blatt ohne Änderung, Pille im Umschalter „Raster | Liste“ gleitet. **Damit sind A16-m und A16-2 abgenommen.** **A16-m Schritt 3 wiederholt (16.11.):** Rückflug in die angetippte Kachel einer gescrollten Reihe (nicht in die doppelte bei „Zuletzt gehört“), Reihe bleibt gescrollt. **(PL) Wischen zurück:** In der HA-App öffnet der Wisch vom linken Rand die Seitenleiste von HA. Zurück geht es auf unserer Seite mit dem Pfeil oben links; keine eigene Wischgeste, nichts an HA geändert |
| **A-3 Teil 1 gebaut (16.11.): A3b3, A3c, A4c3, A8d** | Backend: Kapitel und Codecs aus einem `ffprobe`-Lauf (`kapitel.py`), Store `tobibox.medieninfo` mit `info_v` (Bestand wird einmal nachgemessen), Hörkopie (`hoerkopie.py`, Ordner `hoerkopien/` neben `medien/`, alle Grenzen als Konstanten in `const.py`), Zweig Kopie der Audio-Ansicht, Befehl 45. `audio.py`: Abbruch durch den Client endet still (Fund aus A16-2). Seite: Kapitel im Player (Zeile, Knopf, Blatt), Abschnitt „Kapitel“ nur beim Hörbuch aus einer Folge (AM12), Zeilen ganz antippbar (AM11, AM13), „Hörprobe wird vorbereitet“ in der Zeile unter dem Knopf (AM20), Technik-Zähler, „Hörkopie neu erzeugen“ (admin). Prüfläufe grün: pytest 1268 (nur der alte OGG-Fehler), jsdom 735, Browser alles in Ordnung. **(PL) Auslegungen des Backend-Agents, angenommen:** Zeitgrenze 5400 s nach Vertrag 14.10 (nicht 60 Min. aus dem Designtext); `-fs` mit 64 KiB Sockel; `hello.grenzen.hoerkopie_schlange` (`dateien`, `dateien_max`, `bytes`, `bytes_max`) als Zusatzfeld für Technik (nicht im Vertrag, beim nächsten Vertragsstand nachtragen); `audio/bereit` `fehlt` mit `grund: nicht_angelegt` bei `vorbereiten=false`; Kapitelliste erst ab 2 Kapiteln; Folge-Objekt bekommt `hoerkopie` (`zustand`, `grund`); Verschieben nimmt den Kopie-Zustand nicht mit. **Lehre für das Prüfskript:** Ein Fehler im Mock (`audio/bereit` mit `wird_vorbereitet` zählte die Signatur nicht) ließ den Schritt `player-fehler` scheitern; der Schritt setzt voraus, dass Signaturnummer = Zahl der Aufrufe. **Offen:** Teil 2 (A3e, A11c „Anders einsortieren“), Neustart und Abnahme A16-3, Messung der Kodierzeit auf HA-Hardware, Aufräumen der Kopien nur beim Start |
| **Kapiteltitel AM22 und AM23 (16.11.)** | A-3 Teil 1 in HA eingespielt (Sicherung `2026-11-16_1014.zip`), Bestand mit Kapiteln nachgemessen. Echte Titel waren oft unbrauchbar: AM22 (bereinigen beim Ausgeben, Store hält Rohtitel, `MEDIENINFO_VERSION` 3) eingespielt (Sicherung `2026-11-16_1408.zip`), danach etwa 25 Serien noch unschön (Intro als erstes Kapitel, „Track #02“, „Kapitel 01“). AM23 (Ausreißer, Nummernwörter, Nummer aus dem Titel) gebaut: pytest 1298 grün (bekannter OGG-Fehlschlag), jsdom 737. AM23 eingespielt (Sicherung `2026-11-16_1448.zip`), Titel in HA geprüft: Benjamin, Bibi, Spidey, Princess Adventure, Yakari, Hörbuch „1Trim“ jetzt sauber. Bewusst roh bleiben Folgen aus zwei Alben („Räuber Ratte / Superwurm - Track #01“, Conni, Zogg) und Folgen mit mehreren Geschichten (Gute-Nacht-Geschichten, Leo). Player mit Kapiteln im echten HA geprüft (mit Tobias' Zustimmung, Zippel): Zeile antippen startet ab Kapitel 3, Liste zeigt „gehört“/„läuft“, Player zeigt „Kapitel 2.2 & Kapitel 3.1 (3 von 42)“ ohne doppeltes „Kapitel“, Kapitelauswahl springt auf Kapitel 4 (9:58). Danach angehalten; die Hörstelle bei Zippel bleibt |
| **A-3 Teil 2 gebaut (16.11.): A3e, A11c „Anders einsortieren“** | Backend (Sonnet): Rückweg Medien → Eingang ist machbar ohne Vertragsänderung (`neu_einsortieren.py`): Das Einsortieren merkt sich ab jetzt je Protokollzeile einen `rueckweg` (Stand der Serie, Dateien und Größen, Art, Cover; nie in `eingang/list`); Dateien werden verschoben, nie kopiert; bei Fehler wird zurückgelegt, bei Abbruch bleibt schlimmstenfalls eine Folge doppelt; neu angelegte Serien gehen als leere Hülle in den Papierkorb; Prüfung 6 über `Hoerstellen.hat_gehoert` (nur ja/nein). Auslegungen: AM24 (PL). Seite (Sonnet): Knopf „Anders einsortieren …“ auf den Karten „bitte ansehen“ (an Stelle von „Das stimmt nicht“) und „fertig“ sowie im Serienmenü „Das stimmt nicht“; Blatt „Was ist das?“ ist das Hochladen-Blatt mit drei Wahlen (ohne „Sortier du“). Fehlertext aus Design 6.1. Hinweis: Einträge der letzten 24 h von vor dem Einspielen zeigen den Knopf, liefern aber `neu_einsortieren_nicht_moeglich` (kein Rückweg gemerkt). Tests: pytest 1345 (bekannter OGG-Fehlschlag), jsdom 762, voller Browserlauf alles in Ordnung |
| **A16-3 am Mac abgenommen (16.11.)** | Teil 2 eingespielt (Sicherung `2026-11-16_1633.zip`). Schritte mit Tobias: (1) Upload OGG Opus mit drei eingebetteten Kapiteln als Hörbuch: fertige Karte mit „Anders einsortieren …“; (2) sofort reinhören ohne Warten, Kapitelabschnitt mit drei Kapiteln, Sprung auf Kapitel 2, Player „(2 von 3)“; (3a) Anders einsortieren nach dem Anhören: Meldung `neu_einsortieren_nicht_moeglich`, drei Wahlen ohne „Sortier du“; (3b) frischer Upload, Anders einsortieren als Hörspiel: zurückgeholt, neu einsortiert, alte Serie im Papierkorb; (4) Hörprobe aus dem Bestand (WAV, 2:06): **15 s** bis zum ersten Ton, Seite ruhig; (5) Ordner-Folge (9 Tracks): Kapitelblatt, Sprung in die dritte Datei sofort; (6) Plausibilitätsfall (FLAC, 2 h Stille, 0,7 MB): keine Hörprobe, Satz aus 6.1, Hörkopie `fehler`/`unplausibel`; (7) Technik › Speicher und Netz › Bibliothek aufräumen: Zähler 0/20 · 0/50 GB, „Hörkopien neu erzeugen“ meldet 1 Folge. **Damit ist A16-3 abgenommen.** Befunde: AM25 (sofort einsortieren, Tobias), AM26, AM27, AM28 (PL); Nacharbeit als A-3n. Testdaten aufgeräumt (mit Tobias' Zustimmung): Zuordnung des Test-Tobies auf Test-Sehglo gelöst, Test-Karottenhase, Test-Party2, Test-Stille, Track-Test (Herkunft unklar) und Test-Sehglo im Papierkorb. Beobachtung: `konfig.export_ok` ist `false`, letzter Export 13.11. — prüfen |
| **A-3n Nacharbeit gebaut (16.11.): AM25 bis AM28** | Backend (Sonnet): „Anders einsortieren“ sortiert sofort ein (Eintrag in `upload_eintraege`, nur im Speicher; nach einem Neustart gilt die Ruhezeit wieder; zählt nicht als neuer Upload); ein zweites Anders-Einsortieren derselben Zeile ist danach wieder möglich (neue Zeile mit eigenem Rückweg). Führende Satzzeichen in Kapiteltiteln fallen weg; nebenbei `NameError` bei nur einem Titel behoben (trat praktisch nicht auf, Kapitellisten haben mindestens zwei). Seite (Sonnet): Hörbuch aus einer Datei ohne Kapitelzahl in Vorschau, Karte und „Daraus ist geworden“ (bei gemeldeten `tracks` > 1 bleibt die Zahl); Administratoren sehen in der Folgenzeile „Keine Hörprobe: …“ mit dem Grund. Tests: pytest 1347 (bekannter OGG-Fehlschlag), jsdom 764, voller Browserlauf (68 Läufe) alles in Ordnung. Lehre: Die Ablauf-Läufe schreiben erst nach etwa 7 Minuten eine Zeile; ein Stillstands-Wächter braucht mindestens 15 Minuten. Eingespielt (Sicherung `2026-11-16_2135.zip`), HA neu gestartet, keine Tobi-Box-Fehler; „.Titelsong“ heißt jetzt „Titelsong“. **Damit ist Stufe A-3 und der geplante Bau der HA-Oberfläche abgeschlossen.** Offen: Vertragsrevision (`hoerkopie_schlange`, AM24, AM25), AC6, AC8, AC10, AC11, ERR_ABORTED-Prüfung schärfen, EGM Online-Suche. (`konfig.export_ok = false` war ein Fehlalarm: Die Antwort kam direkt nach einer Änderung, während der Export im Hintergrund lief; kurz danach `export_ok = true`, geschrieben 16.11. 16:06 UTC.) |
| **A-Rest gebaut (16.11.): AC6, AC8, AC10, AC11, Vorladen, „ab 0:00“, ERR_ABORTED** | Backend (Sonnet): Zurückholen aus dem Papierkorb benennt den Eintrag erst in einen Arbeitsnamen `.zurueck-<id>` um, den `papierkorb/list` überspringt; Abbruch wird beim Listen/Start zurückgeführt (AC6). Seite (Sonnet): Namensvorschlag ohne alle Audio-Endungen (AC8), Punkt am Technik-Symbol 8 px (AC10), Eingangs-Karte ohne Audiodatei ohne Zahl (AC11), Vorladen nur bei Absicht (Zeiger ohne Bewegung, 80/100 ms), „ab …“ erst ab 5 s, Browser-Prüfung mit eigener Audio-Prüfung (`audio-doppelt`, `audio-abbruch`) statt pauschaler Duldung. Tests: pytest 1351 (bekannter OGG-Fehlschlag), jsdom 766, voller Browserlauf (68) alles in Ordnung. Noch nicht eingespielt (Python, Neustart nötig) |
| **B0 freigegeben (17.11.)** | Tobias gibt den Vertragsentwurf B0 frei: `mqtt-v1.md` (Ereignis `gespielt`, Befehl `gehoert_quittung`, Handshake über `status.gehoert_wartet`), `data-model.md` (`gehoert.json` auf der Box, `gehoert.sqlite` und Store `tobibox.favoriten` in HA), `ha-websocket-v1.md` (Befehle 50 bis 56, Fähigkeiten `gehoert` und `favoriten`, Zählregel Abschnitt 15, Reste aus A). Design Rev. 3.1 angenommen → `docs/designs/gehoert.md`. Nächste Schritte: B2a (Messung am iPhone mit gesperrtem Bildschirm, mit Tobias), dann B1 Box ‖ B2 HA-Speicher |
| **B2a gemessen (17.11.)** | HA-App am iPhone, gesperrter Bildschirm: Hörstelle lückenlos alle 10 s gespeichert (5 Minuten, Position 25 → 316 s). Safari nicht gemessen (wird nicht benutzt). Hinweis „nur ungefähr gezählt“ entfällt (PL). Nebenbefund: Das HA-Gerät hat am 17.11. um 03:03 von selbst neu gebootet (nicht durch uns; Ursache unbekannt), Tobi Box lief danach ohne Fehler. Box-Tests am Mac vor B1: 3344 bestanden, 2 Fehlschläge schon vorher (`test_cuj07_ha.py::test_box_offline_meldet_gesammelte_kennung_sobald_ha_erreichbar_ist`, `test_fruehton.py::test_unsichere_uhr_kleinste_leiser_grenze_nie_stumm`) |
| **B1 und B2 gebaut (17.11.)** | **B1 Box** (Sonnet): `gehoert.py` (rein) und `gehoert_puffer.py`, Anbindung in `app.py`, `ha.py`, `status.py`: Sitzungen aus der Wiedergabe, Puffer `gehoert.json` (500 Zeilen, offene Sitzung höchstens alle 2 min, synchron vor Herunterfahren/Dienstende, Nachholen gescheiterter Schreibvorgänge höchstens alle 60 s), Handshake über `status.gehoert_wartet`, Senden, Quittung über Sitzungs-UUIDs. **B2 HA** (Sonnet): `gehoert.py` (SQLite `gehoert.sqlite`, Aufnahme, Quittung erst nach COMMIT, Handshake, Zählregel je Gruppe, Technik-Zeilen, Obergrenzen gegen unsinnige Werte), `reinhoeren.py` (Sitzungen aus `hoerstelle/set` mit `spieler`/`spielt`, `dienst_ende` beim Herunterfahren von HA), `favoriten.py` (Store `tobibox.favoriten`), Mitschreiben beim Verschieben/Zusammenführen. Je ein unabhängiges Review (Sonnet), kein hoher Befund, mittlere und niedrige Befunde nachgearbeitet. Festlegungen PL zu den offenen Punkten der Agents: `docs/egm/stufe-b/resolve.md` „B1/B2“. Tests: Box 3411 (2 Fehlschläge wie vorher), HA 1522 (bekannt: OGG am Mac; `test_rechte_schutz` zählt 49 statt 56 Befehle, wird mit B3 grün). Noch nicht eingespielt: kommt zusammen mit B3 (Befehle 50–56, Fähigkeiten), damit HA keine Hördaten sammelt, die niemand sehen kann |
| **B3 gebaut (17.11.)** | HA (Sonnet): Befehle 50–56 (`gehoert_abfrage.py`, `gehoert_export.py` mit signiertem CSV-Pfad), Fähigkeiten `gehoert` (nur mit offener Datenbank) und `favoriten`, Felder `favorit`, `zuletzt_gehoert_am`, `akku_entitaet`, Sortierungen `zuletzt_gehoert`/`meist_gehoert`, Filter `favorit`, Ereignis-Themen; Reste aus A im Backend (`einsortierung/bestaetigen` setzt `pruefen` zurück, `eingang/list` mit Dateinamen und Gruppenzahl). Befehl 50 am Mac mit 30 000 Zeilen: Median 2–52 ms, höchstens 64 ms (Ziel 300 ms; echte HA folgt). pytest 1646 (nur OGG am Mac), jsdom 764/766: die 2 fehlenden verlangen den Seitentext für `wer_ungueltig` (seit B0 im Vertrag, kommt mit B4). Festlegungen PL zu den B3-OFFEN-Punkten: `resolve.md` „B3“. Review folgt. Nicht eingespielt |
| **B3-Review und B5 gebaut (17.11.)** | B3-Review (Sonnet): kein hoher Befund; nachgearbeitet (`8d1929a`): Export und Technik-Verlauf im Executor (Export 30 000 Zeilen ~260 ms, Loop höchstens 18 ms blockiert), Löschen „alle“/„Reinhören“ erfasst laufende Reinhör-Sitzungen, Favoriten-Grenze zählt nur sichtbare Sterne, Ereignis beim Umziehen von Sternen, Zwischenspeicher vor jeder Kurzform. So gelassen (PL): Export-Link 10 Minuten mehrfach abrufbar (HA-Standard, Vertrag). **B5** (Sonnet): Test-Box am Mac (`box/config/boxsim.example.toml`, Passwort nur aus Umgebungsvariable oder gitignorierter Datei, neu `[mqtt] passwort_umgebung`/`passwort_datei` in `config.py`), Szenario-Werkzeug `box/tools/gehoert_szenario.py` (simulierte Zeit über die echte `gehoert`-Logik, schreibt den Puffer `gehoert.json`, damit Handshake, Senden und Quittung echt laufen; Szenarien alltag, wiederholen, hoerbuch, neustart, strom_weg, offline, ueberlauf, uhr_nie_gut; `--serien` mit echten Serien und Dauern aus HA, Datei nur lokal), Anleitung `docs/betrieb/test-box-am-mac.md`. Probe mit 12 echten Serien, 40 Tage: 127 Sitzungen, 65 h. Box-Tests 3449 (2 wie vorher). Kein Mosquitto am Mac: Ende-zu-Ende gegen den echten Broker erst in B6 |
| **B4 gebaut (17.11.)** | Seite (Sonnet): Unterseite `#gehoert` („Wer hat was gehört?“ in Geräte; Auswahl Alle · Alle Boxen · je Box · je Person; Woche/Monat/Jahr/Alles; Rangliste Hörzeit · Mal · fertig mit Aufteilung nach Folgen; Säulen Hörzeit und Tageszeiten mit `role="img"` und Tabelle; „Was wird gezählt?“ ohne „Handy ungefähr“), Start-Reihen „Zuletzt auf den Boxen gehört“ und „Favoriten“, Sortierungen „Zuletzt gehört“/„Meist gehört“, Filter „Favoriten“, Stern an Serie und Folge, Player sendet `spieler`/`spielt`, Technik-Karten „Verlauf“ (Akku-Kurve aus der Langzeitstatistik) und „Hördaten“ (Tabelle sichern, Löschen zweistufig), Reste aus A (Eingangsliste mit Dateinamen und Gruppenzahl). Ohne Fähigkeit `gehoert`/`favoriten` bleibt alles wie bisher (Browser-Profil `alt`). Review (Sonnet) ohne hohen Befund, nachgearbeitet (Zeitraumwechsel ohne Mischanzeige, verworfene Hördaten als Summe der Zuwächse, Zeitzone der Akku-Achse u. a.). So gelassen (PL): leerer Zustand nur „Noch nichts gehört.“, „Alle Boxen“ ab einer Box, „Zu Favoriten“ als zweiter Menüpunkt, Tabelle bei „Alle“ mit Summe/Davon. Offen für B6: CSV-Download in der HA-App am iPhone. jsdom 842/842, voller Browserlauf (70 Läufe) alles in Ordnung |
| **Stufe B eingespielt (17.11.)** | Freigabe Tobias „Ja, einspielen“. Sicherung `2026-11-17_1220.zip`, Stand `92fe4a3`, HA neu gestartet: Integration läuft, `hello` meldet `favoriten` und `gehoert`, `gehoert.sqlite` angelegt, kein Fehler von Tobi Box im Protokoll. Hinweis zum Einspielen: rsync legt Hilfsdateien `.<name>.xxxx` an; für `__init__.py` heißt das `.__init__.py…`, was der Samba-Share als AppleDouble-Name (`._…`) ablehnt → diese Datei mit `cp` kopieren oder rsync mit `--inplace`. Weiter mit der Abnahme B6 |
| **B6 abgenommen (18.11.)** | Schritte mit Tobias: (1) Seite neu: Zeile „Wer hat was gehört?“ mit „Noch nichts gehört.“, Stern auf der Serienseite; (2) Reinhören am iPhone (HA-App), ein Lied ganz: eigene Zeile unter dem Benutzer, 172 s, 1 Mal, fertig; (3) Stern, Reihe „Favoriten“ auf Start, Filter „Favoriten“, „Meist gehört“ (Hinweis: „Zuletzt gehört“ zählt laut Vertrag nur Boxen, die Anleitung der PL war hier falsch, der Code richtig); (4) Mosquitto-Konto `boxsim` und Test-Box durch Tobias (Stolperstein: Passwort mit Zeilenumbruch in die Zwischenablage kopiert → „Not authorized“; neu mit `tr -d '\n'`); (5) Test-Box am Mac mit 40 Tagen Hördaten (12 echte Serien, 122 Sitzungen, 63 h): Handshake, Senden, Quittung in zwei Paketen (100 + 22), HA zeigt genau 63,0 h / 120 Mal / 59 fertig; Rangliste, Säulen, Auswahl „Wer?“, Aufteilung nach Folgen, Reihe „Zuletzt auf den Boxen gehört“ passen; (6) Technik-Karte „Verlauf“ passt, „Als Tabelle sichern“ in der HA-App am iPhone öffnet die CSV mit Teilen-Menü (B4-OFFEN 3 erledigt); (7) Daten der Test-Box gelöscht (Wort LÖSCHEN), danach 0 Einträge, nur das Reinhören bleibt; (8) Test-Box aus der Integration genommen. **Behalten (Tobias, 18.11.):** Mosquitto-Konto `boxsim` und lokal `box/config/boxsim.toml`/`boxsim.pw` (gitignoriert), damit die Test-Box bei späteren Änderungen an „Gehört“ in einer Minute wieder da ist. Nicht eigens geprüft: Reinhören am Mac (derselbe Weg wie am iPhone, durch Tests und Browserlauf abgedeckt). **Befunde:** BB1 (Tobias) Papierkorb leert sich nach 30 Tagen selbst; BB2 (PL) Karte „Papierkorb“ zeigt die neuesten 5 Einträge plus „Alle … zeigen“, Karte „Hördaten“ steht darüber. Beides kommt als kleines Paket, dafür wird der Vertragssatz „Nie endgültig“ (ha-websocket-v1, Papierkorb) angepasst. B7 (Box-Teile an echter Hardware) folgt, wenn die Boxen gebaut sind |
| **BB1/BB2 gebaut (18.11.)** | Sonnet: Papierkorb leert sich nach 30 Tagen (`PAPIERKORB_TAGE`, Tageslauf plus ein Lauf 120 s nach dem Start, `Medien.papierkorb_aufbewahrung`, nur vollständige Einträge mit lesbarem Datum, Ereignis und Protokollzeile nur bei Wirkung); Karte „Papierkorb“ zeigt die neuesten 5 Einträge mit „Alle n zeigen“/„Weniger zeigen“, „Hördaten“ steht darüber. Vertrag vorher angepasst (`b4c9ae8`). pytest 1662 (bekannt OGG), jsdom 843/843, Browser voll 71 Läufe mit 1 Befund `kapitel-blatt` (Player, user/dunkel/390), gezielt wiederholt ohne Befund (Zeitverhalten bei 4 parallelen Läufen, wie schon am 17.11.). Stand des echten Papierkorbs: 260 Einträge, 0,9 GB, ältester vom 13.11. → der erste Lauf löscht nichts, die ersten Einträge fallen ab 13.12. weg |
| **BB1/BB2 eingespielt (18.11.)** | Freigabe Tobias „Ja, verbunden“. Sicherung `2026-11-18_0957.zip`, Stand `c76b0cf` (rsync jetzt mit `--inplace`, kein Problem mehr mit `__init__.py`), HA neu gestartet, `hello` ok, kein Fehler von Tobi Box. Tobias hat die Karte geprüft: „Hördaten“ oben, Papierkorb mit 5 Einträgen und „Alle 260 zeigen“ |
| **EGM Online-Suche: Design angenommen (18.11.)** | Brief vom 14.11. gegen den Stand geprüft (Bibliothek 341 Einträge, 173 „bitte ansehen“, Art 259 geraten, Cover 233 aus Tags; Namen nach den Läufen vom 14.11. meist gut). Messung: Apple liefert bei Hörspiel-Alben weder Beschreibung noch Alter; die Tonie-Shopseite hat beides, aber nur für Tonies im Shop (577 deutsche Seiten). Regeln der Läufe vom 14.11. aus den Agent-Protokollen nachträglich beschrieben (Brief 7.5). **Tobias (O10–O16):** Rest-Lauf ja; sichere Treffer beim Upload gleich übernehmen; Art nur wo geraten; Tonie-Liste zweite Quelle; Treffer von Hand: alles, abwählbar; Zusammenführen/Verschieben nur Vorschlag; Beschreibung und Alter von der Tonie-Shopseite, wo vorhanden. Zwei Goldfische (50 Befunde, 12 hoch), **Resolve (Tobias, R1–R5):** Hinweis „Aus der Online-Suche übernommen“ für alle, Rücknahme nur Admin; höchstens 1 falscher in 50 sicheren Treffern je Feld, Trockenlauf **vor** der Vertragsfreigabe; Apples Hörbuch-Beschreibung auch für Hörspiele, wenn sicher; Beschreibung nur auf Tipp; Quellen heißen „Apple“ und „Tonies“. Rest (PL), Kurzprüfung Rev. 2 mit 14 Auflagen eingearbeitet. **Angenommen (Tobias):** `docs/designs/online-suche.md` (Rev. 2.1; Rev. 2.2 = Korrektur PL nach der Annahme: zurückgenommene Felder kommen im Lauf nicht automatisch wieder, `resolve.md` Runde 3), Entstehung `docs/egm/online-suche/`. Nächster Schritt: **OS1 Trockenlauf** (nur lesend, Stichproben an Tobias), dann **OS0** Vertragsfreigabe; kein Code vor OS0 |
| **OS1 Trockenlauf Online-Suche: abgenommen (18.11.)** | Messskript (Sonnet, im Scratchpad, nur lesend) über die echte Bibliothek (340 Einträge, 819 Folgen; 1 956 Apple-Anfragen, 129 Tonie-Shopseiten, 450 Aufrufe von Claude über `ai_task.claude_ai_task`). Stichproben Feld für Feld mit Tobias, Soll höchstens 1 falscher in 50. **Ergebnis:** Cover 1 von 29 falsch (Mulan, Realfilm), Regel bleibt (T3); Art, Beschreibung, Alter je 0 von 50; Nummer 2 von 50 falsch (Nummer aus fremder Reihe bei Einzeltiteln) → Regel strenger (T2); Folgentitel: Alben 50 von 50 richtig, aber Titelbildung strich Seriennamen → heutiger Wortlaut bleibt, nur „Folge N:“ (T1). **Name:** Regel 4.6 fiel durch (Sammelnamen „Disney“, Autoren als Künstler), auch Claude erreicht das Soll nicht (22 von 25 „sicheren“ richtig, „Die drei !!!“ → „Die drei ???“) → **Name nie automatisch, Claude liefert nur Vorschläge mit Grund** (R6, R7). Gegenprobe 23/23; `tonies.com` leitet nicht weiter; Lauf in HA etwa 3,5 Stunden statt 1 bis 2. Design Rev. 2.3 mit Anhang 4.A (`docs/designs/online-suche.md`), Entscheidungen `docs/egm/online-suche/resolve.md` Runde 4, Fixtures `homeassistant/tests/fixtures/online/`. Danach: vier PL-Punkte von Tobias bestätigt (Claude gleich eingeschaltet, nur bei neu einsortiert und `serie_aus_*`; `serie_aus_*` bleibt bis zur Bestätigung von Hand; kein Verschieben; Quelle „Claude“), T4 („Hörspiel“ im Apple-Titel ergibt Hörspiel), Fehler `woerter` („???“/„!!!“) behoben, Goldfisch OS0 (18 Befunde, `review_goldfisch_os0.md`, Resolve Runde 5) eingearbeitet → **Design Rev. 2.4**; Nachlauf Claude mit neuem Anweisungstext 63 von 110 richtig. Gemessener Regelstand `docs/egm/online-suche/os1_regeln.md`. **OS0 freigegeben (Tobias, 18.11., „Ja, freigeben“)** und übernommen: Vertrag W (Befehle 57–64, Fähigkeit `online_suche`, Thema `online`, 6 Fehlercodes, Wert `online` in `cover_quelle`/`art_quelle`) und `data-model.md` (`cover-online.jpg`, Store `tobibox.online`, `tonies.json`); Entwurf und Diffs in `docs/egm/online-suche/os0_entwurf/`. Nicht committet. Nächster Schritt: **OS2** (`online_quellen.py`, `online_abgleich.py` nach `os1_regeln.md`, `online_ki.py`; Tests nur mit Fixtures). |
| **OS2 gebaut (18.11.)** | Drei Module (Sonnet), noch von nichts aufgerufen: `online_quellen.py` (`hole` mit Host-Liste, eigenen Weiterleitungen, Größen auf entpackte Bytes, Drossel 8.2 mit reservierten Anteilen, Pause 15 min, Tonie-Liste mit ETag und Ersetzungsregel, Sitemap, Shopseite, Zwischenspeicher 7.4, `online_text`), `online_abgleich.py` (Abschnitt 4 als reine Funktionen nach `os1_regeln.md` plus Nachträge „???/!!!“ und T4; keine Namensregel), `online_ki.py` (`ai_task.generate_data`, Anweisung und `structure` zeichengleich mit `os0_entwurf/claude_anweisung.md`, Prüfung der Antwort, Drossel 3 s / 60 je Stunde / 200 am Tag). Tests nur mit Fixtures (`fixtures/online/`, neu `ergaenzung_os2.json` mit echten, auf die Serie gekürzten Antworten aus dem OS1-Cache), dazu Tests der Nähte zwischen den Modulen (`test_online_naht.py`): 637 neue Tests; ganze Suite 2315 grün, 1 rot (bekannter OGG-Fehlschlag, libvorbis fehlt im lokalen ffmpeg). `erwartung.json` gilt mit einer Ausnahme (`muppets`/Art: T4 ergibt `hoerspiel`). Vergleich mit dem Messskript über die ganze Bibliothek (vom bauenden Agent, auf den Rohdaten des Caches): Unterschiede nur aus den Nachträgen („Die drei !!!“ „Der Super-Papagei“ Nummer nicht mehr sicher; T4 ändert die Art bei 8 Einträgen: 5 der 6 aus `resolve.md` T4 von `hoerbuch` auf `hoerspiel`, „Der kleine Prinz“ nicht (die Art kommt dort aus der Tonie-Kategorie `audio-book`), zwei steigen von unsicher auf sicher `hoerspiel` („Der kleine Wassermann“, „Die kleine Hexe“), Micky Maus bleibt unsicher; **Frage an Tobias**). Review Goldfisch `docs/egm/online-suche/review_goldfisch_os2.md` (GO2-1 bis GO2-9): GO2-1, -6, -7 behoben, der Rest wie OS1 gemessen, unverändert. **Auflagen an OS3:** Werte vor dem Schreiben durch `online_text`; Beschreibung erst nach den Shopseiten bewerten; Pausengruppen der Quellen auf Befehl 63 abbilden; `lese_version` im Executor; Marke `claude` und Vorschlag zum Zusammenführen (8.4) dort testen; Rückgabe von `shop_seite` direkt als `shop_daten[model]` (`None` = geholt, unbrauchbar). **Offen für Tobias:** T4-Wirkung (oben); Eingabe an Claude enthält wie gemessen zusätzlich `einzeltitel`, `folgen_gesamt`, `folgen_gezeigt` (nicht in 3.4/8.3 genannt); der bestehende Test „keine Modellnamen im Code“ (`test_texte.py`) verträgt sich nicht mit den Vertragsbezeichnern `claude` (Quelle, `marke.claude`, `quellen.claude`), Entscheidung vor OS3. Nicht committet. |
| **Fragen aus OS2 entschieden (19.11.)** | **Tobias** (`docs/egm/online-suche/resolve.md` Runde 6): T5 Eingabe an Claude behält `einzeltitel`, `folgen_gesamt`, `folgen_gezeigt` (wie OS1 gemessen); T6 Wirkung von T4 bestätigt (Tonie-Kategorie geht vor, „Der kleine Prinz“ bleibt Hörbuch; „Der kleine Wassermann“ und „Die kleine Hexe“ neu sicher Hörspiel); T7 Ausnahme im Test „keine Modellnamen“ für genau `claude` und `anthropic`, Vertrag bleibt (Umsetzung in OS3). Design Rev. 2.5 (3.4, 4.7, 8.3). Nächster Schritt: **OS3** (Anbindung an HA: Befehle 57–64, Store, Optionsdialog, Einsortieren; Auflagen aus der Zeile OS2). |
| **OS3 gebaut (19.11.)** | Freigabe Tobias („Ja, OS3 starten“). Gebaut von Sonnet-Agents: `online.py` (Store `tobibox.online`, Dienst mit Schlange und Lauf, Übernahme, Rücknahme, Schnappschuss, `hand`, Marken samt `marke.claude`, Rückweg, Ereignis `online` nur für Administratoren, Beschreibung und Alter), Cover-Vorrang eigen > online > auto (`cover.py`), Pflegestellen (`media.py`, `neu_einsortieren.py`, `eingang.py`), Anbindung in `hub.py`, Befehle 57–64 (`websocket_api.py`), Vorschau und `DELETE …?quelle=online` (`http.py`), sechs Fehlercodes, Abo-Filter, Ausgabefelder `online`/`online_vorschlaege`/`online_vorschlaege_liste`/Folgenfelder, Filter `online_vorschlag`, Konstanten in `const.py`; Optionsdialog `online_ki_entitaet` (`config_flow.py`, Vorgabe die eine Anthropic-`ai_task`-Entität), `manifest.json` `after_dependencies: ai_task`, T7 in `test_texte.py`. Alle Auflagen aus der Zeile OS2 umgesetzt und getestet. Review `docs/egm/online-suche/review_goldfisch_os3.md` (GO3-1 bis GO3-13, 1 hoch, 5 mittel, 7 niedrig): alle behoben, je mit Test. Dazu Fehler aus OS2 behoben (Stand der Tonie-Liste änderte sich bei jedem Wochenabgleich). **Entscheidung Tobias T8:** Marke `fehler` verfällt nach 1 Tag (Vertrag W und data-model mit Vermerk 19.11., Design Rev. 2.6). Festlegungen (PL) und vier kleine offene Punkte für Tobias: `resolve.md` Runde 7. Ganze Suite 2451 grün, 13 übersprungen, 1 rot (bekannter OGG-Test, libvorbis fehlt lokal). Nichts in HA eingespielt. **Für OS4:** Lauf `abgebrochen` ohne `grund` anzeigen können. **Für OS5:** in `docs/betrieb/` festhalten, dass Claude ohne eigene Einstellung eingeschaltet ist; vor dem ersten echten Lauf und vor den Abnahmeschritten 14/15 die Option ausdrücklich setzen oder leeren. Nächster Schritt: **OS4** (Seite). |
| **Verträge an OS3 angeglichen (19.11.)** | **Tobias** (`resolve.md` Runde 7, T9 „Vertrag angleichen“): die fünf kleinen Abweichungen aus OS3 in den Verträgen nachgetragen, der Code bleibt. `data-model.md`: `laeufe.grund` im Store (5b), Zusammenführen kopiert alle Cover-Dateien der Quelle (5), `tonies.json` mit `version`, `geladen`, `stand`, `etag`, `eintraege` (13). Vertrag W: Nr. 57 holt bis zu eine Tonie-Shopseite (3.15), `grund` kann bei `abgebrochen` fehlen (Nr. 63, Ereignis `fertig`). Je mit Änderungsvermerk 19.11. Ob und wann **OS4** kommt, entscheidet Tobias. |
| **OS4 gebaut (19.11.)** | Freigabe Tobias („Ja, OS4 starten“). Seite (Sonnet): Blatt „Online suchen“ an Eintrag und Folge (Admin; Treffer mit Vorschau, Übersicht „heute → neu“ mit Häkchen nach O14, „von Hand gesetzt“), Vorschläge in der Karte „bitte ansehen“ (Übernehmen/Nein, Namensvorschlag „von Claude“ mit Grund, Zusammenführen), Zeile „Aus der Online-Suche übernommen“ für alle, „Zurücknehmen“ für Admins, Beschreibung und „ab N“ an der Folge (voller Text auf Tipp), „Online-Cover entfernen“, Technik → „Online-Suche“ (Lauf, Quellen, letzte Läufe auch `abgebrochen` ohne Grund, „Alle zurücknehmen“), Filter „Mit Vorschlag der Online-Suche“; Knopf „Cover aus den Dateien neu lesen“ (GR-17). Neu `seiten/online.js`, `seiten/technik_online.js`; Mock um 57–64. Review `docs/egm/online-suche/review_goldfisch_os4.md` (GO4-1 bis GO4-12, keiner hoch): alle behoben. Festlegungen (PL): `resolve.md` Runde 8. jsdom 916 grün; voller Browserlauf (70 Läufe) 1 Befund: Wischen am Blatt „Online suchen“ bei 390 px (3 Läufe), in Einzelläufen nicht nachstellbar; vermutet ein Rennen im Test (Blatt wächst beim Nachladen), Test wartet jetzt auf ruhige Maße, gezielte Läufe sauber; **am Handy bei OS5 prüfen**. Nichts in HA eingespielt. Nächstes: Nachpaket T10/T11 (Vorschau für Cover-Vorschläge, Liste je Lauf). |
| **Nachpaket T10/T11 gebaut (19.11.)** | **Tobias** (`resolve.md` Runde 8): T10 Vorschau auch für Cover-Vorschläge (`vorschau_id` aus Nr. 58), T11 Liste der Änderungen je Lauf (neuer Befehl Nr. 65 `online/lauf_aenderungen`, Fähigkeit `online_lauf_liste`); Vertrag W mit Vermerk 19.11. (additiv), Design Rev. 2.7. Gebaut (Sonnet): Backend (`online.py`, `online_quellen.py` eigener Vorschau-Speicher, `websocket_api.py`, `const.py`), Seite (Vorschlag zeigt das neue Cover; Technik → Online-Suche: je Lauf „Liste der Änderungen“ mit „Zurücknehmen“ je Eintrag), Mock und Tests. Review `docs/egm/online-suche/review_goldfisch_t10_t11.md` (GT-1 bis GT-8, keiner hoch): alle behoben, Festlegungen (PL) in `resolve.md`. Python 2465 grün, 1 rot (bekannter OGG-Test); jsdom 934 grün; Browser `--schnell` voll (vor den GT-Korrekturen) und danach `ablauf_online`/`ablauf_blaetter` in allen Themen, Breiten und Rollen ohne Befund. Nichts in HA eingespielt. **Nächster Schritt: OS5** (Doku `docs/betrieb/`, Einspielen nur mit Tobias’ Ja, Abnahme Schritt für Schritt) – macht Tobias. |
| **OS5 abgenommen (20.–22.11.)** | Doku `docs/betrieb/online-suche.md` (neu) und Abschnitt in `ha-seite-alltag.md`. Eingespielt 20.11. (c469989, Neustart mit Ja), Abnahme mit Tobias im Chat und im eingebauten Browser: Schritte 1–7, 9–12, 14–16 bestanden; 8 (Ausfall der Quellen) ausgelassen (Tests decken es ab, PL), 13 (Konto der Partnerin) ausgelassen (Tobias). Lauf über die Bibliothek: 340 Kandidaten; nach Neustart „abgebrochen“, neuer Start mit 333 weiter; mit Claude 295 Einträge fertig (123 geändert, 125 Vorschläge, 99 ohne Treffer; 167 Beschreibungen, 102 Alter, 28 Arten, 16 Cover). Claude-Namensvorschläge im Lauf (Übernehmen und Nein geprüft). Stichprobe 10: 8 richtig, 2 falsch, beide Art (Mischeintrag Lieder+Hörspiel; Lesung als „Hörspiel“ bestätigt), Cover/Beschreibung/Alter alle richtig; Tobias sieht die Arten über „bitte ansehen“ selbst durch. Befunde `resolve.md` Runde 9: B1 (Zahlen eines durch Neustart abgebrochenen Laufs 0, dadurch auch keine Knöpfe „Liste der Änderungen“/„Alle zurücknehmen“) so lassen; B2 Design behalten (Abnahmeschritt 12 angeglichen, Rev. 2.8); B3 Claude auch bei Pause einer Quelle (33fa815); B4 „Ansehen“/„Übernehmen“ eines Cover-Vorschlags nach Neustart `unknown_error` (Quellen nicht bereit), behoben ebe34be. 22.11. eingespielt über das HA-Terminal direkt von GitHub (kein Upload vom Mac; Tailscale-Uploads hatte die Firmen-Sicherheitssoftware gemeldet), Neustart mit Ja, „Ansehen“ geprüft. Test-Serien im Papierkorb. Wischen der Blätter bei 375 px im Browser geprüft (Maus, nicht am echten Handy). **Online-Suche abgeschlossen.** |
| **Altersfilter: gebaut, Abnahme offen (23.11.)** | Wunsch Tobias: Bibliothek nach Alter der Kinder filtern. Bestand: `alter_ab` nur je Folge aus dem Tonie-Shop; Messung 23.11. (nur lesend): 85 von 341 Einträgen mit Alter, 256 ohne. **Tobias (A1–A8):** „Für ein Kind mit X Jahren“ (≤ X), eigene Wahl „Ohne Altersangabe“, jüngste Folge zählt, Alter von Hand je Eintrag (Recht alltag), oben auf der Serien-Seite, nur Bibliothek, nicht merken. Goldfisch (19 Befunde, 3 hoch), Resolve (Tobias): Überraschungs-Serie wie jeder Eintrag, Zusammenführen übernimmt das Alter der Quelle, oben nur das Alter ohne Quelle, Zahlen 0 bis 12. **Design angenommen** `docs/designs/altersfilter.md` (Rev. 2), Entstehung `docs/egm/altersfilter/`. **AF0 freigegeben (Tobias, „Ja, freigeben“):** Vertrag W (Fähigkeit `alter`, Kurzform `alter_ab`/`alter_hand`, Eingabe `alter` bei `serien/list`, Befehl Nr. 66 `serie/alter_setzen`) und `data-model.md` (`alter_hand` in `serie.json`). Gebaut (Sonnet): AF1 Backend, AF2 Seite; Code-Review (0 hoch, 1 mittel, behoben). Tests: HA 2575 grün (rot nur bekannt `test_ffprobe`), Seite 957/957, Box `test_library.py` grün. Nächster Schritt: **AF3 Abnahme** mit Tobias im echten HA |
| **AF3 Altersfilter abgenommen (23.11.)** | Eingespielt über das HA-Terminal direkt von GitHub (69b5fb2, Sicherung `/config/tobibox.vor-altersfilter`, Neustart mit Ja). Abnahme mit Tobias im Chat, Testeintrag ADAC: Alle 340 (ein Eintrag von Tobias gelöscht), „Ohne Altersangabe“ 256 mit sauberem Ende, „12 Jahre“ 84 (256 + 84 = 340), „4 Jahre“ 46, Stichprobe passt; ADAC von Hand auf 4: oben „ab 4“, Filter 4 → 47, 3 → ohne ADAC, „ohne“ → 255; Hand 6 über Shop 3 und wieder gelöscht bestanden; Tastatur (Fokus sichtbar, Wahl mit Eingabe) bestanden; Wahl nach Neuladen wieder „Alle“ bestanden; Wert von Hand bei ADAC gelöscht → wieder 256, ADAC dabei (Pflicht). Schritt 12 (Konto ohne alltag) ausgelassen, es gibt keins; Tests decken es ab. **Befund B1 (Handy):** lange Blätter ließen sich nicht scrollen („Sortieren und Filter“ mit Knopfreihe abgeschnitten). Ursache: `touch-action: pan-x pinch-zoom` an jedem Blatt statt nur an Blättern, die hineinpassen (Abweichung vom Prototyp, seit A5b). Behoben 93f0c02 (Klasse `fix` per ResizeObserver, Wegwischen weiter über Griff und Überschrift), 3 Tests, Seite 960/960; eingespielt ohne Neustart (Sicherung `/config/tobibox.vor-blattfix`), am iPhone geprüft: scrollt, Wegwischen am Griff geht. Festgehalten in `docs/egm/altersfilter/resolve.md` Runde 3. **Altersfilter abgeschlossen.** |
| **Deckel-Test Teil 2 (23.11.)** | Mit Tobias am Mac (Leser 1.0.0, ohne Deckel). 5b: nicht magnetische Scheibe mittig, 100 %. 6: Filz je 3 mm, bis 6 mm 100 %, 9 mm 50 bis 97 %, 12 mm etwa 45 %, ab 15 mm nichts. **Festlegung PL:** Deckel über der Antenne höchstens 3 mm, Antenne mit höchstens 1 mm Luft darunter. Test 7 entfällt vorerst (kein USB-Messgerät). Offen: Deckel-Magnet am Breadboard. Rev. 3.23. |
| **Bestellung Charge 1 (24.11.)** | **Tobias:** beide PiSugar 3 Plus mit Charge 1 bestellen, Akku für Box 2 bei etwa 50 % lagern (ändert Punkt 24). Pi 3 A+ überall ausverkauft (Nachschub frühestens 03/2027); **Tobias:** Probelauf und Breadboard mit seinem vorhandenen Pi 3 B+ (HiFiBerry kommt ab), kein Pi-Kauf. **Tobias (24.11.): Die Boxen bekommen weiter den Pi 3 A+.** Zwei Stück kaufen, sobald er wieder zu normalem Preis (~25–30 €) lieferbar ist (Preisalarm Tobias); sonst vor dem Bau als Notlösung AliExpress (~53 € je Stück). Pi 3 B+ nur Notnagel: größer, Schätzung ~5–6 h statt 8–9 h Laufzeit. Der Strom am 3 B+ wird am Breadboard gemessen. Hinweis: Der 3 A+ ist bei Händlern als „für neue Designs nicht empfohlen“ markiert. **Tobias (25.11.):** möglichst viel bei Reichelt, den LED-Ring bei Mouser; MAX98357A und SN74AHCT125N (DIP) gibt es bei Reichelt nicht und kommen mit zu Mouser, Berrybase entfällt. Magnete und USB-Tester später. Reichelt-Warenkorb Tobias: Lautsprecher, Drehgeber, PTC, Kühlkörper und Elko je 2× (Box 2 gleich mit); microSD und Jumperkabel hat er schon; Pi-Netzteil und Micro-Arcade-Taster (weiß, gelb, grün je 2×) doch bei Reichelt. **Bestellt am 25.11.** (Reichelt, Mouser, Tinytronics); bei Mouser mit Reserve über die Versandgrenze: 3 Ringe, 4× MAX98357A, 4× SN74AHCT125N. **Pi 3 A+ bestellt (27.11.):** 2× bei Conrad (1886407, je 31,99 €), Lieferung laut Conrad erst im April 2027. Bis dahin Probelauf, Breadboard und CAD mit dem Pi 3 B+ und den Maßen aus dem Datenblatt des 3 A+; der Einbau in die Gehäuse wartet auf die Lieferung. AliExpress bleibt Rückfall, falls Conrad weiter verschiebt. Liste `docs/plan/bestellliste-charge1.md`. **Angekommen (01.12., Tobias):** u. a. PiSugar 3 Plus und Pi 3 A+ (Herkunft des Pi und Storno bei Conrad noch offen). **Tobias (01.12.):** Probelauf gleich mit dem Pi 3 A+ auf dem PiSugar, ohne Vorlauf mit Netzteil (ersetzt den Hinweis in der Bestellliste). **Probelauf Schritt 1–4 (01.12.):** PiSugar am Pi 3 A+ verschraubt, Taster ein/aus und Akkustand gehen; SD mit Pi OS Lite Legacy 32 Bit (Bookworm), Hostname `tobibox1`; Start vom Akku, nach etwa 80 s im WLAN (Handy-Hotspot), SSH geht; `armv7l`, `throttled=0x0`, 425 MiB RAM. **Schritt 5–6:** I²C an, `i2cdetect` zeigt 0x57 (PiSugar) und 0x68 (Uhr), damit 3.1.1 erfüllt; `pisugar-server` mit dem Hersteller-Skript (`-c release`, Modell „PiSugar 3“) installiert, `active`, `get model` = PiSugar 3, `get battery` = 72 %. **Schritt 7–8:** `battery_power_plugged` true/false passt zum Netzteil am PiSugar; PiSugar-Uhr per `rtc_pi2rtc` gestellt. **Startzeit (Schritt 16–17):** frisches Image Kernel 4,5 s + Userspace 10,5 s = 15,0 s (`multi-user` nach 7,1 s); kritischer Weg Dateisystem (3,6 s) → Grundsystem (4,4 s) → dbus → NetworkManager → ssh. Abgeschaltet: `NetworkManager-wait-online`, `e2scrub_reap`, `ModemManager`, `bluetooth`, `hciuart`, `keyboard-setup` → 4,5 s + 6,5 s = 11,0 s (`multi-user` nach 6,4 s). Folgerung (PL): MPD, Frühton und Box-Dienst nach Dateisystem und Sound-Treiber starten, nicht nach `multi-user` oder Netz; Kernelstart straffen; Ziel 8,5 s (5 V bis Bereit) erst mit MPD und Box-Software am Pi messen. Teileliste mit Lieferstand als Artefakt (Claude liest mit). |
