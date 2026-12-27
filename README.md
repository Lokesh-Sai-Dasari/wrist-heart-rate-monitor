# wrist-heart-rate-monitor

A watch measures heart rate by shining light on the skin and watching how much comes back. The trouble is that a moving arm changes the light more than a heartbeat does. This project streams recordings from a real wrist sensor through a simulated wireless link, removes the arm's movement, and compares the result with a chest ECG worn at the same time.

Built with AI pair-programming (Claude Code); I reviewed and ran it.

## What it found, on people the settings were not chosen on

Average difference from the chest sensor, in beats a minute:

| Activity | Strongest rhythm (simple method) | With the arm's movement removed |
|---|---|---|
| Walking (3 recordings) | 61.9 | **4.7** |
| Running (4) | 58.2 | 29.0 |
| Cycling (2) | 35.3 | 30.1 |

- **It works for walking.** Removing the movement cuts the error by more than ten times.
- **It does not work for running or cycling.** An error of about 30 beats a minute is not usable. When a runner's steps and heartbeat come at similar rates, removing one also removes the other. Cycling went well for the three people used for tuning and badly for the two new ones, which is why the split by person matters.
- **Its own confidence helps only partly.** Readings it marks "not sure" are worse on average, but some confident readings while running are wrong as well.
- **Lost packets matter.** With 10% of packets lost, the walking error rises from 4.7 to 7.3; with 20% it is 12.3.

## How it works

1. **The link** (`monitor/packets.py`). The device sends one packet a second with a number and a checksum. The receiver puts late packets back in order, drops damaged and repeated ones, and marks a second as missing after two later packets have arrived.
2. **The movement** (`monitor/heart.py`). The light signal is fitted as a mix of the wrist's acceleration over a quarter of a second before and after. What the movement can explain is subtracted.
3. **The rate.** The strength of every rate from 45 to 200 is measured over 8 seconds, and a running belief, updated every 2 seconds, prevents sudden jumps.

One update takes about 1 ms, so there is plenty of room on a small computer.

## Run it

```
pip install -r requirements.txt
python -m pytest -q
python -m monitor.live s8_walk --loss 0.1 --speed 20    # a device and receiver talking over UDP
python evaluate.py --smoke                              # two recordings
python evaluate.py                                      # all 19, about 50 MB of downloads
```

No physical device was used: the packets carry recorded sensor data. This is a study, not a medical device.

Data: [Wrist PPG During Exercise](https://physionet.org/content/wrist/1.0.0/), Jarchi and Casson, *Data* 2017, from PhysioNet. 19 recordings from 8 people.
