#!/usr/bin/env python3
"""Messprotokoll fuer lpcd_probe: liest die USB-Serielle, setzt Zeitstempel vor
jede Zeile, zeigt sie an und schreibt sie in eine Datei. Was man tippt, geht an
die Firmware (Befehle). Verbindet sich nach dem Tiefschlaf von selbst neu.

Aufruf (pyserial steckt im PlatformIO-Python, das System-Python hat es nicht):
  ~/.platformio/penv/bin/python firmware/lpcd_probe/tools/mitschreiben.py M0 [--port /dev/cu.usbmodemXXXX]

Die Datei heisst <Ordner>/<Datum>_<Messung>.log; Standardordner ~/Tobi_box_messungen
(ausserhalb des Repos). Nur Ergebnisse als Tabelle kommen ins Repo, nie Rohprotokolle
mit Geraetenamen.
"""
import argparse
import datetime as dt
import glob
import os
import select
import sys
import time

try:
    import serial
except ImportError:
    sys.exit("pyserial fehlt: dieses Skript mit ~/.platformio/penv/bin/python starten")


def finde_port(wunsch):
    if wunsch:
        return wunsch
    for muster in ("/dev/cu.usbmodem*", "/dev/ttyACM*", "/dev/cu.usbserial*"):
        treffer = sorted(glob.glob(muster))
        if treffer:
            return treffer[0]
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("messung", help="Name der Messung, z. B. M0 oder M4")
    ap.add_argument("--port")
    ap.add_argument("--ordner", default=os.path.expanduser("~/Tobi_box_messungen"))
    a = ap.parse_args()
    os.makedirs(a.ordner, exist_ok=True)
    pfad = os.path.join(a.ordner, f"{dt.date.today():%Y-%m-%d}_{a.messung}.log")
    print(f"# Protokoll: {pfad}  (Strg+C beendet; Tippen + Enter sendet einen Befehl)")
    ser = None
    with open(pfad, "a", encoding="utf-8") as f:
        def schreibe(text):
            zeile = f"{dt.datetime.now():%Y-%m-%d %H:%M:%S.%f}"[:-3] + " " + text
            print(zeile, flush=True)
            f.write(zeile + "\n")
            f.flush()

        puffer = b""
        try:
            while True:
                if ser is None:
                    port = finde_port(a.port)
                    if not port:
                        time.sleep(0.5)
                        continue
                    try:
                        ser = serial.Serial(port, 115200, timeout=0.05)
                        schreibe(f"# verbunden: {port}")
                    except (serial.SerialException, OSError):
                        time.sleep(0.5)
                        continue
                try:
                    daten = ser.read(256)
                except (serial.SerialException, OSError):
                    schreibe("# Verbindung weg (Tiefschlaf oder Kabel); warte auf neue Verbindung")
                    ser = None
                    continue
                if daten:
                    puffer += daten
                    while b"\n" in puffer:
                        zeile, puffer = puffer.split(b"\n", 1)
                        schreibe(zeile.decode("utf-8", "replace").rstrip("\r"))
                if select.select([sys.stdin], [], [], 0)[0]:
                    eingabe = sys.stdin.readline()
                    if eingabe == "":
                        break
                    if ser is not None:
                        try:
                            ser.write(eingabe.encode())
                            schreibe(f"> {eingabe.strip()}")
                        except (serial.SerialException, OSError):
                            ser = None
        except KeyboardInterrupt:
            pass
    print("\n# Ende")


if __name__ == "__main__":
    main()
