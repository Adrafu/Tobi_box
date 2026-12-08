# Lautheits-Container (AP 3.9, D6): rsgain v3.8 fest, amd64 (QNAP, x86).
# rsgain kommt als offizieller statischer Linux-Build (Tarball, FFmpeg eingebaut), nicht als .deb:
# das .deb braucht libswresample6 (FFmpeg 8), das Debian trixie nicht hat. Es gibt kein FFmpeg aus Debian.
# Basisbild mit Digest festgenagelt (debian:trixie-slim, Stand 07.12.2026, Index fuer alle Architekturen).
# Die apt-Pakete sind nicht versioniert: ein neuer Bau kann andere Paketstaende holen. Der Bau steht
# darum nicht im Betrieb; rsgain selbst ist ueber die Pruefsumme fest.
FROM debian:trixie-slim@sha256:8aa5a7bf5a1955bddbe7d74fcdd0b91ab30e74362a8b73af672b0481b35b44a0

ARG RSGAIN_VERSION=3.8
ARG RSGAIN_SHA256=4939de3b2022a50edc0751343b10a791ea8c1c9ca6505012f21413bf8de365a0

# Tarball laden, Pruefsumme pruefen (bricht den Bau ab, wenn sie nicht stimmt), nur die Datei "rsgain" auf
# stdout streamen. Grund: Auf dem QNAP-Kern (Docker 27.1.2-qnap, seccomp) scheitert tar beim Setzen von
# Ordnerrechten mit "Bad address" (neuer chmod-Aufruf der trixie-glibc). Darum legt tar hier nie Ordner an
# und setzt keine Rechte; chmod aus coreutils funktioniert. Der Ordner presets/ im Archiv wird nur vom
# Easy-Modus gebraucht und deshalb nicht entpackt.
RUN apt-get update \
    && apt-get install -y --no-install-recommends curl ca-certificates xz-utils util-linux findutils coreutils grep \
    && curl -fsSL -o /tmp/rsgain.tar.xz \
        "https://github.com/complexlogic/rsgain/releases/download/v${RSGAIN_VERSION}/rsgain-${RSGAIN_VERSION}-Linux.tar.xz" \
    && echo "${RSGAIN_SHA256}  /tmp/rsgain.tar.xz" | sha256sum -c - \
    && test "$(tar -tJf /tmp/rsgain.tar.xz | grep -c '/rsgain$')" = 1 \
    && tar -xJOf /tmp/rsgain.tar.xz --wildcards '*/rsgain' > /usr/local/bin/rsgain \
    && test -s /usr/local/bin/rsgain \
    && chmod 0755 /usr/local/bin/rsgain \
    && rm -rf /var/lib/apt/lists/* /tmp/rsgain.tar.xz

# Rauchtest beim Bau: bricht ab, wenn das Programm nicht startet (z. B. fehlender Lader oder Bibliothek).
RUN rsgain --version

COPY lautheit.sh entrypoint.sh /usr/local/bin/
RUN chmod 0755 /usr/local/bin/lautheit.sh /usr/local/bin/entrypoint.sh

VOLUME /state
STOPSIGNAL SIGTERM
ENTRYPOINT ["/usr/local/bin/entrypoint.sh"]
