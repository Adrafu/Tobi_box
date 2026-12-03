# Ladeschutz: Einspielen und Abnahme LS4

Stand 03.12. · Projektleitung · Grundlage: `docs/designs/akku-ladeschutz.md` (Rev. 2.2, Abschnitte 7, 9 und 11), Stand `94b450b`.

Wir gehen die Schritte **gemeinsam im Chat** durch, einen nach dem anderen (CLAUDE.md). Jeder Schritt nennt Befehle und was
Tobias sehen soll. Ergebnisse trägt die Projektleitung hier ein. Nichts wird nebenher im HA oder am Pi geändert.

## Festlegungen der Projektleitung (PL, 02.12.)

- **Kein Schritt im Broker.** Das Mosquitto-Add-on hat keine eigene Zugriffsliste (Befund B1 der Abnahme AW5,
  `docs/egm/auswahl-je-box/abnahme_aw5.md`): Jedes angemeldete Konto darf alles, die Box liest `tobibox/<box>/vorgaben` ohne
  Änderung. Damit entfällt auch der Neustart des Add-ons aus Design 7. Die Zeile im Beispiel `accesscontrollist.example` gilt erst,
  wenn eine Zugriffsliste eingerichtet wird.
- **Reihenfolge:** HA, dann Pi (Design 7). Eine Box ohne neuen Stand ignoriert das Thema; HA ohne neue Box zeigt keine Hinweise.
- **AW5 läuft auf demselben Pi.** Eingespielt wird gemeinsam mit AW5 nach dem großen Sync (Schritt 1); ein früheres Einspielen
  am Pi würde den Sync unterbrechen.
- **Tests vorher:** Box 3867, Integration 2704, Seite 1010 grün; auf dem Einspielstand `49c1bd8` (sauberer Worktree, AW5): Box 3869, Integration 2704, Seite 1010 grün (rot nur der ogg-Test, ffmpeg am Mac ohne libvorbis). Nicht
  gelaufen: Tests mit echtem Mosquitto am Mac (nicht installiert) und der Browserlauf (Playwright fehlt); beides deckt diese
  Abnahme am echten System ab.
- **Ladeschutz an Box 1 ist seit 10:58 von Hand an.** Der neue Stand findet ihn also schon an und setzt beim Start nichts.

## Schritte

| Nr. | Schritt | Soll | Ergebnis |
|---|---|---|---|
| 1 | HA und Pi einspielen | **Gemeinsam mit AW5 (Abstimmung mit der Projektleitung AW5, 02.12.):** nach dem Ende des großen AW5-Syncs, Stand `49c1bd8` oder neuer (enthält `94b450b`), HA mit Neustart nach Tobias' Ja, dann Pi (`git pull`, `sudo deploy/pi/install.sh`). Geführt im AW5-Chat; LS4 geht danach mit der Prüfung weiter. Nie HA ohne Neustart einspielen (die Seite käme sofort neu, das Backend bliebe alt). Prüfung nach dem Einspielen: Im Protokoll kein Fehler von Tobi Box. Seite „Geräte“ → Box 1: Zeile „Ladeschutz (lädt nur bis etwa 80 %)“, **An** hervorgehoben, noch keine Hinweise (Box alt). Am Gerät „Tobi Box …“ die Auswahl „Ladeschutz“ mit „An“ | Eingespielt durch AW5 (02.12., ca. 22:40), Stand `49c1bd8`: HA über das HA-Terminal (Sicherung `/config/tobibox_sicherung/2026-12-02_2232.tgz`), Neustart mit Ja, Protokoll nur die übliche Warnung „custom integration“; Pi `git pull` a8b7658 → 49c1bd8, `install.sh` ohne Fehler. Prüfung der Seite folgt in Schritt 2 |
| 2 | Pi läuft neu | Nach dem Einspielen (Schritt 1): Im Protokoll keine Zeile `power`/`ladeschutz`/`gesetzt` (Ist war schon an). HA: kein Hinweis unter der Zeile; Akku-Zeile „am Strom“ | **Bestanden (03.12.).** Am Pi keine Zeile mit `ladeschutz` im Protokoll seit dem Start, `battery_input_protect_enabled: true`. Seite Box 1: „Akku 79 %, am Strom“, Zeile „Ladeschutz (lädt nur bis etwa 80 %)“ mit **An** hervorgehoben, kein Hinweis. Dass die Box den neuen Stand wirklich ausführt, zeigt erst Schritt 3 (die Seite sieht mit alter und neuer Box gleich aus) |
| 3 | 24 Stunden aus | In HA „24 Stunden aus“. Binnen 10 s: Protokoll `gesetzt` (`grund` `neu`), am Pi `get battery_input_protect_enabled` → `false`. Seite: „Aus bis morgen, HH:MM Uhr, dann wieder an.“, kein Hinweis „noch nicht übernommen“ | **Bestanden (03.12., 12:55 Uhr).** Protokoll: `ladeschutz` `vorgaben` `angenommen` (`aus_bis`, `bis` 1796385328 = 04.12., 12:55:28 Uhr, genau +24 h), 2,7 s später `power` `ladeschutz` `gesetzt` (`an` false, `ist_vorher` true, `grund` `neu`); am Pi `false`. Seite: „24 Stunden aus“ hervorgehoben, „Aus bis morgen, 12:55 Uhr, dann wieder an.“, kein Hinweis. Damit ist auch belegt, dass die Box den neuen Stand ausführt |
| 4 | Wieder an | In HA „An“. Binnen 10 s `true`, Hinweis weg | **Bestanden (03.12., 13:05 Uhr).** Protokoll: `vorgaben` `angenommen` (`an`, `bis` null), 4,8 s später `gesetzt` (`an` true, `ist_vorher` false, `grund` `neu`); am Pi `true`. Seite: „An“ hervorgehoben, Satz „Aus bis …“ weg, Akku „91 %, am Strom“ (Schutz an und über 77 %: sofort `laedt = false`) |
| 5 | Entität | In HA an der Auswahl „Ladeschutz“ „Aus“ wählen: Seite zeigt **Aus**, am Pi `false`. Zurück auf „An“ | **Bestanden (03.12., 13:07 Uhr).** Auswahl „Ladeschutz“ am Gerät auf „Aus“: Protokoll `vorgaben` `angenommen` (`aus`), 1,9 s später `gesetzt` (`an` false, `grund` `neu`); am Pi `false`. Seite: „Aus“ hervorgehoben, Akku „91 %, lädt“ (+3 Punkte gegenüber 15 min vorher). Zurück auf „An“: am Pi `true` |
| 6 | Neustart (M3) | `sudo reboot` am Pi. Nach dem Start: Protokoll `gesetzt` mit `grund` `start` (PiSugar war nach dem Neustart aus) oder nichts (war an); am Pi `true` | **Bestanden (03.12., 13:10 Uhr).** Nach `sudo reboot`: am Pi `true` (der PiSugar behält die Einstellung über den Neustart), keine Zeile `gesetzt`. Keine Zeile `vorgaben`: die Box schreibt sie nur, wenn sich das Soll ändert, und „an“ ist schon der Startwert (`ladeschutz.py`). Die Box war nach knapp 2 min wieder mit HA verbunden (`ha` `verbunden` bei mono 117 s), bis dahin zeigte HA „nicht verfügbar“; danach online. Der Fall „PiSugar nach dem Start aus“ (`grund` `start`) kam nicht vor; abgedeckt durch die Tests |
| 7 | „lädt“ / „am Strom“ | Nach 15 min am Strom: Akku-Zeile bleibt „am Strom“ (Schätzung `laedt = false`). Optional: Strom ab → Anzeige ohne „am Strom“ | **Teil „lädt“ gesehen (03.12.):** Schutz aus seit 12:55 Uhr (Schritt 3), Seite 12:55 „87 %, am Strom“, kurz darauf „91 %, am Strom“, vor 13:05 Uhr (Schritt 4) **„lädt“**, also binnen etwa 10 min. Vorher galt `laedt = false` (Schutz an); umgeschaltet wird erst bei mindestens +3 Punkten gegenüber 15 min vorher, dazwischen bleibt der alte Wert stehen. Teil „am Strom“ mit Schutz an: siehe Schritt 2 (79 %, am Strom) |
| 8 | Ablauf 24 h (optional, G16) | Nur nach Tobias' Ja: von Hand `tobibox/box1/vorgaben` mit `aus_bis = jetzt + 120 s` veröffentlichen; nach 2 min schaltet die Box selbst wieder an (`abgelaufen`) | **Ausgelassen (Tobias, 03.12.).** Der Ablauf ist in den Tests der Box und der Integration abgedeckt; im Alltag zeigt er sich beim ersten echten „24 Stunden aus“ |
| 9 | M1 von unten (später) | Box ohne Strom auf etwa 60 % entladen, mit Schutz anstecken: Seite „lädt“, dann bei etwa 80 % „am Strom“; Mitschrieb wie am 02.12. | Offen (später, braucht einen entladenen Akku) |
| 10 | Box 2 | Sobald Box 2 läuft: Schritte 2 bis 6 dort; Schwelle prüfen (Design 12) | Offen (Box 2 läuft noch nicht) |

## Befunde

| Nr. | Befund | Folge |
|---|---|---|
| – | Keine Befunde. Beobachtungen: Nach `sudo reboot` zeigt HA knapp 2 min „nicht verfügbar“, bis die Box verbunden ist (wie bisher). Nach dem Ausschalten des Schutzes bei etwa 87 % kam „lädt“ nach etwa 10 min (gewollte Trägheit der Schätzung) | keine |

## Ergebnis

**LS4 an Box 1 abgenommen (03.12., Tobias).** Schritte 1 bis 6 bestanden, Schritt 7 in beiden Teilen gesehen, Schritt 8 ausgelassen.
Damit sind auch der Browserlauf der Seite und das Zusammenspiel mit dem echten Mosquitto am echten System gezeigt. Offen bleiben
Schritt 9 (M1 von unten) und Schritt 10 (Box 2); beide sind eigene Termine und halten den Ladeschutz nicht auf.
