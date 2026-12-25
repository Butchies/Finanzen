using System;
using System.Collections.Generic;
using System.Drawing;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Text;
using System.Text.RegularExpressions;
using System.Windows.Forms;

class Tx { public DateTime D; public long A; public string N="", T="";
  public string Key { get { return D.ToString("yyyy-MM-dd")+"|"+A+"|"+N+"|"+T; } }
  public string Who { get { return N.Length>0?N:T; } } }

class Map { public int Date=-1,Amt=-1,Soll=-1,Haben=-1,SH=-1,In=-1,Out=-1,Name=-1,Text=-1;
  public bool Usable { get { return Date>=0 && (Amt>=0 || (Soll>=0 && Haben>=0)); } } }

partial class App : Form {
  static readonly CultureInfo De = new CultureInfo("de-DE");
  static readonly string[][] Cats = {
    new[]{"Gehalt & Einkommen","gehalt|lohn|bezüge|rente|kindergeld"}, new[]{"Wohnen & Energie","miete|nebenkosten|stadtwerke|strom|abschlag|rundfunk|vattenfall"},
    new[]{"Lebensmittel","rewe|edeka|aldi|lidl|kaufland|netto|penny|norma|bäcker"}, new[]{"Drogerie","dm\\b|rossmann"},
    new[]{"Mobilität","tankstelle|aral|shell|esso|deutsche bahn|db vertrieb|kfz"}, new[]{"Versicherung","versicher|allianz|huk|krankenkasse"},
    new[]{"Internet & Abos","telekom|vodafone|o2|1&1|netflix|spotify|disney|amazon prime"}, new[]{"Einkaufen","amazon|paypal|zalando|otto|ebay|ikea"},
    new[]{"Bargeld","bargeld|geldautomat|auszahlung"}, new[]{"Sparen & Umbuchung","sparplan|tagesgeld|umbuchung|depot"}, new[]{"Sonstiges",""} };

  List<Tx> tx = new List<Tx>(); Dictionary<string,string> own = new Dictionary<string,string>();
  string dataFile = Path.Combine(AppDomain.CurrentDomain.BaseDirectory,"FinanzDaten.txt");
  DateTime loadedStamp; bool filling; string month;
  Label kpi = new Label(); Panel chart = new Panel();
  DataGridView gMonths = Grid(), gCats = Grid(), gTx = Grid(); TextBox search = new TextBox();

  static DataGridView Grid() { return new DataGridView { Dock=DockStyle.Fill, ReadOnly=true, AllowUserToAddRows=false, AllowUserToDeleteRows=false,
    RowHeadersVisible=false, SelectionMode=DataGridViewSelectionMode.FullRowSelect, MultiSelect=false,
    AutoSizeColumnsMode=DataGridViewAutoSizeColumnsMode.Fill, BackgroundColor=Color.White }; }

  App(string[] files) {
    Text="Finanz-Monitor"; Width=1150; Height=780; Font=new Font("Segoe UI",9.5f); StartPosition=FormStartPosition.CenterScreen;
    var bar = new FlowLayoutPanel { Dock=DockStyle.Top, Height=42, Padding=new Padding(4) };
    Action<string,Action> btn = (s,a) => { var b=new Button{Text=s,AutoSize=true,Height=30}; b.Click+=(o,e)=>a(); bar.Controls.Add(b); };
    btn("Bank-CSV laden…", () => { var d=new OpenFileDialog{Multiselect=true,Filter="CSV-Dateien|*.csv;*.txt|Alle Dateien|*.*"}; if(d.ShowDialog(this)==DialogResult.OK) Import(d.FileNames); });
    btn("Monatsauswertung exportieren…", Export);
    btn("Alle Daten löschen", () => { if(MessageBox.Show(this,"Wirklich alle Buchungen, PayPal-Daten, Kredite und Lohnzettel löschen?\nDie vorige Datei bleibt als FinanzDaten.bak erhalten.",Text,MessageBoxButtons.YesNo)==DialogResult.Yes){ tx.Clear(); own.Clear(); ClearExtra(); Save(); Fill(); } });
    kpi.Dock=DockStyle.Top; kpi.Height=34; kpi.Font=new Font("Segoe UI",11f,FontStyle.Bold); kpi.TextAlign=ContentAlignment.MiddleLeft;
    chart.Dock=DockStyle.Top; chart.Height=200; chart.BackColor=Color.White; chart.Paint+=Draw; chart.Resize+=(o,e)=>chart.Invalidate();

    var tabs = new TabControl{Dock=DockStyle.Fill};
    var p1=new TabPage("Monate"); p1.Controls.Add(gMonths); p1.Controls.Add(chart);
    var p2=new TabPage("Kategorien"); p2.Controls.Add(gCats);
    var p3=new TabPage("Buchungen"); search.Dock=DockStyle.Top; p3.Controls.Add(gTx); p3.Controls.Add(search);
    tabs.TabPages.AddRange(new[]{p1,p2,p3});
    AddExtraTabs(tabs);
    Controls.Add(tabs); Controls.Add(kpi); Controls.Add(bar);

    Cols(gMonths,"Monat","Einnahmen","Ausgaben","Saldo"); Cols(gCats,"Kategorie","Ausgaben","Anteil"); Cols(gTx,"Datum","Empfänger / Absender","Verwendungszweck","Betrag");
    var cb=new DataGridViewComboBoxColumn{HeaderText="Kategorie",FlatStyle=FlatStyle.Flat}; foreach(var c in Cats) cb.Items.Add(c[0]); gTx.Columns.Add(cb);
    gTx.ReadOnly=false; for(int i=0;i<4;i++) gTx.Columns[i].ReadOnly=true; gTx.EditMode=DataGridViewEditMode.EditOnEnter;
    gTx.CurrentCellDirtyStateChanged+=(o,e)=>{ if(gTx.IsCurrentCellDirty) gTx.CommitEdit(DataGridViewDataErrorContexts.Commit); };
    gTx.CellValueChanged+=(o,e)=>{ if(filling||e.RowIndex<0||e.ColumnIndex!=4)return; var x=(Tx)gTx.Rows[e.RowIndex].Tag; own[x.Who]=(string)gTx.Rows[e.RowIndex].Cells[4].Value; Save(); BeginInvoke((Action)Fill); };
    gMonths.SelectionChanged+=(o,e)=>{ if(filling||gMonths.SelectedRows.Count==0)return; month=(string)gMonths.SelectedRows[0].Tag; FillDetail(); };
    search.TextChanged+=(o,e)=>FillDetail();
    foreach(Control c in Controls) c.Visible=false;
    Shown+=(o,e)=>{ if(!Unlock()){Close();return;} foreach(Control c in Controls) c.Visible=true; Fill(); if(files.Length>0) Import(files); Notify_(); };
  }
  static void Cols(DataGridView g, params string[] n){ foreach(var s in n){ int i=g.Columns.Add(s,s); g.Columns[i].SortMode=DataGridViewColumnSortMode.NotSortable; } }

  // ---------- Speichern auf dem NAS ----------
  static string Clean(string s){ return (s??"").Replace('\t',' ').Replace('\r',' ').Replace('\n',' '); }
  void Load_(){ tx.Clear(); own.Clear(); ClearExtra(); if(!File.Exists(dataFile))return;
    try{ var lines=Vault.IsEncrypted(dataFile)?vault.Read(dataFile):File.ReadAllLines(dataFile,Encoding.UTF8);
        foreach(var l in lines){ var p=l.Split('\t');
          if(p[0]=="T") tx.Add(new Tx{D=DateTime.ParseExact(p[1],"yyyy-MM-dd",null),A=long.Parse(p[2]),N=p[3],T=p[4]});
          else if(p[0]=="K") own[p[1]]=p[2]; else LoadExtra(p); }
        loadedStamp=File.GetLastWriteTimeUtc(dataFile); }
    catch(Exception ex){ MessageBox.Show("Datendatei nicht lesbar, das Programm wird beendet, damit nichts überschrieben wird.\n"+ex.Message); Environment.Exit(1); } }
  void Save(){
    try{ if(File.Exists(dataFile) && File.GetLastWriteTimeUtc(dataFile)!=loadedStamp){ MessageBox.Show("Die Daten wurden inzwischen woanders geändert. Sie werden neu geladen, bitte die letzte Aktion wiederholen."); Load_(); return; }
      var l=tx.Select(x=>"T\t"+x.D.ToString("yyyy-MM-dd")+"\t"+x.A+"\t"+Clean(x.N)+"\t"+Clean(x.T)).Concat(own.Select(k=>"K\t"+Clean(k.Key)+"\t"+k.Value)).Concat(SaveExtra()).ToArray();
      vault.Write(dataFile+".tmp",l);
      if(File.Exists(dataFile)&&Vault.IsEncrypted(dataFile)) File.Copy(dataFile,Path.ChangeExtension(dataFile,".bak"),true);
      File.Copy(dataFile+".tmp",dataFile,true); File.Delete(dataFile+".tmp"); loadedStamp=File.GetLastWriteTimeUtc(dataFile); }
    catch(Exception ex){ MessageBox.Show("Speichern fehlgeschlagen (Schreibrechte auf dem NAS?):\n"+ex.Message); } }

  // ---------- CSV-Import ----------
  static List<string[]> Parse(string t,char d){ var rows=new List<string[]>(); var row=new List<string>(); var f=new StringBuilder(); bool q=false;
    for(int i=0;i<t.Length;i++){ char c=t[i];
      if(q){ if(c=='"'){ if(i+1<t.Length&&t[i+1]=='"'){f.Append('"');i++;} else q=false; } else f.Append(c); }
      else if(c=='"'&&f.ToString().Trim()==""){q=true;f.Length=0;}
      else if(c==d){row.Add(f.ToString().Trim());f.Length=0;}
      else if(c=='\n'){row.Add(f.ToString().Trim());f.Length=0; if(row.Any(x=>x!=""))rows.Add(row.ToArray()); row.Clear();}
      else if(c!='\r') f.Append(c); }
    row.Add(f.ToString().Trim()); if(row.Any(x=>x!=""))rows.Add(row.ToArray()); return rows; }
  static long? Amount(string s){ s=Regex.Replace(s??"",@"EUR|€|\s|'","").Replace("−","-"); if(s=="")return null;
    int sign=1; if(s.EndsWith("-")||s.EndsWith("S"))sign=-1; s=Regex.Replace(s,"[-+SH]$","");
    if(s.LastIndexOf(',')>s.LastIndexOf('.')) s=s.Replace(".","").Replace(',','.');
    else if(Regex.IsMatch(s,@"^[+-]?\d{1,3}(\.\d{3})+$")) s=s.Replace(".",""); else s=s.Replace(",","");
    decimal v; if(!decimal.TryParse(s,NumberStyles.AllowLeadingSign|NumberStyles.AllowDecimalPoint,CultureInfo.InvariantCulture,out v))return null;
    return (long)Math.Round(sign*v*100); }
  static Map Guess(string[] head){ var h=head.Select(x=>x.ToLower()).ToList();
    Func<string[],int> find=res=>{ foreach(var r in res){ int i=h.FindIndex(x=>Regex.IsMatch(x,r)); if(i>=0)return i; } return -1; };
    return new Map{ Date=find(new[]{"^buchungstag","^buchungsdatum","^buchung$","booking date","^datum","^date","valuta|wertstellung|^wert$"}),
      Amt=find(new[]{"^betrag","^umsatz( in|$| \\()","^amount"}), Soll=find(new[]{"^soll$","^ausgang|^belastung"}), Haben=find(new[]{"^haben$","^eingang|^gutschrift$"}),
      SH=find(new[]{@"^soll ?/ ?haben|^s/h$"}), In=find(new[]{"zahlungspflichtige"}), Out=find(new[]{"zahlungsempfänger"}),
      Name=find(new[]{"begünstigt|beguenstigt|auftraggeber|zahlungsbeteiligt|empfänger|partner name|^name"}), Text=find(new[]{"verwendungszweck","reference","buchungstext|beschreibung"}) }; }
  static string Get(string[] r,int i){ return i>=0&&i<r.Length?r[i]:""; }

  void Import(string[] files){ var report=new StringBuilder();
    foreach(var file in files){ try{
      var bytes=File.ReadAllBytes(file); string t;
      try{ t=new UTF8Encoding(false,true).GetString(bytes); } catch(ArgumentException){ t=Encoding.GetEncoding(1252).GetString(bytes); }
      t=t.TrimStart('\uFEFF'); var head=string.Join("\n",t.Split('\n').Take(40).ToArray());
      char d=new[]{';',',','\t'}.OrderByDescending(c=>head.Count(x=>x==c)).First();
      var rows=Parse(t,d); if(rows.Count==0){report.AppendLine(Path.GetFileName(file)+": leer");continue;}
      if(IsPayPal(rows[0])){ report.AppendLine(Path.GetFileName(file)+": "+ImportPayPal(rows)); continue; }
      int h=rows.Take(40).ToList().FindIndex(r=>Guess(r).Usable); Map m;
      if(h>=0) m=Guess(rows[h]); else { h=rows.Take(40).ToList().FindIndex(r=>r.Length==rows.Take(40).Max(z=>z.Length)); m=Ask(Path.GetFileName(file),rows[h]); if(m==null)continue; }
      var have=tx.GroupBy(x=>x.Key).ToDictionary(g=>g.Key,g=>g.Count()); int ok=0,dup=0,bad=0;
      foreach(var r in rows.Skip(h+1)){ DateTime date; long? a=null;
        bool okd=DateTime.TryParseExact(Get(r,m.Date),new[]{"d.M.yyyy","d.M.yy","yyyy-MM-dd"},De,DateTimeStyles.None,out date);
        if(m.Amt>=0){ a=Amount(Get(r,m.Amt)); var f=Get(r,m.SH).ToUpper(); if(a!=null&&f.StartsWith("S"))a=-Math.Abs(a.Value); if(a!=null&&f.StartsWith("H"))a=Math.Abs(a.Value); }
        else { long? s=Amount(Get(r,m.Soll)), hb=Amount(Get(r,m.Haben)); if(s!=null||hb!=null) a=Math.Abs(hb??0)-Math.Abs(s??0); }
        if(!okd||a==null){bad++;continue;}
        var x=new Tx{D=date,A=a.Value,N=Clean(Get(r,m.Name)),T=Clean(Get(r,m.Text))};
        if(m.In>=0&&m.Out>=0) x.N=Clean(Get(r,a<0?m.Out:m.In));
        int n; if(have.TryGetValue(x.Key,out n)&&n>0){have[x.Key]=n-1;dup++;} else {tx.Add(x);ok++;} }
      report.AppendLine(Path.GetFileName(file)+": "+ok+" übernommen, "+dup+" doppelt, "+bad+" nicht lesbar");
    } catch(Exception ex){ report.AppendLine(Path.GetFileName(file)+": "+ex.Message); } }
    month=null; Save(); Fill(); if(report.Length>0) MessageBox.Show(this,report.ToString(),"Import"); }

  Map Ask(string name,string[] head){
    var f=new Form{Text="Spalten zuordnen: "+name,Width=420,Height=270,StartPosition=FormStartPosition.CenterParent};
    var labels=new[]{"Datum","Betrag","Empfänger/Absender","Verwendungszweck"}; var boxes=new ComboBox[4];
    for(int i=0;i<4;i++){ f.Controls.Add(new Label{Text=labels[i],Left=10,Top=18+i*36,Width=140});
      boxes[i]=new ComboBox{Left=160,Top=15+i*36,Width=230,DropDownStyle=ComboBoxStyle.DropDownList}; boxes[i].Items.Add("–"); boxes[i].Items.AddRange(head); boxes[i].SelectedIndex=0; f.Controls.Add(boxes[i]); }
    var ok=new Button{Text="Übernehmen",Left=160,Top=170,Width=110,DialogResult=DialogResult.OK}; f.Controls.Add(ok); f.AcceptButton=ok;
    if(f.ShowDialog(this)!=DialogResult.OK)return null;
    var m=new Map{Date=boxes[0].SelectedIndex-1,Amt=boxes[1].SelectedIndex-1,Name=boxes[2].SelectedIndex-1,Text=boxes[3].SelectedIndex-1};
    return m.Usable?m:null; }

  // ---------- Auswertung ----------
  string Cat(Tx x){ string c; if(own.TryGetValue(x.Who,out c))return c; var s=(x.N+" "+x.T).ToLower();
    foreach(var k in Cats){ if(k[1]==""||(k[0]=="Gehalt & Einkommen"&&x.A<0))continue; if(Regex.IsMatch(s,"(?<![a-zäöü])(?:"+k[1]+")"))return k[0]; } return "Sonstiges"; }
  static string Eur(long c){ return (c/100m).ToString("N2",De)+" €"; }
  static string MName(string m){ return DateTime.ParseExact(m,"yyyy-MM",null).ToString("MMM yyyy",De); }
  class Sum { public string M; public long I,O; public long S{get{return I-O;}} }
  List<Sum> Months(){ return tx.GroupBy(x=>x.D.ToString("yyyy-MM")).OrderBy(g=>g.Key).Select(g=>new Sum{M=g.Key,I=g.Where(x=>x.A>0).Sum(x=>x.A),O=-g.Where(x=>x.A<0).Sum(x=>x.A)}).ToList(); }

  void Fill(){ var ms=Months(); if(!ms.Any(x=>x.M==month)) month=ms.Count>0?ms.Last().M:null;
    var cur=DateTime.Today.ToString("yyyy-MM"); var full=ms.Where(x=>string.CompareOrdinal(x.M,cur)<0).ToList(); if(full.Count==0)full=ms;
    var b=full.Skip(Math.Max(0,full.Count-3)).ToList();
    if(b.Count==0) kpi.Text="  Noch keine Daten – oben auf „Bank-CSV laden…“ klicken.";
    else { long i=(long)b.Average(x=>x.I),o=(long)b.Average(x=>x.O);
      kpi.Text="  Ø pro Monat ("+b.Count+" Mon.):  Einnahmen "+Eur(i)+"   Ausgaben "+Eur(o)+"   Übrig "+Eur(i-o)+"   |  12 Monate: "+Eur((i-o)*12); }
    filling=true; gMonths.Rows.Clear();
    foreach(var s in Enumerable.Reverse(ms)){ int r=gMonths.Rows.Add(MName(s.M)+(s.M==cur?" (läuft)":""),Eur(s.I),Eur(s.O),Eur(s.S)); gMonths.Rows[r].Tag=s.M;
      gMonths.Rows[r].Cells[3].Style.ForeColor=s.S<0?Color.Firebrick:Color.DarkGreen; }
    gMonths.ClearSelection(); foreach(DataGridViewRow r in gMonths.Rows) if((string)r.Tag==month) r.Selected=true;
    filling=false; FillDetail(); FillExtra(); }
  void FillDetail(){ filling=true; gCats.Rows.Clear(); gTx.Rows.Clear(); var q=search.Text.ToLower();
    var list=tx.Where(x=>x.D.ToString("yyyy-MM")==month).OrderByDescending(x=>x.D).ToList();
    long total=-list.Where(x=>x.A<0).Sum(x=>x.A);
    foreach(var g in list.Where(x=>x.A<0).GroupBy(x=>Cat(x)).OrderBy(g=>g.Sum(x=>x.A))) gCats.Rows.Add(g.Key,Eur(-g.Sum(x=>x.A)),(-g.Sum(x=>x.A)*100.0/total).ToString("N0",De)+" %");
    foreach(var x in list.Where(x=>(x.N+" "+x.T).ToLower().Contains(q))){ int r=gTx.Rows.Add(x.D.ToString("dd.MM.yyyy"),x.N,x.T,Eur(x.A),Cat(x)); gTx.Rows[r].Tag=x; gTx.Rows[r].Cells[3].Style.ForeColor=x.A<0?Color.Firebrick:Color.DarkGreen; }
    filling=false; chart.Invalidate(); }
  void Draw(object o,PaintEventArgs e){ var all=Months(); int fit=Math.Max(1,(chart.Width-20)/80); var ms=all.Skip(Math.Max(0,all.Count-fit)).ToList(); if(ms.Count==0)return;
    long max=Math.Max(1,ms.Max(x=>Math.Max(x.I,x.O))); int h=chart.Height-50;
    e.Graphics.DrawString("Grün = Einnahmen   Orange = Ausgaben",Font,Brushes.Gray,10,4);
    for(int i=0;i<ms.Count;i++){ int x=15+i*80, a=(int)(h*ms[i].I/max), b=(int)(h*ms[i].O/max);
      e.Graphics.FillRectangle(Brushes.SeaGreen,x,28+h-a,25,a); e.Graphics.FillRectangle(Brushes.DarkOrange,x+28,28+h-b,25,b);
      e.Graphics.DrawString(MName(ms[i].M),Font,Brushes.Black,x-3,31+h); } }
  void Export(){ var d=new SaveFileDialog{FileName="Monatsauswertung.csv",Filter="CSV|*.csv"}; if(d.ShowDialog(this)!=DialogResult.OK)return;
    try{ File.WriteAllLines(d.FileName,new[]{"Monat;Einnahmen;Ausgaben;Saldo"}.Concat(Months().Select(s=>s.M+";"+(s.I/100m).ToString("F2",De)+";"+(s.O/100m).ToString("F2",De)+";"+(s.S/100m).ToString("F2",De))),Encoding.UTF8); }
    catch(Exception ex){ MessageBox.Show(ex.Message); } }

  [System.Runtime.InteropServices.DllImport("user32.dll")] static extern bool SetProcessDPIAware();
  [STAThread] static void Main(string[] args){ try{SetProcessDPIAware();}catch{} Application.EnableVisualStyles(); Application.Run(new App(args)); }
}
