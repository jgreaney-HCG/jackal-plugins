# Draft 03 — `roar/docs/standards/frontend-style.md`
**Target path:** `roar/docs/standards/frontend-style.md` · sits alongside `python-style.md` (767 lines) and `module-chrome.md`

You have `python-style.md` and no frontend equivalent. `module-chrome.md` covers one
structural invariant (the two-header rule, pinning, `--chrome-height`, z-index) and
explicitly says "Tokens only. Zero raw hex" — but nothing states *which* token means
what, and that ambiguity is what shipped three dark-mode contrast defects in 48
hours while raw-hex discipline was already perfect (0 literals in workbench
components).

Items marked **DECIDE:** need your call — I can infer the intent from commits but
shouldn't invent canon.

---

```markdown
# Frontend style

> Companion to [python-style.md](./python-style.md) for `apps/web/` and
> `packages/shared/ui/`. Structural chrome rules live in
> [module-chrome.md](./module-chrome.md) and are not repeated here.

## Why this exists

Between 2026-06-25 and 2026-07-30 the workbench absorbed 31 UI-churn commits.
Three clusters were pure rework, and each traces to a convention that was real but
unwritten:

- **Section headers** were restyled three times over nine days; `92cddb61` needed
  16 files across 3 tabs to unify one concept, because Discovery used
  `SectionHeader` `title` mode for in-tab sections while Design-intent and Roles
  used `eyebrow` mode. Both followed their phase files.
- **Dark-mode contrast** produced three separate defects within 48 hours of dark
  mode landing (`bc431725`, `fd2375c1`, `5ee02aed`) — none from raw hex, all from
  the *wrong semantic token* (`--color-white` where `--color-surface` was meant) or
  a token with no dark override.
- **Copy tone** ("de-opex") was scrubbed in two uncoordinated same-day commits.

The lesson: "no raw hex" is necessary and nowhere near sufficient. What was missing
is *which token, and which mode, for which purpose.*

## 1. Tokens

**Single source.** `packages/shared/ui/styles/tokens.css` mirrors the Huron Design
System (`colors_and_type.css`) as CSS custom properties. It is the only place hex
values may appear. Consume tokens via `@roar/ui`; never re-declare a palette value
in a module.

**Never a raw literal in a component.** No hex, `rgb()`, `hsl()`, or named CSS
colors in `.tsx` or `.module.css`. This includes **SVG `fill` and `stroke`** — the
failure mode documented in `apps/web/CLAUDE.md` (lines 107–118), which passes both
axe and eslint and still ships illegible in dark mode. The `noColorLiterals`
source-text test pattern (`apps/web/src/feedback/noColorLiterals.test.ts`, 28 files;
`UnitSpendDensityChart.test.tsx`) is the enforcement mechanism.

**Semantic over palette.** Reach for the role token, not the swatch:

| Purpose | Use | Not |
|---|---|---|
| Page background | `--color-page-bg` | `--color-ecru-50` |
| Card/panel surface | `--color-surface` | `--color-white` |
| Body text | `--color-ink` | `--color-gray-900` |
| Secondary text | `--color-muted` | `--color-gray-500` |
| Rules/dividers | `--color-rule` | any gray |

`--color-white` is a *palette* value meaning literal white in both themes. Using it
for a surface is the `fd2375c1` bug: the FileDrop dropzone rendered white-on-white
in dark mode. **If a value should invert with the theme, it must be a semantic
token with a `[data-theme='dark']` override.**

**Adding a token** requires: a semantic name, an entry in the `:root` palette block,
a `[data-theme='dark']` override, and a verified AA contrast pair. A token without a
dark override is an incomplete token. (`bc431725` records `--color-gray-500` at
`#9E9995` = 2.82:1 on white — a shipped AA failure.)

## 2. Themes

Both themes are first-class. **Verify every UI change in both, in a real browser** —
not Storybook alone (`apps/web/CLAUDE.md:107-119`; the sign-in gate dark-mode
failure is the cautionary case).

WCAG **AA is the floor**: 4.5:1 body text, 3:1 large text and meaningful UI
boundaries. See `.claude/skills/wcag-accessibility` for method.

## 3. Typography

**DECIDE:** the canonical scale. From the mockup's working layer and current
components I read roughly: display / H1 / section-title 16px charcoal /
eyebrow 12px uppercase micro-label / body / caption. State the real set, with the
token or class for each, and the rule that components compose from the scale rather
than setting `font-size` ad hoc.

Brand fonts (Bricolage Grotesque, Roboto) are **self-hosted via Fontsource**. Never
a CDN `@import` — `scripts/check_no_external_assets.py` fails the build, and #515
records the incident where `fonts.googleapis.com` degraded the entire SPA rather
than one module.

## 4. Section headers and shared primitives — the canonical modes

This section exists because its absence cost 16 files in one reconciliation commit.

**`SectionHeader` has two modes and they are not interchangeable:**

| Mode | Appearance | Use for | Do NOT use for |
|---|---|---|---|
| `title` | 16px charcoal subhead | **All in-tab body sections** | rail labels |
| `eyebrow` | 12px uppercase micro-label | `EngagementRail` labels, tab-header kickers | in-tab section headings |

**DECIDE:** confirm this is the intended split — `92cddb61` standardized in-tab
sections on `title`, which is what I've written, but you own the call.

**One concept, one component.** Before adding a component, check
`apps/web/src/workbench/components/`. Do not fork a primitive to adjust one
instance; add a variant to the shared component. Primitives are shared surface —
changing one is a cross-tab change and should be reviewed as such.

**New primitives belong to the design step, not a tab slice.** `StatTile` and
`ProgressBar` entered from a per-tab branch (`0fc798b5`) and four more arrived five
days after the per-tab plans froze (`d75edb41`). A primitive that appears mid-epic
was a missing row in the vocabulary table.

## 5. Density and spacing

**DECIDE:** the spacing scale and the density target for control rows. The rail
churned across four commits (#557, #626, #634, #749) partly because "dense" was
never quantified. State the step values and the default gap for control rows,
cards, and section stacks.

## 6. Copy

Sentence case for headings and labels. Prefer the client-facing term over the
internal one — "Opex" not "operational expense readout" (#770, #783). Numbers carry
explicit units and bounded decimals (#783 "bounded decimals"; #680 FTE unit fix).
FTE is a 0.5-grain quantity: round for display, keep precision underneath (#780/#785).

**DECIDE:** whether a term list belongs here or in `docs/canon/glossary.md`. Given
the `role` / `census` / `bucket` overloads flagged repeatedly by the lexicon warden,
the glossary is probably the right home, with this file linking to it.

## 7. Enforcement

| Rule | Mechanism | Status |
|---|---|---|
| No color literals | `noColorLiterals` source-text test | per-component opt-in — **should be centralized** to one glob over `apps/web/src/**/*.{tsx,module.css}` |
| No external assets | `scripts/check_no_external_assets.py` | enforced in CI |
| Module boundaries | `eslint.config.js` `no-restricted-imports` | enforced |
| a11y lint | `eslint-plugin-jsx-a11y` | **absent** — `@storybook/addon-a11y` only runs when a human opens the panel |
| Visual regression | Playwright `toHaveScreenshot()` | **absent** — see draft 01 |
| Both-themes check | prose in `apps/web/CLAUDE.md` | manual |

## See also
- `.claude/skills/huron-branding` — brand palette, typography, component patterns
- `.claude/skills/wcag-accessibility` — POUR method, contrast, keyboard, SR testing
- `docs/standards/module-chrome.md` — chrome structure invariants
```

---

## Two companion edits

**1. Reference it from `apps/web/CLAUDE.md`.** That file already carries the
both-themes invariant and the `noColorLiterals` pointer; add a line to
`frontend-style.md` so an agent editing this package finds it.

**2. The cheapest fix in the whole set — skill routing.**
`jackal-house-style/skills/programming-in-react/SKILL.md` has **zero visual
content**, and it's the skill every React implementor reaches via
`coding-effectively`. Two lines make two mature, unreachable skills reachable at
exactly the right moment:

```markdown
## Visual and accessibility standards
Writing UI for a branded product? Invoke `huron-branding` for tokens, type scale,
and component patterns. Invoke `wcag-accessibility` before shipping any interactive
surface — AA contrast and keyboard operability are floors, not enhancements.
In ROAR specifically, read `docs/standards/frontend-style.md` first: it names the
canonical component modes, and picking the wrong one is the single most expensive
UI defect this repo has had.
```

Ten minutes of work, and it addresses the discoverability gap directly:
`huron-branding` and `wcag-accessibility` are both well-built and neither is
referenced from `roar/CLAUDE.md`, `implementor.md`, or `programming-in-react`.
