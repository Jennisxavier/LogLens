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

  function applyFilters() {
    const keyword = search.value.trim().toLowerCase();
    let count = 0;
    for (const record of records) {
      const visible = matches(record, level, keyword);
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

setupDashboard();
