#!/bin/sh
# Vom Windows-Assistenten per SSH aufgerufen: assist.sh <alles|pruefen|installieren|konto|an|aus|status>
APP=$(cd "$(dirname "$0")" && pwd); . "$APP/env.sh"
P=${PROXY_DIR:-/mnt/HD/HD_a2/butchies-raucherstube/https-proxy}
ok() { echo "  OK      $*"; }
no() { echo "  FEHLT   $*"; }
running() { [ "$(docker inspect -f '{{.State.Running}}' $NAME 2>/dev/null)" = true ]; }
account() { docker exec $NAME test -f /data/Gezeiten.sqlite3 2>/dev/null && docker exec $NAME python3 -c 'import sys,vault; sys.exit(0 if vault.exists() else 1)' 2>/dev/null; }
case "$1" in
pruefen)
  if docker info >/dev/null 2>&1; then ok "Docker läuft"; else no "Docker (WD-Dashboard > Apps > Docker installieren/starten)"; fi
  if [ -f "$P/httpd-https.conf" ]; then ok "HTTPS-Proxy der Website"; else no "HTTPS-Proxy der Website ($P) - ohne ihn kein Zugriff von außen"; fi
  df -h /mnt/HD/HD_a2 2>/dev/null | tail -n1 | awk '{print "  Frei auf dem NAS: " $4}' ;;
installieren)
  touch "$LOG"; tail -n0 -f "$LOG" & T=$!
  sh "$APP/run.sh" "$APP"; sleep 3; kill $T 2>/dev/null
  if running && curl -fs -m 5 -o /dev/null "http://127.0.0.1:$PORT/"; then ok "Server antwortet. Weiter mit Schritt 3."; else no "Server antwortet nicht - siehe Meldungen oben"; docker logs --tail 20 $NAME 2>&1; exit 1; fi ;;
konto)
  WANT=gezeiten-server:$(sed -n 's/^Version:[[:space:]]*//p' "$APP/apkg.rc")
  if ! running || [ "$(docker inspect -f '{{.Config.Image}}' $NAME 2>/dev/null)" != "$WANT" ]; then sh "$0" installieren; fi
  running || exit 1
  if account; then ok "Konto ist bereits eingerichtet."; else sh "$APP/setup-account.sh" "$2"; fi ;;
alles)
  echo "== 1/4 NAS prüfen"; sh "$0" pruefen
  docker info >/dev/null 2>&1 || exit 1
  echo "== 2/4 Server bauen und starten (beim ersten Mal mehrere Minuten)"; sh "$0" installieren || exit 1
  echo "== 3/4 Konto"; sh "$0" konto "$2"
  account || { no "Konto wurde nicht angelegt. Knopf noch einmal drücken."; exit 1; }
  ok "Konto vorhanden"
  echo "== 4/4 Zugriff aus dem Internet"; sh "$APP/enable-remote.sh" || exit 1
  i=0; until curl -fs -m 5 -o /dev/null "http://127.0.0.1:$PORT/"; do i=$((i+1)); [ $i -gt 45 ] && { no "Server antwortet nicht"; exit 1; }; sleep 2; done
  ok "Alles eingerichtet: $ORIGIN" ;;
an) sh "$APP/enable-remote.sh" ;;
aus) sh "$APP/disable-remote.sh" ;;
status)
  if curl -fs -m 5 -o /dev/null "http://127.0.0.1:$PORT/"; then ok "Server antwortet"; else no "Server antwortet nicht"; docker logs --tail 15 $NAME 2>&1; fi
  if account; then ok "Konto eingerichtet"; else no "Konto (Schritt 3)"; fi
  if [ -f "$P/gezeiten.conf" ]; then ok "Zugriff von außen eingeschaltet: $ORIGIN"; else no "Zugriff von außen (Schritt 4)"; fi
  if netstat -tln 2>/dev/null | grep -q ":${ORIGIN##*:} "; then ok "Port ${ORIGIN##*:} ist offen am NAS"; else no "Port ${ORIGIN##*:} am NAS"; fi
  echo; echo "Letzte Meldungen:"; tail -n 8 "$LOG" 2>/dev/null ;;
*) echo "Unbekannte Aktion: $1"; exit 1 ;;
esac
