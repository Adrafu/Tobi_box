# Lautheits-Container (AP 3.9, D6): rsgain v3.8 fest, amd64 (QNAP, x86).
# Basisbild mit Digest festgenagelt (debian:trixie-slim, Stand 07.12.2026, Index fuer alle Architekturen).
# Die apt-Pakete sind nicht versioniert: ein neuer Bau kann andere Paketstaende holen. Der Bau steht
# darum nicht im Betrieb; rsgain selbst ist ueber die Pruefsumme fest.
FROM debian:trixie-slim@sha256:8aa5a7bf5a1955bddbe7d74fcdd0b91ab30e74362a8b73af672b0481b35b44a0

ARG RSGAIN_VERSION=3.8
ARG RSGAIN_SHA256=4ee99636264f360c17d419ca6a03426b05cd98a3c66907b0152e273736a73020

RUN apt-get update \
    && apt-get install -y --no-install-recommends curl ca-certificates util-linux findutils coreutils grep \
    && curl -fsSL -o /tmp/rsgain.deb \
        "https://github.com/complexlogic/rsgain/releases/download/v${RSGAIN_VERSION}/rsgain_${RSGAIN_VERSION}_amd64.deb" \
    && echo "${RSGAIN_SHA256}  /tmp/rsgain.deb" | sha256sum -c - \
    && apt-get install -y --no-install-recommends /tmp/rsgain.deb \
    && rm -rf /var/lib/apt/lists/* /tmp/rsgain.deb

COPY lautheit.sh entrypoint.sh /usr/local/bin/
RUN chmod 0755 /usr/local/bin/lautheit.sh /usr/local/bin/entrypoint.sh

VOLUME /state
STOPSIGNAL SIGTERM
ENTRYPOINT ["/usr/local/bin/entrypoint.sh"]
