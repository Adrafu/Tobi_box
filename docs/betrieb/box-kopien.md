# Tobi Box: Box-Kopien für lange Einzeldateien und Ordner-Folgen (für den Administrator)

Was beim Einspielen und Einrichten zu beachten ist, damit lange Hörspiele, die aus einer einzigen Datei oder aus einem Ordner mit großen Tracks bestehen, nach dem Auflegen schnell anfangen. Grundlage: `docs/designs/schneller-start.md` (Rev. 3.1, angenommen am 07.12.; nicht zu verwechseln mit dem Schalter `--schneller-start` für die Startzeit der Box in `pi-installation.md`). Ab 09.12. gelten die Grenze von 10 MB und die Ordner-Folgen aus `docs/designs/start-polster.md` (Rev. 2, Abschnitte 6.1 und 6.6). Stand 10.12.: Einzeldatei-Kopien sind gebaut und eingespielt (S1, S2, Abnahme S3). Ordner-Kopien sind auf der Box gebaut (P3) und seit P2 auch in HA gebaut; Einspielen (erst die Box, dann HA, Abschnitt 2) und Abnahme am Pi (P4) stehen aus.

## 1. Worum es geht

Home Assistant legt für jede Folge, die eine **Box-Kopie** bekommt, eine an: Das sind lange Einzeldateien und Ordner-Folgen, bei denen alle Audio-Tracks mp3 sind und mindestens ein Track ab 10 MB groß ist. Die Kopie ist neu kodiert (128 kbit/s; ein Track mit höchstens 160 kbit/s und fester Bitrate wird nur geschnitten, ein Mono-Track bekommt 64 kbit/s) und in Stücke geteilt, im Serien-Ordner unter `.box/<Name der Folge>/` auf dem NAS. Bei einer Ordner-Folge enthält sie die ganze Folge, über alle Tracks nummeriert (`stuecke.json` mit `kopie_art` `tracks`); jeder Track wird für sich geteilt: Ein Track bis etwa 6 Minuten bleibt ein Stück, nur der erste Track der Folge wird schon ab etwa 3 Minuten geteilt; das erste Stück der ganzen Folge hat etwa 2 Minuten, alle weiteren etwa 5. Ein Track, der sich nicht umwandeln lässt (zum Beispiel kein echtes mp3), lässt die ganze Folge ohne Kopie; die Box spielt dann das Original. Die Boxen holen und spielen die Stücke statt des Originals und fangen nach dem ersten Stück (etwa 2 Minuten Hörspiel) an. Das Original bleibt auf dem NAS für Home Assistant (Bibliothek, Reinhören, Hörstellen). Auf den Boxen wird der Platz sogar weniger, weil die Kopie das Original ersetzt.

## 2. Einspielen: erst die Box, dann Home Assistant

Die Reihenfolge ist wichtig:

1. **Zuerst die Box** auf den neuen Stand bringen (wie in `pi-installation.md`, Abschnitt „Aktualisieren“). Eine Box, die den neuen Stand hat, meldet im Status die Fähigkeit `boxkopie`. Für Ordner-Folgen braucht sie zusätzlich `boxkopie_tracks` (Software ab 09.12.).
2. **Dann Home Assistant** einspielen (direkt von GitHub über das HA-Terminal, wie bisher).

Home Assistant baut Box-Kopien und meldet sie den Boxen erst, wenn **mindestens eine** Box `boxkopie` meldet. Ordner-Folgen baut HA erst, wenn **mindestens eine** Box `boxkopie_tracks` meldet. Dazwischen gilt alles wie bisher. Würde Home Assistant zuerst eingespielt, passiert noch nichts Schlimmes, es werden nur keine Kopien gebaut, bis die Box so weit ist.

## 3. Betriebsregel: eine neue Box bekommt zuerst die aktuelle Software

**Eine neue Box bekommt vor ihrer Einrichtung in Home Assistant die aktuelle Software.** Der Grund: Eine Box mit alter Software kennt `.box` nicht. Sie würde das Original **und** die Kopien holen (etwa 40 % mehr Platz) und MPD würde die Kopien als eigene Titel einlesen. Meldet keine Box `boxkopie_tracks`, nimmt HA Ordner-Folgen nicht in `kopien` auf; die Box holt dann wie bisher das Original. Es gibt zurzeit nur eine Box (Box 1); für die zweite Box gilt die Regel, sobald sie dazukommt.

## 4. Rechte der Freigabe für `.box`

Die Box holt die Medien über den rsync-Dienst des NAS (`tailscale-nas.md`, Abschnitt 4) und braucht nur **Lesen**. Zu prüfen (einmal, beim ersten Test, Abnahme S3):

- Der rsync-Dienst liefert den **versteckten Ordner** `.box/` im Serien-Ordner aus. Probe vom Pi aus: `rsync --list-only` auf `…/medien/<Serie>/.box/` (Adresse und Konto wie in der Konfiguration der Box, nie ins Repo schreiben).
- Home Assistant darf in `medien/<Serie>/` einen Ordner `.box/` **anlegen und beschreiben** (die SMB-Freigabe, über die HA schreibt, hat Schreibrecht auf `medien/`; `.box/` ist nach `serie.json` und dem Cover der zweite Schreibbereich von HA dort).
- Ein Ordnername, der auf `.MP3` endet (`.box/<Folge>.MP3/`), stört den Medien-Index des NAS nicht (Abnahme 2). Der Lautheits-Lauf (`rsgain`) darf `.box` lesen, ändert dort aber nichts (Abnahme 10); die Stücke tragen die Lautheits-Tags schon.
- Das Kontingent für `.box` auf dem NAS ist 500 GB (Tobias, 10.12., nach Messung F3a; `docs/designs/start-polster.md`, Abschnitt 7). Es ist nur eine Sicherung gegen einen Fehler, der den NAS vollschreibt, keine Platzplanung: der Bestand braucht nach der Messung höchstens etwa 71 GB. Ist das Kontingent voll, steht an der Folge der Grund „der Platz für Box-Kopien ist voll“.

## 5. Was du in Home Assistant siehst (nach S2)

In der Ansicht einer Folge mit Box-Kopie (lange Einzeldatei oder Ordner-Folge) steht eine Zeile, zum Beispiel „Für die Boxen vorbereitet (14 Stücke, 72 MB).“, „Wird für die Boxen vorbereitet.“ oder „Wartet auf die Lautstärke-Messung.“ Unter „Technik“ steht die Länge der Warteschlange der Box-Kopien („1 Folge wartet“, „3 Folgen warten“, mit der Summe der Größen aller Tracks; eine Ordner-Folge zählt als eine Folge). Das Vorbereiten läuft im Hintergrund und kann beim Bestand einige Stunden dauern (Schätzung 10 bis 30 Stunden; der Bestandslauf pausiert, solange der Eingang sortiert oder eine Prüfung läuft). Ändert sich eine Ordner-Folge (ein Track kommt dazu, wird ersetzt oder fällt weg), erkennt HA es bei der nächsten Prüfung der Freigabe (alle 10 Minuten) an der Liste der Tracks und baut die Kopie neu; ein Papierkorb-Wiederherstellen findet eine passende Kopie wieder, ohne neu zu bauen. Mit dem Befehl zum Neu-Erzeugen (Befehl 45, mit der Variante für Box-Kopien) lassen sich Kopien im Zustand „Fehler“ neu bauen.
