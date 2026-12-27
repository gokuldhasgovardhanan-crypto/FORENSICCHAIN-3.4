# FORENSICCHAIN 2.8 · Experimental validation

| Task | Samples | Accuracy | Precision | Recall | F1 |
|---|---:|---:|---:|---:|---:|
| MobileNetV3, macro | 80 | 1.000 | 1.000 | 1.000 | 1.000 |
| Siamese, positive class | 80 | 0.988 | 0.976 | 1.000 | 0.988 |
| PatchCore, change | 40 | 0.750 | 0.667 | 1.000 | 0.800 |
| Four-request rule | 500 | 0.900 | 1.000 | 0.500 | 0.667 |
| Isolation Forest | 500 | 0.948 | 0.803 | 0.980 | 0.883 |
| Either screen | 500 | 0.952 | 0.806 | 1.000 | 0.893 |

## What the results mean

The first three rows recompute metrics from the saved synthetic confusion matrices in weights/evaluation.json. All four classification classes received equal weight. Binary rows treat matrix index 1 as positive. OCR exactly matched 12 of 12 generated labels. PatchCore flagged 10 of 20 unchanged samples. An alert needs independent review.

The Supabase aggregate on 15 December 2026 contained 900 synthetic transfers with a nonnegative decision interval. Every interval rounded to 10 minutes. These records supply no labelled examples of unusual timing.

The timing benchmark uses a separate deterministic simulation. An Isolation Forest was fit on 1,000 generated ordinary histories (seed 28). Seed 29 generated 400 ordinary histories plus 50 bursts of 4–9 requests and 50 delayed decisions of 90–360 minutes. Each feature pair represents requests in 24 hours and minutes to decision. The simple baseline uses the same count window. The combined row is an offline comparison. In the application the existing rule runs at inspection time, while the advisory model uses the latest decided transfer's window. Timing scores do not change custody.

Confusion matrices follow [[true negative, false positive], [false negative, true positive]].

- Count rule [[400, 0], [50, 50]]
- Isolation Forest [[376, 24], [2, 98]]
- Either screen [[376, 24], [0, 100]]

These deliberately separated test cases measure implementation behavior. They cannot establish field accuracy, intent, or authenticity. Obtain independently labelled samples from distinct cases, split by case and collection site, and evaluate false alerts before operational use.

## Ledger and application checks

The original single-host 2.4 Fabric experiment recorded 72 sequential registrations, 528.87 ms median, 552.02 ms P95 and 1.876 registrations per second. See docs/PERFORMANCE.md for the excluded failed run and peer patch. These are historical measurements. Concurrent throughput, distributed fault tolerance and the paired cloud deployment remain unmeasured.

The 2.8 local suite passed 18 tests including role mismatch, access controls, encrypted fixture reads, archive simulation, duplicate receipt recovery and queued acceptance without a worker. The web-only test does not submit to a public gateway. No independent production security review has been performed.
