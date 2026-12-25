using System;
using System.Collections.Generic;
using System.Drawing;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Net.Security;
using System.Net.Sockets;
using System.Security.Cryptography;
using System.Text;
using System.Text.RegularExpressions;
using System.Threading;
using System.Windows.Forms;

class Loan { public string Name="", Search=""; public decimal Sum, Zins, Rate; public int Months; public DateTime Start; }
class Mail { public DateTime Date; public string From="", Subject="", Kind=""; }

static class Calc {
  public static decimal Rate(decimal sum,decimal zins,int n){ double i=(double)zins/1200; if(i==0)return Math.Ceiling(sum*100/n)/100; return Math.Ceiling((decimal)((double)sum*i/(1-Math.Pow(1+i,-n)))*100)/100; }
  public static int Months(decimal sum,decimal zins,decimal rate){ double i=(double)zins/1200; if(rate<=sum*zins/1200) return -1;
    double n= i==0 ? (double)(sum/rate) : -Math.Log(1-i*(double)sum/(double)rate)/Math.Log(1+i); return (int)Math.Ceiling(n-0.000001); }
  public static decimal Sum(decimal zins,int n,decimal rate){ double i=(double)zins/1200; if(i==0)return rate*n; return Math.Round((decimal)((double)rate*(1-Math.Pow(1+i,-n))/i),2); }
  // Zeilen: Monat, Rate, Zinsen, Tilgung, Restschuld
  public static List<decimal[]> Plan(decimal sum,decimal zins,decimal rate,int n){ var l=new List<decimal[]>(); decimal rest=sum;
    for(int m=1;m<=n&&rest>0;m++){ decimal z=Math.Round(rest*zins/1200,2); decimal r=(m==n||rate>=rest+z)?rest+z:rate; rest-=r-z; l.Add(new[]{m,r,z,r-z,rest}); } return l; }
}

static class Imap {
  static string Line(Stream s){ var b=new List<byte>(); int c; while((c=s.ReadByte())>=0 && c!='\n') b.Add((byte)c); if(c<0&&b.Count==0) throw new IOException("Verbindung beendet"); return Encoding.GetEncoding(28591).GetString(b.ToArray()).TrimEnd('\r'); }
  static void Send(Stream s,string t){ var b=Encoding.UTF8.GetBytes(t+"\r\n"); s.Write(b,0,b.Length); s.Flush(); }
  static List<string> Wait(Stream s,string tag,List<string> literals){ var lines=new List<string>();
    while(true){ var l=Line(s); var m=Regex.Match(l,@"\{(\d+)\}$");
      if(l.StartsWith(tag+" ")){ if(!l.StartsWith(tag+" OK")) throw new IOException("Server meldet: "+l.Substring(tag.Length+1)); return lines; }
      lines.Add(l);
      if(m.Success){ var buf=new byte[int.Parse(m.Groups[1].Value)]; int got=0; while(got<buf.Length){ int n=s.Read(buf,got,buf.Length-got); if(n<=0) throw new IOException("Verbindung beendet"); got+=n; }
        if(literals!=null) literals.Add(Encoding.GetEncoding(28591).GetString(buf)); } } }
  static void Login(Stream s,string user,string pw){
    Send(s,"a1 LOGIN {"+Encoding.UTF8.GetByteCount(user)+"}"); Expect(s);
    Send(s,user+" {"+Encoding.UTF8.GetByteCount(pw)+"}"); Expect(s); Send(s,pw); Wait(s,"a1",null); }
  static void Expect(Stream s){ var l=Line(s); while(l.StartsWith("* ")) l=Line(s); if(!l.StartsWith("+")) throw new IOException("Anmeldung abgelehnt: "+l); }
  // Liest nur (EXAMINE + BODY.PEEK): nichts wird als gelesen markiert, verschoben oder gelöscht.
  public static List<Mail> Fetch(Stream s,string user,string pw,int max){
    Line(s); Login(s,user,pw); Send(s,"a2 EXAMINE INBOX");
    int count=0; foreach(var l in Wait(s,"a2",null)){ var m=Regex.Match(l,@"^\* (\d+) EXISTS"); if(m.Success)count=int.Parse(m.Groups[1].Value); }
    var res=new List<Mail>(); if(count>0){ var lit=new List<string>(); Send(s,"a3 FETCH "+Math.Max(1,count-max+1)+":"+count+" (BODY.PEEK[HEADER.FIELDS (FROM SUBJECT DATE)])"); Wait(s,"a3",lit);
      foreach(var h in lit) res.Add(Header(h)); }
    Send(s,"a4 LOGOUT"); return res.OrderByDescending(x=>x.Date).ToList(); }
  public static Mail Header(string raw){
    try{ raw=new UTF8Encoding(false,true).GetString(Encoding.GetEncoding(28591).GetBytes(raw)); }catch(ArgumentException){}
    raw=Regex.Replace(raw,@"\r?\n[ \t]+"," "); var m=new Mail();
    foreach(var l in raw.Split('\n')){ int p=l.IndexOf(':'); if(p<0)continue; var k=l.Substring(0,p).ToLower(); var v=Decode(l.Substring(p+1).Trim());
      if(k=="from")m.From=v; else if(k=="subject")m.Subject=v;
      else if(k=="date"){ DateTimeOffset d; if(DateTimeOffset.TryParse(Regex.Replace(v,@"\s*\(.*\)$",""),CultureInfo.InvariantCulture,DateTimeStyles.None,out d)) m.Date=d.LocalDateTime; } }
    m.Kind=Kind(m.Subject,m.From); return m; }
  static string Decode(string v){ v=Regex.Replace(v,@"(\?=)\s+(=\?)","$1$2");
    return Regex.Replace(v,@"=\?([^?]+)\?([bBqQ])\?([^?]*)\?=",x=>{ try{ var enc=Encoding.GetEncoding(x.Groups[1].Value.Split('*')[0]); var t=x.Groups[3].Value;
      if(x.Groups[2].Value.ToUpper()=="B") return enc.GetString(Convert.FromBase64String(t));
      var b=new List<byte>(); for(int i=0;i<t.Length;i++){ if(t[i]=='='&&i+2<t.Length){ b.Add(Convert.ToByte(t.Substring(i+1,2),16)); i+=2; } else b.Add((byte)(t[i]=='_'?' ':t[i])); }
      return enc.GetString(b.ToArray()); }catch{ return x.Value; } }); }
  public static string Kind(string subject,string from){ var s=(subject+" "+from).ToLower();
    string[][] k={ new[]{"1 Mahnung / Dringend","mahnung|zahlungserinnerung|inkasso|rücklastschrift|überfällig|letzte frist"},
      new[]{"2 Raten & Kredit","\\brate\\b|ratenzahlung|kredit|darlehen|finanzierung|klarna|tilgung"}, new[]{"3 Rechnung","rechnung|invoice|zahlungsbeleg|abschlag"},
      new[]{"4 PayPal","paypal"}, new[]{"5 Lohn","gehaltsabrechnung|lohnabrechnung|entgeltabrechnung|verdienstabrechnung"},
      new[]{"6 Bank","kontoauszug|sparkasse|volksbank|\\bdkb\\b|\\bing\\b|comdirect|postbank|\\bbank\\b"}, new[]{"7 Vertrag & Versicherung","vertrag|versicherung|kündigung|beitrag|police"} };
    foreach(var x in k) if(Regex.IsMatch(s,x[1])) return x[0]; return "9 Sonstiges"; }
}

partial class App {
  List<Tx> pp=new List<Tx>(); List<Loan> loans=new List<Loan>(); SortedDictionary<string,Dictionary<string,decimal>> slips=new SortedDictionary<string,Dictionary<string,decimal>>();
  DataGridView gLoans=Grid(), gPlan=Grid(), gPP=Grid(), gMail=Grid(), gSlip=Grid();
  static readonly CultureInfo Inv=CultureInfo.InvariantCulture;

  static decimal? Num(string s){ var a=Amount(s); return a==null?(decimal?)null:a.Value/100m; }
  static string Money(decimal d){ return d.ToString("N2",De)+" €"; }
  static Button Btn(Control bar,string text,Action a){ var b=new Button{Text=text,AutoSize=true,Height=30}; b.Click+=(o,e)=>a(); bar.Controls.Add(b); return b; }
  static FlowLayoutPanel Bar(){ return new FlowLayoutPanel{Dock=DockStyle.Top,AutoSize=true,Padding=new Padding(4)}; }
  static Label Info(FlowLayoutPanel bar){ var l=new Label{AutoSize=true,Margin=new Padding(8,9,0,0)}; bar.Controls.Add(l); return l; }
  static TabPage Page(TabControl t,string name,Control grid,Control bar){ var p=new TabPage(name); p.Controls.Add(grid); p.Controls.Add(bar); t.TabPages.Add(p); return p; }

  // "2" = Geheimnis für Stufe 2
  void ClearExtra(){ pp.Clear(); loans.Clear(); slips.Clear(); }
  void LoadExtra(string[] p){
    if(p[0]=="2") secret=p[1];
    else if(p[0]=="P") pp.Add(new Tx{D=DateTime.ParseExact(p[1],"yyyy-MM-dd",null),A=long.Parse(p[2]),N=p[3],T=p[4]});
    else if(p[0]=="L") loans.Add(new Loan{Name=p[1],Search=p[2],Sum=decimal.Parse(p[3],Inv),Zins=decimal.Parse(p[4],Inv),Rate=decimal.Parse(p[5],Inv),Months=int.Parse(p[6]),Start=DateTime.ParseExact(p[7],"yyyy-MM-dd",null)});
    else if(p[0]=="S"){ if(!slips.ContainsKey(p[1]))slips[p[1]]=new Dictionary<string,decimal>(); slips[p[1]][p[2]]=decimal.Parse(p[3],Inv); } }
  IEnumerable<string> SaveExtra(){
    return new[]{"2\t"+secret}.Concat(pp.Select(x=>string.Join("\t","P",x.D.ToString("yyyy-MM-dd"),x.A.ToString(),Clean(x.N),Clean(x.T))))
      .Concat(loans.Select(l=>string.Join("\t","L",Clean(l.Name),Clean(l.Search),l.Sum.ToString(Inv),l.Zins.ToString(Inv),l.Rate.ToString(Inv),l.Months.ToString(),l.Start.ToString("yyyy-MM-dd"))))
      .Concat(slips.SelectMany(s=>s.Value.Select(v=>string.Join("\t","S",s.Key,v.Key,v.Value.ToString(Inv))))); }
  void FillExtra(){ FillLoans(); FillPayPal(); FillSlip(); FillDue(); }

  void AddExtraTabs(TabControl tabs){ DueTab(tabs); SlipTab(tabs); LoanTab(tabs); CalcTab(tabs); PayPalTab(tabs); MailTab(tabs); }

  // ---------- Lohnzettel ----------
  // Gruppe: B Brutto, F steuerfrei, S Steuern, V Sozialversicherung, A Abzüge. "*" = häufig
  static readonly string[] Fields={ "B*Grundgehalt / Stundenlohn","B*Zuschläge (steuerpflichtig)","B*Überstunden","B Prämie / Bonus","B Urlaubsgeld","B Weihnachtsgeld / 13. Gehalt","B AG-Anteil VWL","B Geldwerter Vorteil (Dienstwagen, Sachbezug)","B Sonstige Bezüge",
    "F*Steuerfreie Zuschläge (Nacht, Sonntag, Feiertag)","F Fahrtkosten / Jobticket","F Spesen / Verpflegung","F Kurzarbeitergeld","F Sonstige steuerfreie Zahlungen",
    "S*Lohnsteuer","S*Solidaritätszuschlag","S*Kirchensteuer",
    "V*Krankenversicherung (inkl. Zusatzbeitrag)","V*Pflegeversicherung","V*Rentenversicherung","V*Arbeitslosenversicherung",
    "A*Betriebliche Altersvorsorge","A VWL-Sparbetrag","A Abzug geldwerter Vorteil","A Vorschuss / Abschlag","A Pfändung","A Jobrad / Leasing","A Kantine / Verpflegung","A Sonstige Abzüge" };
  ComboBox slipMonth=new ComboBox{Width=110}; CheckBox allFields=new CheckBox{Text="Alle Felder zeigen",AutoSize=true,Margin=new Padding(8,8,0,0)}; Label slipInfo; bool slipFilling;
  static string Name_(string f){ return f.Substring(2); }
  string SlipKey(){ DateTime d; return DateTime.TryParseExact(slipMonth.Text,"MM.yyyy",null,DateTimeStyles.None,out d)?d.ToString("yyyy-MM"):null; }
  void SlipTab(TabControl tabs){ var bar=Bar(); bar.Controls.Add(new Label{Text="Monat (MM.JJJJ):",AutoSize=true,Margin=new Padding(4,9,0,0)});
    var now=DateTime.Today; for(int i=0;i<24;i++) slipMonth.Items.Add(now.AddMonths(-i).ToString("MM.yyyy")); slipMonth.Text=now.ToString("MM.yyyy"); bar.Controls.Add(slipMonth); bar.Controls.Add(allFields);
    Btn(bar,"Vom letzten Lohnzettel übernehmen",()=>{ var k=SlipKey(); if(k==null)return; var prev=slips.Keys.LastOrDefault(x=>string.CompareOrdinal(x,k)<0);
      if(prev==null){MessageBox.Show(this,"Kein früherer Lohnzettel vorhanden.");return;} if(slips.ContainsKey(k)&&MessageBox.Show(this,"Vorhandene Werte überschreiben?",Text,MessageBoxButtons.YesNo)!=DialogResult.Yes)return;
      slips[k]=new Dictionary<string,decimal>(slips[prev]); Save(); FillSlip(); });
    slipInfo=new Label{Dock=DockStyle.Bottom,Height=92,Font=new Font("Segoe UI",10.5f,FontStyle.Bold),Padding=new Padding(8)};
    gSlip.Columns.Add("g","Gruppe"); gSlip.Columns.Add("f","Posten"); gSlip.Columns.Add("v","Betrag (€) – hier eintragen"); gSlip.ReadOnly=false; gSlip.Columns[0].ReadOnly=true; gSlip.Columns[1].ReadOnly=true;
    gSlip.SelectionMode=DataGridViewSelectionMode.CellSelect; gSlip.EditMode=DataGridViewEditMode.EditOnEnter;
    foreach(DataGridViewColumn c in gSlip.Columns)c.SortMode=DataGridViewColumnSortMode.NotSortable;
    gSlip.CellEndEdit+=(o,e)=>{ if(slipFilling||e.ColumnIndex!=2)return; var k=SlipKey(); if(k==null){MessageBox.Show(this,"Monat bitte als MM.JJJJ eingeben.");return;}
      var f=(string)gSlip.Rows[e.RowIndex].Tag; var text=Convert.ToString(gSlip.Rows[e.RowIndex].Cells[2].Value).Trim(); var v=Num(text);
      if(text!=""&&v==null){MessageBox.Show(this,"Keine gültige Zahl: "+text);}
      else { if(!slips.ContainsKey(k))slips[k]=new Dictionary<string,decimal>(); if(v==null)slips[k].Remove(f); else slips[k][f]=v.Value; if(slips[k].Count==0)slips.Remove(k); Save(); }
      BeginInvoke((Action)(()=>SlipTotals())); };
    slipMonth.TextChanged+=(o,e)=>FillSlip(); allFields.CheckedChanged+=(o,e)=>FillSlip();
    var p=Page(tabs,"Lohnzettel",gSlip,bar); p.Controls.Add(slipInfo); }
  void FillSlip(){ var k=SlipKey(); slipFilling=true; gSlip.Rows.Clear(); var groups=new Dictionary<char,string>{{'B',"Brutto"},{'F',"Steuerfrei"},{'S',"Steuern"},{'V',"Sozialversicherung"},{'A',"Sonstige Abzüge"}};
    Dictionary<string,decimal> d=null; if(k!=null)slips.TryGetValue(k,out d);
    foreach(var f in Fields){ var n=Name_(f); bool has=d!=null&&d.ContainsKey(n); if(!has&&f[1]!='*'&&!allFields.Checked)continue;
      int r=gSlip.Rows.Add(groups[f[0]],n,has?d[n].ToString("N2",De):""); gSlip.Rows[r].Tag=n; }
    slipFilling=false; SlipTotals(); }
  void SlipTotals(){ var k=SlipKey(); Dictionary<string,decimal> d=null; if(k!=null)slips.TryGetValue(k,out d);
    if(d==null){slipInfo.Text="Noch nichts eingetragen.";return;}
    Func<char,decimal> sum=g=>Fields.Where(f=>f[0]==g&&d.ContainsKey(Name_(f))).Sum(f=>d[Name_(f)]);
    decimal brutto=sum('B'),frei=sum('F'),st=sum('S'),sv=sum('V'),ab=sum('A'),netto=brutto-st-sv,aus=netto+frei-ab;
    var pay=tx.Where(x=>x.A>0&&Math.Abs(x.A/100m-aus)<0.005m&&(x.D.ToString("yyyy-MM")==k||x.D.AddMonths(-1).ToString("yyyy-MM")==k)).FirstOrDefault();
    slipInfo.Text="Gesamtbrutto "+Money(brutto)+"  −  Steuern "+Money(st)+"  −  Sozialvers. "+Money(sv)+"  =  Netto "+Money(netto)+
      "\nNetto  +  steuerfrei "+Money(frei)+"  −  sonstige Abzüge "+Money(ab)+"  =  Auszahlung "+Money(aus)+
      (brutto>0?"   (Abzüge Steuern+SV: "+((st+sv)*100/brutto).ToString("N1",De)+" %)":"")+
      "\nBankabgleich: "+(pay!=null?"Eingang am "+pay.D.ToString("dd.MM.yyyy")+" gefunden":"kein Geldeingang in dieser Höhe gefunden"); }

  // ---------- Raten & Kredite ----------
  Label loanInfo;
  void LoanTab(TabControl tabs){ var bar=Bar(); Btn(bar,"Neu…",()=>EditLoan(null,new Loan{Start=DateTime.Today})); Btn(bar,"Bearbeiten…",()=>{ var l=Sel(); if(l!=null)EditLoan(l,l); });
    Btn(bar,"Löschen",()=>{ var l=Sel(); if(l!=null&&MessageBox.Show(this,"„"+l.Name+"“ löschen?",Text,MessageBoxButtons.YesNo)==DialogResult.Yes){loans.Remove(l);Save();FillLoans();FillDue();} }); loanInfo=Info(bar);
    Cols(gLoans,"Name","Rate / Monat","Fällig / gesamt","Gezahlt laut Plan","Restschuld","Letzte Rate","Abgleich Konto"); Page(tabs,"Raten && Kredite",gLoans,bar); }
  Loan Sel(){ return gLoans.SelectedRows.Count>0?(Loan)gLoans.SelectedRows[0].Tag:null; }
  static int Due(Loan l,DateTime until){ int n=0; while(n<l.Months&&l.Start.AddMonths(n)<=until)n++; return n; }
  void FillLoans(){ gLoans.Rows.Clear(); decimal rates=0,rest=0;
    foreach(var l in loans){ var plan=Calc.Plan(l.Sum,l.Zins,l.Rate,l.Months); int due=Math.Min(Due(l,DateTime.Today),plan.Count);
      decimal paid=plan.Take(due).Sum(r=>r[1]), r0=due==0?l.Sum:plan[due-1][4]; if(due<plan.Count)rates+=l.Rate; rest+=r0;
      string check="kein Suchwort";
      if(tx.Count==0)check="keine Kontodaten"; else if(l.Search!=""){ DateTime a=tx.Min(x=>x.D),b=tx.Max(x=>x.D);
        // Abgleich nur im Zeitraum der geladenen Kontoauszüge, je Fälligkeit höchstens eine Buchung
        var hits=tx.Where(x=>x.A<0&&(x.N+" "+x.T).ToLower().Contains(l.Search.ToLower())&&Math.Abs(-x.A/100m-l.Rate)<=1m).ToList(); int exp=0,found=0;
        for(int i=0;i<plan.Count;i++){ var f=l.Start.AddMonths(i); if(f<a||f.AddDays(5)>b)continue; exp++; var h=hits.FirstOrDefault(x=>Math.Abs((x.D-f).TotalDays)<=10); if(h!=null){found++;hits.Remove(h);} }
        check=exp==0?"keine Fälligkeit im Zeitraum":found+" von "+exp+(found<exp?"  ⚠ fehlt "+(exp-found):"  ✔"); }
      int i2=gLoans.Rows.Add(l.Name,Money(l.Rate),due+" / "+plan.Count,Money(paid),Money(r0),l.Start.AddMonths(Math.Max(0,plan.Count-1)).ToString("MM.yyyy"),check); gLoans.Rows[i2].Tag=l; }
    loanInfo.Text="Laufende Raten: "+Money(rates)+" pro Monat   |   Offen: "+Money(rest); }
  static TextBox Field(Control f,string label,int row,string value){ f.Controls.Add(new Label{Text=label,Left=12,Top=18+row*34,Width=190}); var t=new TextBox{Left=205,Top=15+row*34,Width=200,Text=value}; f.Controls.Add(t); return t; }
  void EditLoan(Loan old,Loan v){
    var f=new Form{Text="Rate / Kredit",ClientSize=new Size(420,310),StartPosition=FormStartPosition.CenterParent,Font=Font,FormBorderStyle=FormBorderStyle.FixedDialog};
    var name=Field(f,"Name",0,v.Name); var sum=Field(f,"Kreditsumme (€)",1,v.Sum>0?v.Sum.ToString("N2",De):""); var z=Field(f,"Zins % pro Jahr (0 = zinsfrei)",2,v.Zins.ToString(De));
    var rate=Field(f,"Monatsrate (€)",3,v.Rate>0?v.Rate.ToString("N2",De):""); var n=Field(f,"Laufzeit (Monate)",4,v.Months>0?v.Months.ToString():""); var st=Field(f,"Erste Rate (TT.MM.JJJJ)",5,v.Start.ToString("dd.MM.yyyy")); var se=Field(f,"Suchwort im Kontoauszug",6,v.Search);
    var ok=new Button{Text="Speichern",Left=205,Top=262,Width=110}; f.Controls.Add(ok); f.AcceptButton=ok;
    ok.Click+=(o,e)=>{ var s=Num(sum.Text); var zi=Num(z.Text); var r=Num(rate.Text); int m; DateTime d;
      if(name.Text.Trim()==""||s==null||s<=0||zi==null||zi<0||r==null||r<=0||!int.TryParse(n.Text,out m)||m<1||m>600||!DateTime.TryParseExact(st.Text,"d.M.yyyy",null,DateTimeStyles.None,out d)){ MessageBox.Show(f,"Bitte alle Felder prüfen (Laufzeit 1–600)."); return; }
      var l=new Loan{Name=name.Text.Trim(),Sum=s.Value,Zins=zi.Value,Rate=r.Value,Months=m,Start=d,Search=se.Text.Trim()}; if(old!=null&&loans.Contains(old))loans[loans.IndexOf(old)]=l; else loans.Add(l); Save(); FillDue(); f.DialogResult=DialogResult.OK; };
    if(f.ShowDialog(this)==DialogResult.OK)FillLoans(); }

  // ---------- Kreditrechner ----------
  void CalcTab(TabControl tabs){ var top=new Panel{Dock=DockStyle.Top,Height=215};
    var sum=Field(top,"Kreditsumme (€)",0,""); var z=Field(top,"Zins % pro Jahr",1,"0"); var rate=Field(top,"Monatsrate (€)",2,""); var n=Field(top,"Laufzeit (Monate)",3,"");
    top.Controls.Add(new Label{Text="Ein Feld leer lassen (Summe, Rate oder Laufzeit) – es wird berechnet.",Left=430,Top=18,Width=520,Height=40});
    var res=new Label{Left=430,Top=65,Width=600,Height=110,Font=new Font("Segoe UI",11f,FontStyle.Bold)}; top.Controls.Add(res); Loan last=null;
    var go=new Button{Text="Berechnen",Left=205,Top=155,Width=110,Height=30}; var keep=new Button{Text="Als Kredit speichern…",Left=12,Top=155,Width=170,Height=30}; top.Controls.Add(go); top.Controls.Add(keep);
    go.Click+=(o,e)=>{ last=null; gPlan.Rows.Clear(); var s=Num(sum.Text); var zi=Num(z.Text)??0; var r=Num(rate.Text); int m; bool hm=int.TryParse(n.Text,out m);
      if((s!=null?1:0)+(r!=null?1:0)+(hm?1:0)!=2||s<=0||r<=0||(hm&&(m<1||m>600))||zi<0||zi>100){ res.Text="Bitte genau zwei der drei Felder sinnvoll ausfüllen (Laufzeit 1–600)."; return; }
      if(s==null)s=Calc.Sum(zi,m,r.Value); else if(r==null)r=Calc.Rate(s.Value,zi,m); else { m=Calc.Months(s.Value,zi,r.Value); if(m<0||m>600){res.Text="Die Rate ist zu niedrig, der Kredit wäre nicht in 600 Monaten abbezahlt.";return;} }
      var plan=Calc.Plan(s.Value,zi,r.Value,m); decimal total=plan.Sum(x=>x[1]);
      res.Text="Kreditsumme: "+Money(s.Value)+"\nRate: "+Money(r.Value)+" (letzte: "+Money(plan.Last()[1])+")\nLaufzeit: "+plan.Count+" Monate ("+(plan.Count/12)+" J. "+(plan.Count%12)+" M.)\nGesamt gezahlt: "+Money(total)+"   davon Zinsen: "+Money(total-s.Value);
      foreach(var x in plan) gPlan.Rows.Add(x[0],Money(x[1]),Money(x[2]),Money(x[3]),Money(x[4]));
      last=new Loan{Sum=s.Value,Zins=zi,Rate=r.Value,Months=plan.Count,Start=DateTime.Today}; };
    keep.Click+=(o,e)=>{ if(last==null)MessageBox.Show(this,"Bitte zuerst berechnen."); else EditLoan(null,last); };
    Cols(gPlan,"Monat","Rate","Zinsen","Tilgung","Restschuld"); Page(tabs,"Kreditrechner",gPlan,top); }

  // ---------- PayPal ----------
  Label ppInfo;
  static bool IsPayPal(string[] head){ var h=head.Select(x=>x.ToLower()).ToList(); return h.Contains("brutto")&&h.Contains("name")&&h.Contains("datum"); }
  string ImportPayPal(List<string[]> rows){ var h=rows[0].Select(x=>x.ToLower()).ToList(); int d=h.IndexOf("datum"),n=h.IndexOf("name"),a=h.IndexOf("brutto"),cur=h.IndexOf("währung"),st=h.IndexOf("status"),ty=h.FindIndex(x=>x=="typ"||x=="beschreibung"),code=h.IndexOf("transaktionscode");
    int ok=0,dup=0,skip=0; var have=new HashSet<string>(pp.Select(x=>x.Key));
    foreach(var r in rows.Skip(1)){ DateTime date; var v=Amount(Get(r,a));
      if(v==null||!DateTime.TryParseExact(Get(r,d),new[]{"d.M.yyyy","d.M.yy"},null,DateTimeStyles.None,out date)||(cur>=0&&Get(r,cur)!="EUR")||(st>=0&&Get(r,st)!="Abgeschlossen")||Regex.IsMatch(Get(r,ty),"Bankgutschrift|Abbuchung|Autorisierung|Einbehaltung")){skip++;continue;}
      var x=new Tx{D=date,A=v.Value,N=Clean(Get(r,n)),T=Clean(Get(r,ty)+" "+Get(r,code))}; if(have.Add(x.Key)){pp.Add(x);ok++;} else dup++; }
    return "PayPal: "+ok+" übernommen, "+dup+" doppelt, "+skip+" übersprungen (z. B. Umbuchungen, Fremdwährung)"; }
  void PayPalTab(TabControl tabs){ var bar=Bar(); Btn(bar,"PayPal-CSV laden…",()=>{ var d=new OpenFileDialog{Multiselect=true,Filter="CSV|*.csv"}; if(d.ShowDialog(this)==DialogResult.OK)Import(d.FileNames); }); ppInfo=Info(bar);
    Cols(gPP,"Datum","Empfänger","PayPal-Betrag","Abbuchung Konto","Status"); Page(tabs,"PayPal-Abgleich",gPP,bar); }
  void FillPayPal(){ gPP.Rows.Clear(); var bank=tx.Where(x=>x.A<0&&(x.N+" "+x.T).ToLower().Contains("paypal")).ToList(); int open=0,ok=0;
    foreach(var p in pp.Where(x=>x.A<0).OrderBy(x=>x.D)){ var m=bank.Where(b=>b.A==p.A&&(b.D-p.D).TotalDays>=-1&&(b.D-p.D).TotalDays<=7).OrderBy(b=>b.D).FirstOrDefault(); if(m!=null){bank.Remove(m);ok++;}else open++;
      gPP.Rows.Add(p.D.ToString("dd.MM.yyyy"),p.N,Eur(p.A),m!=null?m.D.ToString("dd.MM.yyyy"):"–",m!=null?"✔ gefunden":"⚠ nicht auf dem Konto (Guthaben/Karte?)"); }
    foreach(var b in bank) gPP.Rows.Add(b.D.ToString("dd.MM.yyyy"),b.Who,"–",Eur(b.A),"⚠ Abbuchung ohne PayPal-Eintrag");
    ppInfo.Text=ok+" abgeglichen, "+open+" PayPal-Zahlungen offen, "+bank.Count+" Abbuchungen ohne PayPal-Eintrag"; }

  // ---------- E-Mail ----------
  List<Mail> mails=new List<Mail>(); Label mailInfo; CheckBox important=new CheckBox{Text="Nur wichtige",Checked=true,AutoSize=true,Margin=new Padding(8,8,0,0)};
  // Zugang liegt nur auf diesem PC (nicht auf dem NAS), Passwort mit Windows-Verschlüsselung
  static string MailCfg{ get{ return Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),"FinanzMonitor","mail.cfg"); } }
  void MailTab(TabControl tabs){ var bar=Bar(); var server=new TextBox{Width=150,Text="imap.gmx.net"}; var user=new TextBox{Width=180}; var pw=new TextBox{Width=130,UseSystemPasswordChar=true}; var rem=new CheckBox{Text="Passwort merken",AutoSize=true,Margin=new Padding(4,8,0,0)};
    Action<string,Control> add=(s,c)=>{ bar.Controls.Add(new Label{Text=s,AutoSize=true,Margin=new Padding(4,9,0,0)}); bar.Controls.Add(c); };
    add("IMAP-Server",server); add("E-Mail",user); add("Passwort",pw); bar.Controls.Add(rem); Button get=null;
    try{ if(File.Exists(MailCfg)){ var c=File.ReadAllLines(MailCfg); server.Text=c[0]; user.Text=c[1]; if(c.Length>2&&c[2]!=""){ pw.Text=Encoding.UTF8.GetString(ProtectedData.Unprotect(Convert.FromBase64String(c[2]),null,DataProtectionScope.CurrentUser)); rem.Checked=true; } } }catch{}
    get=Btn(bar,"Mails abrufen",()=>{ string s=server.Text.Trim(),u=user.Text.Trim(),p=pw.Text; if(s==""||u==""||p==""){MessageBox.Show(this,"Server, E-Mail und Passwort ausfüllen.");return;}
      get.Enabled=false; mailInfo.Text="Rufe ab…";
      new Thread(()=>{ List<Mail> res=null; string err=null;
        try{ using(var c=new TcpClient()){ c.ReceiveTimeout=c.SendTimeout=30000; c.Connect(s,993); using(var ssl=new SslStream(c.GetStream())){ ssl.AuthenticateAsClient(s,null,System.Security.Authentication.SslProtocols.Tls12,true); res=Imap.Fetch(ssl,u,p,300); } } }
        catch(Exception ex){ err=ex.Message; }
        if(IsDisposed)return; BeginInvoke((Action)(()=>{ get.Enabled=true; if(err!=null){mailInfo.Text="Fehler: "+err;return;} mails=res; FillMail();
          try{ Directory.CreateDirectory(Path.GetDirectoryName(MailCfg)); File.WriteAllLines(MailCfg,new[]{s,u,rem.Checked?Convert.ToBase64String(ProtectedData.Protect(Encoding.UTF8.GetBytes(p),null,DataProtectionScope.CurrentUser)):""}); }catch(Exception ex){mailInfo.Text+="  (Zugang nicht gespeichert: "+ex.Message+")";} })); }){IsBackground=true}.Start(); });
    bar.Controls.Add(important); important.CheckedChanged+=(o,e)=>FillMail(); mailInfo=Info(bar); mailInfo.Text="Nur lesender Zugriff, Posteingang, die letzten 300 Mails.";
    Cols(gMail,"Sortierung","Datum","Von","Betreff"); gMail.Columns[0].FillWeight=60; gMail.Columns[1].FillWeight=45; gMail.Columns[3].FillWeight=180; Page(tabs,"E-Mail",gMail,bar); }
  void FillMail(){ gMail.Rows.Clear(); foreach(var m in mails.Where(x=>!important.Checked||!x.Kind.StartsWith("9")).OrderBy(x=>x.Kind).ThenByDescending(x=>x.Date)) gMail.Rows.Add(m.Kind.Substring(2),m.Date.ToString("dd.MM.yyyy"),m.From,m.Subject);
    mailInfo.Text=gMail.Rows.Count+" von "+mails.Count+" Mails angezeigt. Absender werden nicht geprüft – Vorsicht bei Links."; }
}
