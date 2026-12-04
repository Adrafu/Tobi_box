# Ohne Überraschung: Concepts Brief

Stand 04.12. · Projektleitung · Anlass: Abnahme W1-4, Befund B3 (`docs/egm/spielen-waehrend-sync/abnahme_w1.md`).
Tobias, 04.12.: „Ich glaub wir werden die Überraschung ganz wegnehmen, die ist verwirrend.“
Bestand mit Belegstellen: `fakten.md` (dieser Ordner).

## 1. Problem

Heute spielt die Box eine eigene Serie, die Überraschung, wenn sie zu einem Tobie nichts Passendes hat:
unbekannter Tobie, gesperrter Tobie, Serie oder Folgen-Ziel nicht auf der Box, W1-Rückfall. Für das Kind ist nicht zu
erkennen, warum etwas anderes läuft als sein Hörspiel. Bei einem neuen Tobie hört es zuerst die Überraschung und
nach dem Zuordnen plötzlich das richtige Hörspiel (B3). Das verwirrt.

## 2. Grenzen

- Die Überraschung entfällt ganz: in der Box, in HA (Anlegen, Banner, Auswahl „immer“), in den Verträgen.
- Bleibt: Warten mit Ton `holen` und Ring `laedt` (W1), K3 (Serie da, Lesezeichen-Folge fehlt: nächste vorhandene Folge), Lernmodus,
  Meldung unbekannter Tobies an HA, „stumm“ startet nie von selbst.
- Die vorhandene Überraschungs-Serie auf dem NAS wird nicht gelöscht, ohne dass Tobias es sagt.

## 3. Vorschlag der Projektleitung (zur Entscheidung)

Leitidee: **Die Box spielt nur, was zum Tobie gehört. Sonst sagt sie kurz, warum nicht, und bleibt still.** Kommt das Hörspiel,
während der Tobie liegt, startet es von selbst (Ton `holen`).

| Fall | Heute | Vorschlag |
|---|---|---|
| A Unbekannter Tobie | Ton „Diesen Tobie kenne ich noch nicht. Hier ist eine Überraschung.“, Ring magenta, Überraschung | Ton „Diesen Tobie kenne ich noch nicht.“, Ring magenta, Meldung an HA, dann still. Wird er zugeordnet, während er liegt: wie neu aufgelegt (spielt, sonst Warten und Holen). Löst B3 |
| B Gesperrter Tobie (Kennung nicht lesbar) | Überraschung, ohne Meldung | wie A, ohne Meldung (PL) |
| C Serie fehlt, Holen läuft | Warten, nach 2 Minuten Überraschung | Frage 2 |
| C Serie fehlt, Holen geht nicht (offline, Regel, Platz, nicht in der Auswahl) | sofort Überraschung | neuer Ton „Dieses Hörspiel ist noch nicht auf der Box.“, dann still; kommt es später, während der Tobie liegt: startet von selbst |
| D Folgen-Ziel fehlt | wie C | wie C |
| E/F Lesezeichen-Folge oder -Track fehlt | K3, keine Überraschung | unverändert |
| Bibliothek beim Start noch nicht geladen | sofort Überraschung | warten, bis sie geladen ist, dann wie oben |
| Start oder Neustart mit unbekanntem Tobie | Überraschung still gesetzt | nichts gesetzt |
| Zuordnung in HA gelöst | Tobie spielt danach die Überraschung | Tobie ist wieder unbekannt (Fall A) |
| Keine, mehrere oder leere Überraschung | Fehlerton, Prüfpunkt `medien` | entfällt |
| HA | Knopf „Überraschungs-Serie anlegen“, Banner, Auswahl-Grund `immer`, Fehlercodes | entfällt; die vorhandene Serie wird eine normale Serie (Frage 3) |

## 4. Offene Fragen an Tobias

1. **Unbekannter Tobie:** Ansage „kenne ich noch nicht“ und dann still (Vorschlag), oder nur Ring und Ton ohne Ansage?
2. **Hörspiel fehlt, Holen läuft:** Warten mit Komet, solange geholt wird, ohne 2-Minuten-Grenze (Vorschlag)? Oder nach 2 Minuten Ansage
   „dauert noch“ und still, und es startet von selbst, wenn es da ist?
3. **Vorhandene Überraschungs-Serie:** wird eine normale Serie und bleibt auf dem NAS (Vorschlag), oder löschen?

## 4a. Entscheidungen von Tobias (04.12.)

- **Ü1 Unbekannter Tobie:** „Ansage, dann still“: Ton „Diesen Tobie kenne ich noch nicht.“, Ring magenta, Meldung an HA, dann still. Zugeordnet, während er liegt: wie neu aufgelegt.
- **Ü2 Warten:** „Solange es holt“: Warten mit Komet, solange geholt wird, ohne 2-Minuten-Grenze; startet ab dem ersten Track. Geht Holen nicht: Ansage
  „Dieses Hörspiel ist noch nicht auf der Box.“, dann still; kommt es später, während der Tobie liegt, startet es von selbst.
- **Ü3 Bestand:** „Löschen“: Die vorhandene Überraschungs-Serie kommt vom NAS und aus HA weg. Gelöscht wird erst nach dem Bau, von Tobias selbst in HA
  (echte Daten, PL löscht nichts).

## 5. Folgen für W1

- Die Abnahme W1-4 ruht für die Schritte, die den Rückfall prüfen (4 teilweise, 5). Schritt 2 (B2 prüfen) und die Zeitmessung über den Hotspot
  bleiben sinnvoll.
- Das Design W1 (`docs/designs/spielen-waehrend-sync.md`) bekommt nach der Entscheidung eine Revision: Rückfall K3 „Serie fehlt“, S3, S5 und die
  Frist von 2 Minuten.
