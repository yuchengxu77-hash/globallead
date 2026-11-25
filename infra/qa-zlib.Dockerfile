ARG BASE_IMAGE
FROM ${BASE_IMAGE}
USER root
ADD --checksum=sha256:8c27c342230503b73dfde629642c3b352e87b554e06d60cf58772f236a305ceb https://security.debian.org/debian-security/pool/updates/main/z/zlib/zlib1g_1.3.dfsg+really1.3.1-1+deb13u1_amd64.deb /tmp/zlib-security.deb
RUN test "$(dpkg --print-architecture)" = amd64 \
    && dpkg -i /tmp/zlib-security.deb \
    && rm /tmp/zlib-security.deb
ARG RUN_UID=10001
USER ${RUN_UID}
