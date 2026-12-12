# tracking-plan-diff

**Your tracking plan says one thing. Your code ships another.** tracking-plan-diff compares an analytics tracking plan with the tracking calls in your repository and lists what drifted: events shipped without a plan, planned events no code sends, names that forked (`signup_completed` vs `Signup Completed`), names that break your convention, and properties the plan never listed. It runs as a CLI, a CI gate and a Claude Skill.

```text
**4 of 5** planned events are sent by the code (80.0%). 7 tracking calls scanned.
- `Signup Completed` at src/signup.tsx:7 (did you mean `signup_completed`?)
- `checkout_started` at src/checkout.js:2: unplanned property `items`
```

## Why
Product analytics breaks quietly. Mixpanel's own guide calls every unplanned event technical debt in your data, and RudderStack describes how event definitions drift across teams without an enforced plan. Governance platforms (Avo, Segment Protocols, Amplitude Data) solve this if you adopt them: Avo through its generated tracking wrappers and a live-traffic Inspector, Segment's Typewriter by generating typed clients from a Segment plan. Many teams have neither, just a spreadsheet and raw `analytics.track("...")` calls. tracking-plan-diff is the free, offline check for that case: no account, no SDK change, no network.

## Install
```bash
pip install git+https://github.com/Shivjahagirdar/tracking-plan-diff   # or copy tracking_plan_diff.py (standard library only)
```
As a Claude Skill: copy `skill/tracking-plan-diff/` into `~/.claude/skills/`, then ask *"Does our app still match the tracking plan?"*

## Use
```bash
tracking-plan-diff tracking-plan.csv src/                       # Markdown report
tracking-plan-diff tracking-plan.json src/ --json               # JSON
tracking-plan-diff plan.csv src/ --convention snake             # enforce snake_case, title or camel
tracking-plan-diff plan.csv src/ --fail-on unplanned,near_duplicate   # exit 1 in CI
```
**Plan formats.** CSV with an `event` column and an optional `properties` column (values separated by `;` or `|`). This is close to what Amplitude Data, Mixpanel Lexicon, Avo and most spreadsheets export. Or JSON: `[{"event": "...", "properties": [...]}]`, `{"events": [...]}`, or `{"event_name": ["prop", ...]}`.

**What it scans.** `.js .jsx .ts .tsx .mjs .cjs .vue .svelte .py .rb .swift .kt .java .dart .go .php`. It skips `node_modules`, `dist`, `build`, `vendor` and `.venv`.

## How accurate it is
It matches literal event names in calls named `track`, `trackEvent`, `logEvent`, `capture`, `sendEvent` or `recordEvent` (any receiver: `analytics.`, `mixpanel.`, `posthog.`, `amplitude.` and others), plus `gtag('event', ...)`. It reads the top-level keys of an inline object literal, including JavaScript shorthand. It does **not** follow wrapper functions with other names, properties passed as a variable, or spreads. Calls whose event name is not a literal are listed as "dynamic, not checked" instead of guessed. "Unimplemented" means not found in the scanned folder; the event may be sent server-side from another repo. So far it has been tested on synthetic fixtures (20 tests), not on a production codebase.

## Demo
**Live:** https://shivjahagirdar.github.io/tracking-plan-diff/ (runs in your browser, nothing is uploaded).
`demo/index.html` runs the same rules in the browser, with no network. A parity test checks it against the CLI.

## Roadmap
- Wrapper names via `--call myTrack`
- Property type checks when the plan has types
- Read Segment Protocols, RudderStack and Avo JSON exports directly
- GitHub Action with PR comments

MIT © Shivani Jahagirdar
