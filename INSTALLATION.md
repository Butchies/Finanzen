# Gezeiten 2.1 installieren

## WD My Cloud EX2 Ultra (OS 5), NAS-Paket 2.2.0
1. Docker auf dem NAS aktivieren. Der erste ARMv7-Build benötigt Internet, freien Speicher und RAM. Der vorhandene Apache-Proxy nimmt HTTPS auf Port 8931 an und leitet an 127.0.0.1:8098 weiter.
2. Vor einem Update beide Volumes gezeiten-data und gezeiten-tls sichern, während gezeiten-server und gezeiten-https gestoppt sind.
3. Im WD-Dashboard unter Apps das Paket downloads/Gezeiten-MyCloudEX2Ultra-OS5.bin manuell installieren und aktivieren. Das Paket baut das Serverimage beim Start. Den Start unter `/mnt/HD/HD_a2/gezeiten.log` prüfen. Bestehende Einstellungen in `/mnt/HD/HD_a2/gezeiten.conf` haben Vorrang. Auch diese Datei vor dem Update sichern.
4. Die vorhandene HTTPS-Konfiguration und das Zertifikat des Apache-Proxys beibehalten.
5. https://butchies-groove.duckdns.org:8931 öffnen. Mit bestehendem Konto anmelden. Das bestehende Einzelkonto ist als Benutzer **bestand** mit bisherigem Passwort und Authenticator erreichbar. Nur wenn noch gar kein Konto besteht: über SSH `sh /mnt/HD/HD_a2/Nas_Prog/Gezeiten/setup-account.sh` ausführen und die angezeigte Heimnetz-Adresse öffnen. Neue Konten: „Registrieren“ wählen, Benutzername und Passwort (mindestens sechs Zeichen) festlegen, QR-Code mit einer Authenticator-App scannen und den Code bestätigen. Das Konto bleibt gesperrt, bis **bestand** es unter „Anmeldung“ → „Benutzer freigeben“ freigibt.

## Anderer Linux-Server
ZIP entpacken, `cp .env.example .env`, FINANZ_HOST und optional FINANZ_IMAP_HOST setzen. `docker compose up -d --build` ausführen. Compose veröffentlicht HTTPS standardmäßig auf Port 8931. Anleitung für das Zertifikat unter web/README.md beachten.

## Android
Android 11 oder neuer, aktuelles Android System WebView und eingerichtete starke Gerätebiometrie erforderlich. APK installieren. Beim Öffnen und bei der Rückkehr aus dem Hintergrund erscheint die biometrische Freigabe. Unter „Server“ lässt sich die Adresse ändern. Voreinstellung ist https://butchies-groove.duckdns.org:8931. Das Zertifikat des Servers muss auf dem Gerät vertrauenswürdig sein. App-Freigabe und Serveranmeldung sind getrennt. Das Webkonto benötigt Passwort und zweiten Faktor.

## PC und Konten
Gezeiten-Windows.exe öffnet die voreingestellte NAS-Adresse im Windows-x64-Standardbrowser. Andere Adressen direkt im Browser öffnen. Unter „Bank & Karten“ eine Bezeichnung und IBAN oder Kartennummer eingeben. Gezeiten erkennt IBAN, Visa und Mastercard lokal. Nur Typ, Bezeichnung und die letzten vier Zeichen verlassen das Gerät. Im Kontowähler das Ziel auswählen, bevor eine CSV importiert wird. Die Einrichtung stellt keine Live-Verbindung zur Bank her.

## Tägliche Aktualisierung (2.1)
Unter Buchungen oder PayPal beim gewünschten Konto „Täglichen Abruf einrichten“ öffnen. Zugänge ausschließlich auf dem eigenen HTTPS-Server eingeben. Bei Postbank zuerst die FinTS-Produkt-ID des Betreibers wie in README-KI.md beschrieben setzen. PayPal benötigt eigene Live-API-Zugangsdaten mit Transaction-Search-Berechtigung. Ohne diese Voraussetzungen führen die Schaltflächen direkt zur Bankanmeldung bzw. zum PayPal-Aktivitätsbericht. Dort CSV auswählen und einmal in Gezeiten importieren. Manuelle Downloads müssen bei neuen Umsätzen wiederholt werden.
