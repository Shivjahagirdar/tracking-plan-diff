# Your Tracking Plan Is a Promise Your Code Stopped Keeping

*A PM's case for a five-minute analytics audit, plus a free tool that does it for you*

---

Most product teams have a tracking plan. It starts as a careful spreadsheet: one row per event, the properties it carries, why it exists. Six months later, the spreadsheet and the code describe two different products.

Nobody decides to let this happen. It happens one pull request at a time:

- An engineer adds a `checkout_complete` event for a quick experiment. It never makes it into the plan.
- A planned `report_exported` event is in the spec but nobody wires it up, so the feature adoption chart shows zero.
- Someone types `Signup Completed` while the plan says `signup_completed`. Your analytics tool now has two events, and your conversion funnel quietly splits in half.

Mixpanel's own implementation guide calls every unplanned event technical debt in your data. RudderStack describes the same thing as schema drift: event definitions wander when producers and consumers aren't held to one contract.

## The tools exist, if you adopt them

There are good governance platforms. Avo generates typed tracking functions from your plan and watches live traffic for mismatches. Segment's Typewriter generates typed clients from a Segment plan. Amplitude offers an agent that compares your plan with live data.

All of these work best when you commit to the platform. Many teams haven't. They have a CSV and a few hundred raw `analytics.track("...")` calls. For them, the check that would catch drift before a launch review doesn't exist.

## So I built a small one

**Tracking Plan Diff** takes two inputs: your tracking plan (CSV or JSON) and your code folder. It reads the code and never runs it, then reports five things, each with a file and line number:

1. **Unplanned events**: shipped without a plan entry, with a "did you mean" hint for likely typos.
2. **Unimplemented events**: in the plan, but no code in this folder sends them.
3. **Near-duplicate names**: one metric that forked into two.
4. **Naming rule breaks**: snake_case, Title Case or camelCase, whichever your team chose.
5. **Unplanned properties**: keys the code sends that the plan never listed.

It understands the common SDKs out of the box, including Segment, Amplitude, Mixpanel, PostHog, RudderStack and GA4's gtag, across JavaScript, TypeScript, Python, Swift, Kotlin and more. It needs no account and no SDK change, and it never touches the network. Add `--fail-on unplanned` and it becomes a CI gate.

## Three product decisions

**Don't guess.** When an event name is built at runtime, such as `track(name)`, the tool lists the call as *not checked* instead of pretending. An audit that hides its blind spots is worse than none.

**Say "not found here," not "never fires."** An event missing from your web repo might be sent from the backend. The report says exactly that.

**Deterministic core, AI on top.** The comparison is plain code, so the same repo gives the same answer every time. As a Claude Skill, Claude reads the report and explains it in plain language, for example "your signup funnel is split across two event names."

## Try it

```bash
pip install git+https://github.com/Shivjahagirdar/tracking-plan-diff
tracking-plan-diff tracking-plan.csv src/
```

There's also a browser demo that runs entirely on your machine. It's v0.1, tested so far on synthetic fixtures, and the README lists exactly what it doesn't do yet. If you own a tracking plan, run it and tell me your coverage number. I'd love to know how far real plans drift.
