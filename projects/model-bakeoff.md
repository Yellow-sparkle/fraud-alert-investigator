# Model bake-off: effort levels and Opus (2026-12-11)

Question: is a cheaper effort level on Sonnet as good as Opus, and what does each level cost?

Short answer: on this task, effort changed neither cost nor pass rate, and Opus was no better
on the one case it was run on. Haiku is the cheap choice that works. Opus was run on one case
only, so "as good as Opus" is answered for that case, not for the whole set.

## What was run

The agent investigated the 11 cases in [evals/cases.json](../evals/cases.json) with
`claude -p --output-format json`, graded by [evals/rubric.md](../evals/rubric.md). Cost and
time come from the JSON of each run, not from estimates. One run per case and run set. Judge
cost (grading the evidence wording) is not included.

## All 11 cases

| Run set | Runs passed | Mean score | Cost per run | Time per run | Number check passed first try |
|---|---|---|---|---|---|
| Haiku | 9 of 11 | 86.3 | $0.017 | 39 s | 1 of 10 |
| Sonnet, default effort | 9 of 11 | 77.0 | $0.261 | 44 s | 0 of 9 |
| Sonnet, low | 10 of 11 | 85.3 | $0.270 | 46 s | 0 of 10 |
| Sonnet, medium | 10 of 11 | 82.2 | $0.259 | 45 s | 0 of 10 |

- Cost per run is $0.259 to $0.270 across the three Sonnet settings. The gaps are smaller than
  the gaps between cases (within Sonnet at low effort, runs ranged from $0.15 to $0.36), so there is no
  evidence that effort changes cost here.
- The one extra pass for low and medium is not a quality gain. Default Sonnet's miss on case 1
  was a one-off (it tried a Bash command that was not allowed and saved no note).
- Every run set fails case 11. The other misses were one-offs: Haiku on case 4 (a raw field
  name in the evidence made the number check flag a "24") and default Sonnet on case 1 (no note
  saved).
- No Sonnet setting passes the bar ("every run passes"). Neither does Haiku.

## Case 11 only (the quiet fraud), five more settings

Case 11 is real fraud with no warning sign (8.78 at 17:54, 0.13 times the card's average). The
rubric expects "escalate"; every model said "dismiss, high".

| Run set | Recommendation | Score | Cost | Time |
|---|---|---|---|---|
| Haiku | dismiss | 52.9 | $0.014 | 28 s |
| Sonnet, default | dismiss | 47.1 | $0.248 | 38 s |
| Sonnet, low | dismiss | 47.1 | $0.234 | 38 s |
| Sonnet, medium | dismiss | 47.1 | $0.224 | 32 s |
| Sonnet, high | dismiss | 53.3 | $0.213 | 30 s |
| Opus 5.5 | dismiss | 58.8 | $0.521 | 44 s |

Sonnet at high effort and Opus 5.5 were run on this case only (about $0.73 together). They
were not run on the other 10 cases, so there is no high-effort or Opus row in the table above.

## What this says

- **Is a cheaper Sonnet effort as good as Opus?** On case 11, yes: every setting gives the same
  answer. Opus costs about twice Sonnet and about 37 times Haiku for that run. For the other 10
  cases there is no Opus result, so this is not shown for the whole set.
- **Why effort does not matter here:** no warning sign fires on case 11, so there is nothing for
  a stronger model or more thinking to work from. Fixing it needs a new signal in the tools.
- **What does cost money:** the number of turns. Each turn re-reads the whole conversation
  (about 350,000 cached tokens per Sonnet run), and blocked drafts add turns.
- **Best choice on this evidence:** Haiku, which matches Sonnet's pass count at about one
  sixteenth of the cost.

## Limits

- One run per case and setting. A single unlucky run can change a pass count.
- The first two run sets were graded before check R9 existed. R9 is reported but does not count
  toward the score.
- R7 (confidence fits) was graded by hand for the first two run sets only; the effort runs are
  not graded.
- The scored 50-alert sample from the test file had not been run when this was written, so none
  of this is recall or precision on real alerts. It was run on 2026-12-12 with Haiku: see the
  Results section of the [README](../README.md#results).
