# PRD: tracking-plan-diff v0.1

**Thesis.** Teams that run product analytics without a paid governance platform have no free, static way to check that their code still matches their tracking plan. A deterministic diff that runs in CI closes that gap.

**Evidence.** Mixpanel: unplanned events are technical debt and drive schema drift (docs.mixpanel.com/guides/guides-by-workflow/embed-data). RudderStack: definitions drift across teams without an enforced plan (rudderstack.com/learn/data-strategy/tracking-plans-as-code). Digital Applied: taxonomies rot through naming drift, and a plan is worthless without a CI gate (digitalapplied.com/blog/product-analytics-event-taxonomy-tracking-plan-2026). Amplitude ships a gap-analysis agent tied to its platform (amplitude.com/agent-library/tracking-plan-gap-analysis).

**Competitors.** Avo (adopt its Codegen wrappers; Inspector checks live traffic). Segment Typewriter (generates typed clients from a Segment plan). Amplitude's agent (Amplitude-only, compares against live data). Gap: none audits raw tracking calls in a repo against a plain CSV or JSON plan, offline and free.

**Users and jobs.** A PM who owns the tracking plan: "before launch, are all planned events implemented?" An analytics engineer: "stop new unplanned events in CI." A data analyst: "why does this metric have two names?"

**Goals.** Five checks (unplanned, unimplemented, near-duplicate, naming, unplanned property), file:line for each finding, a CI exit code, a Claude Skill. **Non-goals.** Live event validation, type checks, editing code.

**Acceptance criteria.**
1. Reads CSV and JSON plans in three JSON shapes; a CSV without an event column is a clear error.
2. Finds literal calls across JS/TS/Python and other common languages, and in gtag.
3. Reports each check correctly on the fixtures.
4. Lists dynamic event names as not checked, and never guesses them.
5. `--fail-on` exits 1 only for the chosen checks; bad input exits 2.
6. The demo gives the same summary as the CLI.
7. No network, no writes, standard library only.

**Architecture.** One stdlib module: regex call scanner → literal-object key extractor → set comparison and edit-distance matching. ADR-1: regex instead of language parsers, so it runs with zero dependencies across 16 languages, and the limits are documented. ADR-2: deterministic code, with Claude explaining the findings. ADR-3: a JavaScript port for the demo, kept honest by a parity test.

**Threat model.** It reads untrusted repository text. It never executes it, imports it or makes network calls; output is text and JSON only. File paths come only from the user.

**Status.** Built as an owner override: engine v1.1 risk-adjusted score 50.9, below the 60 build bar (Dec 11, 2026).
