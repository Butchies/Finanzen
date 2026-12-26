#!/bin/sh
P=${PROXY_DIR:-/mnt/HD/HD_a2/butchies-raucherstube/https-proxy}
HTTPD=${HTTPD:-/usr/local/apache2/bin/httpd}; [ -x "$HTTPD" ] || HTTPD=$(command -v httpd)
sed -i "\#^Include $P/gezeiten.conf#d" "$P/httpd-https.conf"; rm -f "$P/gezeiten.conf"
"$HTTPD" -f "$P/httpd-https.conf" -k graceful && echo "Zugriff von außen ist aus. Portfreigaben kannst du löschen."
