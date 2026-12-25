using System;
using System.Collections.Generic;
using System.Drawing;
using System.IO;
using System.Linq;
using System.Security.Cryptography;
using System.Text;
using System.Windows.Forms;

// Datendatei: AES-256 verschlüsselt und mit HMAC gegen Veränderung gesichert. Schlüssel nur aus dem Passwort.
class Vault {
  const string Head="FM1:"; byte[] salt, keys;
  public static bool IsEncrypted(string file){ using(var r=new StreamReader(file)){ var b=new char[4]; return r.Read(b,0,4)==4 && new string(b)==Head; } }
  static byte[] Derive(string pw,byte[] salt){ using(var k=new Rfc2898DeriveBytes(pw,salt,600000)) return k.GetBytes(64); }
  static byte[] Random(int n){ var b=new byte[n]; using(var r=RandomNumberGenerator.Create()) r.GetBytes(b); return b; }
  public static Vault Create(string pw){ var v=new Vault{salt=Random(16)}; v.keys=Derive(pw,v.salt); return v; }
  public static Vault Open(string file,string pw){ var all=Convert.FromBase64String(File.ReadAllText(file).Substring(4)); var v=new Vault{salt=all.Take(16).ToArray()}; v.keys=Derive(pw,v.salt); return v.Decrypt(all)==null?null:v; }
  byte[] Mac(byte[] data,int len){ using(var h=new HMACSHA256(keys.Skip(32).ToArray())) return h.ComputeHash(data,0,len); }
  string Decrypt(byte[] all){ if(all.Length<64)return null; var mac=Mac(all,all.Length-32); int diff=0; for(int i=0;i<32;i++)diff|=mac[i]^all[all.Length-32+i]; if(diff!=0)return null;
    using(var a=Aes.Create()){ a.Key=keys.Take(32).ToArray(); a.IV=all.Skip(16).Take(16).ToArray(); using(var d=a.CreateDecryptor()) return Encoding.UTF8.GetString(d.TransformFinalBlock(all,32,all.Length-64)); } }
  public string[] Read(string file){ var t=Decrypt(Convert.FromBase64String(File.ReadAllText(file).Substring(4))); if(t==null)throw new IOException("Passwort passt nicht oder Datei beschädigt."); return t.Split(new[]{'\n'},StringSplitOptions.RemoveEmptyEntries); }
  public void Write(string file,string[] lines){ using(var a=Aes.Create()){ a.Key=keys.Take(32).ToArray(); a.IV=Random(16); byte[] c; var p=Encoding.UTF8.GetBytes(string.Join("\n",lines)); using(var e=a.CreateEncryptor()) c=e.TransformFinalBlock(p,0,p.Length);
      var body=salt.Concat(a.IV).Concat(c).ToArray(); File.WriteAllText(file,Head+Convert.ToBase64String(body.Concat(Mac(body,body.Length)).ToArray())); } }
}

// Einmalcodes wie in Google-/Microsoft-Authenticator (RFC 6238)
static class Totp {
  const string A="ABCDEFGHIJKLMNOPQRSTUVWXYZ234567";
  public static string NewSecret(){ var b=new byte[32]; using(var r=RandomNumberGenerator.Create()) r.GetBytes(b); return new string(b.Select(x=>A[x%32]).ToArray()); }
  public static byte[] Bytes(string s){ var res=new List<byte>(); int buf=0,bits=0; foreach(var c in s){ buf=((buf<<5)|A.IndexOf(c))&0xFFFF; bits+=5; if(bits>=8){bits-=8;res.Add((byte)(buf>>bits));} } return res.ToArray(); }
  public static string Code(byte[] key,long unix){ var m=BitConverter.GetBytes(unix/30); if(BitConverter.IsLittleEndian)Array.Reverse(m); byte[] h; using(var x=new HMACSHA1(key))h=x.ComputeHash(m);
    int o=h[19]&15; int v=((h[o]&127)<<24)|(h[o+1]<<16)|(h[o+2]<<8)|h[o+3]; return (v%1000000).ToString("D6"); }
  public static bool Check(string secret,string code){ long now=DateTimeOffset.UtcNow.ToUnixTimeSeconds(); var k=Bytes(secret); return new[]{-30,0,30}.Any(d=>Code(k,now+d)==code.Replace(" ","")); }
}

partial class App {
  Vault vault; string secret="";

  // Stufe 1: Passwort (entschlüsselt die Daten). Stufe 2: Code vom Handy (sperrt das Programm).
  bool Unlock(){
    if(File.Exists(dataFile)&&Vault.IsEncrypted(dataFile)){
      for(int i=0;i<5;i++){ var v=Prompt("Anmelden – Stufe 1","Passwort:",true); if(v==null)return false; vault=Vault.Open(dataFile,v); if(vault!=null)break; MessageBox.Show(this,"Falsches Passwort."); System.Threading.Thread.Sleep(2000); }
      if(vault==null)return false; Load_(); if(secret=="")return true;
      for(int i=0;i<3;i++){ var c=Prompt("Anmelden – Stufe 2","6-stelliger Code aus der Authenticator-App:",false); if(c==null)return false; if(Totp.Check(secret,c))return true; MessageBox.Show(this,"Code falsch. Uhrzeit am PC und Handy prüfen."); }
      return false; }
    // Erster Start: Schutz einrichten
    string pw;
    while(true){ pw=Prompt("Schutz einrichten – Stufe 1","Neues Passwort (mind. 10 Zeichen).\nACHTUNG: Ohne Passwort sind die Daten verloren.",true); if(pw==null)return false;
      if(pw.Length<10){MessageBox.Show(this,"Zu kurz.");continue;} var again=Prompt("Schutz einrichten","Passwort wiederholen:",true); if(again==null)return false; if(again==pw)break; MessageBox.Show(this,"Stimmt nicht überein."); }
    var s=Totp.NewSecret();
    while(true){ var c=Prompt("Schutz einrichten – Stufe 2","Am Handy in der Authenticator-App „Schlüssel eingeben“ wählen\nund diesen Schlüssel abtippen (auf Papier sicher aufheben):\n\n"+Regex4(s)+"\n\nDann den angezeigten 6-stelligen Code hier eingeben:",false); if(c==null)return false; if(Totp.Check(s,c))break; MessageBox.Show(this,"Code falsch, bitte erneut."); }
    Load_(); secret=s; vault=Vault.Create(pw); Save(); return true; }
  static string Regex4(string s){ return string.Join(" ",Enumerable.Range(0,s.Length/4).Select(i=>s.Substring(i*4,4)).ToArray()); }
  string Prompt(string title,string text,bool hidden){
    var f=new Form{Text=title,ClientSize=new Size(520,250),StartPosition=FormStartPosition.CenterScreen,Font=Font,FormBorderStyle=FormBorderStyle.FixedDialog,MaximizeBox=false,MinimizeBox=false};
    f.Controls.Add(new Label{Text=text,Left=14,Top=14,Width=495,Height=150});
    var t=new TextBox{Left=14,Top=170,Width=490,UseSystemPasswordChar=hidden}; var ok=new Button{Text="Weiter",Left=394,Top=208,Width=110,DialogResult=DialogResult.OK};
    f.Controls.Add(t); f.Controls.Add(ok); f.AcceptButton=ok; f.ActiveControl=t; return f.ShowDialog(this)==DialogResult.OK?t.Text:null; }
}
