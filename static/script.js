// Keep the original UTC timestamp for export and search both timestamp formats.
function readRecord(row) {
  const fields = Array.from(row.cells, cell => cell.textContent);
  const displayedTime = fields[0];
  fields[0] = row.cells[0].dataset.timestamp;
  const searchable = [...fields, displayedTime].map(value => value.toLowerCase());
  return { row, fields, searchable };
}

function matches(record, level, keyword) {
  return (!level || record.fields[1] === level) &&
    record.searchable.some(value => value.includes(keyword));
}

function csvCell(value) {
  // Quoting alone does not prevent spreadsheet apps from evaluating formulas.
  if (/^[\t\r\n]|^\s*[=+@\-＝＋＠－]/u.test(value)) {
    value = "'" + value;
  }
  return '"' + value.replace(/"/g, '""') + '"';
}

function buildCsv(records) {
  const lines = ["timestamp,severity,host,source,message"];
  for (const record of records) {
    if (!record.row.hidden) lines.push(record.fields.map(csvCell).join(","));
  }
  return lines.join("\r\n") + "\r\n";
}

function setupDashboard() {
  const search = document.querySelector("#search");
  const filters = document.querySelectorAll("#entries nav button");
  const records = Array.from(document.querySelectorAll("tbody tr[data-level]"), readRecord);
  const exportButton = document.querySelector("#export");
  let level = document.querySelector('nav button[aria-pressed="true"]').dataset.level;

  let activeBar = null;
  const clearChart = document.querySelector("#clear-chart");

  function selectBar(bar) {
    if (activeBar) activeBar.setAttribute("aria-pressed", false);
    activeBar = bar;
    clearChart.hidden = !bar;
    if (bar) {
      bar.setAttribute("aria-pressed", true);
      const label = bar.dataset.minute || bar.dataset.service;
      clearChart.textContent = "Clear error filter · " + label + " ×";
    }
  }

  const summary = document.querySelector("#spikes");
  if (summary) {
    const input = document.querySelector("#threshold");
    const bars = document.querySelectorAll(".plot [data-minute]");
    input.addEventListener("input", () => updateAlerts(input, bars, summary));
    updateAlerts(input, bars, summary);

    for (const bar of document.querySelectorAll(".plot button")) {
      bar.addEventListener("click", () => {
        selectBar(activeBar === bar ? null : bar);
        level = "";
        for (const filter of filters) filter.setAttribute("aria-pressed", !filter.dataset.level);
        applyFilters();
        document.querySelector("#entries").scrollIntoView();
      });
    }
    clearChart.addEventListener("click", () => {
      selectBar(null);
      applyFilters();
    });
  }

  function applyFilters() {
    const keyword = search.value.trim().toLowerCase();
    let count = 0;
    for (const record of records) {
      const visible = matches(record, level, keyword) && matchesBar(record.fields, activeBar);
      if (record.row.hidden === visible) record.row.hidden = !visible;
      if (visible) count++;
    }
    document.querySelector("#visible-count").textContent = count;
    document.querySelector("#empty").hidden = count !== 0;
    exportButton.disabled = count === 0;
  }

  search.addEventListener("input", applyFilters);
  document.querySelector("#clear-search").addEventListener("click", () => {
    search.value = "";
    search.focus();
    applyFilters();
  });
  for (const button of filters) {
    button.addEventListener("click", () => {
      if (activeBar) selectBar(null);
      level = button.dataset.level;
      for (const filter of filters) filter.setAttribute("aria-pressed", filter === button);
      applyFilters();
    });
  }

  exportButton.addEventListener("click", () => {
    const blob = new Blob([buildCsv(records)], { type: "text/csv;charset=utf-8" });
    const link = document.createElement("a");
    link.href = URL.createObjectURL(blob);
    link.download = "loglens.csv";
    link.click();
    setTimeout(() => URL.revokeObjectURL(link.href), 1000);
  });
  applyFilters();
}


// Changing the threshold only needs the minute counts already in the page.
function updateAlerts(input, bars, summary) {
  const threshold = input.valueAsNumber;
  const valid = Number.isSafeInteger(threshold) && threshold >= 1;
  let spikes = 0;
  for (const bar of bars) {
    const spike = valid && Number(bar.dataset.count) >= threshold;
    bar.classList.toggle("alert", spike);
    if (spike) spikes++;
  }
  summary.classList.toggle("alert", !valid || spikes > 0);
  summary.textContent = !valid ? "Enter a positive whole number." :
    spikes ? `Spike alerts: ${spikes} · Highlighted minutes meet or exceed the threshold.` :
    "No minutes reached the alert threshold.";
}

function matchesBar(fields, bar) {
  if (!bar) return true;
  const [timestamp, severity, , source] = fields;
  if (severity !== "ERROR") return false;
  if (bar.dataset.minute) {
    // Pad single-digit components accepted by Python's timestamp parser.
    const parts = timestamp.split(/[-T:]/).slice(0, 5).map(part => part.padStart(2, "0"));
    return parts.join("-") === bar.dataset.minute.replace(/[T:]/g, "-");
  }
  const service = source.replace(/\[\d+\]$/, "") || source;
  return service === bar.dataset.service;
}

setupDashboard();
