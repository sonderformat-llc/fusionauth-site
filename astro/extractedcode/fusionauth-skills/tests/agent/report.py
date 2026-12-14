"""Summarizes trial records as Markdown: pass rates per case, a milestone funnel per skill, and each failed trial's reasons."""

import math
from collections import defaultdict

Z = 1.96  # 95% interval


def wilson(passed, total):
    if not total:
        return 0.0, 1.0
    rate = passed / total
    denominator = 1 + Z * Z / total
    center = (rate + Z * Z / (2 * total)) / denominator
    half = Z * math.sqrt(rate * (1 - rate) / total + Z * Z / (4 * total * total)) / denominator
    return max(0.0, center - half), min(1.0, center + half)


def pass_at_k(total, passed, k):
    # the chance that at least one of k trials passes (Chen et al. 2021)
    if total - passed < k:
        return 1.0
    return 1 - math.comb(total - passed, k) / math.comb(total, k)


def pass_hat_k(total, passed, k):
    # the chance that all k trials pass (Yao et al. 2024): what a user who runs the skill k times sees
    return math.comb(passed, k) / math.comb(total, k) if total >= k else 0.0


def summarize(records, specs):
    """records: trial records from run.py; specs: milestone specs by skill name."""
    by_case, by_skill = defaultdict(list), defaultdict(list)
    for record in records:
        by_case[record["case"]].append(record)
        by_skill[record["skill"]].append(record)
    k = min(3, min((len(trials) for trials in by_case.values()), default=0)) or 1

    lines = ["## Cases", "", f"| Case | Passed | Rate | 95% interval | pass^{k} | Cost |", "| --- | --- | --- | --- | --- | --- |"]
    for case, trials in sorted(by_case.items()):
        total, passed = len(trials), sum(trial["pass"] for trial in trials)
        low, high = wilson(passed, total)
        cost = sum(trial.get("cost_usd") or 0 for trial in trials)
        lines.append(f"| {case} | {passed} of {total} | {passed / total:.2f} | {low:.2f}–{high:.2f} | {pass_hat_k(total, passed, k):.2f} | ${cost:.2f} |")

    for skill, trials in sorted(by_skill.items()):
        # one column per case, because some cases are meant to stop early
        cases = sorted({trial["case"] for trial in trials})
        lines += ["", f"## Funnel: {skill}", "", "Trials that reached each milestone.", "",
                  "| Milestone | " + " | ".join(cases) + " |", "| --- |" + " --- |" * len(cases)]
        for milestone in specs[skill]["milestones"]:
            counts = [f"{sum(milestone['id'] in t['reached'] for t in by_case[case])}/{len(by_case[case])}" for case in cases]
            lines.append(f"| {milestone['id']} {milestone['label']} | " + " | ".join(counts) + " |")

    failed = [record for record in records if not record["pass"]]
    lines += ["", "## Failed trials", ""]
    # a multi-line command in a reason would break the list
    lines += [f"- {record['case']}, trial {record['trial']}: {' '.join('; '.join(record['reasons']).split())}" for record in failed] or ["None."]
    total_cost = sum(record.get("cost_usd") or 0 for record in records)
    lines += ["", f"{len(records)} trials, ${total_cost:.2f}."]
    return "\n".join(lines) + "\n"
