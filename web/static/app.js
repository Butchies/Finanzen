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
  chartObserver,
  lockTimer,
  editLoan = null;
function status(s) {
  $(data ? "message" : "loginMsg").textContent = s;
}
function locked() {
  clearTimeout(lockTimer);
  if (chartObserver) chartObserver.disconnect();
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
function summary() {
  const tx = current(),
    [inc, out] = totals(tx),
    cats = new Map();
  tx.filter((r) => r[1] < 0).forEach((r) =>
    cats.set(r[4], (cats.get(r[4]) || 0) - r[1]),
  );
  return (
    '<div class="kpis">' +
    [
      ["Monatssaldo", inc - out],
      ["Einnahmen", inc],
      ["Ausgaben", out],
    ]
      .map(
        ([k, v]) =>
          '<div class="card">' + k + "<b>" + esc(euro(v)) + "</b></div>",
      )
      .join("") +
    '</div><div class="split">' +
    panel(
      "Sechs Monate im Verlauf",
      '<canvas id="chart" role="img" aria-label="Einnahmen und Ausgaben der letzten sechs Monate"></canvas><div class="legend">Grün · Einnahmen &nbsp; / &nbsp; Ocker · Ausgaben</div>',
    ) +
    panel(
      "Ausgaben nach Kategorie",
      [...cats]
        .sort((a, b) => b[1] - a[1])
        .map(([k, v]) => row(k, euro(v)))
        .join("") || empty("Noch keine Ausgaben in diesem Monat."),
    ) +
    "</div>" +
    panel(
      "Letzte Buchungen",
      simpleTx(tx.slice(0, 5)) +
        '<div class="actions">' +
        button("openBook", "Buchungen öffnen", true) +
        button("export", "Monatsauswertung exportieren", true) +
        "</div>",
    ) +
    (data.due.length
      ? panel(
          "Als Nächstes fällig",
          row(
            date(data.due[0][0]) + " · " + data.due[0][1],
            euro(data.due[0][2]),
          ),
        )
      : "")
  );
}
function simpleTx(tx) {
  return table(
    ["Datum", "Zahlungspartner", "Betrag"],
    tx.map((r) => [date(r[0]), esc(r[2] || r[3]), amount(r[1])]),
  );
}
function amount(v) {
  return (
    '<b class="' + (v < 0 ? "expense" : "income") + '">' + esc(euro(v)) + "</b>"
  );
}
function draw() {
  const c = $("chart");
  if (!c) return;
  const w = c.clientWidth,
    h = 174,
    scale = window.devicePixelRatio || 1;
  c.width = w * scale;
  c.height = h * scale;
  const ctx = c.getContext("2d");
  ctx.scale(scale, scale);
  let [y, m] = $("month").value.split("-").map(Number);
  const series = Array.from({ length: 6 }, (_, i) => {
    const d = new Date(y, m - 6 + i, 1);
    return [
      d.toLocaleString("de-DE", { month: "short" }),
      ...totals(
        data.transactions.filter((r) => r[0].startsWith(iso(d).slice(0, 7))),
      ),
    ];
  });
  const max = Math.max(1, ...series.flatMap((r) => r.slice(1))),
    step = w / 6;
  ctx.strokeStyle = "#e2e8df";
  for (const line of [25, 65, 105, 145]) {
    ctx.beginPath();
    ctx.moveTo(0, line);
    ctx.lineTo(w, line);
    ctx.stroke();
  }
  series.forEach(([label, a, b], i) => {
    const x = (i + 0.5) * step,
      width = Math.min(19, step * 0.26);
    [a, b].forEach((v, j) => {
      ctx.fillStyle = j ? "#ba8250" : "#23866e";
      const height = (120 * v) / max;
      ctx.fillRect(x + (j ? 1 : -width - 1), 145 - height, width, height);
    });
    ctx.fillStyle = "#516761";
    ctx.textAlign = "center";
    ctx.font = "12px system-ui";
    ctx.fillText(label, x, 166);
  });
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
  if (chartObserver) chartObserver.disconnect();
  $("heading").textContent = page;
  $("period").hidden = ![pages[0], pages[1], pages[3]].includes(page);
  [...$("nav").children].forEach((b) =>
    b.setAttribute("aria-current", b.textContent === page ? "page" : "false"),
  );
  const box = $("content");
  if (page === pages[0]) {
    box.innerHTML = summary();
    chartObserver = new ResizeObserver(draw);
    chartObserver.observe($("chart"));
    $("openBook").onclick = () => {
      page = pages[1];
      render();
    };
    $("export").onclick = monthsCSV;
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
