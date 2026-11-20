# Sybil swarm fix (needs owner decision)

**Status: proposal only. Nothing has been built, and `popindex/index.py` is unchanged.** The owner
must choose an option before anyone implements it. The answer goes in `decisions/sybil.md`.

**In one plain sentence:** if someone registers many fake sources that copy the published index,
add a little noise and put one person on top, today each fake counts as a new independent
platform. Should the index require a source to show a lasting point of view of its own (or a
vetted operator) before its vote counts?

## Problem (measured, redteam/round2/rt-sybil.md)

The SPEC.md criterion 3 bound ("Nobody can game it… bounded, saturating effect") is broken. On
committed real data (Sept 2026, 210 people, 4 platforms):

| fake sources k | median person #105 → | last place #209 → |
|---|---|---|
| 1 | #65 | #161 |
| 5 | #14 | #72 |
| 20 | **#0** | #10 |

The swarm is almost invisible to everyone else (Kendall τ of the rest ≥ 0.968). The cause is in
METHOD.md Step 3: redundancy is measured *pairwise*. A fake that copies a *blend* of all platforms
resembles no single platform, and its fresh daily noise keeps it under the 0.1 co-movement floor.

## Options

| | Option | Cutoff? | Stops the measured attack? | Cost / risk |
|---|---|---|---|---|
| A | **Provenance gate.** A new source earns weight only after the owner records its operator and its measurement of real attention in `decisions/`. | none | Yes, for any source that is not admitted. | Human step at *admission* only, not daily. A forger who gets admitted is not stopped. |
| B | **Persistence factor.** `w_s ← w_s · max(0, persist_s)`, where `persist_s` = trailing-30-day mean correlation between consecutive days of the source's deviation from the leave-one-out consensus. | none (continuous) | Fresh-noise fakes: measured persistence .02–.07 vs honest .78–.86, so the swarm's weight would be cut ~15×. *Unverified end to end.* | Also rewards honest platforms with a stable taste, and gives a slight discount to genuinely noisy ones (GDELT .81, so small). The attacker answers with persistent noise. |
| C | **Co-movement with the consensus of others.** Add `sim(s, consensus₋ₛ)` = R² of daily moves, continuous, no floor, as a GLS entry. | none | Persistent-noise fakes: measured move R² .88–.91 vs honest .05–.32. *Unverified end to end.* | Honest platforms share real events with the consensus (R² up to .32), so they lose some vote. Needs the D1 smoothing of the 0.1 floor. |
| B+C | Both | none | Covers both ends of the noise mix α. Mixed α ≈ .5–.7 is partly discounted by each, and the residual gain is **not yet measured**. | Two more method steps. |
| D | Cap the total weight of new or unproven sources | **yes** | Yes, up to the cap. | Violates the "no tunable cutoff" preference. Not recommended. |

## Recommendation

**A now, and B+C prototyped next.**

* A costs no method change and matches Douceur's result: without an external cost on identities,
  Sybils cannot be ruled out ([Douceur 2002](https://www.microsoft.com/en-us/research/publication/the-sybil-attack?ref=blog.kleros.io)).
  Today sources are already code-reviewed modules in `popindex/sources/`, so A only formalises
  the review.
* The daily index stays fully automatic, because A applies once, at admission.
* B+C should be prototyped behind a flag and measured with `tests/redteam/test_r2_sybil_swarm.py`
  (whose bounds should then be tightened). Validation (YouGov Spearman, event recall) must be
  re-checked before B+C is adopted.
