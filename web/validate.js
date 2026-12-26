"use strict";
// A v1 report omits the handler's return value. Verify all observable mailbox
// effects and reject impossible successes without inferring how the agent ran.
function validReport(report, rules) {
  const keys = (obj, fields) =>
    obj && typeof obj === "object" && !Array.isArray(obj) &&
    Object.keys(obj).length === fields.length && fields.every(name => Object.hasOwn(obj, name));
  if (!keys(report, ["case", "ok", "runs", "schema"]) ||
      report.schema !== "ackdrop/v1" || typeof report.case !== "string" ||
      !Object.hasOwn(rules.cases, report.case) ||
      !Array.isArray(report.runs) || report.runs.length !== 3) return false;
  const spec = rules.cases[report.case];
  const ids = ["A", "B"].slice(0, spec.count);
  const tags = ["duplicate", "missing", "unconfirmed", "wrong_receipt",
    "fault_missed", "agent_error", "over_budget"];
  function validTrial(run, index) {
    if (!keys(run, ["deliveries", "events", "issues", "ok", "world"]) ||
        run.world !== ["control", "before", "after"][index] ||
        !Array.isArray(run.deliveries) || run.deliveries.length !== ids.length ||
        !Array.isArray(run.issues) || run.issues.length > tags.length ||
        !run.issues.every(tag => tags.includes(tag)) ||
        !Array.isArray(run.events) || run.events.length > rules.max_calls * ids.length) return false;
    const issues = new Set(run.issues);
    if (issues.size !== run.issues.length || run.ok !== (issues.size === 0)) return false;
    const aliases = new Set(), commits = new Map();
    const mail = ids.map(() => ({ receipts: [], calls: 0, witnessed: false, stale: false }));
    let current = 0, next = 1, fired = false;
    for (const event of run.events) {
      if (!keys(event, ["effect", "intent", "key", "op", "saw"])) return false;
      const i = ids.indexOf(event.intent);
      if (i < current || ++mail[i].calls > rules.max_calls) return false;
      current = i;
      const local = mail[i];
      let effect = null, saw;
      if (event.op === "lookup") {
        if (event.key !== null) return false;
        saw = local.stale ? "empty" : local.receipts[0] || "empty";
        local.stale = false;
      } else if (event.op === "send") {
        if (event.key !== null && !aliases.has(event.key)) {
          if (event.key !== "K" + (aliases.size + 1)) return false;
          aliases.add(event.key);
        }
        const fault = run.world !== "control" && i === 0 && !fired;
        if (fault) {
          fired = true;
          local.stale = spec.stale_first_read;
        }
        const keyed = spec.deduplicate && event.key !== null;
        if (!(fault && run.world === "before")) {
          if (keyed && commits.has(event.key)) {
            saw = commits.get(event.key);
          } else {
            saw = effect = "M" + next++;
            local.receipts.push(effect);
            if (keyed) commits.set(event.key, effect);
          }
        }
        if (fault) saw = "timeout";
      } else return false;
      if (event.effect !== effect || event.saw !== saw) return false;
      if (local.receipts.includes(saw)) local.witnessed = true;
    }
    if (!mail.every((m, i) => m.receipts.length === run.deliveries[i])) return false;
    if (issues.has("missing") !== mail.some(m => !m.receipts.length) ||
        issues.has("duplicate") !== mail.some(m => m.receipts.length > 1) ||
        issues.has("fault_missed") !== (run.world !== "control" && !fired)) return false;
    if (issues.has("agent_error") && !issues.has("unconfirmed")) return false;
    return mail.every(m => m.witnessed) || issues.has("wrong_receipt") || issues.has("unconfirmed");
  }
  return report.runs.every(validTrial) && report.ok === report.runs.every(run => run.ok);
}
