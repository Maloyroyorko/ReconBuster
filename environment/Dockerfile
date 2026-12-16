# Pinned development-only Kali fixture; no reconnaissance tooling.
FROM kalilinux/kali-last-release@sha256:b09160bee24f9245b079960ea699e5160177c76b3032d90db1180c4820aa7e40
COPY packages.lock /tmp/packages.lock
RUN set -eu; \
    apt-get update; \
    DEBIAN_FRONTEND=noninteractive xargs apt-get install -y --no-install-recommends < /tmp/packages.lock; \
    rm -rf /var/lib/apt/lists/* /tmp/packages.lock
ENV PYTHONDONTWRITEBYTECODE=1
USER 65534:65534
WORKDIR /workspace
