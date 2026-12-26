# Gezeiten 1.1 – Installation

## WD My Cloud EX2 Ultra mit My Cloud OS 5
Voraussetzungen: Docker-App läuft, HTTPS-Proxy der Website (DEINE-ADRESSE.duckdns.org) läuft, SSH ist an.

1. WD-Dashboard → Apps → App manuell installieren → `Gezeiten_1.5.0_EX2Ultra.bin`.
2. Beim ersten Start baut das NAS das Image (einige Minuten, Internet nötig). Stand in PuTTY:
   `tail -f /mnt/HD/HD_a2/gezeiten.log` bis „Server läuft“ erscheint (Ende mit Strg+C).
3. Konto anlegen: `sh /mnt/HD/HD_a2/Nas_Prog/Gezeiten/setup-account.sh`, die angezeigte Adresse im Browser öffnen, QR-Code scannen.
4. Zugriff aus dem Internet einschalten (PuTTY): `sh /mnt/HD/HD_a2/Nas_Prog/Gezeiten/enable-remote.sh`
5. TCP 8921 im Hub an die Fritzbox und in der Fritzbox an das NAS freigeben.
6. Am Handy über mobile Daten `https://DEINE-ADRESSE.duckdns.org:8921` öffnen, anmelden,
   unter „Anmeldung“ den Passkey (Fingerabdruck) einrichten.

Ausschalten: `sh /mnt/HD/HD_a2/Nas_Prog/Gezeiten/disable-remote.sh`.
Andere Adresse oder Mailserver: in `/mnt/HD/HD_a2/gezeiten.conf` z. B. `ORIGIN=https://name:8921`
und `IMAP_HOST=imap.gmx.net` eintragen, App aus- und wieder einschalten.
Die Daten liegen im Docker-Volume `gezeiten-data` und bleiben beim Deinstallieren erhalten.
App selbst bauen: `sh build-nas.sh`.

## Android
Gezeiten-Android.apk auf dem eigenen Gerät installieren. Die App startet mit einer editierbaren HTTPS-Adresse. „Finanzkonto öffnen“ öffnet den Server im Android-Browser. Das Konto zuerst mit Passwort und Authenticator öffnen, dann unter „Anmeldung“ den Android-Passkey registrieren. Die App speichert ausschließlich die Serveradresse. Biometrie und Anmeldung übernimmt der Browser am Server. Eine Neusignierung mit einem anderen Schlüssel erfordert eine Neuinstallation der Starter-App.

## Windows und Web
Gezeiten-Windows.exe startet die NAS-Adresse im Standardbrowser von Windows x64. Für andere Adressen oder Betriebssysteme die HTTPS-Adresse im Browser öffnen. Auf einem separaten Linux-Server das ZIP entpacken und web/README.md für Docker Compose befolgen. Compose nimmt standardmäßig Port 443, der WD-Installer 8443. Beide Installationen haben getrennte Datenvolumes. Alle Clients auf denselben Server richten.

## Prüfung
Unter Linux (x86) geprüft: Servertests, Anmeldung über Apache-HTTPS mit dem Proxy-Skript, ARM-Pakete auf
32-KB-Speicherseiten, Bau der .bin. Noch offen: Installation und Image-Bau auf dem NAS, Zugriff von außen,
Fingerabdruck am echten Handy.
