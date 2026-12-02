# Code-Review AW4 „Auswahl je Box“, Seite (Goldfisch)

Geprüft: die nicht eingecheckten Änderungen an `texte.js`, `bausteine.js`, `tobibox-app.js`, `seiten/serie.js`, `seiten/bibliothek.js`, `seiten/geraete.js` und den Tests.
Gegen: Design `auswahl-je-box.md` (6, 4.6, 5.4, 5.6), Vertrag `ha-websocket-v1.md` (3.11, 3.16 Nr. 67/68, 4.12, 7, 14.1, 14.2), Backend `hub.py`, `auswahl.py`, `websocket_api.py`.

## Testläufe (einmal, vor jeder Änderung)

| Datei | Tests | pass | fail |
|---|---|---|---|
| `bibliothek.test.mjs` | 54 | 54 | 0 |
| `geraete.test.mjs` | 55 | 55 | 0 |
| `serie.test.mjs` | 76 | 76 | 0 |
| `texte.test.mjs` | 33 | 33 | 0 |
| `panel.test.mjs` (zusätzlich, hat 2 neue Zeilen) | 82 | 82 | 0 |

## Gesamteindruck

Die Seite folgt dem Vertrag sauber:
- **Befehle und Rechte:** Befehl 67 geht als `alltag`, Befehl 68 und das Feld Altersgrenze gibt es nur für `admin`. Ein Nicht-Admin sieht weder das Feld noch den Knopf „Bestätigen“ (`geraete.js:608`, `_auswahl`: `this.ctx.admin ? this._alterFeld() : nothing`).
- **Fähigkeit `auswahl`:** Ohne sie entfallen Häkchen, Filter, Zeile, Hinweise und der Abschnitt. Das Thema `auswahl` wird nicht abonniert (`tobibox-app.js:271`). Der Filter wird nicht gesendet (`listenAnfrage` mit `ohneAuswahl`).
- **Abo:** Es gibt keine doppelten Abos. `start()` meldet vorher ab (`_awAb?.()`), `stop()` ebenfalls.
- **Altersgrenze:** Die Vorschau läuft über `nur_pruefen`. Die Schwelle ist ≥ 10 % der Einträge (`fragtNach`). Bei gesperrter Auswahl entfällt die Vorschau richtig, denn `vorschau_alter` würde dort `konfig_nicht_bereit` melden (`auswahl.py:884`).
- **Sperre:** Sie wird nur über `einstellungen/set auswahl_alter` aufgehoben (`frageSperre` → `_alterSpeichern`).
- **Fehler:** `nichts_wartet` und `stand_veraltet` zeigen eigene Texte und laden `boxen/list` neu (`ladeBoxen`). `konfig_nicht_bereit` kommt über `fehlerText` und hat den Satz mit dem Verwalter. `box_offline`, `mqtt_nicht_verbunden` und `unauthorized` laufen über `fehlerText` mit dem Box-Namen.
- **Ereignisse:** `auswahl.geaendert` und `snapshot` aktualisieren die Zeile. Ein fehlendes `auswahl_alter` im Ereignis lässt den alten Wert stehen (getestet). `boxen.geaendert` ersetzt das Box-Objekt samt `auswahl`.
- **Texte:** Sie sind deutsch und einfach. Es kommt kein echter Name vor, die Box-Namen kommen aus `anzeige`, `anzeigename` oder `box`. Das GB-Format ist dasselbe wie in `technik.js:352`.

## Befunde

| Nr. | Schwere | Datei:Zeile | Befund | Vorschlag |
|---|---|---|---|---|
| AS-1 | mittel | `geraete.js:664` (`frageSperre`), `texte.js:1188` (`gesperrt.frage_text`), `texte.js:1184` (`gesperrt.admin`) | Der Knopf „Sperre aufheben“ setzt still die Altersgrenze auf den Wert, den die Seite gerade kennt, und die Rückfrage nennt ihn nicht. Der Sperrzustand entsteht, weil `auswahl.json` und `.bak` verloren sind. Dann liefert `einstellungen/get` den Standardwert `auswahl_alter = null` (`auswahl.py:461`), also steht im Feld „Aus“. `setze_alter` übernimmt genau diesen Wert und rechnet sofort neu (`auswahl.py:897-915`). Ein Admin, der vorher „6 Jahre“ eingestellt hatte, hebt die Sperre auf und entfernt damit unbemerkt die Altersregel für beide Boxen. Das Design sagt: „die Altersgrenze ist dann wieder ein **bewusst gesetzter** Wert“ (4.6). Die Text-Zeile „wähle einen Wert oder tippe auf Sperre aufheben“ erweckt außerdem den Eindruck, der Knopf behalte etwas. | In die Rückfrage den Wert schreiben („Die Altersgrenze wird dabei auf ‚Aus‘ gesetzt“ bzw. „auf N Jahre“). Besser: den Knopf nur anbieten, wenn der Admin im Feld einen Wert gewählt hat (oder das Blatt hat selbst eine Auswahl 0 bis 18 / Aus). Den Satz in `gesperrt.admin` klarer fassen. Test dafür ergänzen. |
| AS-2 | niedrig bis mittel | `geraete.js:563-577` (`bestaetige`, `finally { this._bestaetigt.delete(...) }`) | Das Doppel-Tippen **während** der Anfrage ist abgefangen (`_bestaetigt`, `disabled`). Nach der Antwort `{}` wird der Knopf aber sofort wieder frei, obwohl `box.auswahl.wartet` bis zum nächsten Status der Box unverändert dasteht. Der Vertrag sagt zu Nr. 68: „Idempotent: nein“. HA prüft vorab nur gegen den **gemeldeten** Stand (3.16), und der ist noch der alte. Ein zweiter Tipp (oder ein Tipp vom zweiten Handy) sendet daher einen zweiten `loeschen_bestaetigen` an die Box. Die Box startet damit womöglich einen weiteren Sync. Außerdem sieht Tobias nach dem Tipp bis zum Status nur ein kurzes „Bestätigt“ und danach weiter „Box wartet auf Bestätigung“ mit aktivem Knopf. | Nach Erfolg den Zustand für diese `box + revision + bytes + anzahl` merken und den Knopf mit Text „Bestätigt, die Box löscht gleich“ sperren, bis `wartet` sich ändert oder verschwindet. Der Merker darf nicht an die Seiteninstanz gebunden sein, sonst geht er beim Seitenwechsel verloren (besser im Speicher der App oder anhand `wartet`). Test: zweimal tippen nacheinander gibt genau einen Befehl 68. |
| AS-3 | niedrig | `geraete.js:259-267` (`auswahlHinweise`), `texte.js:1209` (`abgelehnt_zeit`) | Der Hinweis „Eine Box hat die Auswahl abgelehnt, weil sie älter wirkt … Vielleicht geht die Uhr von Home Assistant falsch“ wird auch bei `revision_zu_niedrig` gezeigt. Das Design verlangt nur `liste_id_fremd` (6, 5.6). Der Hinweis hat keine Box, keine Handlung und bleibt stehen, bis die Box eine neue Auswahl annimmt. Für Eltern ist er nicht verwertbar. Zusätzlich kennt `texte.js` keinen Namen der Box dazu. | Entweder streichen (Verhalten wie Design) oder den Box-Namen ergänzen und im Design (6) nachtragen. Entscheidung bei Tobias. |
| AS-4 | niedrig | `bibliothek.js` (Plakette), `serie.js:567-585`, `tobibox-app.js:_aufnehmen` (kein Zweig für `auswahl`) | Das Ereignis `auswahl.geaendert` erreicht nur die Seite „Geräte“. Ändert sich die Auswahl durch einen anderen Admin (Altersgrenze) oder durch eine Prüfung, bleiben die Plaketten in der Bibliothek und die Zeile „Auf den Boxen: wegen des Alters“ im Kopf einer offenen Serienseite bis zum nächsten Laden alt. Der Vertrag nennt das Ereignis nur als Hinweis (4.12), und das Design verlangt hier nichts. Die Anzeige ist also nicht falsch, nur möglicherweise veraltet. | Bei `auswahl.geaendert` auf der Bibliothek still neu laden (wie `neuLaden`) oder bewusst so lassen und in der Doku vermerken. |
| AS-5 | niedrig (Tests) | `geraete.test.mjs`, `serie.test.mjs` | Lücken bei Fehlern und Rechten: (a) Es gibt keinen Test, dass ein zweiter Tipp auf „Bestätigen“ nur einen Befehl 68 schickt. Der Schutz `_bestaetigt` ist ungeprüft. (b) Es gibt keinen Test, dass nach einem Ereignis `boxen.geaendert` ohne `wartet` der Hinweis und der Knopf verschwinden. (c) Es gibt keinen Test für `konfig_nicht_bereit` bei Altersgrenze oder Bestätigen (Feld und Knopf `disabled` bei `ctx.gesperrt`). (d) Es gibt keinen Test für `box_offline` und `unauthorized` bei Nr. 68. (e) Beim Ereignis `gesperrt: true → false` ohne eigene Aktion wird nur das Verschwinden des Hinweises geprüft, nicht, dass das Feld wieder frei ist. (f) Es gibt keinen Test, dass ein Nicht-Admin bei Befehl 67 `unauthorized` nie sieht. Das ist laut Vertrag `alltag` und im Mock so (der Test deckt es ab). | Tests (a), (b), (c) ergänzen; (d) bis (f) nach Bedarf. |

## Beobachtungen ohne Handlungsbedarf (nur zur Klarheit)

- **10-%-Schwelle:** `fragtNach` rechnet in **Einträgen** (`entfaellt.anzahl >= gesamt * 0.1`). Das Design sagt „ab 10 % der Auswahl“ ohne Einheit. Die Rechnung in Einträgen ist vertretbar. Wer Bytes meint, muss es im Design nachtragen. Bei `gesamt = 0` fragt die Seite immer nach, das kommt praktisch nicht vor.
- **Texte `gekuerzt`:** Der Vertrag nennt `gekuerzt` nur im Abschnitt „Auf den Boxen“. Das Design nennt in 6 „Auswahl gekürzt“ unter den Warnungen der Box-Karte. Die Seite zeigt es im Abschnitt, nicht an der Karte. Die Warnung „Auf Box 1 ist nicht genug Platz“ deckt den Fall `weggelassen_anzahl > 0` ab.
- **Offline-Boxen:** Hinweise (`weggelassen`, `wartet`) stehen auch bei einer Box, die offline ist. Der Knopf „Bestätigen“ meldet dann `box_offline` und zeigt den Text dazu. Das ist in Ordnung.
- **Stil:** `.sent` ist in `geraete.js` nur unter `.gstatus` gestylt. Die Summenzeile im Abschnitt „Auf den Boxen“ bekommt es nicht. Das ist nur Optik.

## Rechte, Fähigkeit, Barrierefreiheit

- **Rechte:** Das Feld Altersgrenze ist nur für `admin` da (`geraete.js:_auswahl`). Der Knopf „Bestätigen“ ist nur für `admin` da, sonst steht „Das kann nur ein Administrator bestätigen.“ (`_hinweise`). Das Häkchen steht allen offen. Die Sperre wird dem Nicht-Admin mit „Bitte dem Administrator Bescheid sagen“ gezeigt. Das Backend prüft dieselben Rechte noch einmal.
- **Barrierefreiheit:**
  - Das Auswahlfeld hat `label for`, `aria-describedby` auf die Hilfe und läuft per Tastatur (natives `select`).
  - Die Hinweise sind `role="group"` mit `aria-label`. Die Sperre ist `role="alert"`.
  - Der Häkchen-Punkt im Menü hat `aria-pressed`. Der Zusatz mit dem Grund steht im selben Knopf.
  - Die Plaketten haben Text.
  - Der Link „Weggelassene ansehen“ hat 44 px Mindesthöhe.
  - Kein Befund.

## Nicht geprüft

- Keine Prüfung am echten HA und an echten Boxen. Der Browser wurde nicht gestartet, und es gab keinen Blick auf Layout, Dunkelmodus oder Handy-Breite der neuen Teile (`.gwarn`, `.aplak`, `.se-opt-zeile`).
- Das Verhalten mit echtem MQTT-Status (Zeitpunkt, an dem `wartet` verschwindet) kenne ich nur aus dem Vertrag und dem Mock, nicht aus einem Lauf.
- Die Annahme in AS-1, dass `einstellungen/get` nach Dateiverlust `auswahl_alter = null` liefert, stammt aus dem Lesen von `auswahl.py:461` und nicht aus einem Lauf.
- Die Box-Software (`box/src`) und die Backend-Tests wurden nicht geprüft, das ist nicht Teil dieses Pakets.
