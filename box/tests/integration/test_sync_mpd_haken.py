"""``MpdHaken`` gegen ein echtes MPD: ``currentsong`` und ``playlistinfo`` (Schutz beim Löschen, Auswahl je Box 5.3 Schritt 4).

Beim Löschen gilt „keine Auskunft, keine Löschung“: Ein Fehler hier ließe die Box still nie löschen."""

from __future__ import annotations

from conftest import abspielen as _abspielen
from tobibox.player import Player
from tobibox.sync import MpdHaken


async def test_aktuelle_datei_und_warteschlange_gegen_echtes_mpd(mpd):
    haken = MpdHaken("127.0.0.1", mpd.port)
    assert await haken.aktuelle_datei() is None and await haken.playlist_dateien() == []
    p = Player(lambda e: None, "127.0.0.1", mpd.port, medien=mpd.medien, abfrage_s=0.05)
    p.start()
    try:
        assert await p.warte_verbunden(5.0)
        await p.lautstaerke_setzen(20, 50)
        await p.abspielen(_abspielen("lang", "lang", "a.wav", 0.0, "v1"))
        assert await haken.aktuelle_datei() == "lang/a.wav"
        assert await haken.playlist_dateien() == ["lang/a.wav"]  # Pfade relativ zum Medienordner, wie ``currentsong``
    finally:
        await p.stop()
