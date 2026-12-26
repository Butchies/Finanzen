# Gezeiten · Finanz-Monitor

[Installationspakete](downloads/) · [Einrichtung](INSTALLATION.md) · [Technische Übergabe für Entwickler und KI](README-KI.md)


**Serverversion für PC und Android.** Im Browser gibt es eine gemeinsame Monatsübersicht mit Buchungen, Kategorien, fälligen Zahlungen, Lohnzetteln, Krediten, PayPal-Abgleich und Postfach. Das Passwort entsperrt die verschlüsselte Finanzdatei. Den zweiten Schritt bestätigt man per Authenticator-Code oder auf Android mit einem registrierten Passkey.

[Server einrichten und bestehende Daten übernehmen](web/README.md)

[Ansicht auf dem PC](bilder/Web-PC.jpg) · [Ansicht auf Android](bilder/Web-Android.jpg)

**Gezeiten auf dem NAS öffnen:** https://butchies-groove.duckdns.org:8931/ (HTTPS-Port 8931). In der bereits veröffentlichten Android-App unter „Server“ diese vollständige Adresse eintragen.

**NAS-Paket 2.1.1** für die WD My Cloud EX2 Ultra mit OS 5: [BIN herunterladen](downloads/Gezeiten-MyCloudEX2Ultra-OS5.bin). Das Paket verwendet die Anwendung aus 2.1, ARMv7-Python-Pakete und den vorhandenen Apache-Proxy. Der Paketinhalt wurde geprüft. Der Gerätetest steht aus. Bauen mit `sh build-nas.sh`. Für Python 3.9 enthält das NAS-Paket FinTS 5.0.0. Ein echter Bankabruf wurde nicht getestet.

## Bestehende Installation aktualisieren

Ausgangspunkt für Änderungen ist der aktuelle Projektstand. `referenz-1.5.0/` dient zum Nachschlagen einzelner Funktionen. Änderungen einzeln mit dem aktuellen Code abgleichen. Die unten genannten Ports, Pfade und Adressen beschreiben frühere Installationen. Bei einem Update haben die tatsächlich eingerichteten Werte Vorrang.

Vor einem NAS-Update das verwendete Datenvolume, die Serverkonfiguration, Schlüssel und Proxy-Konfiguration ermitteln und zusammen sichern. Die Wiederherstellung auf einer getrennten Testinstallation prüfen. Dort das Update mit einer Kopie des Bestands durchspielen und Anmeldung mit bestehendem Konto, Kontostände, Buchungen, Abrufeinstellungen und Zugriff über die bisherige Serveradresse prüfen. Erst danach das Paket auf dem laufenden NAS einsetzen.

## Bisherige Windows-Anwendung

Windows-Programm, das auf dem NAS liegt und vom PC gestartet wird.

## Funktionen
- Einnahmen und Ausgaben je Monat mit Kategorien (Bank-CSV)
- Anstehende Ausgaben mit Hinweis beim Start und Kalenderdatei fürs Handy
- Lohnzettel mit allen Abzügen und Abgleich mit dem Geldeingang
- Raten, Kredite und Kreditrechner
- PayPal-Abgleich (CSV)
- E-Mails lesend abrufen (IMAP) und sortieren
- Zwei Stufen Schutz: Passwort (verschlüsselt die Daten) und Code aus der Authenticator-App

## Start
`FinanzMonitor.exe` und `Anleitung.txt` auf eine eigene NAS-Freigabe kopieren und die EXE starten.
Selbst bauen: `build.bat` ausführen.

## Stand
- Getestet nur unter Linux mit Mono, noch nicht unter Windows.
- E-Mail-Abruf nur mit einem simulierten Server getestet.
- Noch kein Direktabruf von Bank (FinTS) oder PayPal.
- Die EXE ist nicht signiert.

Die Bilder in `bilder/` zeigen erfundene Beispieldaten.


## Sinnvolle nächste Änderungen (Stand 26.12.2026, Version 2.1)

Gezeiten läuft im Heimnetz und von unterwegs. Die Punkte unten betreffen Version 2.1 und sind noch nicht umgesetzt.

### 1. Freischaltung nur mit Genehmigung des Besitzers
- Registrierung ist standardmäßig ausgeschaltet.
- Der Besitzer (Admin) wird einmalig bei der Einrichtung im Heimnetz festgelegt.
- Neue Konten entstehen nur über einen Einladungscode, den der Besitzer erzeugt (einmal gültig, läuft nach 24 Stunden ab).
- Jedes neue Konto bleibt gesperrt, bis der Besitzer es in der App freigibt. Vorher kein Login und kein Datenabruf.
- Der Besitzer sieht alle Konten und kann sie sperren oder löschen.
- Offene Anfragen sind begrenzt, damit niemand den Server damit füllt.

### 2. Weiterer Schutz
- Sperre nach Fehlversuchen je Absenderadresse und Benutzer statt für alle gemeinsam.
- Banking-PIN nicht dauerhaft speichern. Falls der tägliche Abruf sie braucht: Schlüssel getrennt von den Daten aufbewahren und den Abruf je Konto abschaltbar machen.

### 3. Betrieb auf der WD My Cloud EX2 Ultra
- Basis-Image `arm32v7/debian:bullseye-slim` statt `trixie` (Debian 11 erhält keine Sicherheitsupdates mehr, daher nur Übergangslösung).
- Container mit `--network host` starten.
- Serveradresse einstellbar statt fest `den früheren Heimnetz-Host`, auch in Android-App und Windows-Starter.
- Installationsskript nach `Nas_Prog/Gezeiten` kopieren lassen.

### 4. Bedienung
- Ersteinrichtung mit QR-Code.
- Mindestlänge des Passworts 6 Zeichen.
- Ein Kamera-Knopf, der Beleg oder Lohnzettel erkennt und die Werte zur Bestätigung einträgt.

### 5. Angaben zum Bauen der Server-Datei (.bin)

Zielgerät
- WD My Cloud EX2 Ultra, OS 5, ARMv7 (32 Bit), Docker über die WD-App.

Erfahrungen auf diesem Gerät
- `python:3.12-slim-trixie` startet nicht. `arm32v7/debian:bullseye-slim` verwenden (Python 3.9, der Code muss dazu passen).
- Das Quellverzeichnis `bullseye-security` liefert 404. Im Dockerfile nur die Hauptquelle verwenden.
- Veröffentlichte Docker-Ports antworten nicht (`Empty reply from server`). `--network host` verwenden.
- Port 8921 ist belegt.

Funktionierender Aufbau (Stand 1.2.x)
- uvicorn nur auf `127.0.0.1:8098`.
- HTTPS über den vorhandenen Apache-Webserver mit eigenem VirtualHost auf Port 8931, `ProxyPass` mit `timeout=240`.
- `FINANZ_ORIGIN` muss genau der Adresse im Browser entsprechen (einstellbar, nicht fest im Skript).
- Ersteinrichtung nur im Heimnetz auf Port 8099.
- Datenvolume `gezeiten-data` beibehalten und vor jedem Update sichern.
- Vor dem Start alte Container entfernen, die dieses Volume nutzen (sonst Sperrfehler beim Start).

Paket bauen
- `nas/Gezeiten` in ein frisches Verzeichnis `Gezeiten` kopieren, `web` ohne Daten und Konfiguration hinein.
- Darin `mksapkg-OS5 -E -s -m MyCloudEX2Ultra` ausführen (Projekt paul-norman/WD-NAS-App-Builder).
- Versionsnummer in `apkg.rc` und Docker-Tag gleich halten.
- Keine Benutzerdaten, `.env`, privaten Schlüssel oder Zertifikate einpacken.
- Danach `downloads/SHA256SUMS` neu erzeugen.

### 6. Weitere NAS-Punkte

Pakete und Image
- Auf dem NAS nichts kompilieren: fertige ARMv7-Pakete (Wheels, Python 3.9) beim Bauen der .bin herunterladen und mit `--no-index` installieren.
- Geprüfte Versionen: fastapi 0.128.8, uvicorn 0.39.0, starlette 0.49.3, pydantic 2.13.5, pydantic-core 2.46.5, cryptography 45.0.7, webauthn 2.7.0, pyotp 2.9.0.
- `python3-cffi-backend` aus Debian mitinstallieren. Für die Fotoerkennung zusätzlich `tesseract-ocr` und `tesseract-ocr-deu`.
- Falls die Debian-Hauptquelle wegfällt: `archive.debian.org` als Ersatz.
- Neue Abhängigkeiten aus 2.1 (`fints`, `requests`, `tzdata`) sind auf dem Gerät noch nicht erprobt.

Paket und Start
- WD ruft `install.sh <entpacktes Paket> <Nas_Prog>` auf.
- Der Start läuft im Hintergrund (sonst Zeitüberschreitung im Dashboard), wartet auf Docker und prüft, ob der Server antwortet.
- Docker liegt unter `/mnt/HD/HD_a2/Nas_Prog/docker/docker` (in `PATH` aufnehmen).
- Einstellungen in `/mnt/HD/HD_a2/gezeiten.conf` (bleibt bei Updates erhalten), Protokoll in `/mnt/HD/HD_a2/gezeiten.log`.
- Zum Bauen wurde `mksapkg-OS5` aus `WDCommunity/wdpksrc` verwendet (mit OpenSSL-Legacy-Provider).

Zugriff von außen
- Der Apache-Proxy gehört zur Website (`/mnt/HD/HD_a2/butchies-raucherstube/https-proxy`). Eigene Datei `gezeiten.conf` per `Include` einbinden, deren Zertifikat mitnutzen.
- Vor der Änderung sichern, mit `httpd -t` prüfen, bei Fehler zurücksetzen.
- Den Port (8931) in Internet-Hub **und** Fritzbox freigeben (doppeltes NAT).

### 7. Mitgelieferter Code: `referenz-1.5.0/`
Stand 1.5.0, auf dem die NAS-Angaben oben beruhen. Er ist noch **nicht** mit Version 2.1 zusammengeführt.

| Pfad in `referenz-1.5.0/` | Inhalt |
|---|---|
| `nas/Gezeiten/` | NAS-Skripte, Dockerfile, ARM-Paketliste |
| `build-nas.sh` | baut die Server-Datei: `sh build-nas.sh` |
| `web/` | Server und Oberfläche samt QR-Einrichtung, Kamera-Knopf und Tests |
| `windows/` | Einrichtungsassistent für Windows |
| `clients/android/` | Quellen der Android-Start-App |

Benötigt zum Bauen: Linux, `git`, `pip`, Internet. Für Windows-Assistent zusätzlich Mono (`mcs`), für die APK JDK und Android-Build-Tools.

Vor dem Bauen `DEINE-ADRESSE.duckdns.org` durch die eigene Adresse ersetzen. Signierschlüssel, Passwörter und Zugangsdaten sind nicht enthalten.

Vom Assistenten auf NAS, Handy und Windows nicht selbst getestet. Der Serverstart mit 1.2.x lief auf dem NAS; spätere Versionen sind dort unbestätigt.

### 8. Prüfergebnis Version 2.1 (26.12.2026)

| Bereich | Befund | Siehe |
|---|---|---|
| NAS | Basis-Image `trixie`, kein `--network host`, Adresse fest, Installationsziel `Nas_Prog` statt `Nas_Prog/Gezeiten` | Abschnitt 3 und 5 |
| Zugang | Registrierung offen, Sperre gilt für alle gemeinsam | Abschnitt 1 und 2 |
| Abruf | Banking-PIN und Schlüssel liegen auf derselben Platte | Abschnitt 2 |
| Apps | Android und Windows voreingestellt auf `finanzen.home.arpa` | Abschnitt 3 |
| Anleitung | teils noch „2.0“ | `INSTALLATION.md`, `README-KI.md` |

Die 5 mitgelieferten Tests liefen durch, die Prüfsummen stimmten. Die NAS-Befunde stammen aus früheren Erfahrungen auf dem Gerät. Nicht geprüft: NAS, Docker-Build, Handy, Windows, echter Abruf bei Postbank und PayPal.

### 9. Wünsche an die Bedienung
- Ein Knopf richtet alles ein. Passwort nur einmal eingeben.
- QR-Code bei der Ersteinrichtung statt Abtippen des Schlüssels.
- Ein Kamera-Symbol oben rechts: Programm erkennt Lohnzettel, Bankumsatz, PayPal oder Kredit selbst und zeigt die Werte zur Bestätigung.
- Fotos werden nicht gespeichert, nur die bestätigten Werte.
- Lohnzettel landen beim passenden Monat.
- Eine kleine KI auf dem Server ordnet Buchungen zu.
- Kein direkter Mailabruf nötig. Falls später doch: Outlook/MSN braucht OAuth2, Anmeldung mit Passwort über IMAP geht nicht.

In `referenz-1.5.0/` sind QR-Code, Kamera-Knopf, Texterkennung und Zuordnung bereits umgesetzt.

### 10. Windows-Assistent und Android
Windows (`sh windows/build.sh`, braucht `mcs` und `pip`; Ergebnis `dist/Gezeiten-Einrichtung.exe`)
- Felder: NAS-Adresse im Heimnetz, SSH-Benutzer, Internet-Adresse, Port von außen, Mailserver (optional).
- „Alles automatisch einrichten“ überträgt die Dateien und ruft `assist.sh` auf. Das SSH-Passwort wird nur im schwarzen Fenster eingegeben und nicht gespeichert.
- Voraussetzung: OpenSSH-Client unter Windows, SSH am NAS eingeschaltet, Docker-App installiert.

Android (`sh clients/android/build.sh`; braucht `aapt`, `apksigner`, `zipalign`, `dalvik-exchange`, `javac`, Android-Plattform 23)
- `KEYSTORE` und `KEYPASS` als Umgebungsvariablen setzen.
- Die 1.5.0-App öffnet nur die Serveradresse. Für Updates denselben Signierschlüssel verwenden, sonst muss die alte App vorher deinstalliert werden.

### 11. Reihenfolge der offenen Arbeiten
1. Freischaltung nur mit Genehmigung.
2. NAS-Korrekturen in 2.1 übernehmen.
3. Kamera-Erkennung und QR-Einrichtung aus 1.5.0 übernehmen.
4. Neue Server-Datei bauen und auf dem NAS testen.
