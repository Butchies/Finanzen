# Finanz-Monitor auf dem Server

Ein privates Finanzkonto für PC und Android. Beide Geräte öffnen dieselbe HTTPS-Adresse. Buchungen, Kategorien, Lohnzettel und Kredite liegen gemeinsam in der SQLite-Datenbank Gezeiten.sqlite3 mit verschlüsseltem FM1-Inhalt (bei Docker Compose). Der Webserver braucht genau einen Prozess und exklusiven Schreibzugriff auf seinen Datenordner.

## Start im Heimnetz

1. Einen Linux-Server mit Docker und Compose wählen. Im Heimnetz den Namen `finanzen.home.arpa` per lokalem DNS auf dessen IP zeigen lassen. Der Name muss auch vom Handy im WLAN erreichbar sein.
2. Im Hauptordner `cp .env.example .env` ausführen und FINANZ_HOST ggf. anpassen. Für den Postfachabruf zusätzlich den Host des eigenen IMAP-Anbieters in FINANZ_IMAP_HOST eintragen.
3. `docker compose build finanz` ausführen.
4. Bei einem neuen Konto `docker compose run --rm finanz python setup_account.py` ausführen, Passwort vergeben, den Schlüssel in der Authenticator-App eintragen und den ersten Code bestätigen.
5. Bei vorhandenen Desktopdaten Schritt 4 auslassen. Desktopprogramm schließen. Die bestehende verschlüsselte Datei auf dem Server bereitlegen. In einer Linux-Shell im Projektordner einmalig importieren:

   ```sh
   docker compose run --rm -T finanz python -c 'import sys, vault; data=sys.stdin.buffer.read(); assert data.startswith(b"FM1:"), "FM1-Datei erforderlich"; f=vault.FILE.open("xb"); f.write(data); f.close()' < /pfad/zur/FinanzDaten.txt
   ```

   Dafür gelten anschließend dasselbe Passwort und derselbe Authenticator wie bisher. Die Kopie im Servervolume ist jetzt der gemeinsame Datenbestand. Änderungen an einer getrennten Desktopkopie werden nicht synchronisiert.
6. `docker compose up -d` startet Anwendung und HTTPS auf Port 443. Bei bereits belegtem Port den vorhandenen Reverse-Proxy mit einem gültigen HTTPS-Zertifikat verwenden. Dafür den Dienst finanz nur an einen lokalen Port binden, den Proxy auf diesen Port richten und nur den Dienst finanz starten.
7. Bei der mitgelieferten lokalen Zertifizierungsstelle das öffentliche Stammzertifikat auf dem Server mit `docker compose cp https:/data/caddy/pki/authorities/local/root.crt ./finanz-root.crt` exportieren. Über einen vertrauenswürdigen Weg auf PC und Android übertragen und als vertrauenswürdiges CA-Zertifikat installieren. Die privaten Schlüssel verbleiben auf dem Server.
8. Am PC und Android die Adresse aus FINANZ_HOST per HTTPS öffnen. Beim ersten Mal mit Passwort und Authenticator-Code anmelden. Auf Android unter **Anmeldung → Android-Passkey einrichten** das Gerät bestätigen. Beim nächsten Login nach dem Passwort **Mit Fingerabdruck bestätigen** wählen. Ob Fingerabdruck, PIN oder ein anderes Geräteverfahren angeboten wird, steuert Android. Der Authenticator-Code funktioniert weiterhin.

## Betrieb und Sicherung

- Für ein Backup den Dienst finanz stoppen und das gesamte Volume finanzdaten sichern. Das Volume zertifikate getrennt geschützt sichern. Erneut starten mit `docker compose up -d`.
- Im SQLite-Betrieb enthält die Datenbank auch die vorherige verschlüsselte Version. Der Dateimodus verwendet FinanzDaten.bak.
- Nach 20 Minuten endet eine Anmeldung automatisch. Bei Konflikten zwischen Geräten fordert die Anwendung zum Aktualisieren auf. Den Serverdatenordner nicht gleichzeitig mit der Windows-EXE bearbeiten.
- Einen verlorenen Geräte-Passkey nach Anmeldung mit Passwort und Authenticator unter **Anmeldung** entfernen. Zur erneuten Einrichtung ist ein funktionierender Authenticator oder ein anderer registrierter Passkey erforderlich.
- Lokaler Funktionstest ohne Reverse-Proxy: im Ordner web eine virtuelle Python-3.12-Umgebung einrichten, `pip install -r requirements.txt`, `python setup_account.py`, dann `uvicorn server:app --host 127.0.0.1 --port 8000`. Am selben PC `http://localhost:8000` öffnen. Für Android ist die HTTPS-Adresse erforderlich.
