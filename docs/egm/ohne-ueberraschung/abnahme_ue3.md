# Ohne Überraschung: Abnahme Ü-3 (mit dem Rest von W1-4)

Stand 04.12. · Projektleitung · Grundlage: `docs/designs/ohne-ueberraschung.md` (Rev. 3.1, Abschnitte 3, 4, 6.4, 8, 10),
`docs/egm/spielen-waehrend-sync/abnahme_w1.md` (W1-4, Schritte 2 bis 6 offen).

Wir gehen die Schritte **gemeinsam im Chat** durch, einen nach dem anderen (CLAUDE.md). Jeder Schritt nennt Befehle und was Tobias sehen oder
hören soll. Ergebnisse trägt die Projektleitung hier ein. Nichts wird nebenher im HA geändert.

## Festlegungen der Projektleitung (PL, 04.12.)

- **Reihenfolge ist Pflicht (P7):** erst Box 1 (Ü-1), prüfen, dann HA (Ü-2), gleich danach die Checkliste 6.4 (Tobias löscht die Überraschungs-Serie).
  Box 2 ist noch nicht im Einsatz und bekommt den neuen Stand vor ihrem ersten Einsatz.
- **Zwischen Box und HA** läuft die neue Box mit dem alten HA: Die Box liest den Grund `immer` wie `tobie`, das alte HA übersieht das neue
  Statusfeld `still`. Das ist so gewollt und kurz.
- **Test-Tobies:** freie NFC-Karten, nie den Kindern zugeordnet. Für „Hörspiel fehlt“ je Durchgang eine andere Serie, die nicht auf der Box ist
  (Filter „Auf den Boxen“ zeigt sie nicht), wie W1-4. Echte Tobies und ihre Zuordnungen bleiben unberührt.
- **Reihenfolge beim Testen:** Wo nicht anders gesagt, **erst zuordnen, dann auflegen** (W1-4 Schritt 2, zweiter Versuch, ging an der
  Reihenfolge schief).
- **Protokoll:** `journalctl -u tobiboxd -f -o cat` (Zeiten in UTC, Ortszeit +1).
- **Nicht am Pi geprüft, von Tests abgedeckt:** „stumm“, Lernmodus, K3 (nur Lesezeichen-Folge fehlt), Sicherheitsnetz 10 min, Start durch Strom,
  gesperrter Tonie (nur wenn Tobias einen hat: dann Schritt 8).

## Schritte

| Nr. | Schritt | Soll | Ergebnis |
|---|---|---|---|
| 0 | Vorbereitung (PL) | Ü-1 und Ü-2 gebaut, Code-Reviews behoben, volle Testreihen grün, gepusht; B1 behoben | Erledigt (05.12., `0c2eef4`): Box 4338 grün, HA Python 2730 grün (1 rot, ogg, Umgebung), jsdom 1017 grün. Gesprochene Ansagen `unbekannt`, `gesperrt`, `fehlt` mit Piper erzeugt (05.12.) |
| 1 | Box 1 aktualisieren | Zuhause. `cd ~/Tobi_box && git pull && sudo deploy/pi/install.sh`. Dienst „bereit“, kein ERROR. `tobibox status` (B1: jetzt ohne Pfad und ohne `--config`) zeigt keine Zeile zur Überraschung | 05.12., 13:50, zuhause: `install.sh` ohne Fehler („Nichts mehr zu tun“), „bereit“ um 12:50:42 UTC, kein ERROR. `tobibox status` geht jetzt ohne Pfad (B1 behoben), keine Zeile zur Überraschung; Sync ok, 74 Serien. Nebenbei Ü3-B1, Ü3-B2. Bestanden |
| 2 | Unbekannter Tobie | Neue Test-Karte auflegen. Ansage „Diesen Tobie kenne ich noch nicht.“, Ring kurz magenta, dann blau pulsierend, sonst still. HA zeigt ihn als neuen Tobie. Hauptknopf kurz: Ansage noch einmal (nicht öfter als alle 10 s). Protokoll: `session still` mit `grund` `ohne_zuordnung` | 07.12., 08:30 (nach Neustart des Pi, Wiederholung mit neuer Karte): Ansage gehört; Protokoll `session still` `ohne_zuordnung`, `gemeldet unbekannt`, Ring `unbekannte_karte` → `still` (kein Ring verbaut, nur Protokoll). HA (alter Stand) zeigt ihn als neuen Tobie. Hauptknopf über `tobibox sim key haupt` (keine Knöpfe verbaut): 1. Ansage, 2. gleich danach nichts, 3. nach 10 s Ansage. Kein Hörspiel. Bestanden |
| 3 | Zuordnen, während er liegt (B3, Ü1) | Karte liegen lassen. In HA einer Serie zuordnen, die **auf** der Box ist. Die Box startet von selbst, ohne zweite Ansage | 07.12.: Zuordnung in HA (alter Stand) gespeichert, Hörspiel startet von selbst nach unter 1 s, keine zweite Ansage. Bestanden |
| 4 | Hörspiel fehlt, zuhause (W1-4 Schritt 2 und 3, B2) | Zweite Test-Karte zur Seite legen, in HA einer **fehlenden**, großen Serie zuordnen, dann auflegen. Innerhalb von etwa 5 s Ton `holen`, blauer Komet; das Hörspiel beginnt am Anfang, sobald der erste Track da ist, ohne „Da ist etwas schiefgegangen“ (B2). Zeit messen. Danach: Abheben, wieder auflegen: spielt weiter | 07.12., 1. Versuch, „100% Wolf“ (eine Folge, 12 Kapitel): Karte lag schon (still `ohne_zuordnung`), dann Zuordnung. Konfiguration kam 250 ms **vor** der Auswahl mit der Serie → `ziel ende nicht_in_auswahl` → still `fehlt`; danach normaler Sync `auswahl_neu` ohne Ziel-Phase (34 s, 13 Dateien), dann Start von selbst am Anfang, kein Fehlerton. Kein Komet. Tobias: Ton nach etwa 30 s, Hörspiel gleich danach. **Nicht bestanden** (Ü3-B4), wiederholen nach Behebung. Ansage nur „kenne ich noch nicht“, keine zweite (gewollt, `still_angesagt` bleibt). Abheben und wieder auflegen: hält an, spielt an derselben Stelle weiter (bestanden). 4d „erst zuordnen, dann auflegen“ (gleiche Karte neu zugeordnet, Serie mit mehreren Folgen): laufender Sync `auswahl_neu` für das Ziel abgebrochen, Ziel-Phase 1,3 s nach dem Auflegen, Ring `laedt`, erste Folge am Anfang nach 3,4 s, kein Fehlerton (W1-B2 behoben), Ziel-Phase fertig nach 31 s (11 Dateien), Wolf danach aufgeräumt. Tobias: nach Folge 1 kurze Pause, nicht störend (Ü3-B6). Bestanden. **4e, Wiederholung nach Behebung (6bc2f27), 07.12.:** neue Test-Karte aufgelegt (Ansage „kenne ich noch nicht“, still `ohne_zuordnung`), dann in HA einer fehlenden Serie zugeordnet (eine Folge, eine Datei). `app ziel wartet_auf_auswahl` (Frist 10 s), 0,2 s später Ziel-Phase (`sync ziel start`), Ring `laedt`, Ton `holen` sofort, keine Ansage „noch nicht auf der Box“, kein `nicht_in_auswahl`. Hörspiel am Anfang nach 10 s (Tobias: 11 s), Ziel fertig (2 Dateien). Ü3-B4 an der Box bestätigt. Bestanden |
| 5 | Hotspot: Messung (W1-4 Schritt 4) | Pi über den Handy-Hotspot. Nächste fehlende Serie zuordnen, auflegen, Zeit bis zum ersten Ton messen. Neu: keine Überraschung nach 2 Minuten; der Komet bleibt, solange geholt wird | 07.12., Hotspot (am Lader), Serie mit einer Folge als eine mp3-Datei: laufender Sync für das Ziel abgebrochen, Ziel-Phase und Ring `laedt` 0,6 s nach dem Auflegen, Ton `holen` sofort (Piepton), `teil_geladen` nach 72 s, Hörspiel am Anfang (Tobias: 1:13). Keine Überraschung, Komet bis zum Start. Bestanden. Frage Tobias: geht es bei einer Datei mit vielen Kapiteln schneller? (Ü3-B8) |
| 6 | Ohne Netz (W1-4 Schritt 5, neu) | Nächste fehlende Serie zuordnen, gleich danach Hotspot aus, Karte auflegen. Nach etwa 5 s Ansage „Dieses Hörspiel ist noch nicht auf der Box.“, blau pulsierend, still. Hotspot an, Hauptknopf kurz (fragt neu an): Komet, dann Ton `holen` und das Hörspiel | 07.12., WLAN am Pi 90 s aus (`systemd-run`, sonst springt er ins Heim-WLAN): Ansage „noch nicht auf der Box“ (`still fehlt`, `ende_grund offline`), still. Netz nach etwa 3 min zurück (Heim-WLAN), Start von selbst ohne Taste: Ton `holen` und gleich danach das Hörspiel. Aber: kein Komet, keine Ziel-Phase; normaler Takt-Lauf über die ganze Auswahl (24 Dateien, 55 s). **Teilweise bestanden** (Ü3-B9, Ü3-B10) |
| 7 | Neustart mit liegendem Tobie (P10) | Karte aus Schritt 3 liegt. `sudo systemctl restart tobiboxd`. Nach „bereit“: kein Ton, keine Wiedergabe. Hauptknopf kurz: spielt | 07.12., Karte „Bühne frei“ lag: nach `bereit` nur `zugeordnet` und `dienst_neustart` (`pausiert`), kein Ton, keine Wiedergabe. `tobibox sim key haupt`: spielt. **Bestanden** |
| 8 | Gesperrter Tonie (nur wenn vorhanden) | Auflegen: Ansage „Diesen Tobie kann ich nicht lesen.“, dann still, keine Meldung in HA | |
| 9 | HA einspielen (Ü-2) | Über das HA-Terminal von GitHub, mit Sicherung; Neustart nur nach Tobias' Ja. Seite lädt, kein Hinweis und kein Knopf zur Überraschung. „Geräte“: eine noch nicht zugeordnete Test-Karte auflegen → „Box 1: Ein Tobie liegt auf, die Box kennt ihn noch nicht.“ | |
| 10 | Checkliste 6.4 (Ü3, Tobias) | In HA prüfen, ob Tobies auf die Überraschungs-Serie oder eine ihrer Folgen zeigen; wenn ja, neu zuordnen. Dann die Serie in den Papierkorb. Nächster Sync: sie verschwindet von der Box | |
| 11 | Aufräumen | Zuordnungen der Test-Karten in HA entfernen (Tobias). Nächster Sync löscht die Test-Serien; „Geräte“: Box 1 „alles auf der Box“. Lautstärke am Pi zurück auf die Platzhalter (`max` 40, `start` 20, `kopfhoerer` 30; Sicherung `tobibox.toml.vor-w1`) | |

## Messwerte

| Durchgang | Netz | Serie (Größe erster Track) | Auflegen → Ton `holen` | Auflegen → Hörspiel |
|---|---|---|---|---|
| 4 (1. Versuch) | zuhause | „100% Wolf“, eine Folge, 12 Kapitel, 196 MB | keiner (Ü3-B4) | 58 s ab Auflegen, 38 s ab Zuordnen (ganzer Sync) |
| 4d | zuhause | Serie mit mehreren Folgen, 11 Dateien | 1,5 s (Ring `laedt`; Tobias: etwa 1 s) | 3,4 s (Tobias: etwa 1 s) |
| 4e | zuhause | eine Folge, eine Datei (2 Dateien mit `serie.json`) | 0,3 s ab Zuordnen (Ring `laedt`; Tobias: sofort) | 9,8 s ab Zuordnen (Tobias: 11 s) |
| 5 | Hotspot (Relais) | eine Folge, eine mp3-Datei (2 Dateien mit `serie.json`) | 0,6 s (Ring `laedt`; Tobias: sofort) | 72 s (Tobias: 1:13) |

## Befunde

| Nr. | Befund | Entscheidung |
|---|---|---|
| Ü3-B1 | `tobibox status` meldet „Leser: unbekannt, kein Leser-Ereignis im Protokoll (Dienst läuft nicht?)“, obwohl der Dienst läuft und die Status-Karte „leser ok“ zeigt. Die Selbstprüfung sucht im Protokoll, das am Pi im Journal liegt. | Niedrig, später (PL) |
| Ü3-B3 | Beobachtung 07.12.: Konfiguration Revision 64 statt 63, 2 statt 3 Zuordnungen, 73 statt 74 Serien; Tobias hat in HA nichts geändert. | In Schritt 9 in HA ansehen (PL) |
| Ü3-B4 | Zuordnen, während der Tobie liegt, zu einer Serie, die nicht auf der Box ist: HA schickt die Konfiguration etwa 250 ms vor der Auswahl, die die Serie erst enthält. Die Box prüft das Ziel gegen die alte Auswahl, beendet es (`nicht_in_auswahl`) und sagt „noch nicht auf der Box“; die Ziel-Phase fällt aus, die Serie kommt erst mit dem ganzen normalen Sync. Trifft genau den üblichen Weg bei einem neuen Tobie (Ü1). | **PL, 07.12.:** Fehler im Bau. Die Box wartet bei `nicht_in_auswahl` höchstens 10 s auf eine neuere Auswahl (Antwort `vorgemerkt`), dann wie bisher. Behebung durch Agent (Sonnet), danach Schritt 4 im Ablauf „auflegen, dann zuordnen“ wiederholen; W1-Design 5.5 nachziehen |
| Ü3-B5 | Protokoll `app ziel ende` zeigt die Serie mit `repr`-Anführungszeichen (`"'8d74…'"`). | Niedrig, mit Ü3-B4 behoben |
| Ü3-B6 | Nach Folge 1 eine kurze Pause (4d, Ziel-Phase holte noch). Vermutlich Warten am Ende (W1-S4), weil die nächste Folge noch nicht da war. | Beobachtung, nicht störend (Tobias). Bei Gelegenheit im Protokoll prüfen (PL) |
| Ü3-B7 | Der gewollte Abbruch eines normalen Laufs für ein Ziel steht als WARNING im Protokoll (`sync abgebrochen grund ziel`). | Niedrig: sollte INFO sein, später (PL) |
| Ü3-B8 | Die meisten Tobies sind eine Folge in **einer** Datei. Die Box kann eine Datei erst spielen, wenn sie ganz da ist; über den Hotspot (Relais) dauerte das 72 s. Bei Ordner-Folgen (eine Datei je Kapitel) spielt sie schon nach dem ersten Kapitel. Hebel: direkter Weg statt Relais (AW5-B2), HA legt lange Einzeldateien für die Boxen nach Kapiteln geteilt ab, oder Spielen während des Ladens (nur mp3 denkbar). | Idee, eigenes Thema nach der Abnahme; Entscheidung Tobias |
| Ü3-B9 | Nach „offline“ gibt es beim Netz zurück keine Ziel-Phase: `idle` lehnt die Ziel-Anfrage selbst ab (`nicht_erlaubt netz_weg`, später `zu_frueh`), die Vermittlung in `app` kennt das Ziel nie; es läuft ein normaler Takt-Lauf. Design: offenes Ziel überlebt `offline`, Netz zurück → Ziel-Phase, Komet. | **PL, 07.12.:** Fehler im Bau. Behoben (Sonnet): `idle` hält Ablehnungen (`offline`, `regel`, `zu_frueh`) im Zustand fest, `app` merkt das Ziel als offen vor; fällt beim Abheben oder anderem Tobie weg. Box-Reihe 4358 grün. Schritt 6 wiederholen; Verträge und W1-Design 6.3 nachziehen (PL) |
| Ü3-B10 | Ton `holen` aus dem Stillsein: Design (R2-8, Zeile W1) spielt ihn erst beim Start des Hörspiels, beim Beginn des Holens nur Komet. Tobias: „Holen sollte kommen, wenn er beginnt mit dem Holen.“ | **Tobias, 07.12.: A** „beim Holen“: Ton `holen` beim Beginn des Holens, auch aus dem Stillsein; beim Start danach kein Ton. **PL:** genau einmal je Warten aus dem Stillsein; gab es keine Ziel-Phase mit Ton, kommt er beim Start. Bau durch Agent (Sonnet), Design nachziehen |
| Ü3-B11 | Das Protokoll `sync ziel start` und `sync ziel ende` zeigt die Serie noch mit Anführungszeichen (`"'bdda…'"`, `ascii(...)` in `sync.py`); Ü3-B5 hatte nur `app ziel` behoben. | Niedrig, später zusammen mit Ü3-B7 (PL) |
| Ü3-B2 | `tobibox status` nennt als Protokoll „journalctl -u tobibox“; der Dienst heißt `tobiboxd`. | Niedrig, später (PL) |
