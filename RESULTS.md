# Results

Command: `python evaluate.py`, 27 December 2026, Windows 11 laptop, Python 3.12, numpy 2.4. `python -m pytest -q`: 8 passed.

Settings were chosen on people s1 to s3 (10 recordings) and scored on s4, s5, s6, s8 and s9 (9 recordings, 1,326 windows of 8 seconds). An earlier version, which compared the two spectra instead of subtracting the fitted movement, was scored once on the same test people (58.4 bpm). It was then redesigned using only s1 to s3.

| Method | Activity | Mean error (bpm) | Within 5 bpm |
|---|---|---|---|
| strongest rhythm | all | 54.79 | 11% |
| strongest rhythm | bike | 35.28 | 11% |
| strongest rhythm | run | 58.23 | 6% |
| strongest rhythm | walk | 61.9 | 18% |
| tracking only | all | 54.51 | 11% |
| tracking only | bike | 36.74 | 8% |
| tracking only | run | 62.09 | 2% |
| tracking only | walk | 55.48 | 23% |
| tracking + motion | all | 20.61 | 39% |
| tracking + motion | bike | 30.08 | 11% |
| tracking + motion | run | 28.96 | 25% |
| tracking + motion | walk | 4.74 | 74% |

Confident windows ("tracking + motion"): 72%, mean error 17.07. On the tuning people the mean error was 6.25.

Mean error by recording: s4_run 26.35, s5_low_resistance_bike 46.26, s5_run 21.42, s6_low_resistance_bike 13.9, s6_run 18.19, s6_walk 8.34, s8_run 51.14, s8_walk 2.07, s9_walk 4.13.

Packet loss (five random runs each; also 2% damaged, 5% swapped, 2% repeated):

| Test | Mean error (bpm) | Within 5 bpm |
|---|---|---|
| 0% lost | 20.61 | 39% |
| 5% lost | 24.02 | 34% |
| 10% lost | 26.14 | 31% |
| 20% lost | 31.4 | 28% |
| 30% lost | 34.94 | 24% |
| walking, 0% lost | 4.74 | 74% |
| walking, 5% lost | 5.94 | 69% |
| walking, 10% lost | 7.26 | 66% |
| walking, 20% lost | 12.3 | 55% |
| walking, 30% lost | 11.68 | 54% |

One update: 0.88 ms.
