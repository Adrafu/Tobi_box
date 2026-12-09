# Lücke ohne Netz: Abnahme N3 an Box 1

Stand 09.12. (vorbereitet, noch nicht begonnen) · Grundlage: `docs/designs/luecke-ohne-netz.md` Abschnitte 4 bis 6 · Code: N1 (HA), N2 (Box), Commits folgen.
Ablauf wie immer: ein Schritt im Chat, Tobias meldet, dann der nächste. Netz: Handy-Hotspot; „Netz weg“ heißt Hotspot aus.
Reihenfolge des Einspielens (E8): **zuerst HA** (HA-Terminal, von GitHub), dann Box 1.

Hilfsbefehl auf dem Pi (wie P1-A): `ende <s>` springt auf `<s>` Sekunden vor das Ende des laufenden Tracks.
Journal: `journalctl -u tobiboxd -f -o short-precise | grep -E "medien_warten|luecke|still|ring|ziel|folge_zu_ende|zeiger"`

| Nr. | Schritt | Erwartung | Ergebnis |
|---|---|---|---|
| 1 | HA einspielen, Neustart nach Tobias' Ja; Geräte-Seite ansehen | Karte Box 1 wie vorher, kein Fehler im HA-Protokoll | |
| 2 | Box 1 aktualisieren (`git pull`, `sudo deploy/pi/install.sh`) | Dienst `bereit`, kein ERROR | |
| 3 | Folgenende mit liegendem Tobie: kurze vollständige Folge bis zum Ende laufen lassen (`ende 5`), Tobie liegen lassen | HA: „Box 1: Die Folge ist zu Ende. Der Tobie liegt noch auf.“; nach Abheben: „… Es liegt kein Tobie auf.“ | |
| 4 | Track-Lücke ohne Netz (CUJ P1A-B2): Test-Karte auf neue Folge, nach dem Start `ende 30`, Hotspot aus, Track-Ende abwarten | 5 s still (Ring „spielt“), dann Ansage „Hier geht es gleich weiter.“, Ring `still`; HA „„Serie“ wartet auf den Rest. Der Tobie kann liegen bleiben.“ und „nicht im WLAN“; Zeiger auf dem fehlenden Track | |
| 5 | Hauptknopf im stillen Warten | Ansage noch einmal, kein Sprung | |
| 6 | Abheben, 3 min warten, wieder auflegen (Netz weiter aus) | kein Sprung über die Lücke; nach 5 s stilles Warten, Zeiger unverändert (GB-1) | |
| 7 | Hotspot wieder an, Tobie liegt | Ton `holen`, Ring `laedt`; spielt von selbst am fehlenden Track weiter | |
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
