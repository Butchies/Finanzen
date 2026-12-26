"use strict";
const $ = (id) => document.getElementById(id);
const esc = (v) =>
  String(v ?? "").replace(
    /[&<>"']/g,
    (c) =>
      ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[
        c
      ],
  );
const euro = (v) =>
  new Intl.NumberFormat("de-DE", { style: "currency", currency: "EUR" }).format(
    v / 100,
  );
const date = (d) => d.split("-").reverse().join(".");
const iso = (d) =>
  [
    d.getFullYear(),
    String(d.getMonth() + 1).padStart(2, "0"),
    String(d.getDate()).padStart(2, "0"),
  ].join("-");
const android = /Android/i.test(navigator.userAgent);
const pages = [
  "Monatsübersicht",
  "Buchungen",
  "Anstehende Zahlungen",
  "Lohnzettel",
  "Raten & Kredite",
  "PayPal",
  "Postfach",
  "Anmeldung",
  "Bank & Karten",
];
let data,
  page = pages[0],
  lockTimer,
  editLoan = null;
function status(s) {
  $(data ? "message" : "loginMsg").textContent = s;
}
let activeBank="main", enrollment="";
function locked() {
  activeBank="main"; authTab(false);$("review")?.close();
  clearTimeout(lockTimer);
  data = null;
  editLoan = null;
  $("content").replaceChildren();
  $("shell").hidden = true;
  $("gate").hidden = false;
  $("second").reset();
  $("login").reset();
  $("second").hidden = true;
  $("login").hidden = false;
  $("message").textContent = "";
}
async function api(path, body) {
  const res = await fetch(
    "/api/" + path + (path==="book"?"?account="+encodeURIComponent(activeBank):""),
    body === undefined
      ? {}
      : {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(body),
        },
  );
  if (!res.ok) {
    if (res.status === 401) locked();
    const problem = await res.json().catch(() => ({}));
    throw Error(
      typeof problem.detail === "string"
        ? problem.detail
        : "Anfrage fehlgeschlagen (" + res.status + ").",
    );
  }
  return res.json();
}
function handle(fn) {
  return async (e) => {
    e.preventDefault();
    try {
      status("");
      await fn(e);
    } catch (err) {
      status(err.message);
    }
  };
}
function showBook(book) {
  data = book;
  activeBank=book.account;
  $("bank-select").replaceChildren(...book.accounts.map(([id,n,k,last])=>new Option(n+(last?" · "+k+" •"+last:""),id,false,id===activeBank)));
  clearTimeout(lockTimer);
  lockTimer = setTimeout(() => {
    locked();
    status("Sitzung beendet. Bitte erneut anmelden.");
  }, 1000 * book.expiresIn);
  render();
}
async function refresh() {
  showBook(await api("book"));
}
async function enter() {
  await refresh();
  $("second").reset();
  $("login").reset();
  $("gate").hidden = true;
  $("shell").hidden = false;
  $("loginMsg").textContent = "";
}
$("login").onsubmit = handle(async () => {
  const r = await api("login", { username:$("username").value.trim(),password: $("pw").value });
  $("pw").value = "";
  $("login").hidden = true;
  $("second").hidden = false;
  $("code").focus();
  $("finger").hidden = !(android && r.passkey && window.PublicKeyCredential);
});
$("second").onsubmit = handle(async () => {
  await api("code", { code: $("code").value });
  await enter();
});
$("logout").onclick = handle(async () => {
  await api("logout", {});
  locked();
});
function bytes(s) {
  return Uint8Array.from(atob(s.replace(/-/g, "+").replace(/_/g, "/")), (c) =>
    c.charCodeAt(0),
  );
}
function b64(a) {
  return btoa(String.fromCharCode(...new Uint8Array(a)))
    .replace(/\+/g, "-")
    .replace(/\//g, "_")
    .replace(/=/g, "");
}
async function passkey(mode) {
  const reg = mode === "register",
    path = "passkey/" + mode + "/";
  const o = await api(path + "begin", {});
  o.challenge = bytes(o.challenge);
  if (o.user) o.user.id = bytes(o.user.id);
  for (const entry of [
    ...(o.allowCredentials || []),
    ...(o.excludeCredentials || []),
  ])
    entry.id = bytes(entry.id);
  const c = reg
    ? await navigator.credentials.create({ publicKey: o })
    : await navigator.credentials.get({ publicKey: o });
  const response = { clientDataJSON: b64(c.response.clientDataJSON) };
  for (const k of [
    "attestationObject",
    "authenticatorData",
    "signature",
    "userHandle",
  ])
    if (c.response[k]) response[k] = b64(c.response[k]);
  await api(path + "finish", {
    credential: { id: c.id, rawId: b64(c.rawId), type: c.type, response },
  });
  if (reg)
    status(
      "Passkey eingerichtet. Bei der nächsten Anmeldung kannst du ihn verwenden.",
    );
  else await enter();
}
$("finger").onclick = handle(() => passkey("login"));
$("month").value = iso(new Date()).slice(0, 7);
$("month").onchange = () => {
  if ($("month").value) render();
};
$("today").textContent = new Intl.DateTimeFormat("de-DE", {
  weekday: "long",
  day: "numeric",
  month: "long",
  year: "numeric",
}).format(new Date());
pages.forEach((p) => {
  const b = document.createElement("button");
  b.textContent = p;
  b.onclick = () => {
    page = p;
    editLoan = null;
    status("");
    render();
  };
  $("nav").append(b);
});
const panel = (title, body) =>
  '<section class="panel"><h2>' + esc(title) + "</h2>" + body + "</section>";
const empty = (s) => '<p class="empty">' + esc(s) + "</p>";
const button = (id, label, light = false) =>
  '<button type="button" id="' +
  id +
  '" class="' +
  (light ? "light" : "") +
  '">' +
  esc(label) +
  "</button>";
const input = (id, label, type = "text", value = "", opts = "") =>
  "<label>" +
  esc(label) +
  '<input id="' +
  id +
  '" type="' +
  type +
  '" value="' +
  esc(value) +
  '" ' +
  opts +
  "></label>";
const row = (a, b) =>
  '<div class="row"><span>' + esc(a) + "</span><b>" + esc(b) + "</b></div>";
function table(headers, rows) {
  if (!rows.length) return empty("Keine Einträge vorhanden.");
  return (
    '<div class="scroller"><table><thead><tr>' +
    headers.map((h) => "<th>" + esc(h) + "</th>").join("") +
    "</tr></thead><tbody>" +
    rows
      .map(
        (cols) =>
          "<tr>" + cols.map((c) => "<td>" + c + "</td>").join("") + "</tr>",
      )
      .join("") +
    "</tbody></table></div>"
  );
}
const current = () =>
  data.transactions.filter((r) => r[0].startsWith($("month").value));
const totals = (rs) =>
  rs.reduce(([i, o], r) => (r[1] >= 0 ? [i + r[1], o] : [i, o - r[1]]), [0, 0]);
function amount(v) {
  return (
    '<b class="' + (v < 0 ? "expense" : "income") + '">' + esc(euro(v)) + "</b>"
  );
}
function feedBox(provider){
  const bank=provider==="postbank", state=data.feeds?.[provider]||{};
  const url=bank?"https://banking.postbank.de/":"https://www.paypal.com/reports/dlog";
  let html='<div class="feed-panel"><a class="light" href="'+url+'" rel="noreferrer">'+(bank?"Postbank öffnen · Umsätze als CSV":"PayPal-Aktivitätsbericht öffnen")+'</a>';
  if(state.connected){
    return html+'<p>'+esc(state.status)+(state.through?" · Stand "+date(state.through):"")+'</p>'+(state.through?'<button id="latest-feed">Aktuelle CSV speichern</button>':'')+'<button id="unlink">Verbindung trennen</button></div>';
  }
  if(bank&&!data.fintsReady)return html+'<p>CSV im Online-Banking unter den Kontoumsätzen exportieren. Für den täglichen Direktabruf benötigt der Server eine registrierte FinTS-Produkt-ID.</p></div>';
  return html+'<details><summary>Täglichen Abruf einrichten</summary><form id="feedform">'+
    input("feed-login",bank?"Postbank ID":"PayPal Live Client-ID","text","","required")+
    input("feed-secret",bank?"Banking-PIN":"PayPal Live Client-Secret","password","","required autocomplete=off")+
    (bank?input("feed-iban","Postbank-IBAN","text","","required"):"")+
    '<p>Der Server hinterlegt die Zugangsdaten verschlüsselt für den täglichen Lesezugriff auf dieses Konto.</p><button>Verbinden</button></form></details></div>';
}
function bindFeed(provider){
 const endpoint="feed/"+provider+"/",target="?account="+encodeURIComponent(activeBank);
 if($("feedform"))$("feedform").onsubmit=handle(async()=>{
  await api(endpoint+"connect"+target,{login:$("feed-login").value,secret:$("feed-secret").value,iban:$("feed-iban")?.value||""});
  await refresh();
 });
 if($("latest-feed"))$("latest-feed").onclick=handle(async()=>{const r=await api(endpoint+"file"+target);download(provider+"-umsaetze.csv","\ufeff"+r.text,"text/csv");});
 if($("unlink"))$("unlink").onclick=handle(async()=>{if(confirm("Täglichen Abruf trennen?")){await api(endpoint+"disconnect"+target,{});await refresh();}});
}
function importBox() {
  return '<label>CSV-Datei importieren<input id="csv" type="file" accept=".csv,.txt,text/csv"></label>';
}
async function save(b) {
  const result = await api("book", { ...b, version: data.version }).catch(
    async (e) => {
      if (e.message.includes("aktualisieren")) await refresh();
      throw e;
    },
  );
  await refresh();
  status(result.message);
}
function csvBind(source) {
  $("csv").onchange = handle(async (e) => {
    const file = e.target.files[0];
    if (!file) return;
    if (file.size > 5000000) throw Error("Bitte eine Datei unter 5 MB wählen.");
    const raw = await file.arrayBuffer();
    let text;
    try {
      text = new TextDecoder("utf-8", { fatal: true }).decode(raw);
    } catch {
      text = new TextDecoder("windows-1252").decode(raw);
    }
    await save({ action: "import", source, text });
  });
}
function bookRows() {
  const q = $("filter").value.toLocaleLowerCase(),
    tx = current().filter((r) =>
      r.slice(2).join(" ").toLowerCase().includes(q),
    );
  $("list").innerHTML = table(
    [
      "Datum",
      "Empfänger / Absender",
      "Verwendungszweck",
      "Betrag",
      "Kategorie",
    ],
    tx.map((r, i) => [
      date(r[0]),
      esc(r[2]),
      esc(r[3]),
      amount(r[1]),
      '<select aria-label="Kategorie" data-index="' +
        i +
        '">' +
        data.categories
          .map(
            (c) =>
              "<option " +
              (r[4] === c ? "selected" : "") +
              ">" +
              esc(c) +
              "</option>",
          )
          .join("") +
        "</select>",
    ]),
  );
  $("list")
    .querySelectorAll("select")
    .forEach(
      (el) =>
        (el.onchange = handle(() => {
          const r = tx[Number(el.dataset.index)];
          return save({
            action: "category",
            who: r[2] || r[3],
            category: el.value,
          });
        })),
    );
}
function download(name, text, type) {
  if(window.GezeitenExport){
    const reader=new FileReader();reader.onload=()=>window.GezeitenExport.save(name,type,String(reader.result).split(",")[1]);
    reader.readAsDataURL(new Blob([text],{type}));return;
  }
  const u = URL.createObjectURL(new Blob([text], { type })),
    a = document.createElement("a");
  a.href = u;
  a.download = name;
  a.click();
  setTimeout(() => URL.revokeObjectURL(u), 2000);
}
function monthsCSV() {
  const months = [
    ...new Set(data.transactions.map((r) => r[0].slice(0, 7))),
  ].sort();
  const lines = months.map((m) => {
    const [i, o] = totals(data.transactions.filter((r) => r[0].startsWith(m)));
    return [
      m,
      ...[i, o, i - o].map((v) => (v / 100).toFixed(2).replace(".", ",")),
    ].join(";");
  });
  download(
    "Monatsauswertung.csv",
    "\ufeffMonat;Einnahmen;Ausgaben;Saldo\r\n" + lines.join("\r\n"),
    "text/csv",
  );
}
function calendar() {
  const escapeIcs = (s) =>
    s
      .replace(/\\/g, "\\\\")
      .replace(/[;,]/g, (c) => "\\" + c)
      .replace(/[\r\n]+/g, " ");
  const lines = [
    "BEGIN:VCALENDAR",
    "VERSION:2.0",
    "PRODID:-//Finanz-Monitor//DE",
  ];
  const stamp =
    new Date().toISOString().replace(/[-:]/g, "").split(".")[0] + "Z";
  data.due.forEach(([d, n, a], i) =>
    lines.push(
      "BEGIN:VEVENT",
      "UID:" + d + "-" + i + "-" + a + "@finanz-monitor",
      "DTSTAMP:" + stamp,
      "DTSTART;VALUE=DATE:" + d.replace(/-/g, ""),
      "SUMMARY:" + escapeIcs(n + " · " + euro(a)),
      "END:VEVENT",
    ),
  );
  download(
    "Zahlungen.ics",
    lines.concat("END:VCALENDAR", "").join("\r\n"),
    "text/calendar",
  );
}
function slip() {
  const vals = data.slips[$("month").value] || {};
  return panel(
    "Abrechnung",
    '<form id="slip"><div class="formgrid">' +
      data.fields
        .map((f, i) =>
          input(
            "f" + i,
            f.slice(2),
            "number",
            vals[f.slice(2)] || "",
            'step="0.01"',
          ),
        )
        .join("") +
      '</div><p id="slipTotal"></p><button>Speichern</button></form>',
  );
}
function slipTotals() {
  let cents = 0;
  data.fields.forEach((f, i) => {
    cents +=
      Math.round(100 * Number($("f" + i).value || 0)) *
      ("BF".includes(f[0]) ? 1 : -1);
  });
  const month = $("month").value,
    next = new Date(month + "-01T12:00:00");
  next.setMonth(next.getMonth() + 1);
  const match = data.transactions.find(
    (r) =>
      r[1] > 0 &&
      r[1] === cents &&
      [month, iso(next).slice(0, 7)].includes(r[0].slice(0, 7)),
  );
  $("slipTotal").textContent =
    "Auszahlung " +
    euro(cents) +
    " · " +
    (match ? "Geldeingang am " + date(match[0]) : "Kein passender Geldeingang");
}
function loanForm() {
  const l = editLoan || ["", "", "", "", "", "", iso(new Date())];
  return (
    panel(
      "Gespeicherte Kredite",
      table(
        ["Name", "Kreditsumme", "Monatsrate", "Beginn", ""],
        data.loans.map((l, i) => [
          esc(l[0]),
          euro(100 * l[2]),
          euro(100 * l[4]),
          date(l[6]),
          button("edit" + i, "Bearbeiten", true),
        ]),
      ),
    ) +
    panel(
      editLoan ? "Kredit bearbeiten" : "Kreditrechner",
      '<form id="loan"><div class="formgrid">' +
        input("name", "Bezeichnung", "text", l[0], "required") +
        input("search", "Suchtext für Bankabgleich", "text", l[1]) +
        input(
          "sum",
          "Kreditsumme (€)",
          "number",
          l[2],
          'min=".01" step=".01" required',
        ) +
        input(
          "interest",
          "Sollzins (% p. a.)",
          "number",
          l[3] || "0",
          'min="0" max="100" step=".01" required',
        ) +
        input(
          "months",
          "Laufzeit (Monate)",
          "number",
          l[5],
          'min="1" max="1200" required',
        ) +
        input(
          "rate",
          "Monatsrate (€)",
          "number",
          l[4],
          'min=".01" step=".01" required',
        ) +
        input("start", "Erste Rate", "date", l[6], "required") +
        '</div><div class="actions">' +
        button("calc", "Rate berechnen", true) +
        "<button>Kredit speichern</button>" +
        (editLoan ? button("remove", "Kredit löschen", true) : "") +
        '</div><p id="result"></p></form>',
    )
  );
}
function render() {
  $("heading").textContent = page;
  $("period").hidden = ![pages[0], pages[1], pages[3]].includes(page);
  [...$("nav").children].forEach((b) =>
    b.setAttribute("aria-current", b.textContent === page ? "page" : "false"),
  );
  const box = $("content");
  if(page===pages[8]){renderBanks(box);return;}
  if(page===pages[7]&&data.owner)setTimeout(()=>renderUsers().catch(e=>status(e.message)));
  if (page === pages[0]) {
    $("heading").textContent="Kontoverlauf";
    const tx=current().slice().sort((a,b)=>a[0].localeCompare(b[0]));
    tideHome(box,tx,...totals(tx));
    box.querySelectorAll("[data-go]").forEach(b=>b.onclick=()=>{page=pages[Number(b.dataset.go)];render();});
    $("export-months").onclick=monthsCSV;
  } else if (page === pages[1]) {
    box.innerHTML = panel(
      "Kontoumsätze",
      '<div class="formgrid">' +
        input("filter", "Buchungen durchsuchen", "search") +
        importBox() +
        '</div>'+feedBox('postbank')+'<div id="list"></div>',
    );
    bookRows();
    $("filter").oninput = bookRows;
    csvBind("bank");bindFeed("postbank");
  } else if (page === pages[2]) {
    box.innerHTML = panel(
      "Nächste 45 Tage",
      table(
        ["Fällig am", "Empfänger", "Betrag", "Grundlage"],
        data.due.map((r) => [date(r[0]), esc(r[1]), euro(r[2]), esc(r[3])]),
      ) + button("ics", "Kalenderdatei speichern", true),
    );
    $("ics").onclick = calendar;
  } else if (page === pages[3]) {
    box.innerHTML = slip();
    slipTotals();
    $("slip").oninput = slipTotals;
    $("slip").onsubmit = handle(() =>
      save({
        action: "slip",
        month: $("month").value,
        values: Object.fromEntries(
          data.fields.map((f, i) => [f.slice(2), $("f" + i).value]),
        ),
      }),
    );
  } else if (page === pages[4]) {
    box.innerHTML = loanForm();
    data.loans.forEach(
      (l, i) =>
        ($("edit" + i).onclick = () => {
          editLoan = l;
          render();
          $("name").focus();
        }),
    );
    $("calc").onclick = handle(() => {
      const sum = +$("sum").value,
        n = +$("months").value,
        i = +$("interest").value / 1200;
      if (!(sum > 0 && n >= 1 && n <= 1200 && i >= 0))
        throw Error("Kreditsumme, Zins und Laufzeit eingeben.");
      const cents = Math.ceil(
        100 * (i ? (sum * i) / (1 - (1 + i) ** -n) : sum / n),
      );
      $("rate").value = (cents / 100).toFixed(2);
      $("result").textContent = "Monatliche Rate " + euro(cents);
    });
    $("loan").onsubmit = handle(async () => {
      const original = editLoan;
      const values = Object.fromEntries(
        ["name", "search", "sum", "interest", "months", "rate", "start"].map(
          (k) => [k, $(k).value],
        ),
      );
      await save({ action: "loan", original, ...values });
      editLoan = null;
      render();
    });
    if (editLoan)
      $("remove").onclick = handle(async () => {
        if (confirm("Diesen Kredit löschen?")) {
          await save({ action: "deleteLoan", original: editLoan });
          editLoan = null;
          render();
        }
      });
  } else if (page === pages[5]) {
    box.innerHTML = panel(
      "PayPal mit Bankkonto abgleichen",
      importBox() +feedBox("paypal")+
        table(
          ["Datum", "Partner", "Betrag", "Bankabgleich"],
          data.paypal.map((r) => [
            date(r[0]),
            esc(r[1]),
            euro(r[2]),
            esc(r[3]),
          ]),
        ),
    );
    csvBind("paypal");bindFeed("paypal");
  } else if (page === pages[6]) {
    box.innerHTML = panel(
      "E-Mails lesen",
      '<form id="mail"><div class="formgrid">' +
        input("user", "E-Mail-Adresse", "email", "", "required") +
        input("mailpw", "Postfachpasswort", "password", "", "required") +
        '</div><button>Abrufen</button></form><div id="inbox"></div>',
    );
    $("mail").onsubmit = handle(async () => {
      const rows = await api("mail", {
        user: $("user").value,
        password: $("mailpw").value,
      });
      $("mailpw").value = "";
      $("inbox").innerHTML = table(
        ["Datum", "Absender", "Betreff"],
        rows.map((r) => r.map(esc)),
      );
    });
  } else {
    box.innerHTML = panel(
      "Zweiter Anmeldeschritt",
      "<p>Am PC bestätigst du dein Passwort mit dem Code aus deiner Authenticator-App.</p>" +
        (android && window.PublicKeyCredential
          ? button("register", "Android-Passkey einrichten")
          : empty(
              "Öffne diese Seite auf deinem Android-Gerät, um den Fingerabdruck einzurichten.",
            )),
    );
    if (data.passkeys)
      box.insertAdjacentHTML(
        "beforeend",
        panel(
          "Registrierte Passkeys · " + data.passkeys,
          '<form id="resetKeys">' +
            input(
              "resetCode",
              "Neuer Authenticator-Code",
              "text",
              "",
              'pattern="[0-9]{6}" inputmode="numeric" required',
            ) +
            "<button>Alle Geräte-Passkeys entfernen</button></form>",
        ),
      );
    if ($("resetKeys"))
      $("resetKeys").onsubmit = handle(async () => {
        if (confirm("Alle gespeicherten Passkeys entfernen?")) {
          await api("passkey/reset", { code: $("resetCode").value });
          await refresh();
          status("Passkeys entfernt.");
        }
      });
    if ($("register"))
      $("register").onclick = handle(async () => {
        await passkey("register");
        await refresh();
      });
  }
}
function authTab(register){
 enrollment="";$("seed").textContent="";$("qr").width=$("qr").width;$("newpw").value="";$("pw").value="";
 $("login").hidden=register;$("second").hidden=true;$("confirm-enroll").hidden=true;$("enroll").hidden=!register;
 $("auth-title").textContent=register?"Konto erstellen":"Anmelden";$("loginMsg").textContent="";
}
$("signin-tab").onclick=()=>authTab(false);$("signup-tab").onclick=()=>authTab(true);
$("enroll").onsubmit=handle(async()=>{
 const r=await api("register",{username:$("newname").value.trim(),password:$("newpw").value});
 $("newpw").value="";enrollment=r.token;$("seed").textContent=r.secret;drawQr(r.qr);$("enroll").hidden=true;$("confirm-enroll").hidden=false;
});
$("confirm-enroll").onsubmit=handle(async()=>{
 await api("register/confirm",{token:enrollment,code:$("enroll-code").value});authTab(false);$("enroll-code").value="";status("Konto angelegt. Der Besitzer muss es noch freigeben.");
});
$("bank-select").onchange=handle(async e=>{
 const next=e.target.value;
 const result=await api("book?account="+encodeURIComponent(next));showBook(result);
});
function identify(value){
 const n=value.replace(/[ -]/g,"").toUpperCase();
 if(/^[A-Z]{2}[0-9]{2}[A-Z0-9]{11,30}$/.test(n)){
   const digits=(n.slice(4)+n.slice(0,4)).replace(/[A-Z]/g,c=>String(c.charCodeAt(0)-55));
   if(BigInt(digits)%97n===1n)return "Bankkonto";
 }
 if(!/^\d{13,19}$/.test(n))return "";
 let total=0;[...n].reverse().forEach((c,i)=>{let v=Number(c)*(i%2?2:1);total+=v>9?v-9:v;});
 if(total%10)return "";
 if(/^4/.test(n)&&[13,16,19].includes(n.length))return "Visa";
 const prefix=Number(n.slice(0,4));
 if(n.length===16&&(/^5[1-5]/.test(n)||(prefix>=2221&&prefix<=2720)))return "Mastercard";
 return "";
}
function renderBanks(box){
 box.innerHTML=panel("Meine Konten",data.accounts.map(a=>rowBank(a)).join(""))+
 panel("Konto oder Karte hinzufügen",'<form id="bankform"><label>Bezeichnung<input id="bankname" maxlength="64" required></label><label>IBAN oder Kartennummer<input id="banknum" autocomplete="off" required></label><p id="detected"></p><button>Hinzufügen</button></form>');
 $("banknum").oninput=()=>{$("detected").textContent=identify($("banknum").value)||"Nummer vervollständigen oder prüfen.";};
 $("bankform").onsubmit=handle(async()=>{
 const number=$("banknum").value.replace(/[ -]/g,"").toUpperCase(),kind=identify(number);
 if(!kind)throw Error("IBAN oder unterstützte Kartennummer prüfen.");
 const r=await api("accounts",{name:$("bankname").value,kind,suffix:number.slice(-4)});
 $("banknum").value="";showBook(await api("book?account="+encodeURIComponent(r.id)));
 });
}
async function renderUsers(){
 const r=await api("users");
 if(page!==pages[7]||!data||$("userlist"))return;
 const box=document.createElement("div");box.id="userlist";
 box.innerHTML=panel("Benutzer freigeben",r.users.length?r.users.map(u=>'<div class="row"><strong>'+esc(u.name)+'</strong><span>'+(u.pending?"wartet auf Freigabe":"freigegeben")+'</span><span>'+(u.pending?'<button data-user="'+esc(u.name)+'" data-act="approve">Freigeben</button> ':'')+'<button data-user="'+esc(u.name)+'" data-act="delete">Löschen</button></span></div>').join(""):"<p>Keine weiteren Benutzer.</p>");
 $("content").append(box);
 box.querySelectorAll("[data-user]").forEach(b=>b.onclick=handle(async()=>{
  if(b.dataset.act==="delete"&&!confirm("Benutzer "+b.dataset.user+" mit allen Daten löschen?"))return;
  await api("users",{name:b.dataset.user,action:b.dataset.act});render();
 }));
}
function rowBank(a){return '<div class="row"><strong>'+esc(a[1])+'</strong><span>'+esc(a[2])+' '+esc(a[3]?'•••• '+a[3]:'')+'</span></div>';}
api("book")
  .then((book) => {
    showBook(book);
    $("gate").hidden = true;
    $("shell").hidden = false;
  })
  .catch(() => locked());
