# Lücke ohne Netz: Code-Review Box (N2)

Stand 09.12. · Prüfer: frischer Code-Reviewer, nur Lesen · Gegenstand: `git diff -- box/` (nicht committet) plus `box/tests/unit/test_session_luecke.py`, `box/tests/cuj/test_cuj27_luecke_ohne_netz.py`
Gegen: `docs/designs/luecke-ohne-netz.md` Rev. 2, `resolve.md` (Tabelle Box), `core-interface.md` 16 und 12.1, `mqtt-v1.md` (still, figur_liegt).
Läufe: `tests/unit` 4148 bestanden, 4 übersprungen; CUJ 27 grün. Eigene Probe-Tests (nicht im Repo) bestätigen CB-1 und CB-2.

## Befunde

### CB-1 (hoch): Wiedereintritt mit laufendem Holen bleibt beim alten K3-Pfad: die Lücke wird nach 2 min übersprungen (verletzt L1, 4.4)

- **Stelle:** `box/src/tobibox/session.py:858-870` (`_entscheiden`): Die neue Verzweigung gilt nur bei `z.holen is None or z.holen[0] != fehlt[0]`. Läuft das Holen für genau dieses Ziel, geht es weiter in `_warten_beginnen(..., art="nur_lesezeichen")` (K3). Der Ausgang liegt in `_ende_nach_warten` (ca. 1008-1016): `spaeter` gilt nur für `grund == "ende"` mit einem „späteren“ Grund. Bei `frist` (2 min), `netz` (10 min) und `ende(None)` (Lücke weiter da) wird mit `luecke_warten=False` übersprungen.
- **Szenario:** Box im Hotspot, ein Tobie wird aufgelegt, sein Zeiger liegt auf Track 2 von Folge 1, und der Track fehlt. Die Ziel-Phase holt gerade (`laeuft`) und braucht länger als 2 min (große Folge, langsamer Hotspot). Nach 2 min spielt die Box Folge 3 und speichert den Zeiger dort. Das Lesezeichen ist weg, obwohl das Holen noch läuft und der Teil gleich kommt. Probe-Test: `ZielHolen("lu", None, "laeuft")`, dann `auflegen`, dann Takt +125 s ergibt `spielt` mit `datei == "f3"`.
- **Design:** 4.4 und GB-1 in `resolve.md` sagen: Beim Auflegen auf fehlendem Teil gilt **nicht** K3, sondern das Warten am Ende aus 4.1 (Anfrage, stille Frist, stilles Warten). „K3 mit Skip bleibt nur, wenn das Ziel ‚kommt nie‘ meldet.“ Eine Einschränkung auf „ohne Holen“ steht dort nicht. 4.1 „mit Holen: unverändert“ betrifft den Eintritt aus dem Spielen, nicht den Wiedereintritt.
- **Der Umsetzer hat das selbst so festgehalten:** `test_session_ohne_ueberraschung.py` `test_w6_k3_zwei_minuten...`, `test_w7...` und `test_w10...` wurden so umgeschrieben, dass `ZielHolen(laeuft)` **vor** dem Auflegen kommt. Damit bleibt der Skip-Pfad grün. Das ist die Tarnung des Befunds (siehe auch CB-7).
- **Vorschlag:** In `_entscheiden` die Bedingung `z.holen is None or z.holen[0] != fehlt[0]` streichen. Der Zweig soll immer `_warten_am_ende(..., ohne_holen=not holt, ton=holt, leise=True)` aufrufen. Genau das macht `_start` (Zeile 632-640) schon richtig, auch mit Holen. Danach sind K3-Zweige (`art="nur_lesezeichen"`) mit `selbststart_erlaubt` praktisch tot (nur noch `kein_selbststart`/`stumm`, die oben schon abgezweigt sind). `_ende_nach_warten` bräuchte dann den Skip nur noch bei „kommt nie“ und „vergeblich“. Tests W6/W10 wieder auf „Auflegen vor `laeuft`“ und „nach `laeuft`“ prüfen, mit dem Soll „kein Überspringen nach 2 min“.

### CB-2 (mittel): „Zurück“ nach Wiedereintritt (Abheben/Auflegen, Hauptknopf nach Neustart, K3-Ausgang „später“) spielt nichts, nur Hinweiston

- **Stelle:** `session.py:858-870` und `_start` 628-641: `_warten_am_ende(..., ende=None, ...)`. `_springen` (1686-1688) ruft bei `delta < 0` und `beendet` `_zurueck_nach_ende`, und das braucht `z.ende` (1750-1752). Ist `ende is None`, kommt `TonSpielen("hinweis")` und die WARNING `zurueck_folge_fehlt`.
- **Szenario:** Tobie abheben, nach 3 min wieder auflegen (Zeiger auf fehlendem Track), Zurück drücken. Erwartet nach 4.2 „die Folge von vorn“. Probe-Test: ergibt `['hinweis']`, `modus` bleibt `beendet`, nichts spielt. Der Test `test_b_zurueck_spielt_die_folge_von_vorn` startet über `FolgeZuEnde`, dort ist `ende` gesetzt, deshalb fällt es nicht auf.
- **Vorschlag:** Beim Wiedereintritt `ende=(serie.id, datei)` setzen, wenn `datei in serie.folgen` (bei fehlender Folge die vorherige in `soll`, sonst `None` und `_zurueck_nach_ende` auf die Folge am Zeiger zurückfallen lassen). Test „Auflegen am Zeiger, Zurück“ ergänzen.

### CB-3 (niedrig): `luecke_still_seit` bleibt über ein langes Holen; danach zählt das stille Warten sofort nicht mehr als belegt

- **Stelle:** `session.py:1083-1095` (`_luecke_still_beginnen`, `seit = z.luecke_still_seit if ... else jetzt.mono`) und `_ziel_holen` (1960-1962, `luecke_still_seit` bleibt). Der Test `test_c_seit_bleibt_bei_wackligem_netz_innerhalb_derselben_luecke` hält das als gewollt fest.
- **Szenario:** Stilles Warten, nach 5 min läuft das Holen 40 min (Ring „lädt“), dann `ende(netz_weg)`. Das stille Warten beginnt wieder, aber `seit` ist 45 min alt, `idle.belegt` ist falsch, die Leerlauf-Frist (10 min) läuft sofort. Am Akku fährt die Box 10 min nach dem Netzverlust herunter, nicht „30 min wach“ (T1). Nach dem Herunterfahren ist der Zeiger gespeichert, es geht also nichts verloren; es geht um die zugesagte Wartezeit.
- **Einordnung:** T1/GB-12 sagen „ab Beginn des stillen Wartens, nicht verlängert durch Anfragen“. Ob lange Holen-Zeiten das „Konto“ verbrauchen sollen, sagt das Design nicht. Vorschlag: `seit` nur bei wackligem Netz **während der stillen Frist** behalten (kurze laeuft/ende-Wechsel), sonst nach einem Holen, das länger als z.B. 60 s lief, neu setzen. Oder im Design klarstellen und den Test beibehalten.

### CB-4 (niedrig): Ton `luecke` fehlt in `_TOENE_UNTER_STUMM`

- **Stelle:** `box/src/tobibox/core.py:44`. `holen`, `fehlt`, `unbekannt` und `gesperrt` werden unter „stumm“ zu `hinweis`, `luecke` nicht.
- **Szenario:** Heute nicht erreichbar, weil „stumm“ das Warten sofort beendet (`_stumm_beginnt`). Wird später ein Weg eröffnet, in dem ein `ZielHolen(ende)` nach „stumm“ noch durchkommt, spricht die Box unter „stumm“ „Hier geht es gleich weiter“.
- **Vorschlag:** `"luecke"` in die Menge aufnehmen (eine Zeile, Test in `test_core*`).

### CB-5 (niedrig): Konfig-Änderung im stillen Warten (Zuordnung entfernt oder umgestellt)

- **Stelle:** `session.py:2028-2061` (`_konfig_figur`): Der Zweig „Warten auf Medien“ gilt nur für `modus != "beendet"`. Im stillen Warten (`beendet`) fällt es in den Standardweg: Entfernte Zuordnung gibt `ft is None` und nichts passiert. Umgestellt auf ein anderes Ziel ruft `_start` (für `beendet` erlaubt) auf, das ist in Ordnung.
- **Szenario (nur gelesen, nicht gefahren):** HA entfernt die Zuordnung des liegenden Tobies, während die Box still wartet. Die Box bleibt im stillen Warten mit Status „wartet auf den Rest“ und wiederholt den Lauf alle 5 min, bis `gueltig` das offene Ziel verwirft. Das gab es schon im Warten am Ende mit Holen, nur dauert das stille Warten jetzt viel länger.
- **Vorschlag:** `luecke_still` wie OÜ-W11 behandeln (`_ohne_warten`, Stillsein `ohne_zuordnung`). Test in der Matrix (fehlt dort).

### CB-6 (niedrig, Designfrage): `nicht_eingerichtet` (keine `[sync]`-Konfiguration) gehört zu „später“

- **Stelle:** Design 4.3 listet `nicht_eingerichtet` unter „später“, umgesetzt in `session.py` (alles außer `GRUENDE_KOMMT_NIE`/`abgehoben`).
- **Szenario:** Eine Box ohne `[sync]` (Entwicklungsboard) kann einen fehlenden Teil nie bekommen. Früher sprang sie über die Lücke. Jetzt hängt sie an jeder Lücke, sagt „Hier geht es gleich weiter“ und wartet bis zu 30 min wach. Gleiches gilt für `quelle_fehlt` und `anmeldung`, solange die Ursache bleibt. Das ist so entschieden (R2), aber für `nicht_eingerichtet` ist es nie wahr.
- **Vorschlag:** Mit Tobias klären, ob `nicht_eingerichtet` zu „kommt nie“ wandert. Kostet eine Zeile in `GRUENDE_KOMMT_NIE`.

### CB-7 (niedrig): Testlücken und umgeschriebene Tests

- **Umgeschrieben und dabei Verhalten festgeschrieben, das CB-1 verdeckt:** `test_session_ohne_ueberraschung.py` W6, W7, W10 (`ZielHolen(laeuft)` vor das Auflegen verschoben). Kein Test deckt „Auflegen am Zeiger auf fehlendem Teil **bei laufendem Holen**, Takt +2 min, nichts springt“ ab.
- **Sonst plausibel umgeschrieben:** `"abbruch"` zu `"nicht_auf_nas"` (der alte Grund gibt es in `zielvermittlung.py` nicht; ein unbekannter Grund gilt jetzt als „später“, richtig nach 4.3). `test_teilfolge_ohne_holen...` auf E2, `test_folge_zu_ende_naechste_folge_fehlt_ohne_holen...` auf L2, `test_antwortfrist_folgen_tobie...` auf stilles Warten: alle gedeckt durch das Design. `conftest.SimPlayer` sendet jetzt `gen` und `teil` wie der echte Player: richtig.
- **Nicht getestet:** `app.py` Takt-Wiederholung (`LUECKE_WIEDERHOLUNG_S`, 1094-1101), `_sync_start_verworfen` mit `merke` (1252-1253), Ziel-Regel in `setze_netz` nur über einen Unit-Test (`test_sync.py`), nicht mit offenem Ziel im `app`-Takt. CUJ 27 deckt nur den Kern ab (Netz zurück als `BibliothekGeladen`).
- **Matrix aus Design 8 unvollständig:** fehlt „Konfig“ (CB-5), „Zurück nach Wiedereintritt“ (CB-2), „Wiedereintritt mit Holen“ (CB-1), „idle: wirklich 40 min bis aus“ (nur `belegt` geprüft).

## Zu den Prüfpunkten

- **(a)** Ja, Verstoß gegen L1: CB-1.
- **(b)** Übergang stilles Warten → `laeuft` → `ende(netz_weg)` → stilles Warten stimmt: `letzte_datei` und `medien_seit` werden gesetzt (`session.py:1960-1962`), Ansage nur einmal (`luecke_angesagt` bleibt bis `_start`/Abheben/neuer Track), Ton `holen` mit `HOLEN_TON_ABSTAND_S` über `holen_ton_zuletzt`, getrennt von `still_ton_zuletzt`. Einzige Abweichung: CB-3 (`seit`).
- **(c)** Gründe-Gruppen stimmen mit 4.3: kommt nie (plus `keine_auswahl`, harmlos, in `zielvermittlung.py` nur intern auf `nicht_in_auswahl` abgebildet), `ende(None)` mit fehlendem Teil beendet das Warten wie heute, `ersetzt`/`abgebrochen`/unbekannte warten still, `abgehoben` wie heute. Offen nur CB-6 als Designfrage.
- **(d)** `idle`: `belegt(z, jetzt)` mit `LUECKE_WACH_S`, alle Aufrufstellen übergeben `jetzt`. `app`: Wiederholung nur mit offenem Ziel und `luecke_still`, die Netz-Prüfung macht `Sync.takt` (`erlaubt(nur_ziel=True)`). `sync.setze_netz` ist richtig. `merke` bei verworfenem Start: sinnvoll. Ohne Test (CB-7).
- **(e)** `figur_liegt` kommt in `status.py:181-182` sobald ein `ZustandMelden` da ist (Figur nie `None` bei unbekannter/gesperrter Karte, `Figur(...)` wird in beiden Fällen gesetzt); `still = {"grund": "luecke"}` ohne `serie_id`/`folge`; `serie` bleibt über `serie_id` gefüllt. Test vorhanden.
- **(f)** Teilweise (CB-7): Die meisten Umschreibungen folgen dem Design; W6/W7/W10 verdecken CB-1.

## Was stimmt

- E2 (Liste immer vor der ersten Lücke gekürzt) ist konsistent umgesetzt (`_abspielen_ort`), `FolgeZuEnde(teil)` führt jede Lücke in die Sitzung; die Spielzeit läuft nirgends über eine Lücke.
- Ablauf 4.1 (Zeiger nicht neu gespeichert, `medien_ziel` = Ziel des Tobies mit `folge` bei Folgen-Tobie, `SyncBedarf` mit Lesezeichen, stille Frist ohne Ton `holen`, danach stilles Warten) und die Gleichheit `Ziel` über `serie_id`/`folge` greifen sauber.
- Stilles Warten (4.2): Hauptknopf-Zweig vor dem `medien_ziel`-Zweig, „Vor“ F2/T2 über `_luecke_vor`, Ring und Status, Abheben/anderer Tobie/Stumm/Lernmodus/Herunterfahren räumen über `_MEDIEN_AUS`/`_STILL_AUS` ab, keine hängenden Flags gefunden. `_takt` im stillen Warten tut nichts (keine 10-min-Netzfrist, keine Frist).
- `BibliothekGeladen` im stillen Warten: Teil da spielt ohne Polster und ohne Ton, nur mit `selbststart_erlaubt`; Fassungswechsel Box-Kopie/Original rechnet Track und Position um (`_luecke_fassung`, Test mit 117 s).
- „stumm“ an fehlender Folge: `gehalten`, Zeiger auf der fehlenden Folge. Restregel ohne Holen: Warten ohne Frist.
- Vertrag: `TonSpielen`-Literal, `ZustandMelden.still`, `SitzungGeaendert`, `mqtt-v1` und LED-Ring `STILL` stimmen mit core-interface 16/12.1 überein. `lautheit.json`, `make_sounds`, `make_sprache` ergänzt und im Test geprüft.
- Regression im Warten **mit** Holen: bis auf den Wiedereintritt (CB-1) unverändert; die bestehenden 4148 Unit-Tests laufen.
