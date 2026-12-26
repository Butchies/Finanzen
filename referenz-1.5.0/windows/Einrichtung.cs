using System;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.Net;
using System.Net.Sockets;
using System.Reflection;
using System.Security.Cryptography;
using System.Text;
using System.Text.RegularExpressions;
using System.Threading;
using System.Windows.Forms;

class Einrichtung : Form
{
    const string DIR = "/mnt/HD/HD_a2/gezeiten-app";
    TextBox ip, user, host, port, imap;
    Label info;
    readonly string work = Path.Combine(Path.GetTempPath(), "GezeitenEinrichtung");
    readonly string store = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.ApplicationData), "GezeitenEinrichtung.txt");

    [STAThread]
    static void Main() { Application.EnableVisualStyles(); Application.Run(new Einrichtung()); }

    Einrichtung()
    {
        Text = "Gezeiten – Einrichtung auf dem NAS";
        Font = new Font("Segoe UI", 10f);
        ClientSize = new Size(640, 692);
        FormBorderStyle = FormBorderStyle.FixedSingle;
        MaximizeBox = false;
        StartPosition = FormStartPosition.CenterScreen;
        AutoScaleMode = AutoScaleMode.Dpi;
        BackColor = Color.White;

        ip = Field("NAS-Adresse im Heimnetz", "192.168.178.2", 16);
        user = Field("SSH-Benutzer", "sshd", 50);
        host = Field("Internet-Adresse (DuckDNS)", "DEINE-ADRESSE.duckdns.org", 84);
        port = Field("Port von außen", "8931", 118);
        imap = Field("Mailserver (optional)", "", 152);

        var all = new Button(); all.Text = "Alles automatisch einrichten"; all.SetBounds(16, 192, 608, 48);
        all.Font = new Font("Segoe UI", 13f, FontStyle.Bold); all.FlatStyle = FlatStyle.Flat;
        all.BackColor = Color.FromArgb(23, 105, 194); all.ForeColor = Color.White;
        all.Click += delegate { Everything(); };
        Controls.Add(all);
        Step("1.  Verbinden und Dateien übertragen", 252, delegate { Upload(); });
        Step("2.  Server bauen und starten", 294, delegate { Remote("installieren"); });
        Step("3.  Konto anlegen (im Browser, mit QR-Code)", 336, delegate { Account(); });
        Step("4.  Zugriff aus dem Internet einschalten", 378, delegate { Remote("an"); });
        Step("5.  Portfreigaben in Hub und Fritzbox", 420, delegate { Ports(); });
        Step("6.  Gezeiten im Browser öffnen", 462, delegate { if (Valid()) Open("https://" + host.Text.Trim() + ":" + port.Text.Trim()); });
        Small("Status prüfen", 16, delegate { Remote("status"); });
        Small("Von außen ausschalten", 224, delegate { Remote("aus"); });
        Small("Fritzbox öffnen", 432, delegate { Open("http://fritz.box"); });

        info = new Label();
        info.SetBounds(16, 560, 608, 120);
        info.Text = "Normalfall: nur den großen Knopf drücken. Im schwarzen Fenster einmal das SSH-Passwort des NAS "
            + "eintippen (man sieht nichts) und Enter. Beim ersten Mal öffnet sich eine Seite für dein Gezeiten-Passwort "
            + "und den QR-Code.\r\n\r\nDie Knöpfe 1 bis 6 sind nur nötig, falls etwas hakt.";
        Controls.Add(info);
        LoadValues();
    }

    TextBox Field(string label, string value, int y)
    {
        var l = new Label(); l.Text = label; l.SetBounds(16, y + 3, 220, 24);
        var t = new TextBox(); t.Text = value; t.SetBounds(244, y, 380, 26);
        Controls.Add(l); Controls.Add(t);
        return t;
    }

    void Step(string text, int y, EventHandler click)
    {
        var b = new Button(); b.Text = text; b.SetBounds(16, y, 608, 36);
        b.TextAlign = ContentAlignment.MiddleLeft; b.FlatStyle = FlatStyle.Flat;
        b.BackColor = Color.FromArgb(232, 241, 252); b.Click += click;
        Controls.Add(b);
    }

    void Small(string text, int x, EventHandler click)
    {
        var b = new Button(); b.Text = text; b.SetBounds(x, 510, 192, 32); b.Click += click;
        Controls.Add(b);
    }

    // Alle Eingaben landen in einem Befehl – deshalb nur harmlose Zeichen zulassen
    bool Valid()
    {
        int p;
        string bad = null;
        if (!Regex.IsMatch(ip.Text.Trim(), @"^[A-Za-z0-9][A-Za-z0-9.\-]*$")) bad = "NAS-Adresse";
        else if (!Regex.IsMatch(user.Text.Trim(), @"^[A-Za-z0-9_][A-Za-z0-9_\-]*$")) bad = "SSH-Benutzer";
        else if (!Regex.IsMatch(host.Text.Trim(), @"^[A-Za-z0-9][A-Za-z0-9.\-]*$")) bad = "Internet-Adresse (ohne https://)";
        else if (!int.TryParse(port.Text.Trim(), out p) || p < 1024 || p > 65535) bad = "Port (1024 bis 65535)";
        else if (!Regex.IsMatch(imap.Text.Trim(), @"^[A-Za-z0-9.\-]*$")) bad = "Mailserver";
        if (bad != null) { MessageBox.Show("Bitte prüfen: " + bad, Text); return false; }
        try { File.WriteAllLines(store, new[] { ip.Text, user.Text, host.Text, port.Text, imap.Text }); } catch (IOException) { }
        return true;
    }

    void LoadValues()
    {
        try
        {
            if (!File.Exists(store)) return;
            var v = File.ReadAllLines(store);
            var boxes = new[] { ip, user, host, port, imap };
            for (int i = 0; i < v.Length && i < boxes.Length; i++) boxes[i].Text = v[i];
        }
        catch (IOException) { }
    }

    string Target() { return user.Text.Trim() + "@" + ip.Text.Trim(); }

    void Upload() { Send("pruefen", null); }

    // Eine einzige SSH-Verbindung: übertragen, bauen, Konto, Internet – nur ein Passwort
    void Everything()
    {
        if (!Valid()) return;
        Send("alles " + StartSetupPage(), "https://" + host.Text.Trim() + ":" + port.Text.Trim());
    }

    void Send(string action, string openAfter)
    {
        if (!Valid()) return;
        try
        {
            using (var c = new TcpClient())
            {
                var a = c.BeginConnect(ip.Text.Trim(), 22, null, null);
                if (!a.AsyncWaitHandle.WaitOne(4000)) throw new SocketException();
                c.EndConnect(a);
            }
        }
        catch (SocketException)
        {
            MessageBox.Show("Das NAS antwortet nicht auf SSH (Port 22).\nAdresse prüfen und SSH im WD-Dashboard einschalten.", Text);
            return;
        }
        Directory.CreateDirectory(work);
        using (var s = Assembly.GetExecutingAssembly().GetManifestResourceStream("app.tar.gz"))
        using (var f = File.Create(Path.Combine(work, "app.tar.gz"))) s.CopyTo(f);
        string conf = "ORIGIN=https://" + host.Text.Trim() + ":" + port.Text.Trim() + "\\nIMAP_HOST=" + imap.Text.Trim() + "\\n";
        string cmd = "mkdir -p " + DIR + " && tar -xzf - -C " + DIR + " && printf '" + conf + "' > /mnt/HD/HD_a2/gezeiten.conf"
            + " && echo '  OK      Dateien übertragen' && sh " + DIR + "/assist.sh " + action;
        Run("ssh -o ConnectTimeout=10 " + Target() + " \"" + cmd + "\" < \"%~dp0app.tar.gz\"", openAfter);
    }

    // Startet die Einrichtungsseite auf dem NAS und öffnet sie, sobald sie antwortet
    void Account()
    {
        if (!Valid()) return;
        Remote("konto " + StartSetupPage());
    }

    string StartSetupPage()
    {
        var raw = new byte[16];
        using (var rng = RandomNumberGenerator.Create()) rng.GetBytes(raw);
        string token = BitConverter.ToString(raw).Replace("-", "").ToLowerInvariant();
        string url = "http://" + ip.Text.Trim() + ":8099/" + token;
        var wait = new Thread((ThreadStart)delegate
        {
            for (int i = 0; i < 900; i++)
            {
                Thread.Sleep(1000);
                try
                {
                    var q = (HttpWebRequest)WebRequest.Create(url);
                    q.Timeout = 2000; q.Proxy = null;
                    using (q.GetResponse()) { }
                    Open(url);
                    return;
                }
                catch (WebException) { }
            }
        });
        wait.IsBackground = true;
        wait.Start();
        return token;
    }

    void Remote(string action)
    {
        if (!Valid()) return;
        Run("ssh -t -o ConnectTimeout=10 " + Target() + " \"sh " + DIR + "/assist.sh " + action + "\"", null);
    }

    void Run(string ssh, string openAfter)
    {
        if (!File.Exists(Path.Combine(Environment.SystemDirectory, @"OpenSSH\ssh.exe"))
            && !File.Exists(Path.Combine(Environment.GetEnvironmentVariable("windir") ?? "", @"Sysnative\OpenSSH\ssh.exe")))
        {
            MessageBox.Show("Windows-SSH fehlt.\nEinstellungen > System > Optionale Features > OpenSSH-Client installieren.", Text);
            return;
        }
        Directory.CreateDirectory(work);
        string bat = Path.Combine(work, "schritt.cmd");
        File.WriteAllText(bat, "@echo off\r\nchcp 65001 >nul\r\n" + ssh + "\r\n"
            + "if errorlevel 1 (echo. & echo Es gab einen Fehler - siehe oben.)"
            + (openAfter == null ? "" : " else (start \"\" \"" + openAfter + "\")") + "\r\necho.\r\npause\r\n", new UTF8Encoding(false));
        var psi = new ProcessStartInfo("cmd.exe", "/c \"\"" + bat + "\"\"");
        psi.UseShellExecute = true;
        Process.Start(psi);
    }

    void Ports()
    {
        if (!Valid()) return;
        MessageBox.Show("Zwei Freigaben, beide TCP " + port.Text.Trim() + ":\n\n"
            + "1. Im Hub (das Gerät vor der Fritzbox): TCP " + port.Text.Trim() + " an die Fritzbox.\n\n"
            + "2. In der Fritzbox: Internet > Freigaben > Portfreigaben > Gerät " + ip.Text.Trim()
            + " > neue Freigabe TCP " + port.Text.Trim() + ".\n\n"
            + "Testen am Handy über mobile Daten, nicht über WLAN.", Text);
    }

    void Open(string url)
    {
        var psi = new ProcessStartInfo(url); psi.UseShellExecute = true;
        Process.Start(psi);
    }
}
