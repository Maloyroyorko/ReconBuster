# Build a development-only fixture; no reconnaissance tooling.
ARG KALI_IMAGE
FROM ${KALI_IMAGE}
ARG PYTHON_DEB_VERSION=""
RUN set -eu; \
    apt-get update; \
    if [ -n "$PYTHON_DEB_VERSION" ]; then pkg="python3=$PYTHON_DEB_VERSION"; else pkg=python3; fi; \
    DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends "$pkg"; \
    rm -rf /var/lib/apt/lists/*
ENV PYTHONDONTWRITEBYTECODE=1
USER 65534:65534
WORKDIR /workspace
