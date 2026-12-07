# Lautheitsangleich auf dem NAS einrichten (AP 3.9, D6)

*   **Status:** Entwurf, noch nicht am NAS durchgegangen.
*   **Zielgruppe:** Tobias. Die Schritte am NAS kann nur er ausführen.
*   **Gehört zu:** `docs/designs/box-software.md` (D6, AP 3.9), `docs/egm/lautheit/design_draft.md` (Änderungen, Kosten), `docs/egm/lautheit/fakten.md`.
*   **Dateien:** `deploy/nas/Dockerfile`, `lautheit.sh`, `crontab`, `compose.yaml`.

Wo eine Angabe nicht sicher ist, steht **„bitte am Gerät prüfen“**.

## 1. Was der Container tut

Alle 15 Minuten sucht er in der Freigabe `medien/` nach Tondateien (`mp3`, `m4a`, `flac`, `ogg`, `opus`), die **älter als 30 Minuten** sind,
und schreibt ReplayGain-Tags hinein (Ziel −18 LUFS, je Titel, nicht je Album). Dateien, die schon Tags haben, lässt `rsgain` aus (`-S`).

Er fasst **nie** an: `.box/` (Box-Kopien), `_upload/`, `_papierkorb/`, `eingang`, alles mit `.`, `_`, `@`, `#` oder `$` am Anfang.
Den Eingang und `hoerkopien/` bindet er gar nicht erst ein.

**Achtung, Folgen:** Eine getaggte Datei ändert Größe und Änderungszeit. Darum baut HA ihre Box-Kopie neu, und die Boxen holen
die Datei noch einmal. Darum läuft der erste Durchgang in Stufen (Abschnitt 5). Einzelheiten: `docs/egm/lautheit/design_draft.md`, Abschnitt 4.

## 2. Voraussetzungen

1.  Container Station ist auf dem QNAP installiert (bitte am Gerät prüfen: App Center, „Container Station“). Fehlt sie, dort installieren.
2.  Das NAS hat Internet (der Bau lädt `rsgain` von GitHub und Pakete von Debian).
3.  Du kennst den Pfad der Freigabe auf dem NAS, z. B. `/share/<freigabe>/tobibox/medien` (bitte am Gerät prüfen: Dateistation, Eigenschaften des Ordners).
4.  Der Container läuft als Konto mit Schreibrecht auf `medien/`. Container Station läuft meist als Administrator; die Rechte der Dateien bleiben beim Taggen erhalten.
    Ob der QNAP-Konto-Rechtemodell hier etwas verlangt, bitte am Gerät prüfen.

## 3. Dateien aufs NAS bringen

1.  Den Ordner `deploy/nas/` aus dem Repo (nur diese vier Dateien: `Dockerfile`, `lautheit.sh`, `crontab`, `compose.yaml`) in einen eigenen Ordner auf dem NAS legen,
    z. B. in einen Ordner `lautheit` außerhalb von `medien/` (**nicht** in die Freigabe `medien/`).
2.  In `compose.yaml` die Zeile unter `volumes:` anpassen: `<freigabe>` durch den echten Namen ersetzen. Es bleibt genau eine Einbindung, nur `medien`.

## 4. Container anlegen

1.  Container Station öffnen, Anwendungen, „Erstellen“, den Ordner mit `compose.yaml` wählen (bitte am Gerät prüfen: Menü „Applications“ und „Create“).
    Der Name ist `tobibox-lautheit`.
2.  Container Station baut das Bild (Dockerfile) und startet es. Beim Bau prüft `sha256sum`, dass das `rsgain`-Paket das erwartete ist; schlägt das fehl, **nicht** umgehen, sondern melden.
3.  Zwischen Bau und Start: Zeile `MAX_DATEIEN` in `compose.yaml` steht auf **20**. Das ist Absicht (Abschnitt 5).

## 5. Erster Durchgang in Stufen

Vorher: Nimm dir einen Tag, an dem die Box nicht gebraucht wird. HA und Box 1 sollen laufen, damit du die Wirkung siehst.

1.  **Nur messen (Trockenlauf).** In `compose.yaml` `PROBE: "1"` und `MAX_DATEIEN: "5"`, Container neu erstellen. Im Protokoll (Container, „Protokoll“) steht eine Zeile
    `Lauf Start: Kandidaten=…` und die Messwerte von `rsgain`. Es wird **nichts** geschrieben.
    Prüfen, ob schon getaggte Dateien nicht erneut auftauchen (**bitte am Gerät prüfen**, ob `-S` das im Messmodus tut).
    Notiere die Dauer (`Lauf Ende … (…s)`): So lange brauchen 5 Dateien.
2.  **Fünf Dateien schreiben.** `PROBE: "0"`, `MAX_DATEIEN: "5"`. Nach dem ersten Lauf:
    *   Am Mac: `ffprobe -hide_banner -show_entries format_tags <datei>` zeigt `REPLAYGAIN_TRACK_GAIN` und `REPLAYGAIN_TRACK_PEAK`.
    *   Zweiter Lauf in 15 Minuten: dieselben Dateien bleiben unverändert (Änderungszeit gleich), die nächsten fünf kommen dran.
    *   In HA, Technik-Seite: die Folgen mit Box-Kopie erscheinen kurz als „veraltet“ und werden neu gebaut. Das ist erwartet.
    *   An Box 1 den Sync beobachten: kein `kein_platz`.
3.  **Mehr.** `MAX_DATEIEN: "20"`, dann „50“, jeweils über Nacht. Das Protokoll sagt die Dauer je Lauf; ist sie länger als 15 Minuten, überspringt der nächste Lauf (`Lauf uebersprungen`), das ist in Ordnung.
4.  **Alles.** Wenn nichts schief ging: `MAX_DATEIEN: "0"`. Danach ist der Container im Dauerbetrieb und taggt nur noch neue Dateien.

Die Werte stehen in `compose.yaml` unter `environment:`. Nach jeder Änderung den Container neu erstellen (Container Station: „Neu erstellen“ bzw. `docker compose up -d`, bitte am Gerät prüfen).

## 6. Woran du siehst, dass es läuft

*   Im Protokoll alle 15 Minuten zwei Zeilen: `Lauf Start: Kandidaten=…` und `Lauf Ende: OK (…s)`.
*   `Lauf Ende: FEHLER Code=…`: ein Teil der Dateien ging nicht (kaputte Datei, kein Schreibrecht). Die rsgain-Zeilen darüber nennen die Datei. Der Lauf macht mit den übrigen weiter.
*   Eine Datei prüfen: `ffprobe` wie oben.

## 7. Zusammenspiel mit MPD und der Lautstärke

*   MPD wendet ReplayGain je Titel an (`replaygain "track"`, `replaygain_preamp 0`, `replaygain_missing_preamp -6`, `replaygain_limit yes` in `deploy/pi/mpd.conf`).
    Der Test `box/tests/unit/test_replaygain_config.py` prüft diese Zeilen.
*   Dateien ohne Tags spielt MPD um 6 dB leiser. Das gleicht sich aus, sobald der Container sie getaggt hat.
*   ReplayGain ändert nur die Grundlautstärke. Die Lautstärke-Regel der Box (Drehregler, Obergrenze) bleibt darüber bestehen.
*   Positiver Gain ist möglich. `replaygain_limit` schützt vor Übersteuern; die Obergrenze am Ausgang (ALSA) bleibt.
*   Eine Datei, die die Box vor dem Taggen geholt hat, wird einmal nachübertragen. Das ist hingenommen.

## 8. Zurück und Abbruch

*   Container anhalten: Container Station, `tobibox-lautheit`, „Stoppen“. Schon getaggte Dateien bleiben getaggt (nichts wird zurückgenommen).
*   Tags wieder entfernen gibt es hier nicht. (`rsgain custom -s d <Datei>` würde sie löschen; nur nach Rücksprache.)
*   Die Version von `rsgain` steht im Dockerfile (`RSGAIN_VERSION`, `RSGAIN_SHA256`). Ein Update ist eine bewusste Änderung; die Prüfsumme gibt die GitHub-Seite des Pakets an.
