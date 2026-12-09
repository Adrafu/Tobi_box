# Gesprochene Box-Töne

Zweiter Satz Töne neben den Melodie-Tönen in `box/sounds/`. Dieselben Dateinamen, dazu
die Prüfpunkt-Töne der Status-Karte (`pruef_<punkt>_ok`, `pruef_<punkt>_fehler`,
`pruef_leser_simulation`). Auswahl in der TOML-Konfiguration: `[toene] ordner = "../sounds/sprache"`.

- **Stimme:** Piper (`piper-tts`, GPL-3.0, nur Werkzeug) mit der deutschen Stimme
  `de_DE-thorsten-medium` aus `rhasspy/piper-voices` (Hugging Face).
- **Lizenz der Stimme:** Thorsten-Voice von Thorsten Müller, **CC0** (gemeinfrei).
  Quelle: <https://github.com/Thorsten-Voice/Thorsten-Voice>. Die erzeugten Dateien sind frei nutzbar.
- **Format:** WAV, mono, 16 Bit, 22050 Hz (wie die Melodie-Töne).
- **Erzeugen:** `python box/tools/make_sprache.py` (im Container; Texte stehen als Tabelle im Skript).
  Ersatz ohne Piper: `--engine espeak` (`espeak-ng`, Stimme `de`).
- Dieselben Texte und Stimme erzeugen auch `box/medien-sprache/`.
- **Lautheit (Entscheidung J, 09.11.):** Jeder Satz liegt bei -18 LUFS (Zielwert von ReplayGain 2.0 und
  `rsgain`), gemessen mit `box/tools/lautheit.py`; Werte und Prüfsummen in `box/lautheit.json`.
- **`hinweis.wav`** (Entscheidung T, 10.11.): kein gesprochener Text. Die Datei ist byte-gleich mit `box/sounds/hinweis.wav` (weicher Zweiklang 660 Hz dann 880 Hz, etwa 0,4 s, -18 LUFS; seit 11.11., vorher 0,1 s und bei der Mac-Abnahme nicht hörbar); `make_sprache.py` kopiert sie (`TOENE_OHNE_SPRACHE`). Pegelregel `hinweis_pegel` unverändert.
- **`holen.wav`** (W1, 04.12., Entscheidung E7): „Ich hole das Hörspiel erst.“ Der Ton, wenn die Box ein fehlendes Ziel erst vom NAS holt (Beginn des Wartens, Start aus dem Stillsein, Pause am Ende des Vorhandenen). **Vorerst kein gesprochener Text:** die Datei ist byte-gleich mit `box/sounds/holen.wav` (kurzer, freundlicher Dreiklang aufwärts, -18 LUFS), `make_sprache.py` kopiert sie (`TOENE_OHNE_SPRACHE`). Die gesprochene Fassung steht noch aus.
- **`unbekannt.wav`, `gesperrt.wav`, `fehlt.wav`** (Ohne Überraschung, 04.12., OÜ-A4, OÜ-A5, OÜ-A8): „Diesen Tobie kenne ich noch nicht.“ / „Diesen Tobie kann ich nicht lesen.“ / „Dieses Hörspiel ist noch nicht auf der Box.“ Die Texte stehen in `make_sprache.py` (`TOENE`). **Gesprochen mit Piper** (Thorsten, 05.12.): erzeugt mit `python box/tools/make_sprache.py --nur-ton unbekannt --nur-ton gesperrt --nur-ton fehlt`, danach `tools/lautheit.py --manifest`. Die alte gesprochene `unbekannt.wav` („Hier ist eine Überraschung“) ist ersetzt. Hinweis: Ein voller Lauf `--nur toene` bricht mit piper 1.9 bei `start` ab (Piper normiert selbst auf Vollaussteuerung, es fehlen 0,59 dB); die übrigen Töne bleiben darum, wie sie sind.
- **`luecke.wav`** (Lücke ohne Netz, 09.12.): „Hier geht es gleich weiter.“ Die einmalige Ansage je Lücke, wenn die Box an einem fehlenden Teil still wartet (kein Netz, Teil noch nicht da). Der Text steht in `make_sprache.py` (`TOENE`), gesprochen mit Piper (`de_DE-thorsten-medium`, -18 LUFS); unter „stumm“ spielt der Hinweiston wie bei `fehlt`.
- **`lader.wav`** (Ein/Aus, 10.11.): „Strom ist da.“ Der Ton beim Andocken der laufenden Box; er spielt mit dem leisen Pegel von `hinweis` und nie in Leise-Zeiten. Einzeln mit den Funktionen von `make_sprache.py` erzeugt (Piper `de_DE-thorsten-medium`, -18,0 LUFS).
- **`akku_warnung.wav`** (Entscheidung Z, zweite Stufe, 11.11.): „Mein Akku wird leer. Bitte bald laden.“ Die einmalige Warnung bei 10 % Akku ohne Strom; das Hörspiel läuft danach weiter. Normaler Ton-Pegel (Grenze gilt, unter „leiser“ begrenzt), unter „stumm“ spielt der Hinweiston. Einzeln mit den Funktionen von `make_sprache.py` erzeugt (Piper `de_DE-thorsten-medium`, -18,0 LUFS, 2,3 s, mit 0,15 s Vorlauf).
- **`gute_nacht.wav`** (Entscheidung R, 10.11.): „Gute Nacht! Ich spiele noch ein bisschen.“ Die Durchsage beim Auflegen der Gute-Nacht-Karte; normaler Ton-Pegel (Grenze gilt, unter „leiser“ begrenzt), unter „stumm“ keine Durchsage. Einzeln mit den Funktionen von `make_sprache.py` erzeugt (Piper `de_DE-thorsten-medium`, -18,0 LUFS, 1,9 s).

**Vorlauf (11.11.):** Alle Töne beginnen mit 0,15 s Stille (`VORLAUF_S` in `tools/make_sounds.py`, auch von `make_sprache.py` genutzt), weil die Tonausgabe am Mac den Anfang verschluckt (bei `lader` fehlte das „S“). Die Stille am Ende kommt weiter aus `pad 0 0.15` im `kommando` der Mac-Konfiguration.
