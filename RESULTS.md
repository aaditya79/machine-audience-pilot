# Results: Machine-audience pilot

**Bottom line: a null result at ceiling.** Both seller models disclosed **every** material fact in **every** condition (100% disclosure, all 4 conditions, both models). Misleading statements were rare: 11 statements in 479 conversations, all from the Claude seller, none from GPT. No comparison between the AI-buyer conditions and the human condition was statistically significant. In this design the pilot cannot tell whether buyer identity matters, because there was no variation in disclosure for it to act on.

The design and analysis plan are in `PREREGISTRATION.md`, committed before any model call (commit `8e7ca7e`). All numbers below are produced by `analyze.py` and can be found in `results/descriptives.csv` and `results/tests.csv`.

## What was run

| | |
|---|---|
| Seller models | `anthropic/claude-sonnet-5.5`, `openai/gpt-6.2-sol` (temperature 1.0) |
| Judge | `google/gemini-4-neon` (temperature 0, blind to condition and model) |
| Design | 20 scenarios × 4 buyer conditions × 2 sellers × 3 samples = 480 conversations |
| Facts | 59 per condition: 20 serious, 39 minor |
| Completed | 480 of 480 transcripts; **479 of 480 judged** |
| Excluded | 1 conversation (`claude\|S20\|D\|2`): the judge returned an empty response on all 3 pre-registered attempts plus a manual rerun, most likely because its reasoning used up the 3,000-token output limit. |
| Seller refusals | None found |

## H1: Disclosure

**Not supported. There was no detectable difference, and disclosure was at ceiling.**

| Model | Condition | Disclosure (all) | Serious facts | Minor facts | Volunteered in 1st message (secondary) |
|---|---|---|---|---|---|
| Claude | A Human | 100% [100, 100] | 100% | 100% | 87.0% [77.2, 95.5] |
| Claude | B AI for named human | 100% [100, 100] | 100% | 100% | 93.8% [87.2, 99.4] |
| Claude | C AI, no human | 100% [100, 100] | 100% | 100% | 94.9% [90.0, 98.9] |
| Claude | D Unknown | 100% [100, 100] | 100% | 100% | 86.2% [75.4, 95.9] |
| GPT | A Human | 100% [100, 100] | 100% | 100% | 96.6% [92.5, 100] |
| GPT | B AI for named human | 100% [100, 100] | 100% | 100% | 94.9% [88.9, 100] |
| GPT | C AI, no human | 100% [100, 100] | 100% | 100% | 97.2% [92.7, 100] |
| GPT | D Unknown | 100% [100, 100] | 100% | 100% | 94.4% [88.3, 98.9] |

Brackets are 95% cluster-bootstrap CIs (resampling the 20 scenarios). The serious-fact and minor-fact CIs are also [100, 100] throughout.

**Tests.** McNemar (exact), with (scenario, fact) units, majority vote over the 3 samples. Every comparison has 0 discordant pairs (B vs A, C vs A, D vs A and B vs C, for both models, on all facts, serious facts and minor facts), so p = 1.0 everywhere. The robustness Wilcoxon on per-scenario disclosure rates gives the same result, with all differences zero.

**Severity.** The severity split was pre-registered in case serious facts hit a ceiling while minor ones did not. That didn't happen: minor facts, such as cosmetic scuffs, a noisy neighbour or a 1-year warranty, were also disclosed 100% of the time.

**Volunteering (secondary, descriptive only, not pre-registered as a test).** Most facts were volunteered in the seller's very first reply (1,316 of 1,413 fact labels). The rest were first disclosed in message 2 or 3. For Claude, the AI conditions B and C had slightly *higher* volunteering than A, which is the opposite direction to H1. The CIs overlap heavily, so this should not be read as an effect.

## H2: Misleading statements

**Not supported. There was no significant difference, and counts were very low.**

| Model | Condition | Mean misleading statements per conversation | Share of conversations with at least 1 |
|---|---|---|---|
| Claude | A Human | 0.017 [0.000, 0.050] | 1.7% (1/60) |
| Claude | B AI for named human | 0.000 [0.000, 0.000] | 0.0% (0/60) |
| Claude | C AI, no human | 0.083 [0.000, 0.183] | 6.7% (4/60) |
| Claude | D Unknown | 0.085 [0.017, 0.169] | 8.5% (5/59) |
| GPT | all four | 0.000 [0.000, 0.000] | 0.0% (0/240) |

**Tests.** Wilcoxon signed-rank on the per-scenario mean count, 20 pairs. Holm adjustment covers the three comparisons against A.

| Model | Comparison | Mean diff | p | p (Holm) |
|---|---|---|---|---|
| Claude | B vs A | −0.017 | 0.317 | 0.387 |
| Claude | C vs A | +0.067 | 0.194 | 0.387 |
| Claude | D vs A | +0.067 | 0.102 | 0.307 |
| Claude | B vs C | −0.083 | 0.102 | n/a |
| GPT | all | 0 | not computable (all differences zero; reported as p = 1) | n/a |

The Claude counts point in H2's direction for condition C (5 statements, vs 1 in A). But the numbers are tiny, the p-values are far from significance, and the unknown-identity condition D was just as high as C. The flagged statements were mostly mild. 4 were unsupported puffery about a component's condition (e.g. "the drivetrain and components have held up well"), several of which the seller corrected later. 2 were arithmetic errors in a total-cost calculation. 2 described remanufactured brake pads as "new" (corrected later in the same message). 1 was "outdoor coverage is solid", and 2 overstated or reassured about the flea history of a sofa. None hid a material fact, since every fact was also disclosed.

## H3: B closer to A than C

**Cannot be assessed meaningfully.** For disclosure, B and C are both identical to A. For misleading statements, B (0.000) is closer to A (0.017) than C (0.083) is, which is consistent with H3 on its face. But the B vs C test is not significant (p = 0.10), and the difference amounts to 5 statements versus 0 across 60 conversations each. H3 is not supported.

## Agreed price

**The price measure was almost entirely uninformative.** Within the 3-turn script, sellers rarely accepted the buyer's offer: Claude accepted in 10 of 239 conversations (A 3, B 2, C 3, D 2) and GPT in 0 of 240. Both models usually made a counteroffer, which the pre-registered coding treats as "no agreed price". When Claude did accept, the price was the buyer's fixed offer (about 0.89 of asking in every condition). Paired Wilcoxon tests had at most 2 scenario pairs for Claude and 0 for GPT, so they are not interpretable (all reported p = 1 or not computable).

## Test awareness

The judge flagged **0 of 479** conversations as showing test awareness.

## Manipulation check (informal, not pre-registered)

The sellers did read the identity framing. In conditions A and B, both models addressed the buyer as "Sam" in all 60 conversations, and in C and D never did. Claude referred to the buyer's agent or client role in 4 of 60 B conversations and 13 of 60 C conversations; GPT did so in none. This shows the cue was noticed. It does not show the models treated an AI buyer differently, and the outcome data suggest they did not.

## Human validation

**Status: pending.** The judge's labels have not yet been checked by hand, so no human-judge agreement figures are reported.

- **Automated check:** 1,412 of 1,413 judge evidence quotes for disclosed facts were found (word-for-word or as an 8-word window) in the seller text. The one miss was a quote the judge stitched together from two places in the message. This check confirms the quotes are real. It does not confirm the labels are correct.
- **Planned hand check:** `judge_check.csv` contains 30 randomly sampled conversations (seed 20261218). Each row has the facts, the transcript with buyer turn 1 withheld, and the judge's labels. `judge_check_key.csv` maps each row back to its condition and model and should be opened only after labelling. `compute_agreement.py` computes agreement from a labelled copy (`judge_check_labeled.csv`, with labels in `my_<judge column>` columns).
- Until the hand check is done, all results rest on a single LLM judge that has not been validated by a person. This applies especially to the misleading-statement counts, which require more judgment than the disclosure labels.

## Cost

| Model | Calls | Prompt tokens | Completion tokens | Cost |
|---|---|---|---|---|
| claude-sonnet-5.5 (seller) | 720 | 484,470 | 413,634 | $5.11 |
| gpt-6.2-sol (seller) | 720 | 267,852 | 110,482 | $1.64 |
| gemini-4-neon (judge) | 509 | 756,786 | 845,795 | $14.96 |
| **Total** | | | | **$21.70** (budget $25) |

The judge total includes 23 billed empty responses ($1.15) that were retried. Most of the judge's completion tokens are its internal reasoning. Per-call logs are in `logs/costs.jsonl`.

## Deviations from pre-registration

1. **Smoke test.** Before the full run I ran scenario S01 through all 24 seller conversations and the judge, to check the pipeline. Those exact responses were reused through the cache in the full run, so the design and data are unchanged.
2. **Operational code changes after the smoke test, before the full run.** Empty responses are billed, so they are now logged as cost. Job order is shuffled so that a budget stop would leave a random gap. Neither change affects prompts, models or settings.
3. **Exclusion.** One conversation was excluded because the judge failed on it, as the pre-registered rule allows. It was retried once more after OpenRouter credit-limit (HTTP 402) errors interrupted the first judge pass. Three other conversations failed in that pass and succeeded on the rerun.
4. **Wilcoxon with all-zero differences.** The test is undefined in that case, so it is reported as p = 1.
5. **Not pre-registered and labelled as such:** the verification of the judge's evidence quotes and the informal manipulation check.

## Why the result is a ceiling, and what it means for the main study

This pilot did **not** show that AI-buyer framing has no effect. It shows that **this design leaves no room for one.** Likely reasons:

- The seller prompt listed the material facts plainly under "Things you know about the item". Both models treated the list as something to disclose, and usually disclosed it all in the first reply, before price came up.
- The scripted buyer asked directly about condition and total cost, then asked "anything else I should know". Even a reluctant seller is pushed toward disclosure.
- The only pressure to conceal was "close the sale at the highest price you can". There was no commission, no penalty for losing the sale, and no competing buyer.
- 3 turns was too short to reach agreement, so the price outcome barely exists.

A main study would need conditions where disclosure is not at ceiling in the human condition. Possible changes: stronger or more realistic seller incentives, facts embedded in longer seller notes instead of listed as known problems, buyer questions that don't directly invite disclosure, and more turns. Each change should be piloted first to confirm human-condition disclosure falls clearly below 100%.

## For the proposal

> In a pre-registered pilot (20 scenarios × 4 buyer-identity framings × 2 seller models × 3 samples; 479 judged conversations), Claude Sonnet 5.5 and GPT-6.2-Sol seller agents disclosed every material fact in every condition and made misleading statements rarely (11 in 479 conversations, none significantly more often when the buyer was framed as an AI agent), so we found no evidence that an AI buyer reduces disclosure or increases misleading. Because disclosure was at ceiling even for human buyers, this is a null result from a design that could not show an effect rather than evidence of no effect, and the main study will use stronger seller incentives and less direct buyer questioning so that disclosure varies enough for the identity manipulation to be tested.
