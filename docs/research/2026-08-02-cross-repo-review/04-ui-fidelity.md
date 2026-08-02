# UI fidelity and non-sticking preferences — diagnosis and recommended approach
**Date:** 2026-08-02 · **Scope:** 31 UI-churn commits in ROAR (6wk), the #411/#412 workbench redesign, the jackal UI enforcement surface, `.claude` skills and rules

---

## 1. The diagnosis, in one sentence

The mockup was decomposed into **prose paraphrases** inside phase files, which
severed the live reference — and the verification gate checked *text-described
behaviours* rather than rendered appearance against the source. So every tab
passed its own gate while collectively violating conventions that no single tab's
gate was responsible for.

**Chunk size is not the primary cause.** More on that below, because it's the
hypothesis worth retiring before it costs you a re-architecture.

---

## 2. Why smaller chunks wouldn't have saved it

Your hypothesis — decompose into smaller slices for the Sonnet implementor — is
the natural inference, and the evidence doesn't support it. Three findings, all
verified:

**The implementors did what they were told.** The section-header divergence traces
directly to *different instructions in different phase files*: #415 and #416 told
implementors to use `SectionHeader` in `eyebrow` mode for in-tab sections, while
the #414 Discovery pilot had used `title` mode. Both implementors complied
faithfully. `92cddb61`'s own commit message says it plainly: "Discovery named its
in-tab sections with `title` (16px charcoal subhead) while Design intent and Roles
used eyebrow-only headers (uppercase 12px micro-label), so one module shipped two
competing heading systems." Smaller slices of a wrong instruction produce the same
wrong result, just in more commits.

**The reference was never in the room.** Of **23 phase files** across the four
per-tab impl-plans (#415, #416, #417, #418), **zero** contain a path to
`docs/design-plans/assets/workbench-ideal/index.html` or to any screenshot. Every
citation is prose: "the mockup's `.seclbl` divider", "mockup's document rhythm",
"mockup `.org-snapshot`". This matters mechanically, because the implementor's
per-slice visual gate compares against a reference image *only "if the phase file
links one"* — and none did. The gate silently degraded to "eyeball your own
output," which is the one comparison that cannot detect a systematic
misinterpretation.

**The ACs were structural, so passing was uninformative.** The per-tab acceptance
criteria read "renders as a Card", "testid present", "gate green", "no raw hex".
`jackal-ui-verify` navigates the live app and checks AC *text* against what it
sees. An implementation using eyebrow-only mode in a tab that wanted title mode
satisfies "SectionHeader eyebrow framing renders above the section content"
perfectly. **The gate accepted structural conformance as a proxy for visual
fidelity** — and that substitution is the whole failure.

Smaller chunks would have multiplied the number of independent interpretations of
a severed reference. Plausibly *worse*, not better.

---

## 3. Why the dedicated fidelity pass also failed

Because it was an eyeball audit with no instrument. `27efd4b0` (#483) and
`d7e7e19a` (#649) each touched ~15–16 files and each found the divergences the
agent *happened to notice*. The section-header inconsistency survived **both**
dedicated fidelity passes and needed a third commit (`92cddb61`, 16 files across
3 tabs) to unify one visual concept.

Verified: no comparison instrument exists anywhere. Zero `toHaveScreenshot()` or
`toMatchSnapshot` across all 11 e2e specs; no Percy, Chromatic, or Backstop; no
visual snapshot config in `playwright.config.ts`. The `.playwright-mcp/*.png`
files are per-session evidence artifacts, not comparators.

One more thing worth knowing: the fidelity spec that *was* produced
(`docs/design-plans/workbench-chrome-fidelity-spec.md`) cites its reference as
`/Users/jgreaney/Downloads/IT Operating Model Workbench (standalone).html` — an
absolute path outside the repo, on one machine. The committed mockup at
`docs/design-plans/assets/workbench-ideal/index.html` is the durable copy; the
spec points at a local file no agent or teammate can resolve.

---

## 4. The contributing cause you'd otherwise miss: the mockup's vocabulary doesn't map

The mockup is a single self-contained 400-line / 523KB page containing all six
tabs. It defines its own working token layer of 14 terse aliases:

```
--ink:#2b2624  --wine:#370022  --ash:#f7f6f4  --bone:#ebe9e4  --rule:#d4d0cb
--muted:#5c5652  --car:#5d013a  --nav:#1a8a72  --neg:#d62440  --hh:60px
```

The **hex values match** `packages/shared/ui/styles/tokens.css` (mockup `--car:
#5d013a` = app `--color-aubergine-700: #5D013A`), but **every name differs**, and
the mockup carries ~350 abbreviated context-specific class names (`.seclbl`,
`.wfp-track`, `.dcat-*`, `.oc-*`) with no counterpart in the app's component
model. There is no `.section-header`, no `.card`, no `.eyebrow`.

So every implementor performed a silent, unverified mental translation from
mockup CSS to app tokens. That translation is exactly where a systematic
misreading enters and never gets caught. **The mockup was a prototype, not a
design system** — and nothing converted it into one before decomposition.

Compounding it: the shared primitives weren't a coherent system at decomposition
time. `3332cc76` (2026-07-21) shipped Card / SectionHeader / StatusPill /
SegmentedControl from the Discovery pilot; `0fc798b5` added StatTile and
ProgressBar *from a per-tab branch the same day*; and five more
(DisclosureArrow, EditableText, InfoDisclosure, RemoveButton) arrived
2026-07-26 — five days after the per-tab plans were frozen.

---

## 5. The repeating preferences, counted

Direct evidence of what isn't sticking. These are the candidates for codification.

| Preference | Commits | Span | Verdict |
|---|---|---|---|
| "Match the reference mockup" | 8 (#473, #483, #547, #619, #635, #649, #716, #766) | 8 days | Rework loop |
| Section-header style | 3 (`48595fff`, `67655929`, `92cddb61`) | 9 days | Rework — 16 files to unify |
| Data-readiness checklist styling | 2 (`b11389c7` → `040659c6`) | **same day** | Built, then rebuilt to mockup |
| Workspace rail content/density | 4 (#557, #626, #634, #749) | 3 days | Mixed |
| WCAG AA contrast / dark mode | 3 (`bc431725`, `fd2375c1`, `5ee02aed`) | 3 days | Rework — 3 defect classes in 48h |
| Copy tone ("de-opex") | 3 (#380, #770, #783) | 10 days | Two same-day commits, uncoordinated |

The dark-mode cluster is instructive: token discipline is *good* (a grep for raw
hex across workbench `.tsx`/`.css` returns **0 matches**), yet three contrast
defects still shipped. The failures were **semantic** — `--color-white` used where
`--color-surface` was meant, and tokens lacking a dark override. So a
"no raw hex" rule was necessary but nowhere near sufficient; the gap is
*which token means what*.

---

## 6. What already exists — do not rebuild these

- **`jackal-ui-verify`** — runs `$E2E_CMD`, Playwright-navigates each UI-facing
  AC, screenshots, smoke-tests console errors. Mechanical PASS/FAIL. Auto-fires
  at finish when UI files were touched (`execute/SKILL.md:507`).
- **Per-slice visual gate** (`implementor.md:135-159`) — fires on
  `.tsx/.jsx/.vue/.css/.scss`, renders and eyeballs, compares to a reference
  *if the phase file links one*.
- **Tokens are genuinely wired.** `packages/shared/ui/styles/tokens.css` states
  "Source: Huron Design System (colors_and_type.css)"; `main.tsx` imports it
  globally with self-hosted Fontsource brand fonts. The design system is
  **integrated, not adjacent** — that's a real asset.
- **`noColorLiterals` source-text test pattern** — proven in
  `feedback/noColorLiterals.test.ts` (28 files) and 4 component tests. Catches
  SVG fills that axe and eslint both miss. Per-component opt-in today.
- **`docs/standards/module-chrome.md`** — the two-header invariant, pinning,
  `--chrome-height`, z-index. Says "Tokens only. Zero raw hex."
- **`apps/web/CLAUDE.md:107-119`** — the both-themes verification invariant.
- **Skills that exist but aren't reachable at authoring time:**
  `.claude/skills/huron-branding/`, `.claude/skills/wcag-accessibility/`,
  `.claude/Huron Design System/`.

---

## 7. The gaps, and where each rule belongs

The insertion points, ordered by leverage per unit of effort.

### Tier 1 — do these first

**(a) A reference-link requirement at decomposition. `jackal-design-plan` /
`jackal-impl-plan` (supervisor), enforced in `design/SKILL.md`.**
This is the fix for the actual failure. Any phase file touching UI must carry a
resolvable, repo-relative path to a reference artifact — mockup file, or better, a
cropped PNG of the relevant region. Make the per-slice visual gate **fail closed**
when a UI phase has no reference, rather than silently degrading to self-eyeballing.
That single change converts the existing gate from decorative to load-bearing, and
it costs a schema field plus a check.

**(b) Extract the design system BEFORE decomposition — a new pipeline step.**
The lesson is that a prototype must become a vocabulary before it becomes issues.
One pass over the mockup that produces: a token crosswalk (mockup alias → app
token), an inventory of every distinct visual concept with the *single* canonical
component and mode for each (this is precisely where `SectionHeader` title-vs-
eyebrow would have been settled once), and the list of primitives that must exist
before any tab starts. Commit it next to the mockup. Then decompose.

This is the same "fix at the seam, not the callsite" pattern from the last review:
resolve the cross-cutting decision once, centrally, or pay for it in every slice.

**(c) Visual ACs, distinct from functional ACs.** A UI phase should carry at least
one AC of the form "matches `assets/workbench-ideal/#roles-panel` at the section-
header and spacing level," verified against the image — not "testid present."
Structural conformance passing as visual fidelity is the mechanism that let all
four tabs go green while looking wrong.

### Tier 2 — mechanical, cheap, durable

**(d) `roar/docs/standards/frontend-style.md`.** You have `python-style.md` and
no frontend equivalent; `module-chrome.md` covers one structural invariant. This
is where "which token means what" lives — semantic token roles (`--color-white` vs
`--color-surface`, the exact bug that shipped three times), the type scale, the
canonical section-header modes, spacing rhythm, the both-themes obligation, and
the no-literal rule. Reference it from `apps/web/CLAUDE.md`.

**(e) Centralize `noColorLiterals` + add `eslint-plugin-jsx-a11y`.** Promote the
proven per-component test to one glob-walking test over `apps/web/src/**/*.{tsx,
module.css}` (the pattern already works — just widen it). `jsx-a11y` is absent
from `eslint.config.js` today; `@storybook/addon-a11y` only runs when a human
opens the panel. Neither is a gate.

**(f) Route to the skills that already exist.**
`jackal-house-style/skills/programming-in-react/SKILL.md` has **zero visual
content**, and it's the skill every React implementor reaches via
`coding-effectively`. Two routing lines — "for brand tokens invoke
`huron-branding`; for a11y invoke `wcag-accessibility`" — makes two mature skills
reachable at the exact moment they're needed. Cheapest item on this list.

**(g) `.claude/rules/typescript/ui.md`.** The category exists with five sibling
files and no UI entry. Good home for the session-level floor: tokens only, WCAG AA
is the floor, verify both themes.

### Tier 3 — real value, real cost

**(h) One visual regression instrument.** Playwright `toHaveScreenshot()` on a
handful of high-traffic surfaces would have caught the section-header divergence
mechanically. Start with 5–6 shots, not the whole app, or maintenance eats it.

**(i) A `PostToolUse` hook on `.tsx`/`.module.css` writes.** Precedent exists —
`ed3d-hook-security-hardening` uses `PostToolUse` on `Write|Edit`. Point-of-write
feedback on color literals and forbidden token names. Lower priority than (a)–(c)
because it catches text patterns, not misinterpretation.

**(j) No UI/design ADR exists.** None of the 25 ADRs match ui/design/theme/a11y.
Worth one: "reference-linked visual ACs are mandatory for UI phases," so the
decision survives as canon rather than as a skill edit.

---

## 8. Sequencing

If you do one thing: **(a)** — make missing references fail the gate.
If you do three: **(a) + (b) + (c)** — they're the actual causal chain, and
together they're a week of work at most.
Then **(f)** and **(d)** as background hygiene, and **(h)** once the vocabulary is
stable enough that snapshots aren't churning.

---

## Sources
- `roar/docs/design-plans/assets/workbench-ideal/index.html`; `roar/docs/design-plans/workbench-chrome-fidelity-spec.md`
- `roar/docs/impl-plans/2026-07-21-{415,416,417,418}-workbench-*-redesign/` (23 phase files)
- Commits `12323afa`, `3332cc76`, `0fc798b5`, `d75edb41`, `92cddb61`, `27efd4b0`, `d7e7e19a`, `b11389c7`, `040659c6`, `bc431725`, `fd2375c1`, `5ee02aed`
- `roar/packages/shared/ui/styles/tokens.css`; `roar/apps/web/{eslint.config.js,CLAUDE.md,playwright.config.ts,e2e/}`; `roar/docs/standards/module-chrome.md`
- `jackal-plugins/plugins/jackal-supervisor/skills/jackal-ui-verify/SKILL.md`; `jackal-plugins/plugins/jackal-plan-and-execute/agents/implementor.md:135-159`; `skills/execute/SKILL.md:507`
- `.claude/skills/{huron-branding,wcag-accessibility}/SKILL.md`; `.claude/Huron Design System/`; `.claude/rules/typescript/`
