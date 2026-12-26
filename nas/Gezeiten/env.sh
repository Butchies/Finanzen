# Gemeinsame Einstellungen aller Gezeiten-Skripte
CONF=/mnt/HD/HD_a2/gezeiten.conf      # bleibt bei Updates erhalten
LOG=/mnt/HD/HD_a2/gezeiten.log
PORT=8098                             # nur am NAS selbst erreichbar (hinter dem Proxy)
SETUP_PORT=8099                       # nur während der Kontoeinrichtung, nur Heimnetz
ORIGIN=https://butchies-groove.duckdns.org:8931
IMAP_HOST=
[ -f "$CONF" ] && . "$CONF"
PATH="$PATH:/usr/bin:/bin:/sbin:/usr/sbin:/usr/local/bin:/mnt/HD/HD_a2/Nas_Prog/docker/docker"
export PATH
NAME=gezeiten-server
log() { echo "$(date '+%F %T') $*" >> "$LOG"; }
