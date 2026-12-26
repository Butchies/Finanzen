#!/bin/sh
# Konto im Browser anlegen (QR-Code). Aufruf: setup-account.sh [Einmal-Schlüssel]
APP=$(cd "$(dirname "$0")" && pwd); . "$APP/env.sh"
TOKEN=${1:-$(head -c 16 /dev/urandom | od -An -tx1 | tr -d ' \n')}
case "$TOKEN" in *[!0-9a-f]*) echo "Ungültiger Schlüssel"; exit 1;; esac
IMG=gezeiten-server:$(sed -n 's/^Version:[[:space:]]*//p' "$APP/apkg.rc")
docker image inspect "$IMG" >/dev/null 2>&1 || { echo "Erst Schritt 2 (Server bauen) ausführen."; exit 1; }
IP=$(ip -4 route get 1.1.1.1 2>/dev/null | sed -n 's/.* src \([0-9.]*\).*/\1/p')
docker rm -f gezeiten-setup >/dev/null 2>&1
docker stop $NAME >/dev/null 2>&1
# Reste früherer Einrichtungen halten sonst die Sperre (der Server selbst bleibt)
docker ps -a --filter volume=gezeiten-data --format '{{.ID}} {{.Names}}' | while read -r id n; do
 [ "$n" = "$NAME" ] || docker rm -f "$id" >/dev/null 2>&1
done
trap 'docker rm -f gezeiten-setup >/dev/null 2>&1; docker start $NAME >/dev/null 2>&1' EXIT
trap 'exit 1' HUP INT TERM
echo
echo "  Im Browser öffnen:  http://${IP:-NAS-Adresse}:$SETUP_PORT/$TOKEN"
echo "  (Das Programm öffnet die Seite selbst. Dieses Fenster offen lassen.)"
echo
docker run --rm --name gezeiten-setup --network host -v gezeiten-data:/data -e FINANZ_STORAGE=sqlite "$IMG" python3 setup_web.py "$TOKEN" "$SETUP_PORT"
