# Fraud case synthesis

**Scope:** 6 cases from `data/fraudTrain.csv`: 4 fraud, 2 legitimate but unusual. Steps 1 and 2 only.

**How cases were chosen:** fraud cases at random (seed 7), each on a different card and category. Legitimate cases at random among (a) an amount at least 5 times the card's earlier average and (b) a purchase after at least 10 others in 24 hours. Every case needed at least 100 earlier transactions. Rebuild with `python3 src/make_research_cases.py`.

**Read this with care:** six cases suggest ideas and prove nothing. The legitimate cases were picked to look suspicious. Case files give summary figures for the full earlier history and list only the last 15 transactions. Outcomes of earlier transactions are not shown, so the purchases before a flagged one are not known to be fraud.

## Step 1: Top 3 patterns

### 1. Several large purchases shortly before

- **What the fraudster appears to be doing:** spending heavily on the card in a short spree, of which the flagged purchase is one part.
- **Seen in:** 2 of 4 fraud cases (3 and 4); 0 of 2 legitimate cases. Counted as at least two purchases above 600 in the previous 48 hours.
- **Evidence (case 4):** before a flagged purchase of 19.52: 914.00 (2019-11-19 22:17:45), 696.29 (2019-11-20 00:08:37) and 926.91 (2019-11-20 00:22:16).
- **Detected by:** both. B finds the recent purchases; A shows they are large for this card (median 26.14).

### 2. An amount far above the card's usual

- **What the fraudster appears to be doing:** taking a large sum in one purchase.
- **Seen in:** 2 of 4 fraud cases (1 and 3, at least 4 times the earlier average); 1 of 2 legitimate cases (5, chosen for this).
- **Evidence (case 1):** 1020.20 against an earlier average of 57.81, a ratio of 17.65.
- **Detected by:** A. It cannot decide alone: legitimate case 5 has a ratio of 10.27.

### 3. Activity late at night (22:00-03:59)

- **What the fraudster appears to be doing:** buying when the cardholder is unlikely to notice. This is an interpretation; the data does not show intent.
- **Seen in:** flagged purchase at night in 2 of 4 fraud cases (2 and 3); 0 of 2 legitimate cases. The large earlier purchases in cases 3 and 4 were also made at night.
- **Evidence (case 2):** 16.59 at 2020-05-24 01:28:39. This card made 25.5% of its earlier purchases at night, so night alone is weak evidence.
- **Detected by:** neither A nor B as defined here. It belongs to the context check tool.

## Step 2: What is easy to miss one case at a time

**Counting recent purchases does not separate these cases. The size of each recent purchase does.**

| Case | Outcome | Purchases in previous 24 h | Their total | Pattern in them |
|---|---|---|---|---|
| 6 | Legitimate | 11 | 1269.06 | Largest is 348.87 |
| 3 | Fraud | 4 | 1298.16 | Includes 941.83 |
| 4 | Fraud | 5 | 2895.22 | Includes 914.00, 696.29 and 926.91 |

Legitimate case 6 has more than twice as many recent purchases as either fraud case, and almost the same total as case 3. Read alone, case 6 looks like a burst. Meanwhile the flagged purchases in cases 3 and 4 (262.93 and 19.52) are far smaller than the ones before them.

**What this suggests for the agent (to be tested):**

- The velocity tool should return each recent amount, compared with the card's usual, and not only a count and total.
- A small flagged amount should not end the investigation.
- Test case 3 in the brief (burst of rapid transactions) should include a legitimate burst as a contrast.

**A gap:** case 2 shows no large amount and no burst. Apart from the hour, nothing in its case file stands out. Some fraud may be missed, or end as "needs more info".

## Not done

Step 3 (which signal covers more fraud money across the training data) was left out on purpose, so that exercises 4 and 5 stay open. (Both exercises were solved later, in `data-analysis/explore.ipynb`.)
