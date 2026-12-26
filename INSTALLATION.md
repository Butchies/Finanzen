# Gezeiten 1.0 – Installation

## WD My Cloud EX2 Ultra mit My Cloud OS 5
1. Docker auf dem NAS aktivieren. Docker muss ARMv7-Linux-Container ausführen und für den Erstaufbau Images und Python-Pakete herunterladen können. Der erste Build kann auf dem NAS viel RAM, Zeit und freien Speicher benötigen. Port 8443 muss frei sein.
2. Im lokalen DNS den Namen finanzen.home.arpa auf die LAN-Adresse des NAS setzen. Handy und PC müssen diesen Namen im Heimnetz auflösen können.
3. Im WD-Dashboard unter Apps die Datei Gezeiten-MyCloudEX2Ultra-OS5.bin **als App** manuell installieren und aktivieren. Bei einem fehlgeschlagenen Build per SSH im installierten Verzeichnis das Startskript mit dem Verzeichnispfad ausführen, um dessen Ausgabe zu sehen.
4. Über SSH auf dem NAS das Privatkonto einmalig einrichten. Der Server wird dazu kurz gestoppt. Passwort und Einmalcode werden ausschließlich im interaktiven Terminal eingegeben.

       docker stop gezeiten-server
       docker run --rm -it -v gezeiten-data:/data -e FINANZ_STORAGE=sqlite gezeiten-server:1.0 python setup_account.py
       docker start gezeiten-server

5. Öffentliches Stammzertifikat des eigenen NAS in einen lokalen Ordner kopieren:

       docker cp gezeiten-https:/data/caddy/pki/authorities/local/root.crt ./gezeiten-root.crt

   Über einen vertrauenswürdigen Weg auf die eigenen Geräte übertragen und als CA-Zertifikat installieren. Anschließend https://finanzen.home.arpa:8443 öffnen. Einen vorhandenen FM1-Bestand vor der Kontoerstellung nach /data/FinanzDaten.txt im Datenvolume kopieren. Beim ersten Speichern übernimmt der Server ihn in SQLite. Die ursprüngliche Datei bleibt als unveränderte Kopie erhalten.
6. Zum Sichern den Server stoppen und die kompletten Docker-Volumes gezeiten-data und gezeiten-tls geschützt sichern. Dann wieder starten. Die Datenbank Gezeiten.sqlite3 enthält die verschlüsselte aktuelle Fassung und nach Änderungen den vorherigen Stand. Deinstallation der WD-App lässt beide Volumes bestehen.

## Android
Gezeiten-Android.apk auf dem eigenen Gerät installieren. Die App startet mit einer editierbaren HTTPS-Adresse. „Finanzkonto öffnen“ öffnet den Server im Android-Browser. Das Konto zuerst mit Passwort und Authenticator öffnen, dann unter „Anmeldung“ den Android-Passkey registrieren. Die App speichert ausschließlich die Serveradresse. Biometrie und Anmeldung übernimmt der Browser am Server. Eine Neusignierung mit einem anderen Schlüssel erfordert eine Neuinstallation der Starter-App.

## Windows und Web
Gezeiten-Windows.exe startet die NAS-Adresse im Standardbrowser von Windows x64. Für andere Adressen oder Betriebssysteme die HTTPS-Adresse im Browser öffnen. Auf einem separaten Linux-Server das ZIP entpacken und web/README.md für Docker Compose befolgen. Compose nimmt standardmäßig Port 443, der WD-Installer 8443. Beide Installationen haben getrennte Datenvolumes. Alle Clients auf denselben Server richten.

## Prüfung
APK-Signatur (v2/v3), Manifest, Windows-Dateiformat und Erzeugung des WD-App-Pakets geprüft. NAS-Installation, ARM-Container-Build, Windows-Start und Fingerabdruck am echten Handy müssen auf Zielgeräten geprüft werden.
