# Draft 01 — Playwright visual snapshots (no vendor, no egress)
**Target:** `roar/apps/web/` · **Land AFTER draft 03**, once the visual vocabulary is canonical

Baselines freeze whatever exists when you generate them. Generate now and you
enshrine the inconsistency that #411 produced — the same reason Percy or Chromatic
would have reported green through the whole failure. Settle the vocabulary, do one
unification pass, then snapshot.

Why built-in Playwright rather than a SaaS: `scripts/check_no_external_assets.py`
states the posture — ROAR is VPN-only + Entra-gated, and CI gates are "stdlib-only,
hermetic (no network, no third-party import)." Your workflows carry exactly one
secret, `GITHUB_TOKEN`. Percy/Chromatic would add the first vendor credential and
the first outbound upload of rendered screenshots. That's a governance conversation
you don't need, especially with hrcensus scoped for real HR personnel data.

---

## 1. `playwright.config.ts` additions

Keep the existing `branchPort()` logic, `webServer` pair, and the cross-origin
fixture untouched — the e2e-nightly workflow comments are emphatic that collapsing
the two `webServer` entries makes the isolation spec pass while testing nothing.
Add only:

```ts
export default defineConfig({
  testDir: './e2e',
  fullyParallel: true,
  forbidOnly: !!process.env['CI'],
  retries: process.env['CI'] ? 2 : 0,
  workers: process.env['CI'] ? 1 : undefined,
  reporter: 'html',

  // --- visual snapshots (added) ---
  // Baselines are committed per-platform. CI runs linux; devs on darwin get their
  // own directory and never overwrite the CI baselines that gate the PR.
  snapshotPathTemplate:
    '{testDir}/__screenshots__/{platform}/{testFilePath}/{arg}{ext}',

  expect: {
    toHaveScreenshot: {
      // Font antialiasing and subpixel rendering differ even between identical
      // container runs. ~0.2% absorbs that without hiding a real layout shift.
      maxDiffPixelRatio: 0.002,
      // Ignore the caret and any CSS animation mid-flight.
      animations: 'disabled',
      caret: 'hide',
      scale: 'css',
    },
  },

  use: {
    baseURL: `http://localhost:${appPort}`,
    trace: 'on-first-retry',
    // Deterministic viewport — a snapshot at an inherited size is not reproducible.
    viewport: { width: 1440, height: 900 },
  },
  // ... existing projects + webServer unchanged
})
```

`{platform}` in the path template is what keeps a Mac-generated baseline from ever
being compared against a linux CI run. Without it, this whole approach fails on day
one and looks like a tooling problem.

---

## 2. The spec — start with 5–6 surfaces, not everything

`apps/web/e2e/visual-regression.spec.ts` (new). Scope it to the surfaces that
actually churned: the four workbench tabs plus the shell chrome. Snapshot *regions*,
not full pages — a full-page shot of a data-dense tab fails on every content change
and gets muted within a week.

```ts
import { test, expect } from '@playwright/test'

// Visual regression — deliberately NARROW. Each shot is a region whose visual
// language is settled in docs/standards/frontend-style.md; the point is to catch
// silent drift in section-header treatment, card framing, spacing rhythm and
// theme tokens, NOT to pin every pixel of data-dense content.
//
// Adding a shot is a real maintenance commitment. Prefer a region with stable
// content and high visual-convention density.

const SURFACES = [
  { id: 'shell-chrome',        path: '/workbench',               region: '[data-testid="module-subnav"]' },
  { id: 'discovery-catalog',   path: '/workbench/discovery',     region: '[data-testid="discovery-catalog"]' },
  { id: 'roles-benchmark',     path: '/workbench/roles',         region: '[data-testid="wfp-target-slider"]' },
  { id: 'design-intent-first', path: '/workbench/design-intent', region: '[data-testid="intent-sections"]' },
  { id: 'people-org-controls', path: '/workbench/people-org',    region: '[data-testid="people-org-controls"]' },
] as const

// Both themes: three of the six contrast/legibility defects in the last 6 weeks
// were dark-mode-only (fd2375c1 FileDrop white-on-white, 5ee02aed, bc431725).
// A light-only snapshot suite would have caught none of them.
for (const theme of ['light', 'dark'] as const) {
  for (const surface of SURFACES) {
    test(`visual: ${surface.id} (${theme})`, async ({ page }) => {
      await page.emulateMedia({ colorScheme: theme })
      await page.goto(surface.path)

      // Deterministic settle: wait for the region, then for fonts. Brand fonts are
      // self-hosted via Fontsource (#515/#517) so no network flake — but layout
      // still shifts until they're parsed.
      const target = page.locator(surface.region)
      await target.waitFor({ state: 'visible' })
      await page.evaluate(() => document.fonts.ready)

      await expect(target).toHaveScreenshot(`${surface.id}-${theme}.png`)
    })
  }
}
```

Two notes. The `data-testid` selectors are illustrative — I could not verify these
exist; check each against the components. And this spec assumes the app seeds
deterministic demo data; if the synthetic seed randomizes (`faker-university`,
`#605`), pin its seed for the visual project or every run diffs.

---

## 3. Generating baselines in the CI container

The trap that makes people abandon visual testing: baselines generated on macOS
fail forever against `ubuntu-latest` because font rasterization differs. Generate
inside the same image CI uses.

`scripts/gen-visual-baselines.sh` (new):

```bash
#!/usr/bin/env bash
# Generate/refresh visual baselines inside the SAME container CI uses, so
# committed baselines match what pr-checks compares against. Running
# `--update-snapshots` on a dev Mac produces darwin baselines that can never
# match linux CI — that is a rendering-stack difference, not a flaky test.
#
# Usage:  scripts/gen-visual-baselines.sh [extra playwright args]
#   e.g.  scripts/gen-visual-baselines.sh --grep "roles-benchmark"
set -euo pipefail

# MUST match the installed @playwright/test version exactly — a mismatched
# browser build re-rasterizes text and invalidates every baseline.
# Read it rather than hardcoding:
PW_VERSION="$(node -p "require('./apps/web/package.json').devDependencies['@playwright/test'].replace(/[^0-9.]/g,'')")"
IMAGE="mcr.microsoft.com/playwright:v${PW_VERSION}-jammy"

echo "Using ${IMAGE}"
docker run --rm -it \
  -v "$PWD":/work -w /work \
  -e CI=true \
  "$IMAGE" \
  bash -lc '
    npm ci
    npx --workspace apps/web playwright test \
      --config apps/web/playwright.config.ts \
      visual-regression.spec.ts --update-snapshots '"$*"'
  '

echo
echo "Review the diff before committing — every changed .png is a deliberate"
echo "visual decision, and reviewers should see it in the PR."
git status --short "apps/web/e2e/__screenshots__" || true
```

`chmod +x`. Commit the resulting `linux` baselines. `CI=true` matters: it pins
`workers: 1`, and parallel workers can produce subtly different rendering under load.

---

## 4. CI job (mirrors your e2e-nightly shape)

Add to `pr-checks.yml`. I've kept your comment-heavy house style, since those
comments are load-bearing in this repo.

```yaml
  # visual-regression — catches silent drift in the visual conventions codified in
  # docs/standards/frontend-style.md. Baselines are committed under
  # apps/web/e2e/__screenshots__/linux/ and MUST be regenerated via
  # scripts/gen-visual-baselines.sh (same container as this job) — a baseline made
  # on a dev Mac can never match here, because font rasterization differs.
  #
  # Runs in the Playwright container rather than ubuntu-latest + install so the
  # rendering stack is byte-identical to baseline generation. No third-party SaaS,
  # no vendor secret, no screenshot egress — same hermetic posture as
  # check_no_external_assets.py (#516).
  visual-regression:
    name: "Visual regression (Playwright snapshots)"
    runs-on: ubuntu-latest
    timeout-minutes: 15
    container:
      # Keep in sync with @playwright/test in apps/web/package.json.
      image: mcr.microsoft.com/playwright:v1.XX.X-jammy
    steps:
      - uses: actions/checkout@v7

      - name: Install dependencies
        run: npm ci

      - name: Run visual regression suite
        run: |
          npx --workspace apps/web playwright test \
            --config apps/web/playwright.config.ts \
            visual-regression.spec.ts

      # Diff images are the whole point of a failure — without them the reviewer
      # sees "snapshot mismatch" and nothing actionable.
      - name: Upload diff artifacts
        if: failure()
        uses: actions/upload-artifact@v4
        with:
          name: visual-regression-diffs
          path: |
            apps/web/test-results/**/*-actual.png
            apps/web/test-results/**/*-diff.png
            apps/web/playwright-report/
          retention-days: 7
```

Then add `visual-regression` to the aggregate gate's `needs:` list (line ~832,
alongside `storybook-build`).

`v1.XX.X` is a deliberate placeholder — pin it from `package-lock.json`. This is the
single most common cause of "every baseline suddenly fails."

---

## 5. Operating notes

**Updating a baseline is a review event.** When a change is intentional, rerun
`scripts/gen-visual-baselines.sh` and commit the new PNGs. Reviewers see the image
diff in the PR — which is the durable advantage over a SaaS dashboard: the visual
decision lives in your git history next to the code that caused it.

**Add `*-actual.png` / `*-diff.png` to `.gitignore`** if `test-results/` isn't
already ignored, so failure artifacts never get committed.

**Resist growth.** Every shot is maintenance. If a snapshot fails for reasons
unrelated to visual conventions more than a couple of times, delete it rather than
raising the threshold — a muted suite is worse than none, because it looks like
coverage.

**What this does not do.** It cannot tell you the design is *right*, only that it
hasn't changed. Fidelity-to-target is draft 02's job, and that's the ordering
argument: 02 establishes correctness, 01 defends it.
