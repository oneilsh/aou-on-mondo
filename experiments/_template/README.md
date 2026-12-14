---
status: pending
created: {date}
---

# Experiment {date} — {slug}

## Intent
<one short paragraph: the question this run answers, and what each outcome would mean>

## Run
On the workbench:

```bash
cd ~/repos/aou-on-mondo && git fetch origin <branch> && git checkout <branch> && git pull --ff-only && make aou-run SLUG={slug}
```

The scrubbed record is `$RUNS_ROOT/{date}-{slug}/summary.md`.

## Run log
<dated entries: launches, failures and their fixes, with commits>

## Results
<aggregate figures only (counts of codes and terms; patient figures under the egress floor)>

## Interpretation
<what you concluded>
