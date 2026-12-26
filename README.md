# Gezeiten · Finanz-Monitor

[Installationspakete](downloads/) · [Einrichtung](INSTALLATION.md) · [Technische Übergabe für Entwickler und KI](README-KI.md)


**Serverversion für PC und Android.** Im Browser gibt es eine gemeinsame Monatsübersicht mit Buchungen, Kategorien, fälligen Zahlungen, Lohnzetteln, Krediten, PayPal-Abgleich und Postfach. Das Passwort entsperrt die verschlüsselte Finanzdatei. Den zweiten Schritt bestätigt man per Authenticator-Code oder auf Android mit einem registrierten Passkey.

[Server einrichten und bestehende Daten übernehmen](web/README.md)

[Ansicht auf dem PC](bilder/Web-PC.jpg) · [Ansicht auf Android](bilder/Web-Android.jpg)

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

