FROM node:22-bookworm-slim

RUN apt-get update \
    && apt-get install -y --no-install-recommends chromium ffmpeg fonts-noto-cjk fonts-noto-core \
    && rm -rf /var/lib/apt/lists/*
RUN npm install --prefix /opt/svg-render --no-audit --no-fund playwright-core@1.57.0
COPY render.mjs /opt/svg-render/render.mjs
ENV HOME=/tmp
USER 1000:1000
ENTRYPOINT ["timeout", "--kill-after=5s", "180s", "node", "/opt/svg-render/render.mjs"]
