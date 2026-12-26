"""Evidence report and ROI model for Canon for Enterprise.

The report is built only from the governance ledger (rules, waivers, events, evidence) so an
auditor can recompute every number. The ROI section is a model: its measured inputs come from
Canon's own runs, and every assumption is printed next to the result.
"""
from __future__ import annotations

import json

# Measured in Canon's live run with Claude on hosted Meko (Nov 29, 2026; docs/live/canon-live-claude-2026-11-29.log):
# 6 tickets, human corrections 6 → 1, rework cycles 6 → 2.
MEASURED = {"tickets": 6, "corrections_without": 6, "corrections_with": 1, "rework_without": 6, "rework_with": 2}
ASSUMPTIONS = {"developers": 200, "agent_tickets_per_dev_per_week": 5, "minutes_per_correction": 10,
               "minutes_per_rework_cycle": 15, "loaded_cost_per_hour_usd": 100, "working_weeks": 46,
               "canon_price_per_dev_per_month_usd": 19, "meko_cost_per_month_usd": 4096}  # Meko Pro list price, 2026-12


def roi(a: dict | None = None, measured: dict | None = None) -> dict:
    a, m = {**ASSUMPTIONS, **(a or {})}, {**MEASURED, **(measured or {})}
    per_ticket_min = ((m["corrections_without"] - m["corrections_with"]) * a["minutes_per_correction"] +
                      (m["rework_without"] - m["rework_with"]) * a["minutes_per_rework_cycle"]) / m["tickets"]
    tickets = a["developers"] * a["agent_tickets_per_dev_per_week"] * a["working_weeks"]
    hours = tickets * per_ticket_min / 60
    value = hours * a["loaded_cost_per_hour_usd"]
    cost = (a["developers"] * a["canon_price_per_dev_per_month_usd"] + a["meko_cost_per_month_usd"]) * 12
    out = {"minutes_saved_per_ticket": round(per_ticket_min, 1), "tickets_per_year": tickets, "hours_saved_per_year": round(hours),
           "value_usd": round(value), "cost_usd": cost, "roi_multiple": round(value / cost, 1) if cost else None}
    # sensitivity: what if real teams see only a quarter of the measured effect?
    out["value_at_25pct_effect_usd"] = round(value * 0.25)
    out["roi_multiple_at_25pct"] = round(value * 0.25 / cost, 1) if cost else None
    return out


def _table(cols: list[str], rows: list[list]) -> list[str]:
    return ["| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)] + ["| " + " | ".join(str(c) for c in r) + " |" for r in rows]


def evidence_report(app) -> tuple[str, dict]:
    gov = app.gov
    led, ev, events = gov.ledger(), gov.evidence(), gov.events()
    waivers = gov.db.query("SELECT * FROM waivers ORDER BY created_at")
    decisions = [r for r in led if r["kind"] == "decision" and r["status"] in ("approved", "proposed", "rejected")]
    quarantined = [r for r in led if r["status"] == "quarantined"]
    denied = [e for e in events if "DENIED" in e["action"]]
    checked: dict[str, dict] = {}
    for e in ev:
        for rid in json.loads(e["rules"]):
            checked.setdefault(rid, {"reviews": 0})["reviews"] += 1
    r = roi(app.org.get("roi"))
    summary = {"org": app.org["name"], "ledger": app.ledger_store, "reviews": len(ev),
               "reviews_with_ruleset": sum(1 for e in ev if e["ruleset"]), "decisions": len([d for d in decisions if d["status"] == "approved"]),
               "quarantined": len(quarantined), "waivers": len(waivers), "denied_actions": len(denied),
               "blocked": sum(1 for e in ev if e["verdict"] == "blocked"), "roi": r}
    md = [f"# Canon evidence report · {app.org['name']}", "",
          f"Generated {gov.today} from the governance ledger ({app.ledger_store}). Every number below can be recomputed from it.", "",
          "## Summary", "",
          f"- Reviews: {len(ev)}, of which {summary['reviews_with_ruleset']} with a recorded rule-set version and {summary['blocked']} blocked",
          f"- Decisions in force, each with a named approver: {summary['decisions']}; quarantined memories: {len(quarantined)}",
          f"- Waivers: {len(waivers)}; actions refused by ownership rules: {len(denied)}", "",
          "## Decisions", ""]
    md += _table(["id", "rule", "layer", "status", "proposed by", "decided by", "date", "Meko memory", "sha-256"],
                 [[d["id"], d["title"], d["level"], d["status"], d["proposed_by"] or "", d["decided_by"] or "", d["decided_at"] or d["proposed_at"] or "",
                   f"{d['datapack']}/{(d['memory_id'] or '')[:8]}" if d["memory_id"] else "", (d["sha"] or "")[:12]] for d in decisions])
    md += ["", "## Quarantined memories", ""]
    md += _table(["id", "datapack", "written by", "reason"], [[q["id"], q["datapack"], q["proposed_by"], q["reason"]] for q in quarantined]) \
        if quarantined else ["None."]
    md += ["", "## Waivers", ""]
    md += _table(["id", "rule", "repo", "path", "approved by", "from", "expires", "reason"],
                 [[w["id"], w["rule"], w["repo"], w["path"], w["approved_by"], w["created_at"], w["expires"], w["reason"]] for w in waivers]) \
        if waivers else ["None."]
    md += ["", "## Reviews (evidence)", ""]
    md += _table(["date", "repo", "change", "rule set", "verdict", "blocking", "waived", "advisory", "reviewer"],
                 [[e["at"], e["repo"], e["change"], e["ruleset"], e["verdict"], e["blocking"], e["waived"], e["advisory"], e["reviewer"]] for e in ev])
    md += ["", "## Refused actions", ""]
    md += _table(["date", "who", "action", "subject", "detail"], [[e["at"], e["actor"], e["action"], e["subject"], e["detail"]] for e in denied]) \
        if denied else ["None."]
    md += ["", "## Control mapping (suggested; confirm with your auditor)", ""]
    rules = {x["id"]: x for x in led if x["status"] == "approved"}
    md += _table(["rule", "title", "layer", "enforcement", "reviews that checked it", "controls"],
                 [[rid, x["title"], x["level"], x["enforcement"], checked.get(rid, {}).get("reviews", 0), "; ".join(gov.controls(rid))]
                  for rid, x in sorted(rules.items())])
    a = {**ASSUMPTIONS, **(app.org.get("roi") or {})}
    md += ["", "## ROI model", "",
           f"Measured (Canon live run with Claude on hosted Meko, {MEASURED['tickets']} tickets): human corrections "
           f"{MEASURED['corrections_without']} → {MEASURED['corrections_with']}, rework cycles {MEASURED['rework_without']} → {MEASURED['rework_with']}.",
           "Assumptions: " + ", ".join(f"{k.replace('_', ' ')} = {v}" for k, v in a.items()) + ".", "",
           f"- Time saved per agent ticket: **{r['minutes_saved_per_ticket']} min**",
           f"- {r['tickets_per_year']:,} agent tickets a year → **{r['hours_saved_per_year']:,} engineer hours**, worth **${r['value_usd']:,}**",
           f"- Canon at ${a['canon_price_per_dev_per_month_usd']}/developer/month plus Meko at ${a['meko_cost_per_month_usd']:,}/month: "
           f"${r['cost_usd']:,} a year → **{r['roi_multiple']}×**",
           f"- If real teams see a quarter of the measured effect: ${r['value_at_25pct_effect_usd']:,} → {r['roi_multiple_at_25pct']}×",
           "", "The measured effect comes from 6 synthetic tickets; treat the model as a way to size a pilot, not as a forecast."]
    return "\n".join(md) + "\n", {"summary": summary, "evidence": ev, "decisions": decisions, "waivers": waivers}
