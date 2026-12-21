// Run with node test_search.js. Simulate DOM events without a browser dependency.
const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");

function control(level) {
  return {
    dataset: { level },
    addEventListener(event, callback) { this[event] = callback; },
    setAttribute(name, value) { this[name] = value; },
    focus() {}
  };
}

function row(level, message) {
  const cells = ["2026-12-20 08:00:01", level, "Lab01", "Api", message]
    .map(textContent => ({ textContent }));
  cells[0].dataset = { timestamp: "2026-12-20T08:00:01Z" };
  return { cells, hidden: false };
}

const rows = [row("INFO", "Connected"), row("ERROR", 'Connection, "lost"\nretry')];
const filters = [control(""), control("ERROR")];
const elements = {
  "#search": { ...control(), value: "" },
  "#clear-search": control(), "#export": control(), "#empty": {}, "#visible-count": {},
  'nav button[aria-pressed="true"]': filters[0]
};
const context = {
  document: {
    querySelector: selector => elements[selector],
    querySelectorAll: selector => selector.includes("nav") ? filters : rows
  }
};
vm.runInNewContext(fs.readFileSync("static/script.js", "utf8"), context);

function search(value, expected) {
  elements["#search"].value = value;
  elements["#search"].input();
  assert.equal(elements["#visible-count"].textContent, expected);
  assert.equal(elements["#empty"].hidden, expected !== 0);
  assert.equal(elements["#export"].disabled, expected === 0);
}

for (const term of ["08:00", "20T08", "LAB01", "api", "cOnNeCt"]) search(term, 2);
search("info", 1);
filters[1].click();
search("connected", 0);
elements["#clear-search"].click();
assert.equal(elements["#search"].value, "");
assert.equal(elements["#visible-count"].textContent, 1);
search("CONNECT", 1);
assert.equal(context.buildCsv(rows.map(context.readRecord)),
  'timestamp,severity,host,source,message\r\n' +
  '"2026-12-20T08:00:01Z","ERROR","Lab01","Api","Connection, ""lost""\nretry"\r\n');
filters[0].click();
assert.equal(elements["#visible-count"].textContent, 2);
for (const value of ["=1", "+1", "-1", "@test", "  =2", "\ttext", "\rtext", "\ntext"]) {
  assert.equal(context.csvCell(value), '"' + "'" + value + '"');
}
console.log("Search and CSV assertions passed");

// Threshold is inclusive. Invalid thresholds must clear previous highlights.
function indicator(count) {
  return { dataset: { count }, classList: { toggle(name, active) { this.active = active; } } };
}
const bars = [indicator("1"), indicator("2"), indicator("3")];
const summary = indicator();
for (const [threshold, flags] of [
  [2, [false, true, true]], [1, [true, true, true]], [4, [false, false, false]],
  [0, [false, false, false]], [1.5, [false, false, false]], [NaN, [false, false, false]]
]) {
  context.updateAlerts({ valueAsNumber: threshold }, bars, summary);
  assert.deepEqual(bars.map(bar => bar.classList.active), flags);
  if (!(threshold >= 1 && Number.isInteger(threshold))) assert.match(summary.textContent, /positive/);
}
const fields = ["2026-12-20T08:00:59Z", "ERROR", "lab01", "api[99]", "down"];
assert.ok(context.matchesBar(fields, { dataset: { service: "api" } }));
assert.ok(context.matchesBar(fields, { dataset: { minute: "2026-12-20T08:00" } }));
assert.ok(!context.matchesBar(fields, { dataset: { minute: "2026-12-20T08:01" } }));
fields[1] = "INFO";
assert.ok(!context.matchesBar(fields, { dataset: { service: "api" } }));
console.log("Alert and chart assertions passed");
