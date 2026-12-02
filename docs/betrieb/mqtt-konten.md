# MQTT-Konten für die Boxen einrichten

*   **Status:** Anleitung zu AP 3.5, Entwurf. Noch nicht am Gerät durchgegangen.
*   **Zielgruppe:** Tobias.
*   **Gehört zu:** `docs/designs/box-software.md` (Baustein 4, MQTT-Schnittstelle), `docs/protocol/mqtt-v1.md` (Abschnitt 7, Mosquitto-Rechte, und Themenbaum in Abschnitt 2), `docs/betrieb/tailscale-nas.md` (Abschnitt 9 und 10).
*   **Vorlagen dieses AP:** keine eigenen Dateien. Die Beispieldateien für den Broker liegen unter `homeassistant/mosquitto/` (AP 3.1: `acl.conf.example`, `accesscontrollist.example`, `mosquitto-addon.example.yaml`).

Wo eine Angabe nicht sicher ist, steht **„bitte am Gerät prüfen“**.

## 1. Überblick

*   Der MQTT-Broker ist das Mosquitto-Add-on in HA. Er ist nur über Tailscale erreichbar (Port 1883, siehe `tailscale-nas.md`).
*   **Jede Box hat ein eigenes Konto.** Der Kontoname ist der Box-Name, z. B. `box1` (`box_id` in `tobibox.toml`).
*   Die Konten sind **keine** HA-Administratoren. Sie dürfen nur die Themen aus Abschnitt 3.
*   HA und das Add-on-Standardkonto `addons` bleiben unbeschränkt.
*   Ohne Anmeldung geht nichts: Das Add-on erlaubt **keine anonyme Anmeldung** (laut Add-on-Dokumentation).

## 2. Konten anlegen

Für jede Box ein Konto. Für zwei Boxen: `box1` und `box2`.

1.  Ein Passwort je Box erzeugen. Lang und zufällig, mit `openssl rand -hex 16` auf dem Mac. Das Ergebnis enthält nur Ziffern und Buchstaben. Nicht wiederverwenden. Mit `openssl rand -base64` gab es am Mac „Not authorized“ (Anmeldung abgelehnt), diese Form daher nicht nehmen.
2.  Das Passwort sofort notieren, und zwar **nur** in der Box-Konfiguration (Abschnitt 5) und im Add-on (Abschnitt 4). Nirgends sonst.
3.  Das Konto unter `logins` im Add-on eintragen (Abschnitt 4).

## 3. Rechte je Konto

Die Rechte stehen als Vertrag in `docs/protocol/mqtt-v1.md`, Abschnitt 7. Für `box1` (für `box2` entsprechend):

| Thema | Recht | Warum |
|---|---|---|
| `tobibox/config` | lesen | HA-Konfiguration (Zuordnungen) holen |
| `tobibox/auswahl` | lesen | Auswahl je Box (was auf die Box soll) holen, seit 01.12. |
| `tobibox/box1/vorgaben` | lesen | Ladeschutz-Vorgabe (An, 24 Stunden aus, Aus) von HA holen, seit 02.12. |
| `tobibox/box1/cmd` | lesen | Befehle von HA (Lernen, Sync, Update) |
| `tobibox/box1/unknown/+/ack` | lesen | Bestätigung unbekannter Tobies |
| `homeassistant/status` | lesen | Neustart von HA erkennen |
| `tobibox/box1/online` | schreiben | Erreichbarkeit |
| `tobibox/box1/status` | schreiben | Zustand für Sensoren |
| `tobibox/box1/event` | schreiben | Ereignisse |
| `tobibox/box1/unknown/+` | schreiben | unbekannte Tobies melden (auch löschen) |
| `homeassistant/+/tobibox_box1/+/config` | schreiben | eigene Discovery |

Die Box darf **nicht**: `tobibox/config`, `tobibox/auswahl` und `tobibox/box1/vorgaben` schreiben (Ladeschutz, 02.12.: nur lesen), `…/cmd`, `…/ack` oder `…/ui/…` schreiben, Themen der anderen Box anfassen, Discovery anderer Boxen oder andere Teile unter `homeassistant/` schreiben.

Alternative in einer Regel (mit `%u` = Benutzername): Die Vorlage in `mqtt-v1.md`, Abschnitt 7, zeigt sie. Eine Form genügt. **Bitte am Gerät prüfen**, ob das Add-on die Form `pattern` in seiner Mosquitto-Version annimmt. Im Zweifel die Form mit einer Zeile je Thema nehmen.

**Achtung bei der `pattern`-Form:** Die Zeilen `pattern read tobibox/config`, `pattern read tobibox/auswahl` und `pattern read homeassistant/status` müssen **`pattern`** heißen. Neu (02.12.): In der Form mit `pattern` heißt die Zeile `pattern read tobibox/%u/vorgaben` (mit `%u`); in der Form mit `user` steht `topic read tobibox/box1/vorgaben` unter `user box1`. Eine Zeile `topic read …` ohne eigenes `user` gehört zum zuletzt genannten Konto (oder vor dem ersten `user` zu allen anonymen Verbindungen). Dann bekommt die Box weder die Konfiguration noch den HA-Status. Bei der `topic`-Form steht jede Zeile unter `user box1`, also im richtigen Block.

## 4. Einstellung im Mosquitto-Add-on (HA)

HA: Einstellungen > Add-ons > Mosquitto broker > Konfiguration. Als YAML (bitte am Gerät prüfen, ob die Oberfläche YAML oder Felder zeigt):

```yaml
logins:
  - username: box1
    password: "<Passwort von Box 1>"
  - username: box2
    password: "<Passwort von Box 2>"
customize:
  active: true
  folder: mosquitto
```

*   Das Passwort steht in **Anführungszeichen** (`password: "…"`).
*   **ACL-Vorsicht:** Eine ACL-Datei sperrt alle Konten aus, die nicht darin stehen, auch bestehende Geräte. Für den Mac-Test genügt zunächst nur der Login-Eintrag (`logins`) ohne ACL-Datei. Die ACL-Datei erst einrichten, wenn alle Konten darin stehen.
*   `customize.active: true` ist nötig, sonst liest das Add-on keine eigene ACL-Datei.
*   **Zwei Dateien (Add-on 7.1.3, DOCS.md „Access Control Lists“):** `/share/mosquitto/acl.conf` ist eine Mosquitto-**Konfigurationsdatei** (das Add-on liest alle `*.conf` des Ordners) und enthält nur die Zeile `acl_file /share/mosquitto/accesscontrollist`. Die Regeln aus Abschnitt 3 (je Konto ein `user`-Block) stehen in der Datei `/share/mosquitto/accesscontrollist` **ohne** Endung `.conf`. Regeln in einer `*.conf` würde Mosquitto als Konfiguration lesen und abbrechen. Vorlagen: `homeassistant/mosquitto/acl.conf.example` und `accesscontrollist.example`; beide Formen (`user` je Konto und `pattern`) sind gegen Mosquitto 2.0.18 getestet (`homeassistant/tests/test_mosquitto_acl.py`). **Bitte am Gerät prüfen**, ob die Dateien über SMB oder den Dateimanager unter `/share/mosquitto/` ankommen.
*   Passwort als Hash statt Klartext: Das Add-on kann Hash-Einträge verarbeiten (`password_pre_hashed: true`). Die Erzeugung des Hashs ist bitte am Gerät zu prüfen. Der Hash ist trotzdem geheim, wenn er in Abschnitt 5 nicht steht.
*   Nach jeder Änderung das Add-on **neu starten** und das Protokoll des Add-ons ansehen. Dort stehen Anmeldefehler.

**Wichtig:** `homeassistant` und `addons` dürfen nicht durch die ACL ausgesperrt werden. Die Regeln oben nur für die Box-Konten anlegen und die Standardkonten unbeschränkt lassen. **Bitte am Gerät prüfen**, ob das Add-on die Standardkonten mit `topic readwrite #` benötigt (Dokumentation nennt sie so).

## 5. Box: Zugangsdaten

In `tobibox.toml` auf der Box, **nur dort**. Die Datei steht in `.gitignore`.

```toml
[mqtt]
box_id = "box1"               # Box-Name und zugleich MQTT-Konto
host = "<HA-Name oder Tailscale-IP>"
port = 1883
passwort = "<Passwort>"       # nur auf dieser Box
```

*   Die Schlüsselnamen sind seit AP 3.3 festgelegt (`box/src/tobibox/config.py`, Abschnitt `[mqtt]`). Ein Schlüssel `benutzer` ist nicht nötig: Der Benutzername ist immer `box_id`. Der Dienst meldet Passwort-Schlüssel nie in Protokollen (`eventlog.py` ersetzt sie).
*   Dateirechte auf der Box: nur der Dienstbenutzer darf lesen (`chmod 600`, bitte am Gerät prüfen, welcher Benutzer den Dienst startet).
*   Nie in einen Befehl eintippen, der in der Shell-Historie landet. Lieber mit einem Editor öffnen.

## 6. Konto sperren oder Passwort wechseln

*   **Konto sperren:** Den Eintrag `box1` aus `logins` entfernen, Add-on neu starten. Die Box kann sich dann nicht mehr anmelden. Zusätzlich die Regeln für `box1` aus der ACL-Datei löschen, damit nichts übrig bleibt.
*   **Passwort wechseln:** Neues Passwort erzeugen, im Add-on ändern, Add-on neu starten, in `tobibox.toml` der Box ändern.
*   **Box verloren:** Zuerst Tailscale sperren (`tailscale-nas.md`, Abschnitt 9), dann das MQTT-Konto. Reihenfolge egal, aber beides.
*   Retained-Nachrichten der Box (`tobibox/box1/online`, `unknown/…`) bleiben beim Broker liegen. Beim Sperren eines Kontos leer veröffentlichen oder mit Tobias' Admin-Konto löschen. **Bitte am Gerät prüfen**, mit welchem Werkzeug das geht (z. B. `mosquitto_pub` mit leerer Nutzlast und `-r`).

## 7. Prüfen

Nach Abschnitt 4 und 5 muss eine Box sich anmelden können. Ein einfacher Test
von der Box aus (Paket `mosquitto-clients`, bitte am Gerät prüfen):

```
read -rs -p "Passwort: " PW
mosquitto_sub -h <HA-Name> -p 1883 -u box1 -P "$PW" -t 'tobibox/box1/cmd' -v
unset PW
```

*   Der Test muss sich anmelden und warten, ohne Fehler.
*   Ein Thema außerhalb der Rechte, z. B. `mosquitto_sub -t 'tobibox/box2/cmd'`, muss abgelehnt werden. Bei einem Lesetest kommt der Broker oft nur still zurück. **Bitte am Gerät prüfen**, woran man die Ablehnung erkennt (Add-on-Protokoll).
*   Ein falsches Passwort muss abgelehnt werden.
*   `-P` mit Argument ist auf einer Ein-Benutzer-Box vertretbar, weil es nur kurz im Prozesslisting steht. Keine Passwörter in Dateien mit Beispielen.

Die Box-Software prüft diese Verbindung ausführlicher in AP 3.3 (`box/tests/integration/test_ha_mqtt.py`).

## 8. Bitte am Gerät prüfen

*   Oberfläche des Add-ons: YAML oder Felder (Abschnitt 4).
*   Pfad und Dateinamen unter `/share/mosquitto/` (Abschnitt 4).
*   Erzeugung eines Passwort-Hashs für `password_pre_hashed` (Abschnitt 4).
*   Ob die Standardkonten `homeassistant` und `addons` in der ACL eigene Regeln brauchen (Abschnitt 4).
*   Werkzeug zum Leeren retained-Nachrichten (Abschnitt 6).
*   Wie der Dienst auf der Box läuft und wer `tobibox.toml` liest (Abschnitt 5).
*   Woran eine abgelehnte Anmeldung im Add-on-Protokoll erkennbar ist (Abschnitt 7).

## 9. Was Tobias liefern muss

*   Die Namen der Boxen (`box1`, `box2`), so wie sie in Tailscale und `tobibox.toml` stehen.
*   Ergebnis des Tests aus Abschnitt 7 je Box (ohne Passwort).
*   Die Version des Mosquitto-Add-ons und die von HA (AP 3.1 braucht sie).

## Quellen

*   Home Assistant Mosquitto-Add-on, Dokumentation (logins, customize, acl_file, anonyme Anmeldung nicht unterstützt, Port 1883): https://github.com/home-assistant/addons/blob/master/mosquitto/DOCS.md
*   Interne Verträge: `docs/protocol/mqtt-v1.md`, Abschnitte 1, 2, 7.
