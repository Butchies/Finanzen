#!/bin/sh
# Zugriff aus dem Internet: eigene HTTPS-Tür im vorhandenen Proxy der Website (mit deren Zertifikat)
APP=$(cd "$(dirname "$0")" && pwd); . "$APP/env.sh"
P=${PROXY_DIR:-/mnt/HD/HD_a2/butchies-raucherstube/https-proxy}
MAIN=$P/httpd-https.conf; INC=$P/gezeiten.conf
HTTPD=${HTTPD:-/usr/local/apache2/bin/httpd}; [ -x "$HTTPD" ] || HTTPD=$(command -v httpd)
RPORT=${ORIGIN##*:}; HOST=${ORIGIN#https://}; HOST=${HOST%:*}
case "$RPORT" in ''|*[!0-9]*) echo "ORIGIN braucht einen Port, z. B. https://name:8921"; exit 1;; esac
[ -f "$MAIN" ] || { echo "FEHLER: $MAIN nicht gefunden (HTTPS-Proxy der Website)"; exit 1; }
CERT=$(sed -n 's/^[[:space:]]*SSLCertificateFile[[:space:]]*"\{0,1\}\([^"]*\)"\{0,1\}.*/\1/p' "$MAIN" | head -n1)
KEY=$(sed -n 's/^[[:space:]]*SSLCertificateKeyFile[[:space:]]*"\{0,1\}\([^"]*\)"\{0,1\}.*/\1/p' "$MAIN" | head -n1)
[ -n "$CERT" ] && [ -n "$KEY" ] || { echo "FEHLER: kein Zertifikat in $MAIN"; exit 1; }
if [ ! -f "$INC" ] && netstat -tln 2>/dev/null | grep -q ":$RPORT "; then echo "FEHLER: Port $RPORT ist schon belegt"; exit 1; fi
cp -f "$MAIN" "$MAIN.before-gezeiten"
cat > "$INC" <<CONF
Listen $RPORT
<VirtualHost *:$RPORT>
    ServerName $HOST
    SSLEngine on
    SSLCertificateFile "$CERT"
    SSLCertificateKeyFile "$KEY"
    SSLProtocol all -SSLv3 -TLSv1 -TLSv1.1
    ProxyRequests Off
    ProxyAddHeaders On
    LimitRequestBody 8388608
    ProxyPass / http://127.0.0.1:$PORT/ timeout=240
    ProxyPassReverse / http://127.0.0.1:$PORT/
    Header always set Strict-Transport-Security "max-age=31536000"
    ErrorLog "$P/logs/gezeiten-error.log"
</VirtualHost>
CONF
grep -q "^Include $INC" "$MAIN" || echo "Include $INC" >> "$MAIN"
if ! "$HTTPD" -t -f "$MAIN" >/tmp/gezeiten-test.txt 2>&1; then
  cat /tmp/gezeiten-test.txt; cp -f "$MAIN.before-gezeiten" "$MAIN"; rm -f "$INC"; echo "FEHLER: zurückgesetzt"; exit 1
fi
"$HTTPD" -f "$MAIN" -k graceful || echo "Bitte 'sh $P/start-https.sh' ausführen."
echo "Fertig. Jetzt TCP $RPORT in Hub und Fritzbox freigeben. Adresse: $ORIGIN"
