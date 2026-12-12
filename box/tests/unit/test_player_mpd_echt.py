"""U4-B5: Listen-Befehle von python-mpd2 (``outputs``) gegen den echten ``mpd.asyncio.MPDClient``.

Die anderen Player-Tests nutzen eine Attrappe, deren ``outputs()`` eine einfache Koroutine ist. Der echte Client
liefert ein ``CommandResultIterable`` (eine ``asyncio.Future``), das ``asyncio.wait_for`` nie anstößt: die Prüfung
hing bis zur Zeitgrenze. Hier antwortet ein kleiner asyncio-Server im MPD-Protokoll, ohne MPD und ohne Netz.
"""

from __future__ import annotations

import asyncio

import pytest
from mpd.asyncio import MPDClient

from tobibox import player as player_modul
from tobibox.player import Player

AUSGABEN = (
    "outputid: 0\noutputname: Tobi Box\nplugin: alsa\noutputenabled: 1\n"
    "outputid: 1\noutputname: Kopfhoerer\nplugin: alsa\noutputenabled: 0\n"
)


async def _bediene(leser: asyncio.StreamReader, schreiber: asyncio.StreamWriter, ausgaben: str) -> None:
    schreiber.write(b"OK MPD 0.23.5\n")
    idle = False
    try:
        while True:
            zeile = (await leser.readline()).decode().strip()
            if not zeile:
                return
            if zeile == "idle":
                idle = True  # antwortet erst auf ``noidle``
            elif zeile == "noidle":
                if idle:
                    schreiber.write(b"OK\n")
                    idle = False
            elif zeile == "status":
                schreiber.write(b"volume: 50\nstate: pause\nOK\n")
            elif zeile == "outputs":
                schreiber.write(ausgaben.encode() + b"OK\n")
            else:
                schreiber.write(b"OK\n")
            await schreiber.drain()
    except (ConnectionError, asyncio.CancelledError):
        pass
    finally:
        schreiber.close()


async def _mit_player(ausgaben: str, pruefe) -> None:
    server = await asyncio.start_server(lambda r, w: _bediene(r, w, ausgaben), "127.0.0.1", 0)
    port = server.sockets[0].getsockname()[1]
    c = MPDClient()
    try:
        await c.connect("127.0.0.1", port)
        p = Player(lambda e: None)
        p._client = c
        p._verbunden = True
        await pruefe(p)
    finally:
        c.disconnect()
        server.close()
        await server.wait_closed()


async def test_ausgabe_pruefen_mit_echtem_client(monkeypatch):
    monkeypatch.setattr(player_modul, "BEFEHL_TIMEOUT_S", 2.0)

    async def pruefe(p):
        assert await p.ausgabe_pruefen() is True

    await asyncio.wait_for(_mit_player(AUSGABEN, pruefe), 10)


async def test_ausgabe_pruefen_mit_echtem_client_alle_aus(monkeypatch):
    monkeypatch.setattr(player_modul, "BEFEHL_TIMEOUT_S", 2.0)

    async def pruefe(p):
        assert await p.ausgabe_pruefen() is False

    await asyncio.wait_for(_mit_player(AUSGABEN.replace("outputenabled: 1", "outputenabled: 0"), pruefe), 10)


async def test_ausgabe_id_mit_echtem_client(monkeypatch):
    monkeypatch.setattr(player_modul, "BEFEHL_TIMEOUT_S", 2.0)

    async def pruefe(p):
        assert await p._ausgabe_id("Kopfhoerer") == 1
        with pytest.raises(Exception, match="unbekannt"):
            await p._ausgabe_id("gibt es nicht")

    await asyncio.wait_for(_mit_player(AUSGABEN, pruefe), 10)
