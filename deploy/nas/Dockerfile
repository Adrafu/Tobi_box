# Lautheits-Container (AP 3.9, D6): rsgain v3.8 fest, amd64 (QNAP TS-464eU-8G).
# Baut dasselbe Paket wie das Dockerfile im rsgain-Repo (Debian trixie plus .deb).
FROM debian:trixie-slim

ARG RSGAIN_VERSION=3.8
ARG RSGAIN_SHA256=4ee99636264f360c17d419ca6a03426b05cd98a3c66907b0152e273736a73020

RUN apt-get update \
    && apt-get install -y --no-install-recommends curl ca-certificates cron util-linux findutils \
    && curl -fsSL -o /tmp/rsgain.deb \
        "https://github.com/complexlogic/rsgain/releases/download/v${RSGAIN_VERSION}/rsgain_${RSGAIN_VERSION}_amd64.deb" \
    && echo "${RSGAIN_SHA256}  /tmp/rsgain.deb" | sha256sum -c - \
    && apt-get install -y --no-install-recommends /tmp/rsgain.deb \
    && rm -rf /var/lib/apt/lists/* /tmp/rsgain.deb

COPY lautheit.sh /usr/local/bin/lautheit.sh
COPY crontab /etc/cron.d/lautheit
RUN chmod 0755 /usr/local/bin/lautheit.sh && chmod 0644 /etc/cron.d/lautheit

# Die Werte aus der Umgebung gehen in /etc/lautheit.env, damit Cron sie sieht; dann Cron im Vordergrund.
CMD ["/bin/bash", "-c", "printenv | grep -E '^(MEDIEN|MIN_ALTER_MIN|MAX_DATEIEN|PROBE)=' | sed 's/^/export /' > /etc/lautheit.env; exec cron -f"]
