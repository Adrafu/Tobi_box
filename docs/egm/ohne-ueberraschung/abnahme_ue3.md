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
| 1 | Box 1 aktualisieren | Zuhause. `cd ~/Tobi_box && git pull && sudo deploy/pi/install.sh`. Dienst „bereit“, kein ERROR. `tobibox status` (B1: jetzt ohne Pfad und ohne `--config`) zeigt keine Zeile zur Überraschung | |
| 2 | Unbekannter Tobie | Neue Test-Karte auflegen. Ansage „Diesen Tobie kenne ich noch nicht.“, Ring kurz magenta, dann blau pulsierend, sonst still. HA zeigt ihn als neuen Tobie. Hauptknopf kurz: Ansage noch einmal (nicht öfter als alle 10 s). Protokoll: `session still` mit `grund` `ohne_zuordnung` | |
| 3 | Zuordnen, während er liegt (B3, Ü1) | Karte liegen lassen. In HA einer Serie zuordnen, die **auf** der Box ist. Die Box startet von selbst, ohne zweite Ansage | |
| 4 | Hörspiel fehlt, zuhause (W1-4 Schritt 2 und 3, B2) | Zweite Test-Karte zur Seite legen, in HA einer **fehlenden**, großen Serie zuordnen, dann auflegen. Innerhalb von etwa 5 s Ton `holen`, blauer Komet; das Hörspiel beginnt am Anfang, sobald der erste Track da ist, ohne „Da ist etwas schiefgegangen“ (B2). Zeit messen. Danach: Abheben, wieder auflegen: spielt weiter | |
| 5 | Hotspot: Messung (W1-4 Schritt 4) | Pi über den Handy-Hotspot. Nächste fehlende Serie zuordnen, auflegen, Zeit bis zum ersten Ton messen. Neu: keine Überraschung nach 2 Minuten; der Komet bleibt, solange geholt wird | |
| 6 | Ohne Netz (W1-4 Schritt 5, neu) | Nächste fehlende Serie zuordnen, gleich danach Hotspot aus, Karte auflegen. Nach etwa 5 s Ansage „Dieses Hörspiel ist noch nicht auf der Box.“, blau pulsierend, still. Hotspot an, Hauptknopf kurz (fragt neu an): Komet, dann Ton `holen` und das Hörspiel | |
| 7 | Neustart mit liegendem Tobie (P10) | Karte aus Schritt 3 liegt. `sudo systemctl restart tobiboxd`. Nach „bereit“: kein Ton, keine Wiedergabe. Hauptknopf kurz: spielt | |
| 8 | Gesperrter Tonie (nur wenn vorhanden) | Auflegen: Ansage „Diesen Tobie kann ich nicht lesen.“, dann still, keine Meldung in HA | |
| 9 | HA einspielen (Ü-2) | Über das HA-Terminal von GitHub, mit Sicherung; Neustart nur nach Tobias' Ja. Seite lädt, kein Hinweis und kein Knopf zur Überraschung. „Geräte“: eine noch nicht zugeordnete Test-Karte auflegen → „Box 1: Ein Tobie liegt auf, die Box kennt ihn noch nicht.“ | |
| 10 | Checkliste 6.4 (Ü3, Tobias) | In HA prüfen, ob Tobies auf die Überraschungs-Serie oder eine ihrer Folgen zeigen; wenn ja, neu zuordnen. Dann die Serie in den Papierkorb. Nächster Sync: sie verschwindet von der Box | |
| 11 | Aufräumen | Zuordnungen der Test-Karten in HA entfernen (Tobias). Nächster Sync löscht die Test-Serien; „Geräte“: Box 1 „alles auf der Box“. Lautstärke am Pi zurück auf die Platzhalter (`max` 40, `start` 20, `kopfhoerer` 30; Sicherung `tobibox.toml.vor-w1`) | |

## Messwerte

| Durchgang | Netz | Serie (Größe erster Track) | Auflegen → Ton `holen` | Auflegen → Hörspiel |
|---|---|---|---|---|

## Befunde

| Nr. | Befund | Entscheidung |
|---|---|---|
