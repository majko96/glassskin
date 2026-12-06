# Local Jivelite test environment (arm64 / x86_64)
# Jivelite runs on a virtual 800x480 X display, viewable in a browser via noVNC.
FROM debian:bookworm-slim

ARG JIVELITE_REPO=https://github.com/ralph-irving/jivelite.git
ARG JIVELITE_COMMIT=d43a20b1a0248925296e387e016b320b9785e7c4

RUN apt-get update && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
        build-essential git ca-certificates pkg-config \
        libsdl1.2-dev libsdl-ttf2.0-dev libsdl-image1.2-dev libsdl-gfx1.2-dev \
        libluajit-5.1-dev libexpat1-dev \
        xvfb x11vnc novnc websockify \
        squeezelite pv procps imagemagick xdotool luajit \
    && rm -rf /var/lib/apt/lists/*

RUN git clone ${JIVELITE_REPO} /opt/jivelite-src \
    && cd /opt/jivelite-src && git checkout ${JIVELITE_COMMIT} \
    && make PREFIX=/usr \
    && mkdir -p /opt/jivelite \
    && cp -r bin lib share /opt/jivelite/

COPY entrypoint.sh /entrypoint.sh
RUN chmod +x /entrypoint.sh

ENV DISPLAY=:1 \
    SCREEN_W=800 \
    SCREEN_H=480

EXPOSE 6080
ENTRYPOINT ["/entrypoint.sh"]
