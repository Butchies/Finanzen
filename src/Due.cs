using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text;
using System.Windows.Forms;

class Upcoming { public DateTime D; public decimal A; public string Name="", Source=""; }

partial class App {
  DataGridView gDue=Grid(); Label dueInfo;

  // Raten aus "Raten & Kredite" plus Zahlungen, die sich monatlich wiederholen
  List<Upcoming> NextDue(DateTime today,int days){ var res=new List<Upcoming>(); var end=today.AddDays(days);
    foreach(var l in loans){ int n=Calc.Plan(l.Sum,l.Zins,l.Rate,l.Months).Count; for(int i=0;i<n;i++){ var d=l.Start.AddMonths(i); if(d>=today&&d<=end) res.Add(new Upcoming{D=d,A=l.Rate,Name=l.Name,Source="Rate / Kredit"}); } }
    foreach(var g in tx.Where(x=>x.A<0).GroupBy(x=>x.Who)){
      var last=g.OrderByDescending(x=>x.D).First();
      // nur ein Treffer pro Monat, sonst sind es Einkäufe und keine festen Kosten
      if(g.GroupBy(x=>x.D.ToString("yyyy-MM")).Any(m=>m.Count()>1)) continue;
      var prev=g.Where(x=>x!=last&&(last.D-x.D).TotalDays>=25&&(last.D-x.D).TotalDays<=35).FirstOrDefault();
      if(prev==null||Math.Abs(last.A-prev.A)>Math.Abs(last.A)*0.1||(today-last.D).TotalDays>40) continue;
      if(loans.Any(l=>l.Search!=""&&(last.N+" "+last.T).ToLower().Contains(l.Search.ToLower()))) continue;
      for(int i=1;i<=3;i++){ var d=last.D.AddMonths(i); if(d>=today&&d<=end) res.Add(new Upcoming{D=d,A=-last.A/100m,Name=g.Key,Source="wiederkehrend (geschätzt)"}); } }
    return res.OrderBy(x=>x.D).ToList(); }

  void DueTab(TabControl tabs){ var bar=Bar(); Btn(bar,"Erinnerungen für Handy-Kalender speichern…",ExportIcs); dueInfo=Info(bar);
    Cols(gDue,"Datum","In","Empfänger","Betrag","Quelle"); Page(tabs,"Demnächst",gDue,bar); }
  void FillDue(){ gDue.Rows.Clear(); var list=NextDue(DateTime.Today,45);
    foreach(var u in list){ int in_=(u.D-DateTime.Today).Days; gDue.Rows.Add(u.D.ToString("dd.MM.yyyy"),in_==0?"heute":in_+" Tg.",u.Name,Money(u.A),u.Source); }
    dueInfo.Text="Nächste 45 Tage: "+Money(list.Sum(x=>x.A)); }
  void Notify_(){ var list=NextDue(DateTime.Today,7); if(list.Count==0)return;
    MessageBox.Show(this,string.Join("\n",list.Take(15).Select(u=>u.D.ToString("dd.MM.")+"  "+u.Name+":  "+Money(u.A)).ToArray())+"\n\nZusammen: "+Money(list.Sum(x=>x.A)),"Anstehende Ausgaben (7 Tage)",MessageBoxButtons.OK,MessageBoxIcon.Information); }
  static string Ics(IEnumerable<Upcoming> list){ var s=new StringBuilder("BEGIN:VCALENDAR\r\nVERSION:2.0\r\nPRODID:-//FinanzMonitor//DE\r\n");
    foreach(var u in list){ var name=u.Name.Replace("\\","\\\\").Replace(";","\\;").Replace(",","\\,"); if(name.Length>40)name=name.Substring(0,40).TrimEnd('\\');
      s.Append("BEGIN:VEVENT\r\nUID:"+u.D.ToString("yyyyMMdd")+"-"+(uint)(u.Name+u.A).GetHashCode()+"@finanzmonitor\r\nDTSTAMP:"+DateTime.UtcNow.ToString("yyyyMMdd'T'HHmmss'Z'")+
        "\r\nDTSTART;VALUE=DATE:"+u.D.ToString("yyyyMMdd")+"\r\nSUMMARY:Zahlung "+name+"\\, "+u.A.ToString("F2",De).Replace(",","\\,")+" EUR\r\n"+
        "BEGIN:VALARM\r\nACTION:DISPLAY\r\nDESCRIPTION:Zahlung steht an\r\nTRIGGER:-PT15H\r\nEND:VALARM\r\nEND:VEVENT\r\n"); }
    return s.Append("END:VCALENDAR\r\n").ToString(); }
  void ExportIcs(){ var list=NextDue(DateTime.Today,92); if(list.Count==0){MessageBox.Show(this,"Keine anstehenden Zahlungen.");return;}
    var d=new SaveFileDialog{FileName="Zahlungen.ics",Filter="Kalender|*.ics"}; if(d.ShowDialog(this)!=DialogResult.OK)return;
    try{ File.WriteAllText(d.FileName,Ics(list),new UTF8Encoding(false)); }catch(Exception ex){MessageBox.Show(ex.Message);} }
}
