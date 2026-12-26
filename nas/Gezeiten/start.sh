#!/bin/sh
set -eu
cd "$1"
docker build -t gezeiten-server:2.1 ./web
if docker inspect gezeiten-server >/dev/null 2>&1; then docker rm -f gezeiten-server >/dev/null; fi
product_id=""
if [ -r "$(dirname "$1")/_Gezeiten/fints-product-id" ]; then product_id=$(cat "$(dirname "$1")/_Gezeiten/fints-product-id"); fi
docker run -d -e FINTS_PRODUCT_ID="$product_id" --name gezeiten-server --network host --restart unless-stopped -v gezeiten-data:/data -e FINANZ_STORAGE=sqlite -e FINANZ_ORIGIN=https://butchies-groove.duckdns.org:8931 gezeiten-server:2.1 uvicorn server:app --host 127.0.0.1 --port 8098 --workers 1 --no-access-log
if docker inspect gezeiten-https >/dev/null 2>&1; then docker rm -f gezeiten-https >/dev/null; fi
