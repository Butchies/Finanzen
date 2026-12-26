#!/bin/sh
set -eu
cd "$1"
docker network inspect gezeiten-net >/dev/null 2>&1 || docker network create gezeiten-net >/dev/null
docker build -t gezeiten-server:1.0 ./web
if docker inspect gezeiten-server >/dev/null 2>&1; then docker rm -f gezeiten-server >/dev/null; fi
docker run -d --name gezeiten-server --network gezeiten-net --network-alias finanz --restart unless-stopped -v gezeiten-data:/data -e FINANZ_STORAGE=sqlite -e FINANZ_ORIGIN=https://finanzen.home.arpa:8443 gezeiten-server:1.0
if docker inspect gezeiten-https >/dev/null 2>&1; then docker rm -f gezeiten-https >/dev/null; fi
docker run -d --name gezeiten-https --network gezeiten-net --restart unless-stopped -p 8443:443 -v gezeiten-tls:/data -v "$(pwd)/web/Caddyfile:/etc/caddy/Caddyfile:ro" -e FINANZ_HOST=finanzen.home.arpa caddy:2-alpine
