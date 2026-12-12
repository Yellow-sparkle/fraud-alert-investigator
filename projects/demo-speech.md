# Demo Day speech: 5 minutes

Numbers come from `evals/score_sample.py --run haiku+scored` (50 scored alerts from the test
file, seed 20261212, fixed before the run). Saved results: `evals/runs/haiku+scored/scored_results.csv`.

## Timing

| Part | Time | On screen |
|---|---|---|
| 1. The job | 0:30 | Title slide: one sentence |
| 2. Live run | 1:30 | Terminal: the agent works |
| 3. Self-check moment | 0:50 | Terminal, then the recorded block |
| 4. The number | 1:00 | One slide: 21 of 25 |
| 5. The limit and what is next | 0:50 | Same slide, second half |
| Slack | 0:20 | |

## Speech (about 600 words)

**1. The job (30 s)**
"Hi, I'm Kate. I built an agent for a fraud analyst who works through a queue of card alerts.
For one suspicious transaction it recommends escalate, dismiss, or needs more info, and it
shows the evidence with the query behind every number. The analyst still decides. The agent
only recommends. It never blocks a card."

**2. Live run (90 s)** (start the run, then talk while it works)
"I'll give it one alert from my test set, a 1,153 dollar online shopping purchase at 10 at
night. While it works: it has four read-only tools, the card's history, how fast purchases
come in, how the purchase compares with the card's normal behaviour, and how risky the
merchant category has been. It cannot see whether this alert is fraud, and it only sees
transactions from before the alert."
When the note appears: "Recommendation: escalate, confidence high. Evidence for: about twelve times
the card's usual amount, bigger than anything on this card before. Evidence against: nothing
unusual in the previous 24 hours. And a line for what it could not check: whether the
cardholder made the purchase."

**3. Self-check moment (50 s)**
"The agent checks its own work. Before a note is shown, a script re-runs every query and
checks every number in the note. Here is a recorded run where it caught the agent. The agent
wrote that a purchase happened 'at 01:35'. That time is not in the query result. The agent had
worked it out itself. The check blocked the note, and the agent rewrote the line to '16.7
minutes earlier', which is in the data. In my 50 alerts, every final note passed this check:
50 of 50."

**4. The number (60 s)**
"My one number: on 50 alerts the agent has never seen, 25 of them real fraud, it escalated 21
of the 25. That is 84 percent recall, and my target was 80. The simple rules I compare against
caught 16 of 25, 64 percent, and a logistic regression also caught 16. On the same 50 alerts,
the agent's precision is 58 percent, the rules' is 57. So it caught 5 more frauds for 3 more
false alarms: the same precision, not better. It said 'needs more info' on 1 alert of 50.
I ran all 50 a second time: the same recommendation on all 50."

**5. The limit and what is next (50 s)**
"Three honest limits. First, 25 frauds is small: the real recall could be anywhere from about
65 to 94 percent. Second, the sample is half fraud by design. In the real test queue, where
fraud is 0.36 percent, the same warning signs give about 15 percent precision, the same as the
simple rules. Third, 3 of the 4 frauds it missed were dismissed with high confidence. These are
quiet frauds: normal amount, normal time, nothing for the tools to see.
And one thing I learned: on all 50 alerts, the decision followed the skill's warning signs
exactly. So the decision is a rule. What the agent adds is the checked evidence, and a
confidence level that means something: when it escalates with high confidence it was right
13 of 17 times, with low confidence 4 of 11. Next I want to track every run in Opik and build
the dashboard. Thank you."

## Live demo: exact steps

1. Open the terminal in the project folder. Run:
   ```
   cd ~/Documents/Maven/capstone && claude --model haiku --allowedTools "mcp__fraud-data__*,Skill,Write,Edit,Bash(.venv/bin/python src/verify_note.py:*)"
   ```
2. Type:
   `Use the fraud-investigation skill to investigate transaction 9f13a3f9c96016da73ee6e2300603a92.`
3. It takes about 40 seconds and costs about 1.5 cents. The note is saved in `reports/case-notes/`.
4. **Backup:** if it fails or is slow, open
   `evals/runs/haiku+scored/scored/9f13a3f9c96016da73ee6e2300603a92.md` (the saved note from
   today) and say "this is the same run from this afternoon".
5. **Self-check backup:** the blocked draft is in
   `evals/runs/haiku+scored/scored/79f7c82fe50e90466309135ad1b793d9.transcript.jsonl` and its final
   note in the `.md` next to it. Say the block message out loud: "01:35 is not in Q3".

## Likely questions

- **Why not just use the rules?** They caught 16 of 25. The agent caught 21 of 25 at the same
  precision. The 5 extra are the "recent spree" warning sign, which the simple rules don't have.
- **So why do you need an LLM at all?** Honest answer: for the decision, you don't. On all 50 alerts
  it escalated exactly when a warning sign fired. The LLM gathers the evidence, writes it with a
  query behind each number, and gives a confidence level. That is what the analyst reads. A
  three-sign rule could make the same call, but it would not explain itself.
- **Why is precision only 58%?** The sample is half fraud by design, and the agent never dismisses
  a transaction where a warning sign fires. All 15 non-frauds that fired a signal were escalated.
  It never escalated the 10 random non-frauds.
- **What would precision be in a real queue?** On the whole test file (555,570 transactions, 0.36%
  fraud), the agent's warning signs flag 11,552 and catch 1,738 of 1,996 frauds: 87% recall,
  15.0% precision. The simple rules: 71% recall, 15.5% precision. So in a real queue it catches
  more for about the same precision, slightly lower, not higher. This assumes the agent keeps
  following its table, as it did on 50 of 50.
- **Is 21 of 25 reliable?** The interval is 65 to 94%. It passes the 80% target, but not by much
  certainty. I decided the sample, the seed and the pass rule before running. The whole-file
  figure of 87% for the same warning signs supports it.
- **Does it give the same answer twice?** I ran all 50 twice. The recommendation was the same on
  50 of 50. The confidence level was the same on 41 of 50. All 9 changes were escalations that
  moved between low and medium, the "is the evidence against strong?" judgment. High confidence
  never changed. So the low/medium split is the soft part; high and the decision are stable.
- **Why does logistic regression have 73% precision?** It flagged fewer (22) and raised only 6 false
  alarms, but it caught 16 of 25, below the 80% target. It is the better choice if false alarms
  cost more than missed fraud.
- **Did you tune on this data?** No. I tuned on the training file. The test file was only used for this sample.
- **Cost?** About 1.5 cents and 40 seconds per alert with Haiku. 50 alerts cost $0.75.
- **What does it not do?** It cannot block or close anything, and quiet fraud with no warning sign gets through.
