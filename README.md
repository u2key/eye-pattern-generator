# eye-pattern-generator
Generate eye-pattern from CSV data.

## Usage

```
python3 main.py <csv> [bit_rate_mbps] [--mode all|normal|uart] [--sine-mhz F]
                [--threshold V] [--clock auto|fit|nominal] [--outdir DIR]
                [--title TEXT] [--chN-suffix TEXT] [--chN-title TEXT]
                [--x-label TEXT] [--y-label TEXT]
```

- Sample interval, record length, zero index, channel names and units are read from the
  oscilloscope CSV header (Tektronix format; the TIME column is used as a fallback).
- `bit_rate_mbps` may be omitted when the file name contains `tx<N>` (e.g. `tx10` = 10 Mbps).
- `--mode normal` : conventional eye diagram (`normal_eye_*.png`, density map, 2 UI) with
  clock recovery and eye height / width / jitter.
- `--mode uart`   : UART specific eyes (simple, edge-aligned per run length of identical bits).
- All eyes are drawn as density maps (number of traces per time/voltage cell, log scale)
  instead of semi-transparent lines; overlapped plots blend one colour per channel.
- `--sine-mhz F`  : the capture is an F MHz sine wave; the eye is folded on half the period.

- `--title` / `--chN-suffix` / `--chN-title` / `--x-label` / `--y-label` : plot titles and
  axis labels (N = 0, 1, ... for the CSV's channels). Unspecified ones keep the defaults.
  See `python3 main.py --help` for details.

Examples:

```
python3 main.py data/tx10-raw_ALL.csv                # all eyes, 10 Mbps from the file name
python3 main.py data/tx15-equ-adj_ALL.csv --mode normal
python3 main.py sine50.csv --sine-mhz 50 --outdir out
```
