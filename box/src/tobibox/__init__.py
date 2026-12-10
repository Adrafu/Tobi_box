"""Tobi Box: Box-Dienst (tobiboxd) und Hilfsprogramm (tobibox)."""

from . import stand as _stand

#: Version und Commit des **laufenden Standes** aus ``VERSION`` (``/opt/tobibox/current/VERSION``, ``data-model.md`` 6); ohne die Datei ``0.0.0`` und ``None``.
__version__, __commit__ = _stand.lade()
