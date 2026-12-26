const tideModes = {
  net: "Monatssaldo",
  income: "Einnahmen",
  out: "Ausgaben",
  compare: "Einnahmen und Ausgaben",
};
function tideHome(box, tx, income, out) {
  const studioMonth = $("month").value;
  const monthName = (m) =>
    new Date(m + "-15T12:00:00").toLocaleDateString("de-DE", {
      month: "long",
      year: "numeric",
    });
  const points = [{ net: 0, income: 0, out: 0 }];
  for (const r of tx) {
    const prev = points.at(-1),
      v = r[1];
    points.push({
      net: prev.net + v,
      income: prev.income + Math.max(0, v),
      out: prev.out + Math.max(0, -v),
    });
  }
  box.innerHTML =
    '<div class="tide-tools"><label>Diagramm anzeigen<select id="tide-mode">' +
    Object.entries(tideModes)
      .map(([v, n]) => '<option value="' + v + '">' + n + "</option>")
      .join("") +
    '</select></label><span id="tide-period"></span></div><div class="tide-readout" aria-live="polite"><strong id="tide-value"></strong><span id="tide-label"></span></div><div class="tide-key" id="tide-key"></div><svg class="sea" viewBox="0 0 1000 180" preserveAspectRatio="none" role="img"></svg><label class="scrub">Buchung im Verlauf<input id="tide-range" type="range" min="0" max="' +
    tx.length +
    '" value="' +
    tx.length +
    '"></label><div class="tide-actions"><button data-go="1">Buchungen</button><button data-go="2">Fälligkeiten</button><button data-go="5">PayPal</button><button id="export-months">Monatsauswertung exportieren</button></div>';
  const toolbar=box.querySelector(".tide-tools");
  const settings=document.createElement("details");
  settings.className="tide-settings";
  settings.innerHTML="<summary>Diagrammeinstellungen</summary>";
  settings.append(toolbar.querySelector("label"));
  toolbar.prepend(settings);
  addReceiptCamera(toolbar);
  $("tide-period").textContent =
    monthName(studioMonth) + " · kumuliert ab Monatsbeginn";
  try {
    const saved = localStorage.getItem("finanz-gezeiten-diagramm");
    if (Object.hasOwn(tideModes, saved)) $("tide-mode").value = saved;
  } catch {}
  const previous = new Date(studioMonth + "-15T12:00:00");
  previous.setMonth(previous.getMonth() - 1);
  const previousMonth = iso(previous).slice(0, 7);
  const previousRows = data.transactions.filter((r) =>
    r[0].startsWith(previousMonth),
  );
  const [previousIncome, previousOut] = totals(previousRows);
  const metrics = [
    ["Einnahmen", income, previousIncome],
    ["Ausgaben", out, previousOut],
    ["Monatssaldo", income - out, previousIncome - previousOut],
  ];
  const comparison = metrics
    .map(([label, value, prior]) => {
      const change = value - prior;
      const diff = previousRows.length
        ? (change > 0 ? "+" : "") + euro(change) + " zum Vormonat"
        : "Keine Vormonatsdaten";
      return (
        "<div><dt>" +
        label +
        "</dt><dd>" +
        euro(value) +
        "</dd><small>" +
        esc(diff) +
        "</small></div>"
      );
    })
    .join("");
  const expenses = new Map();
  tx.forEach((r, index) => {
    if (r[1] >= 0) return;
    const name = r[4] || "Sonstiges";
    if (!expenses.has(name)) expenses.set(name, { sum: 0, indices: [] });
    const group = expenses.get(name);
    group.sum -= r[1];
    group.indices.push(index);
  });
  const categories = [...expenses]
    .sort((a, b) => b[1].sum - a[1].sum)
    .map(([name, group]) => {
      const share = (group.sum / out) * 100;
      const entries = group.indices
        .map((index) => {
          const r = tx[index];
          return (
            '<button type="button" class="tide-jump" data-point="' +
            (index + 1) +
            '"><span>' +
            esc(date(r[0])) +
            " · " +
            esc(r[2] || r[3]) +
            "</span><b>" +
            euro(r[1]) +
            "</b></button>"
          );
        })
        .join("");
      return (
        '<details class="tide-category"><summary><span>' +
        esc(name) +
        "</span><b>" +
        euro(group.sum) +
        "</b><small>" +
        share.toLocaleString("de-DE", { maximumFractionDigits: 1 }) +
        ' %</small><meter min="0" max="100" value="' +
        share +
        '"></meter></summary>' +
        entries +
        "</details>"
      );
    })
    .join("");
  const detail = document.createElement("section");
  detail.className = "tide-inspector";
  detail.innerHTML =
    '<header><h2>Buchungsdetails</h2><span id="tide-count"></span></header><dl id="tide-detail"></dl>';
  box.querySelector(".scrub").after(detail);
  box.insertAdjacentHTML(
    "beforeend",
    '<section class="tide-month"><h2>Monatsvergleich</h2><p>' +
      esc(monthName(studioMonth)) +
      " und " +
      esc(monthName(previousMonth)) +
      "</p><dl>" +
      comparison +
      '</dl></section><section class="tide-breakdown"><h2>Ausgaben nach Kategorie</h2>' +
      (categories || "<p>Für diesen Monat sind keine Ausgaben erfasst.</p>") +
      "</section>",
  );

  const account = document.createElement("section");
  account.className = "tide-account";
  account.innerHTML =
    "<h2>Kontobewegungen</h2><p>" +
    tx.length +
    " Buchungen · " +
    tx.filter((r) => r[1] > 0).length +
    " Gutschriften · " +
    tx.filter((r) => r[1] < 0).length +
    ' Abbuchungen</p><div class="tide-filters"><label>Buchungen durchsuchen<input type="search" id="account-search" placeholder="Name, Zweck oder Kategorie"></label><label>Buchungsart<select id="account-kind"><option value="all">Alle</option><option value="in">Gutschriften</option><option value="out">Abbuchungen</option></select></label></div><p id="account-count" role="status"></p><div id="account-list"></div>';
  detail.after(account);
  function showList() {
    const term = $("account-search").value.trim().toLocaleLowerCase("de"),
      kind = $("account-kind").value;
    const entries = [];
    for (let i = tx.length - 1; i >= 0; i--) {
      const r = tx[i];
      if ((kind === "in" && r[1] <= 0) || (kind === "out" && r[1] >= 0))
        continue;
      if (
        ![date(r[0]), r[2], r[3], r[4]]
          .join(" ")
          .toLocaleLowerCase("de")
          .includes(term)
      )
        continue;
      entries.push(
        '<button type="button" class="tide-jump" data-point="' +
          (i + 1) +
          '"><span><small>' +
          date(r[0]) +
          " · " +
          esc(r[4]) +
          "</small>" +
          esc(r[2] || r[3]) +
          "</span><b>" +
          euro(r[1]) +
          "</b></button>",
      );
    }
    $("account-count").textContent =
      entries.length + " von " + tx.length + " Buchungen";
    $("account-list").innerHTML =
      entries.join("") || "<p>Keine passenden Buchungen.</p>";
    highlight();
  }
  function highlight() {
    account
      .querySelectorAll("[data-point]")
      .forEach((b) =>
        b.setAttribute(
          "aria-pressed",
          String(b.dataset.point === $("tide-range").value),
        ),
      );
  }
  $("account-search").oninput = showList;
  $("account-kind").onchange = showList;
  let positions = {};
  function plot() {
    const mode = $("tide-mode").value,
      keys = mode === "compare" ? ["income", "out"] : [mode];
    let min = 0,
      max = 0;
    for (const point of points)
      for (const key of keys) {
        min = Math.min(min, point[key]);
        max = Math.max(max, point[key]);
      }
    const span = max - min || 1,
      svg = box.querySelector(".sea");
    positions = {};
    $("tide-key").innerHTML=keys.map(k=>'<span class="key-'+k+'">'+tideModes[k]+'</span>').join("");
    const lines = keys.map((key) => {
      const xy = points.map((p, i) => [
        12 + (976 * i) / Math.max(1, tx.length),
        148 - ((p[key] - min) / span) * 128,
      ]);
      positions[key] = xy;
      const d = xy.map(([x, y], i) => (i ? "L" : "M") + x + " " + y).join(" ");
      const color = key === "out" ? "#ffc38e" : "#9de9d6";
      const fill =
        keys.length === 1
          ? '<path d="' +
            d +
            " L" +
            xy.at(-1)[0] +
            ' 176 L12 176 Z" fill="' +
            color +
            '" opacity=".15"/>'
          : "";
      return (
        fill +
        '<path d="' +
        d +
        '" stroke="' +
        color +
        '" stroke-width="3" vector-effect="non-scaling-stroke" fill="none"/><circle data-marker="' +
        key +
        '" r="5" fill="' +
        color +
        '"/>'
      );
    });
    svg.setAttribute("aria-label", tideModes[mode] + " im Monatsverlauf");
    svg.innerHTML = lines.join("");
    selectPoint();
  }
  function selectPoint() {
    const i = Number($("tide-range").value),
      point = points[i],
      r = tx[i - 1],
      mode = $("tide-mode").value;
    $("tide-value").textContent =
      mode === "compare"
        ? "Einnahmen " + euro(point.income) + " · Ausgaben " + euro(point.out)
        : euro(point[mode]);
    $("tide-value").classList.toggle("two-values", mode === "compare");
    $("tide-label").textContent = r
      ? date(r[0]) + " · " + (r[2] || r[3])
      : "Monatsbeginn";
    $("tide-count").textContent = r
      ? i + " / " + tx.length
      : tx.length
        ? "Vor der ersten Buchung"
        : "Keine Buchungen in diesem Monat";
    $("tide-range").setAttribute("aria-valuetext", $("tide-label").textContent);
    box.querySelectorAll("[data-marker]").forEach((el) => {
      const [x, y] = positions[el.dataset.marker][i];
      el.setAttribute("cx", x);
      el.setAttribute("cy", y);
    });
    const cells = r
      ? [
          ["Buchungsbetrag", euro(r[1])],
          ["Zahlungspartner", r[2] || "–"],
          ["Verwendungszweck", r[3] || "–"],
          ["Kategorie", r[4] || "Sonstiges"],
          ["Monatssaldo davor", euro(points[i - 1].net)],
          ["Monatssaldo danach", euro(point.net)],
        ]
      : [];
    $("tide-detail").innerHTML = cells
      .map(
        ([label, value]) =>
          "<div><dt>" + esc(label) + "</dt><dd>" + esc(value) + "</dd></div>",
      )
      .join("");
    highlight();
  }
  function jump(event) {
    const b = event.target.closest("[data-point]");
    if (!b) return;
    $("tide-range").value = b.dataset.point;
    selectPoint();
    $("tide-range").focus();
  }
  account.onclick = jump;
  box.querySelector(".tide-breakdown").onclick = jump;
  $("tide-mode").onchange = () => {
    try {
      localStorage.setItem("finanz-gezeiten-diagramm", $("tide-mode").value);
    } catch {}
    plot();
  };
  $("tide-range").oninput = selectPoint;
  showList();
  plot();
}

async function addReceiptCamera(toolbar) {
  const media = navigator.mediaDevices;
  if (!window.isSecureContext || !media?.enumerateDevices || !media.getUserMedia) return;
  let devices;
  try {
    devices = await media.enumerateDevices();
  } catch { return; }
  if (!toolbar.isConnected || !devices.some(device => device.kind === "videoinput")) return;
  const launch = document.createElement("button");
  launch.type = "button";
  launch.className = "receipt-camera-button";
  launch.textContent = "Beleg fotografieren";
  toolbar.insertBefore(launch,toolbar.lastElementChild);
  launch.onclick = async () => {
    const dialog = document.createElement("dialog");
    dialog.className = "receipt-camera";
    dialog.setAttribute("aria-label","Beleg fotografieren");
    dialog.innerHTML = '<header><h2>Beleg fotografieren</h2><button type="button" class="dismiss">Schließen</button></header><video playsinline muted autoplay></video><canvas hidden></canvas><p role="status">Kamera wird geöffnet …</p><button type="button" class="capture" disabled>Foto aufnehmen</button><a hidden download="Gezeiten-Beleg.jpg">Foto speichern</a>';
    toolbar.append(dialog);
    const video = dialog.querySelector("video"), canvas = dialog.querySelector("canvas");
    const status = dialog.querySelector("p"), capture = dialog.querySelector(".capture"), save = dialog.querySelector("a");
    let stream, photo, closed=false;
    const stop = () => {stream?.getTracks().forEach(track=>track.stop());video.srcObject=null;};
    const cleanup = () => {
      if(closed)return;
      closed=true;monitor.disconnect();window.removeEventListener("pagehide",cleanup);
      stop();if(photo)URL.revokeObjectURL(photo);dialog.remove();
      if(launch.isConnected)launch.focus();
    };
    const monitor = new MutationObserver(()=>{if(!dialog.isConnected)cleanup();});
    monitor.observe(document.body,{childList:true,subtree:true});
    window.addEventListener("pagehide",cleanup);
    dialog.onclose=cleanup;
    dialog.querySelector(".dismiss").onclick=()=>dialog.close();
    dialog.showModal();
    video.onloadeddata=()=>{capture.disabled=false;status.textContent="";};
    capture.onclick=()=>{
      if(!video.videoWidth)return;
      canvas.width=video.videoWidth;canvas.height=video.videoHeight;
      canvas.getContext("2d").drawImage(video,0,0);
      stop();video.hidden=true;canvas.hidden=false;capture.hidden=true;
      canvas.toBlob(blob=>{
        if(closed||!blob)return;
        if(window.GezeitenExport)save.onclick=e=>{e.preventDefault();const reader=new FileReader();reader.onload=()=>window.GezeitenExport.save("Gezeiten-Beleg.jpg","image/jpeg",String(reader.result).split(",")[1]);reader.readAsDataURL(blob);};
        photo=URL.createObjectURL(blob);save.href=photo;save.hidden=false;
        status.textContent="Du kannst das Foto jetzt auf deinem Gerät speichern.";
      },"image/jpeg",0.9);
    };
    try {
      stream=await media.getUserMedia({video:{facingMode:{ideal:"environment"}},audio:false});
      if(closed||!dialog.isConnected){stop();return;}
      video.srcObject=stream;
    } catch {
      status.textContent="Kamera nicht verfügbar. Prüfe die Kamerafreigabe deines Browsers.";
      video.hidden=true;capture.hidden=true;
    }
  };
}
