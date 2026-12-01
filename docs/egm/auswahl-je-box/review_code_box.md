# Code-Review Box-Seite: Auswahl je Box (Commit d535c6c)

Gegenstand: `box/` im Commit d535c6c gegen `docs/designs/auswahl-je-box.md` (Rev. 3) und die Verträge. Geprüft: `auswahl.py`, `sync.py`, `ha.py`, `app.py`, `events.py`, `status.py`, `idle.py`, `library.py`.
Tests: die vier Auswahl-Testdateien laufen grün (181 bestanden, 1 übersprungen, mit echtem rsync-Daemon). Zwei Probe-Skripte im Scratch bestätigen CB-1 und CB-2.

## Kurzurteil

Die Löschsicherheit ist insgesamt gut gebaut. Bei leerer oder ungültiger Auswahl, bei falscher `liste_id`, bei niedriger Revision und bei fehlender Quelle löscht die Box nichts. Die Grenzen 25 % je Lauf und je 24 Stunden, die Bestätigung als Obergrenze mit Namensmenge und die Filterreihenfolge entsprechen dem Design. Die spielende Serie, die Warteschlange und Dot- und Systemordner sind geschützt. Ich habe keinen Weg gefunden, auf dem die Box ohne den rsync-Weg mehr als 25 % löscht.

**Ein echter Fehler (CB-1):** Antwortet MPD nicht, gilt die Zusage „löscht nichts“ nicht für `rsync --delete`. Der Filter hat dann keine Ausnahme für die spielende Datei, und rsync kann sie löschen. Das habe ich mit einer Probe belegt.
Dazu kommen ein Randfall bei `gekuerzt` (CB-2) und mehrere kleine Hänger- und Wiederholungsrisiken. Keine davon führt zu Endlosschleifen mit Löschen.

Empfehlung: CB-1 vor dem Einspielen beheben. CB-2 und CB-3 bei Gelegenheit. Der Rest ist optional.

## Befunde

### CB-1 (hoch): Ohne MPD-Auskunft läuft `rsync --delete` ohne Schutz der spielenden Datei

- Stelle: `sync.py:721-727` (`mpd_ok` leert nur `plan.loeschliste`), `sync.py:621-626` (`_schreibe_filter` ruft `_spielende_ausnahmen`), `sync.py:836-845` (`_spielende_ausnahmen` schluckt Fehler und gibt `[]` zurück), `sync.py:777-778` (Holen mit `--delete`).
- Szenario: MPD ist beim Sync kurz nicht erreichbar, zum Beispiel beim Neustart oder bei einem Absturz. Ein Kind hat eine Datei spielen (oder in der Warteschlange), die auf dem NAS nicht mehr liegt (umbenannt oder gelöscht). Der Auswahl-Lauf setzt `plan.loeschliste = []` („fail closed“), aber der echte rsync läuft mit `--delete`. Die Filterdatei hat keine Zeile `- /ordner/datei`, also löscht rsync die Datei unter dem laufenden Player. Das Kommentar an `sync.py:726` („löscht der Lauf nichts“) stimmt daher nicht.
- Probe (Scratch): zehn Dateien in einem gewählten Ordner, eine lokale Datei `spielt.mp3` fehlt auf dem NAS, `currentsong` wirft einen Fehler. Ergebnis: `spielt.mp3` ist weg. Mit funktionierender Auskunft bleibt sie. Der Test `test_mpd_ohne_auskunft_loescht_nichts` übergibt nur eine kaputte Warteschlange und prüft nur das Aufräumen, nicht rsync.
- Vorschlag: Bei `not mpd_ok` den Holen-Lauf ohne `--delete` ausführen, wie im Zustand `wartet`, oder ganz abbrechen. Dasselbe gilt für `_spielende_ausnahmen`, wenn `currentsong` allein scheitert: dann ebenfalls ohne `--delete` laufen. Dazu einen Test mit kaputtem `aktuelle_datei` und einer Datei, die auf dem NAS fehlt.
- Verwandt, niedriger: Warteschlangen-Dateien (nicht spielend) in einem gewählten Ordner schützt nur die Aufräum-Logik, nicht rsync `--delete`. Das war schon im alten Spiegelmodus so. Der 20-%-Schutz begrenzt es.

### CB-2 (mittel): Bei `gekuerzt` werden Folgen eines Folgen-Ziel-Ordners als „abgewählt“ gelöscht

- Stelle: `auswahl.py:543-551`.
- Szenario (gemischter Fall, P5, plus `gekuerzt: true`): Eine Serie hat ein Folgen-Ziel (Stufe `tobie`, nur `f1`). Der Eintrag „ganze Serie“ in einer schwächeren Stufe wurde am Listenende abgeschnitten. Lokal liegen `f1`, `f2`, `f3`. `o in weg_position` ist falsch, weil der abgeschnittene Eintrag nicht in der Nachricht steht. `f2` und `f3` landen als Art `a` (Abgewähltes) in der Löschliste. Nach 4.5 und 5.2 Punkt 5 müssten sie bei `gekuerzt` Weggelassenes sein (`b`, nur bei Platzbedarf). Probe: Mit und ohne `gekuerzt` ist das Ergebnis gleich, `[f2 a, f3 a]`.
- Wirkung begrenzt: Die 25-%-Grenze gilt. Es tritt nur auf, wenn eine Nachricht größer als 256 KiB ist, und die Daten sind vom NAS wieder holbar.
- Vorschlag: In `rechne_plan` bei `auswahl.gekuerzt` auch die Folgen eines Ordners, der nur über ein Folgen-Ziel in der Liste steht, als `b` mit der spätesten Position einstufen. Test ergänzen.

### CB-3 (mittel): Aufräumen nach dem Holen läuft mit einem veralteten Plan

- Stelle: `sync.py:780-783` (Schritt 8), Plan aus `sync.py:722-724`.
- Szenario: Ein Lauf dauert lange (viele GB). Währenddessen setzt jemand in HA ein Häkchen für Ordner X, und die Box nimmt Revision N+1 an. Der laufende Lauf endet „normal“ (5.5), löscht aber am Ende X als Abgewähltes nach dem Plan von Revision N. Danach holt der Nachlauf X wieder. Kein Datenverlust (NAS-Kopie), aber unnötig Datenverkehr und Warten, und X fehlt zwischendurch. Dasselbe gilt für das Vorab-Löschen.
- Vorschlag: Vor jedem Ordner in `_loesche_einheit` prüfen, ob `sp.auswahl.revision` noch der Revision des Plans entspricht. Wenn nicht, nicht löschen (der Nachlauf übernimmt). `_nachlauf` ist schon vorhanden.

### CB-4 (niedrig): `ziel_fehlt`-Sperre ist grob

- Stelle: `app.py:666-677`, Annahme `app.py:670`.
- Szenario a: Ist die Revision gesperrt und meldet der letzte Lauf irgendein `weggelassen_anzahl > 0` oder `nicht_gefunden_anzahl > 0` (zum Beispiel ein Ordner, der auf dem NAS umbenannt wurde), werden `ziel_fehlt` für **alle** Tobies bis zur nächsten Revision oder Bestätigung unterdrückt. Ein Tobie, dessen Ziel erst später auf dem NAS auftaucht, wird dann erst vom Takt (stündlich) geholt.
- Szenario b: Der Fall „Ziel steht noch nicht in der Auswahl löst `ziel_fehlt` nicht aus“ (5.5) ist nicht umgesetzt. Ist nichts weggelassen, startet jeder Tap auf einen solchen Tobie einen vollen Sync, höchstens alle 60 s (`ZIEL_FEHLT_SPERRE_S`). Der Lauf holt dann nichts.
- Vorschlag: `SyncBedarf` um die Serie erweitern und die Sperre nur für Ziele anwenden, die in `ignoriert` stehen, oder für Ziele, die nicht in der Auswahl sind. Bis dahin ist es vertretbar, aber im Plan vermerken.

### CB-5 (niedrig): `SyncAbgebrochen("nichts_zu_holen")` kann `idle.sync_laeuft` fälschlich löschen

- Stelle: `app.py:851-854`, `idle.py:474-475`, `status.py:93-100`.
- Szenario: `idle` hat `ziel_fehlt` ausgegeben (`sync_offen`). Bevor der Befehl verarbeitet wird, startet `app` selbst einen Lauf (`auswahl_neu` oder `loeschen_bestaetigt`; diese gehen an `idle` vorbei). Der Lauf beginnt (`SyncGestartet`). Danach wird das unterdrückte `ziel_fehlt` mit `nichts_zu_holen` beantwortet. `idle` setzt `sync_laeuft=False`, obwohl der Lauf noch geht. Das Herunterfahren oder Leerlaufverhalten glaubt dann, es laufe kein Sync. Sehr schmales Zeitfenster, aber die Folge ist falscher Leerlauf mitten im Lauf. Der Status zeigt dabei kurz `idle`.
- Vorschlag: In `_sync_starten` nur dann `nichts_zu_holen` senden, wenn `self.sync.laeuft` falsch ist.

### CB-6 (niedrig): Eine Auswahl-Prüfung kann eine neuere Revision verlieren

- Stelle: `app.py:596-630` (`_plane_auswahl_pruefung` kehrt zurück, solange die Aufgabe läuft; `a` wird nach der Wartezeit gelesen, der Scan läuft aber im Thread).
- Szenario: Revision N+1 kommt, während die Prüfung für N gerade `scanne_lokal` ausführt. Die Prüfung entscheidet mit `a` (N), die neue wird nicht eingeplant. Folge: kein `auswahl_neu`, erst der Takt (stündlich).
- Vorschlag: Nach dem Scan `sp.auswahl.revision` mit `a.revision` vergleichen und bei Abweichung erneut planen.

### CB-7 (niedrig): Eine Bestätigung kann von einem gleichzeitig laufenden Lauf überschrieben werden

- Stelle: `auswahl.py:909-928` (`setze_wartet` setzt `self.bestaetigung = None`) gegen `auswahl.py:871-899` (`bestaetige`).
- Szenario: Ein Takt-Lauf rechnet gerade, `wartet` aus dem Vorlauf ist noch gesetzt. Tobias bestätigt: `bestaetige` nimmt an und setzt `wartet = None`. Der Lauf kommt danach zu `_pruefe_grenzen`, findet die Bestätigung nicht mehr (sie wurde nach seiner Prüfung gesetzt) oder löscht sie in `setze_wartet`, und wartet erneut. Wegen `_nachlauf = "loeschen_bestaetigt"` startet danach ein Lauf, der ebenfalls wartet. Tobias muss ein zweites Mal bestätigen. Kein Lösch-Risiko, nur ein verlorener Klick.
- Vorschlag: In `setze_wartet` die Bestätigung nur löschen, wenn sie schon in der Prüfung verbraucht war; oder die Bestätigung als „gesehen“ markieren.

### CB-8 (niedrig): Verlust von `var/auswahl.json` führt in den Spiegelmodus

- Stelle: `auswahl.py:789-799`, `sync.py:699-705`.
- Szenario: Die Datei ist beschädigt und es gibt keine `.bak` (oder sie fehlt nach einem Update). `laden` liefert „keine Auswahl“. Bis die retained Nachricht vom Broker kommt, gilt P7 „nie gesehen“, und ein Takt-Lauf spiegelt das ganze NAS. Löschen kann das nur außerhalb der NAS-Quelle nicht, und die Platzprüfung des alten Pfads bricht bei 94 GB auf 59 GB mit `kein_platz` ab. Auf einer kleinen Karte oder bei kleiner Bibliothek würde aber alles geholt.
- Vorschlag: Den Sync erst starten, wenn die Nachricht einmal vom Broker kam, oder `sp.laden` als `quelle == "standard"` und zugleich vorhandene Medien als „unbekannter Stand“ behandeln. Alternativ im Takt-Lauf einige Sekunden auf die retained Nachricht warten. Optional.

### CB-9 (niedrig): MPD-Aufrufe ohne Zeitgrenze

- Stelle: `sync.py:1006-1026` (`MpdHaken.aktuelle_datei`, `playlist_dateien`), aufgerufen je Ordner aus `_loesche_einheit` (`sync.py:645-655`).
- Szenario: Nimmt MPD die Verbindung an und antwortet nicht, hängt der Sync für immer: `laeuft` bleibt wahr, kein neuer Lauf, `abbrechen` wartet ewig (Herunterfahren). Vorher war das ein Aufruf je Lauf, jetzt sind es zwei je Ordner. Ein Fehler wird sauber behandelt (fail closed), ein Hänger nicht.
- Vorschlag: `asyncio.wait_for(..., 5)` um `_mpd_pfade`.

### CB-10 (niedrig): 24-Stunden-Protokoll geht bei hartem Ausfall verloren

- Stelle: `auswahl.py:943-946` (nur im Speicher), `sync.py:407-413` (`_nach_abbruch`), `sync.py:795` (`setze_fertig`).
- Szenario: Die Box hat Ordner gelöscht und verliert dann hart den Strom (nicht `akku_tiefstand`). Das Protokoll wurde noch nicht geschrieben. Beim nächsten Lauf zählt die 24-Stunden-Grenze die schon gelöschten Bytes nicht mit. Die Grenze je Lauf gilt weiter, die Wirkung ist klein. Ohne `zeit_ok` werden Löschungen ohnehin nicht protokolliert, und später fehlen sie im Fenster (Design: „nur bei `zeit_ok`“).
- Vorschlag: Nach jedem erfolgreich gelöschten Ordner (nicht pro Datei) `speichern()` aufrufen. Das sind wenige Schreibungen je Lauf und passt zum Schreibbudget.

## Zu den Prüfpunkten

**Löschsicherheit.** Ein Fehler führt nicht zu mehr Löschen als gewollt, außer CB-1 (rsync) und CB-2 (begrenzt durch 25 %). Die Reihenfolge der Filterregeln stimmt: spielende Datei, `AUSSCHLUESSE`, `NIE_AUF_DIE_BOX`, Includes, `- *`. Ein Rücklauf in Stufe 5 ist nicht möglich: Was nicht passt, wird vor dem Holen nicht gelöscht, wenn der Trockenlauf abbricht.

**Hängen oder Pendeln.** `wartet` endet bei Bestätigung, bei neuer Revision oder wenn der nächste Lauf unter der Grenze liegt (`setze_fertig`). Die Sperre je Revision wird bei Annahme, Bestätigung und neuer Revision zurückgesetzt, und der Takt läuft unabhängig davon weiter. Abbrüche vor dem Ende setzen die Sperre nicht und führen deshalb nicht zu einer Sperre ohne Lauf. `idle.sync_offen` hängt nur in dem engen Fall CB-5, sonst wird jedes unterdrückte `ziel_fehlt` beantwortet.

**Korrektheit gegen Design.** Revisionsregel, `liste_id`, Platzprüfung mit Toleranz (`max(2 %, 200 MB)`) und strenge Prüfung nach dem Vorab-Löschen, O1-Überspringen, `weggelassen_ab` und `uebersprungen` (Position im Array der Nachricht), Status-Felder und Ereignisse stimmen mit dem Design überein. Abweichung: der 5.5-Satz zu Tobies, deren Ziel noch nicht in der Auswahl steht (CB-4 b).

## AW3-Annahmen

| Stelle | Urteil |
|---|---|
| `ha.py:896` Meldung `auswahl_ungueltig` als `fehler`-Ereignis | vertretbar |
| `ha.py:915` Revisionsregel nur innerhalb derselben `liste_id` | vertretbar, gleich wie `KonfigStore`; eine neue `liste_id` muss ohne höhere Revision gelten |
| `sync.py:678` bestätigte Löschungen im 24-h-Protokoll | richtig (strenger, nicht lockerer) |
| `sync.py:710` `-8` beim Auflisten | vertretbar, Parser entschlüsselt `\#ooo` trotzdem |
| `sync.py:726` ohne MPD-Auskunft nichts löschen | **unvollständig**, siehe CB-1 |
| `sync.py:745` `wartet` bei Grund `rsync` mit Dateizahl und lokalen Bytes | vertretbar |
| `sync.py:761` strenge Prüfung nur bei `bytes_noetig > 0` | vertretbar |
| `sync.py:811` Lauf beim Warten ohne `--delete` | vertretbar, entspricht O5 |
| `events.py:348` `befehl_id` und `gueltig_bis` im Ereignis | vertretbar |
| `auswahl.py:86` Steuerzeichen und `.`/`..` bei Folgen ungültig | vertretbar, schützt die Filterdatei |
| `auswahl.py:100` Kandidaten ohne `_`-Ordner und `eingang` | vertretbar |
| `auswahl.py:441` `nicht_gefunden` zählt nicht zu `weggelassen`/`fehlt_mb` | vertretbar |
| `auswahl.py:776` zwei Bestätigungen bei zwei Grenzen | vertretbar |
| `auswahl.py:876` `wartet` nach Bestätigung `null` | vertretbar; CB-7 beachten |
| `auswahl.py:967` Statusobjekt vor erstem Lauf | vertretbar |
| `auswahl.py:995` `revision`/`auswahl_id` im `stand` | vertretbar (Nachtrag in `data-model.md` nötig) |
| `app.py:634` Fehlercodes nur im Protokoll | vertretbar |
| `app.py:670` `ziel_fehlt` ohne Ziel-Kenntnis | zu grob, siehe CB-4 |
| `status.py:96` `nichts_zu_holen` | vertretbar, aber CB-5 |

## Testlücken, die Fehler verdecken

1. Kein Test für kaputtes `currentsong` zusammen mit rsync `--delete` (CB-1). `test_mpd_ohne_auskunft_loescht_nichts` prüft nur das Aufräumen.
2. Kein Test für `gekuerzt` zusammen mit Folgen-Ziel und gemischtem Fall (CB-2).
3. Kein Test für eine neue Revision während des Aufräumens (CB-3).
4. Kein Test für eine Bestätigung, die parallel zu einem laufenden Lauf eintrifft (CB-7).
5. Kein Test für `nichts_zu_holen` bei laufendem Sync (CB-5).
6. Kein Test für ein Hängen von MPD (CB-9).

## Geprüft, in Ordnung

- Leere, ungültige und gekürzte Nachricht: kein gültiger Eintrag, mehr als 1 % und mindestens 3 ungültige oder zu große Nachricht werden verworfen und überschreiben den Stand nie (`parse_auswahl`, `ha._auswahl`). Ohne gespeicherten Stand bricht der Lauf mit `auswahl_ungueltig` ab, ohne zu holen oder zu löschen.
- `liste_id`-Wechsel: fremde `liste_id` wird zurückgestellt, der alte Stand bleibt in Kraft, und die zurückgestellte Nachricht wird nach der passenden Konfiguration nachgereicht. Niedrigere Revision wird abgelehnt, gleiche ist still.
- Löschgrenzen: 25 % je Lauf, 25 % je 24 Stunden nur bei `zeit_ok`, unter 1 GB keine Grenze, Bestätigung als Obergrenze (`bytes + 2 %`, Namensmenge). Ein Plan, der darüber hinausgeht, wartet erneut. Die zwei Bestätigungen (Auswahl und rsync) behalten einander.
- Der Zustand `wartet` löscht nichts und holt ohne `--delete` nur `immer` und `tobie`, die ohne Löschen passen.
- Quelle leer oder nicht erreichbar: `quelle_leer`, kein Löschen. Ein Ordner, den die Quelle nicht liefert, ist `nicht_gefunden` und geschützt. Ein Parser-Fehler macht den Ordner ebenfalls `nicht_gefunden`, nicht „abgewählt“.
- Ordner-Namen: Dot, `@`, `#`, `$`, `_`, `eingang`, `/`, `\`, `..` und Steuerzeichen sind ungültig. Lokale Dot- und Systemordner werden nie als Kandidaten gescannt. Symbolische Verbindungen werden weder verfolgt noch gelöscht.
- Löschen ist umbenennen in `.loeschen-<n>`, dann entfernen. `currentsong` und `playlistinfo` werden direkt vor jedem Ordner neu gefragt. Ohne Auskunft bleibt der Ordner. Reste werden beim nächsten Lauf entfernt.
- Abbruch mitten im Aufräumen: `geloescht` wird gemeldet, MPD und Bibliothek werden neu eingelesen, und das Protokoll wird bei kontrolliertem Abbruch gespeichert. Der Neustart rechnet den Plan neu und ist idempotent.
- Platzprüfung: `statvfs`, Toleranz vor dem Löschen, strenge Prüfung danach, Abbruch `kein_platz` vor dem Holen. Die Löschliste ist durch den Plan begrenzt.
- Revision, Status und Ereignisse: Positionen in `uebersprungen` und `weggelassen_ab` sind Indizes im Array der Nachricht (auch bei ungültigen Einträgen davor). Der Status ist über Neustarts erhalten.
- Schreibbudget: `var/auswahl.json` wird je Annahme, Sync-Ende und Wechsel nach `wartet` geschrieben, nicht bei einem Wiederholungslauf im selben Zustand.
- Filterdatei: atomar, Rechte 600, vor jedem rsync neu, Maskierung von `*?[\` und Leerzeichen am Ende, Zeilen immer mit `+ ` oder `- `.
