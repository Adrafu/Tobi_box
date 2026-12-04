"""Die eine Regel, ob ein Medien-Sync laufen darf (Design „Netz, Sync, Strom“, Entscheidung C, CUJ 12).

Es gibt sie **nur hier**. ``power`` (``sync_erlaubt``) und ``sync`` (``regel_erlaubt``) benutzen diese Funktion;
keiner von beiden hat eine eigene Fassung. Das Modul importiert nichts aus dem Dienst, damit ``sync`` weiter
ohne ``net`` und ``power`` auskommt.

Regel:

* ``home``: erlaubt.
* ``hotspot``: nur mit Lader **oder** Akku über ``HOTSPOT_AKKU_MIN_PROZENT`` (genau 50 % reicht nicht). Ist der
  Lader unbekannt und der Akku unbekannt oder zu niedrig, ist der Sync nicht erlaubt: lieber kein Sync als ein leerer Akku.
* ``offline`` (und jede unbekannte oder noch nicht gemessene Klasse): nie.

**Ziel-Regel** (``nur_ziel=True``, W1 Spielen während des Syncs, Entscheidung S6, ``docs/designs/spielen-waehrend-sync.md`` 5.4): Es wird nur das Ziel
eines aufgelegten Tobies geholt, also gilt ein niedrigerer Akku-Wert. ``home``: erlaubt. ``hotspot``: mit Lader **oder** Akku über ``warnung_prozent``
(``[strom] warnung_prozent``, Vorgabe 10; genau auf der Warnung reicht nicht). Hotspot ohne Lader mit unbekanntem Akku: nein (wie bisher). ``offline``: nie.
"""

from __future__ import annotations

#: Im Hotspot läuft der Sync nur, wenn der Lader dran ist oder der Akku **über** diesem Wert liegt.
HOTSPOT_AKKU_MIN_PROZENT = 50
#: Vorgabe für ``warnung_prozent`` der Ziel-Regel (wie ``[strom] warnung_prozent``)
ZIEL_AKKU_VORGABE_PROZENT = 10


def sync_erlaubt(
    klasse: str | None, am_lader: bool | None, akku_prozent: int | None, *, nur_ziel: bool = False,
    warnung_prozent: int = ZIEL_AKKU_VORGABE_PROZENT,
) -> tuple[bool, str]:
    """Darf ein Sync laufen? Gibt ``(erlaubt, grund)``; ``grund`` ist ``"ok"``, ``"regel"`` (Hotspot ohne Lader und
    ohne genug Akku) oder ``"netz_weg"`` (offline).

    Ein Sync, der von der Regel nicht zugelassen wird, meldet ``SyncAbgebrochen("regel")`` (``core-interface.md``);
    ``"netz_weg"`` ist der Grund, wenn das Netz während eines laufenden Syncs wegfällt.

    ``nur_ziel=True``: die Ziel-Regel (siehe Modul), im Hotspot gilt ``warnung_prozent`` statt ``HOTSPOT_AKKU_MIN_PROZENT``."""
    if klasse == "home":
        return True, "ok"
    if klasse == "hotspot":
        grenze = warnung_prozent if nur_ziel else HOTSPOT_AKKU_MIN_PROZENT
        if am_lader is True or (akku_prozent is not None and akku_prozent > grenze):
            return True, "ok"
        return False, "regel"
    return False, "netz_weg"
