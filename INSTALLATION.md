# Gezeiten 2.0 installieren

## WD My Cloud EX2 Ultra (OS 5)
1. Docker auf dem NAS aktivieren. Der erste ARMv7-Build benötigt Internet, freien Speicher und RAM. Port 8443 freihalten. Im lokalen DNS finanzen.home.arpa auf die LAN-Adresse des NAS setzen.
2. Vor einem Update beide Volumes gezeiten-data und gezeiten-tls sichern, während gezeiten-server und gezeiten-https gestoppt sind.
3. Im WD-Dashboard unter Apps das Paket downloads/Gezeiten-MyCloudEX2Ultra-OS5.bin manuell installieren und aktivieren. Das Paket baut das Serverimage beim Start. Mit docker logs gezeiten-server und docker logs gezeiten-https den Start prüfen.
4. Über SSH das öffentliche CA-Zertifikat exportieren: `docker cp gezeiten-https:/data/caddy/pki/authorities/local/root.crt ./gezeiten-root.crt`. Über einen vertrauenswürdigen Weg auf die eigenen Geräte übertragen und als CA installieren. Der private CA-Schlüssel bleibt auf dem Server.
5. https://finanzen.home.arpa:8443 öffnen. „Registrieren“ wählen, Benutzername und Passwort (mindestens zwölf Zeichen) festlegen, Einrichtungsschlüssel in einer Authenticator-App eintragen und den Code bestätigen. Erst danach wird der Zugang aktiv. Das bestehende Einzelkonto ist als Benutzer **bestand** mit bisherigem Passwort und Authenticator erreichbar.

## Anderer Linux-Server
ZIP entpacken, `cp .env.example .env`, FINANZ_HOST und optional FINANZ_IMAP_HOST setzen. `docker compose up -d --build` ausführen. Compose veröffentlicht HTTPS auf Port 443. Anleitung für das Zertifikat unter web/README.md beachten.

## Android
Android 11 oder neuer, aktuelles Android System WebView und eingerichtete starke Gerätebiometrie erforderlich. APK installieren. Beim Öffnen und bei der Rückkehr aus dem Hintergrund erscheint die biometrische Freigabe. Unter „Server“ lässt sich die Adresse ändern. Voreinstellung ist https://finanzen.home.arpa:8443. Ein lokal installiertes CA-Zertifikat wird von der App für diesen Host akzeptiert. Andere Hosts benötigen eine öffentlich vertrauenswürdige Zertifikatskette. App-Freigabe und Serveranmeldung sind getrennt. Das Webkonto benötigt Passwort und zweiten Faktor.

## PC und Konten
Gezeiten-Windows.exe öffnet die voreingestellte NAS-Adresse im Windows-x64-Standardbrowser. Andere Adressen direkt im Browser öffnen. Unter „Bank & Karten“ eine Bezeichnung und IBAN oder Kartennummer eingeben. Gezeiten erkennt IBAN, Visa und Mastercard lokal. Nur Typ, Bezeichnung und die letzten vier Zeichen verlassen das Gerät. Im Kontowähler das Ziel auswählen, bevor eine CSV importiert wird. Die Einrichtung stellt keine Live-Verbindung zur Bank her.

## Tägliche Aktualisierung (2.1)
Unter Buchungen oder PayPal beim gewünschten Konto „Täglichen Abruf einrichten“ öffnen. Zugänge ausschließlich auf dem eigenen HTTPS-Server eingeben. Bei Postbank zuerst die FinTS-Produkt-ID des Betreibers wie in README-KI.md beschrieben setzen. PayPal benötigt eigene Live-API-Zugangsdaten mit Transaction-Search-Berechtigung. Ohne diese Voraussetzungen führen die Schaltflächen direkt zur Bankanmeldung bzw. zum PayPal-Aktivitätsbericht. Dort CSV auswählen und einmal in Gezeiten importieren. Manuelle Downloads müssen bei neuen Umsätzen wiederholt werden.
