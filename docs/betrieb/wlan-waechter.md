# WLAN-Wächter: Handeinbau für eine Box auf altem Stand (B-210)

Der Wächter verbindet das WLAN nach einer Trennung neu, wenn NetworkManager nach `no-secrets` aufgegeben hat (Befund Testtag 11.12.,
iPhone-Hotspot). Mit dem aktuellen `install.sh` (SYSTEM_REV 4) kommt er von selbst. Eine Box, die den Update-Umbau noch nicht hat
(Box 1 auf `511b192`), bekommt ihn so, ohne `install.sh` und ohne die Box-Software anzufassen. Skript und Einheiten liegen
in beiden Fällen am selben Ort, es gibt nur eine Fassung der Service-Datei.

## Einbauen (am Pi, als root, im geklonten Repo)

Der Zweig ist der, auf dem der Wächter liegt (hier `<zweig>`); `git fetch` holt ihn, ohne den Arbeitsstand der Box zu verändern.

```
cd ~/Tobi_box
git fetch origin
sudo sh -c '
  git -c safe.directory="$PWD" show origin/<zweig>:deploy/pi/bin/wlan-waechter > /usr/local/sbin/wlan-waechter &&
  git -c safe.directory="$PWD" show origin/<zweig>:deploy/pi/tobibox-wlan-waechter.service > /etc/systemd/system/tobibox-wlan-waechter.service &&
  git -c safe.directory="$PWD" show origin/<zweig>:deploy/pi/tobibox-wlan-waechter.timer > /etc/systemd/system/tobibox-wlan-waechter.timer &&
  chmod 0755 /usr/local/sbin/wlan-waechter &&
  systemctl daemon-reload &&
  systemctl enable --now tobibox-wlan-waechter.timer
'
```

## Prüfen

```
systemctl list-timers tobibox-wlan-waechter.timer      # NEXT liegt in unter 30 s
sudo systemctl start tobibox-wlan-waechter.service     # eine Prüfung sofort; verbunden: tut nichts
journalctl -t tobibox-wlan -n 30 --no-pager             # Aktionen des Wächters, ohne Passwörter
```

Trennen zum Testen (Hotspot aus und an, oder `sudo nmcli connection down preconfigured`): Im Journal erscheinen „verbinde“
und „WLAN verbunden“; schlägt ein Versuch fehl, geht es 30 s später weiter. Es kann einige Minuten dauern, bis der Hotspot den Pi wieder hereinlässt.

## Wieder entfernen

```
sudo systemctl disable --now tobibox-wlan-waechter.timer
sudo rm /etc/systemd/system/tobibox-wlan-waechter.{service,timer} /usr/local/sbin/wlan-waechter
sudo systemctl daemon-reload
```

Später bringt ein voller `install.sh` (ab SYSTEM_REV 4) dieselben drei Dateien an dieselben Orte; eine Handeinbau-Box braucht dann nichts umzustellen.
