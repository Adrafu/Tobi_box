"""Zähler für Zeiger-Schreibungen (B-055, Schreibbudget aus ``docs/designs/box-software.md``).

Zählt jede Schreibung von ``resume.json`` (Zeiger und Lesezeichen) nur im **Speicher**, schreibt also selbst nie auf die SD.
Einmal pro Tag (beim Tageswechsel) und beim geordneten Herunterfahren geht eine Journalzeile mit der Tageszahl hinaus;
liegt die Zahl über dem Budget, ist es eine WARNING. Der Zähler beginnt mit jedem Dienststart neu: Nach einem Neustart steht
im Journal die Teilzahl des Tages (eine Zeile je Dienstlauf und Tag).
"""

from __future__ import annotations

import datetime as dt

from . import events as ev
from .eventlog import logge

#: höchstens so viele Zeiger-Schreibungen je Tag und Box (2 h Wiedergabe, 40 Pausen oder Wechsel, 40 Track-Wechsel)
BUDGET_TAG = 320


def _tag(jetzt: ev.Jetzt) -> str | None:
    """Kalendertag (Ortszeit) aus der Wanduhr; ``None``, solange die Uhr nicht stimmt."""
    if not jetzt.zeit_ok:
        return None
    return dt.datetime.fromtimestamp(jetzt.wall).date().isoformat()


class Schreibzaehler:
    def __init__(self, budget: int = BUDGET_TAG) -> None:
        self.budget = budget
        self.anzahl = 0  # Schreibungen des laufenden Tages
        self.tag: str | None = None  # ``None``: noch kein Tag bekannt (Uhr nicht ok)

    def zaehle(self, jetzt: ev.Jetzt) -> None:
        """Eine Schreibung von ``resume.json`` ist gelaufen."""
        self.tick(jetzt)
        self.anzahl += 1

    def tick(self, jetzt: ev.Jetzt) -> None:
        """Tageswechsel prüfen (billig, auch aus dem Takt); beim Wechsel steht die Zeile des alten Tages im Journal."""
        neu = _tag(jetzt)
        if neu is None:
            return  # die Uhr stimmt nicht: der Tag bleibt, die Zahlen laufen weiter
        if self.tag is None:
            self.tag = neu  # erster verlässlicher Tag: die bisherigen Schreibungen gehören dazu
        elif neu != self.tag:
            self._melde("tageswechsel")
            self.tag = neu
            self.anzahl = 0

    def abschluss(self, jetzt: ev.Jetzt) -> None:
        """Geordnetes Herunterfahren oder Dienstende: Zeile mit dem bisherigen Stand des Tages."""
        self.tick(jetzt)
        self._melde("herunterfahren")

    def _melde(self, grund: str) -> None:
        daten = {"tag": self.tag, "zeiger": self.anzahl, "budget": self.budget, "grund": grund}
        if self.anzahl > self.budget:
            logge("app", "WARNING", "schreibbudget", "ueber_budget", daten=daten)
        else:
            logge("app", "INFO", "schreibbudget", "tag", daten=daten)
