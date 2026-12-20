FROM mongo:8.0

ARG SUPERCRONIC_VERSION=v0.2.33

RUN apt-get update && apt-get install -y --no-install-recommends curl ca-certificates tzdata \
    && ARCH="$(dpkg --print-architecture)" \
    && curl -fsSL "https://github.com/aptible/supercronic/releases/download/${SUPERCRONIC_VERSION}/supercronic-linux-${ARCH}" \
       -o /usr/local/bin/supercronic \
    && chmod +x /usr/local/bin/supercronic \
    && rm -rf /var/lib/apt/lists/*

RUN mkdir -p /backups /var/log/backup && chown -R mongodb:mongodb /backups /var/log/backup

COPY --chmod=755 backup.sh /usr/local/bin/backup.sh
COPY --chmod=755 restore.sh /usr/local/bin/restore.sh
COPY --chmod=755 entrypoint.sh /usr/local/bin/entrypoint.sh

USER mongodb

VOLUME ["/backups"]

ENTRYPOINT ["/usr/local/bin/entrypoint.sh"]
