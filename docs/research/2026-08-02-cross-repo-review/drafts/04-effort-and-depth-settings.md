# Draft 04 — effort frontmatter + spawn depth + budget caps
**Targets:** `jackal-plugins/plugins/*/agents/*.md`, `~/.claude/settings.json`

Depth is set to **2**, not 1 — your supervisor dispatches agents, so depth 1 would
break `jackal-supervisor → planner/implementor/reviewer`. Depth 2 preserves that and
still forbids the un-justified third tier your `execute/SKILL.md` already prohibits
in prose.

---

## A. Spawn depth and concurrency — make the flat-topology rule mechanical

2.1.219 raised the default nesting depth from 1 to **3**. Your `execute/SKILL.md`
says flat is the default and a nested supervisor tier needs a written one-sentence
justification. That rule is now prose arguing with a permissive default.

`~/.claude/settings.json`:

```json
{
  "env": {
    "CLAUDE_CODE_MAX_SUBAGENT_SPAWN_DEPTH": "2",
    "CLAUDE_CODE_MAX_CONCURRENT_SUBAGENTS": "10"
  }
}
```

**Depth 2** = supervisor → worker. A worker trying to spawn its own fan-out is
denied by the platform rather than by a paragraph an agent may skip — same
prose-to-mechanism conversion as your branch guard and the `.jackal/phase-*` ignore.

**Concurrency 10** (default 20) is a judgment call: your observed fan-out is well
under 10, and the cap exists to stop one message spawning unbounded background
agents. Raise it if a legitimate wide sweep hits the ceiling.

Verified in `.claude/cache/changelog.md`: line 32 (depth 3 default, override to
disable nesting), line 92 (concurrency cap, default 20), line 93.

---

## B. Budget cap — the mechanical backstop you don't have

2.1.217 fixed `--max-budget-usd` so it actually halts background subagents: "once
the cap is reached, new spawns are denied and running background agents are halted"
(changelog line 94).

This is the direct structural answer to the warden runaway (~14.6M cache-read
tokens, 23 minutes) and the drift-checker (~23.6M, 29 min). Your response was
per-agent work budgets in prose — good, but they rely on the agent noticing its own
runaway. A dollar cap does not.

Add to your dispatch wrapper or alias:

```bash
claude --max-budget-usd 75 …
```

**Sizing note:** pick this from your actual burn, not intuition — see the cost
analysis, where the measured figure is far higher than most people guess. A cap set
at a day's normal spend will fire constantly and get disabled; set it at roughly 2×
a heavy session so it only catches genuine runaways.

---

## C. Effort frontmatter — currently unset on all 10 agents

Verified: every agent has `model:` set, **none has `effort:`**.

| Agent | model | effort now | proposed |
|---|---|---|---|
| `jackal-director/director.md` | opus | — | `ultracode` |
| `jackal-plan-and-execute/reviewer-deep.md` | opus | — | `ultracode` |
| `jackal-plan-and-execute/planner.md` | opus | — | `high` |
| `jackal-supervisor/jackal-supervisor.md` | opus | — | `high` |
| `jackal-plan-and-execute/reviewer.md` | sonnet | — | `medium` |
| `jackal-plan-and-execute/implementor.md` | sonnet | — | `medium` |
| `jackal-director/contract-sentinel.md` | haiku | — | `low` |
| `jackal-director/lexicon-warden.md` | haiku | — | `low` |
| `jackal-director/delta-scribe.md` | haiku | — | `low` |
| `jackal-director/registry-drift-checker.md` | haiku | — | `low` |

Frontmatter, e.g. `reviewer-deep.md`:

```yaml
---
name: reviewer-deep
model: opus
effort: ultracode
disallowedTools: Agent, Edit, Write, NotebookEdit
---
```

Three things to know before applying:

1. **`ultracode` is a real effort level**, mapping to xhigh — `/effort ultracode`
   and `claude agents --effort ultracode` both exist (changelog lines 303, 1124).
   It's *also* the renamed dynamic-workflow trigger keyword (line 1133). Two
   distinct features, one word. It is "no longer offered on models that do not
   support it," so pair it only with Opus.
2. **Skill/agent `effort:` frontmatter overrides your baseline** — changelog line
   1327 references "the effort level applied by skill/agent `effort:` frontmatter"
   versus the user's `/effort` setting. Your `settings.json` has
   `"effortLevel": "medium"`, so today every Opus agent reasons at medium.
3. **Effort is visible to hooks** via `effort.level` JSON and `$CLAUDE_EFFORT`
   (line 1718). If you want, a PreToolUse hook can assert that any dispatch naming
   an Opus model also carries an effort level — closing the omission class that
   caused the cost incident, but for effort instead of model.

The `low` settings on the four Haiku adjudicators matter more than they look: they
receive a bounded evidence packet from `conformance_prepass.py` and render a verdict.
That is not a reasoning-heavy job, and medium effort on it is waste.

---

## D. Model migration — the single biggest lever

Verified from 14 days of transcript usage: **Opus 4.8 is 47% of your spend.** Opus 5
is `$10/$50` per Mtok versus 4.8's `$15/$60`, is the new default Opus, and carries a
1M context (changelog lines 9, 30).

Your `.claude/rules/common/performance.md` still names "Opus 4.5 / Sonnet 4.6 /
Haiku 4.5" — stale by two generations. Update the model-selection table there, and
audit for any hardcoded `opus-4-8` in dispatch sites.

Also relevant: 2.1.216 fixed "subagents spawned with an explicit model override
reverting to the parent's model when resumed or sent a follow-up message." Your
model-param discipline was being silently undone on continuations; on 2.1.220 it
holds.

---

## E. Apply order

1. **D** (Opus 4.8 → 5) — largest saving, zero behavior change, do it first.
2. **B** (budget cap) — mechanical runaway backstop.
3. **A** (depth 2, concurrency 10) — makes an existing prose rule real.
4. **C** (effort frontmatter) — quality lever; measure before and after on one
   reviewer-deep run rather than assuming the higher tier pays for itself.
