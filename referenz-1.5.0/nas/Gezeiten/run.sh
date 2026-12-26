#!/bin/sh
# Wartet auf Docker, baut das Image einmal je Version und startet den Server
APP="${1:?}"; . "$APP/env.sh"
i=0
until docker info >/dev/null 2>&1; do
 i=$((i+1)); [ $i -gt 60 ] && { log "FEHLER: Docker läuft nicht. Docker-App installieren/starten."; exit 1; }
 sleep 5
done
IMG=gezeiten-server:$(sed -n 's/^Version:[[:space:]]*//p' "$APP/apkg.rc")
if ! docker image inspect "$IMG" >/dev/null 2>&1; then
 log "Baue $IMG (dauert beim ersten Mal mehrere Minuten)"
 docker build -t "$IMG" "$APP" >> "$LOG" 2>&1 || { log "FEHLER: Build fehlgeschlagen"; exit 1; }
fi
docker rm -f $NAME >/dev/null 2>&1
for c in $(docker ps -aq --filter volume=gezeiten-data); do docker rm -f "$c" >/dev/null 2>&1; done   # Reste früherer Einrichtungen halten sonst die Sperre
docker run -d --name $NAME --restart unless-stopped --network host -v gezeiten-data:/data \
 -e FINANZ_STORAGE=sqlite -e "FINANZ_ORIGIN=$ORIGIN" -e "FINANZ_IMAP_HOST=$IMAP_HOST" "$IMG" \
 python3 -m uvicorn server:app --host 127.0.0.1 --port $PORT --workers 1 --no-access-log >> "$LOG" 2>&1 \
 || { log "FEHLER: Start fehlgeschlagen"; exit 1; }
# Erst melden, wenn der Server wirklich antwortet (auf dem NAS dauert der Start etwas)
i=0
until curl -fs -m 5 -o /dev/null "http://127.0.0.1:$PORT/"; do
 i=$((i+1))
 [ $i -gt 45 ] && { log "FEHLER: Server antwortet nicht auf Port $PORT"; docker logs --tail 20 $NAME >> "$LOG" 2>&1; exit 1; }
 sleep 2
done
log "Server läuft und antwortet (127.0.0.1:$PORT, Adresse $ORIGIN)"
