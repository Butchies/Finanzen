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
];
let data,
  page = pages[0],
  lockTimer,
  editLoan = null;
function status(s) {
  $(data ? "message" : "loginMsg").textContent = s;
}
function locked() {
  $("review").close();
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
    "/api/" + path,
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
  const r = await api("login", { password: $("pw").value });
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
// Ein Kamera-Knopf für alles: auslesen lassen, anzeigen, erst nach Bestätigung speichern.
// Das Bild wird nirgends gespeichert.
function dialog(html) {
  const d = $("review");
  d.innerHTML = html + '<p class="dlgmsg" role="status"></p><button type="button" class="light" id="dlgClose">Abbrechen</button>';
  $("dlgClose").onclick = () => d.close();
  if (!d.open) d.showModal();
}
function dialogStatus(text) {
  const m = $("review").querySelector(".dlgmsg");
  if (m) m.textContent = text;
}
async function scan(file) {
  const bitmap = await createImageBitmap(file, { imageOrientation: "from-image" });
  const scale = Math.min(1, 2200 / Math.max(bitmap.width, bitmap.height));
  const canvas = document.createElement("canvas");
  canvas.width = Math.round(bitmap.width * scale);
  canvas.height = Math.round(bitmap.height * scale);
  const draw = canvas.getContext("2d");
  draw.filter = "grayscale(1)";
  draw.drawImage(bitmap, 0, 0, canvas.width, canvas.height);
  return api("foto", { kind: "auto", image: canvas.toDataURL("image/jpeg", 0.9).split(",")[1] });
}
async function photographed(e) {
  const file = e.target.files[0];
  e.target.value = "";
  if (!file) return;
  dialog("<h2>Foto wird ausgelesen …</h2><p>Das dauert bis zu zwei Minuten.</p>");
  try {
    const found = await scan(file);
    if (!data || !$("review").open) return;
    if (found.kind === "lohn") reviewSlip(found);
    else if (found.kind === "kredit") reviewLoan(found);
    else reviewBookings(found);
  } catch (err) {
    dialog("<h2>Nicht erkannt</h2><p>" + esc(err.message) + "</p>");
  }
}
function confirmForm(fn) {
  $("confirm").onsubmit = async (e) => {
    e.preventDefault();
    try {
      await fn();
    } catch (err) {
      dialogStatus(err.message);
    }
  };
}
function reviewBookings(found) {
  dialog(
    '<h2>Buchungen prüfen</h2><form id="confirm"><label>Gehört zu<select id="source">' +
      '<option value="bank">Bank</option><option value="paypal">PayPal</option></select></label>' +
      found.rows
        .map(
          (r, i) =>
            '<fieldset><label class="take"><input type="checkbox" id="use' + i + '" checked> Eintragen</label>' +
            input("d" + i, "Datum", "date", r[0]) +
            input("a" + i, "Betrag (€, Ausgabe mit Minus)", "text", r[1]) +
            input("n" + i, "Name", "text", r[2]) +
            "</fieldset>",
        )
        .join("") +
      "<button>Richtig, speichern</button></form>",
  );
  $("source").value = found.kind;
  confirmForm(async () => {
    const lines = found.rows
      .map((r, i) => i)
      .filter((i) => $("use" + i).checked)
      .map((i) => [$("d" + i).value, $("a" + i).value, $("n" + i).value].map((v) => '"' + v.replaceAll('"', "") + '"').join(";"));
    if (!lines.length) throw Error("Nichts ausgewählt.");
    const source = $("source").value;
    page = pages[source === "paypal" ? 5 : 1];
    if (lines.length) $("month").value = found.rows[0][0].slice(0, 7);
    await save({ action: "import", source, text: "Datum;Betrag;Name\n" + lines.join("\n") });
    $("review").close();
  });
}
function reviewSlip(found) {
  const names = data.fields.map((f) => f.slice(2)).filter((n) => n in found.values);
  dialog(
    '<h2>Lohnzettel prüfen</h2><form id="confirm">' +
      input("slipMonth", "Monat", "month", found.month || $("month").value, "required") +
      names.map((n, i) => input("v" + i, n, "number", found.values[n], 'step="0.01"')).join("") +
      "<button>Richtig, speichern</button></form>",
  );
  confirmForm(async () => {
    const month = $("slipMonth").value;
    const values = { ...data.slips[month] };
    names.forEach((n, i) => (values[n] = $("v" + i).value));
    page = pages[3];
    $("month").value = month;
    await save({ action: "slip", month, values });
    $("review").close();
  });
}
// Beim Kredit ist das Kreditformular selbst die Bestätigung
function reviewLoan(found) {
  $("review").close();
  page = pages[4];
  editLoan = null;
  render();
  Object.entries(found.values).forEach(([k, v]) => ($(k).value = v));
  status("Werte eingetragen. Bitte prüfen, ergänzen und auf „Kredit speichern“ tippen.");
  $("name").focus();
}
function cameraMenu() {
  dialog(
    '<h2>Abfotografieren</h2><p>Lohnzettel, Kontoauszug, PayPal oder Kreditvertrag</p>' +
      '<button type="button" id="useCamera">Fotografieren</button><button type="button" id="usePicture">Bild wählen</button>',
  );
  $("useCamera").onclick = () => $("camShot").click();
  $("usePicture").onclick = () => $("camPick").click();
}
$("cam").onclick = cameraMenu;
$("camShot").onchange = photographed;
$("camPick").onchange = photographed;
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
        '</div><div id="list"></div>',
    );
    bookRows();
    $("filter").oninput = bookRows;
    csvBind("bank");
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
      importBox() +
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
    csvBind("paypal");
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
api("book")
  .then((book) => {
    showBook(book);
    $("gate").hidden = true;
    $("shell").hidden = false;
  })
  .catch(() => locked());
