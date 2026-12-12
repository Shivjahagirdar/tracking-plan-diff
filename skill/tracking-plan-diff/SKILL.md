---
name: tracking-plan-diff
description: Use when someone asks whether their analytics tracking matches their tracking plan, wants to find unplanned, missing, misnamed or duplicate events, is auditing product analytics instrumentation (Segment, Amplitude, Mixpanel, PostHog, GA4, RudderStack) before a launch or a metrics review, or wants a CI check that blocks tracking drift. Not for analysing the event data itself or designing a new tracking plan from scratch.
---

# Tracking Plan Diff

Compares a tracking plan (JSON or CSV) with the tracking calls in a codebase and reports what drifted. A deterministic script does the comparison; you explain it.

## Steps

1. Find the tracking plan (ask if none: a CSV export from Amplitude Data, Mixpanel Lexicon, Avo or a spreadsheet works; it needs an `event` column and optionally `properties`, separated by `;` or `|`) and the source folder.
2. Run, read-only, no network:
   ```bash
   python "${CLAUDE_SKILL_DIR}/scripts/tracking_plan_diff.py" PLAN CODE_DIR --json
   ```
   Add `--convention snake` (or `title`, `camel`) if the team has a naming rule.
3. Explain the findings in this order, with file:line:
   - **Unplanned events**: shipped without a plan entry. Use `did_you_mean` to spot typos and casing forks.
   - **Unimplemented events**: planned but no code sends them. They may be sent server-side from another repo, so say so.
   - **Near-duplicate names**: one metric split in two.
   - **Unplanned properties**: keys sent that the plan does not list.
   - **Dynamic calls**: event names built at runtime. These were not checked; list them for a manual look.
4. Offer next steps: plan entries to add, code to rename, or the CI gate:
   `python tracking_plan_diff.py plan.csv src --fail-on unplanned,near_duplicate`

## Example

User: "Does our web app still match the tracking plan?" → run on `tracking-plan.csv` and `web/src`, then report "4 of 5 planned events are sent (80%); `Signup Completed` in signup.tsx:7 forks `signup_completed`…"

## Accuracy

The script matches literal event names in common SDK calls (`track`, `trackEvent`, `logEvent`, `capture`, `sendEvent`, `recordEvent`, and `gtag('event', …)`) and top-level keys of an inline object literal. It does not follow wrappers with other names, variables passed as properties, or spreads. Treat "unimplemented" as "not found in this folder", not proof the event never fires. It has been tested only on synthetic fixtures so far.
