#! /usr/bin/python3

import argparse
import os
import re
import numpy as np
import matplotlib
matplotlib.interactive(False)
import matplotlib.pyplot as plt
from load_data import *
from generate_simple_eye_pattern import *
from generate_all_channels_overlapped_eye_pattern import *
from collect_continuous_bits_data import *
from generate_continuous_bits_eye_pattern import *
from generate_all_channels_overlapped_continuous_bits_eye_pattern import *
from generate_normal_eye_pattern import *


def parse_args():
  p = argparse.ArgumentParser(description="Generate eye patterns from oscilloscope CSV data.")
  p.add_argument("csv_path")
  p.add_argument("bit_rate_mbps", nargs="?", type=np.float64,
                 help="bit rate [Mbps] (default: taken from a 'tx<N>' file name, e.g. tx10 -> 10 Mbps)")
  p.add_argument("--sine-mhz", type=np.float64,
                 help="the signal is a sine wave of this frequency [MHz] (eye UI = half period)")
  p.add_argument("--mode", choices=["all", "normal", "uart"],
                 help="normal: conventional eye only, uart: UART specific eyes only (default: all; normal for --sine-mhz)")
  p.add_argument("--threshold", type=np.float64, help="threshold voltage for the normal eye (default: auto)")
  p.add_argument("--clock", choices=["auto", "fit", "nominal"], default="auto",
                 help="normal eye clock: fit = fitted rate, nominal = given rate (default: auto, fit with fallback)")
  p.add_argument("--alpha", type=np.float64, default=1.0, help="line alpha of the UART specific eyes")
  p.add_argument("--outdir", default=".", help="output directory")
  return p.parse_args()


def main():
  args = parse_args()

  csv_path = args.csv_path
  csv_name = csv_path.replace("/", "_").replace(".csv", "")
  print(f"CSV Name: {csv_name}")
  waveform = load_data(csv_path)
  print(waveform.describe())

  if args.sine_mhz is not None:
    window_interval_ns = 1.0e+3 / args.sine_mhz / 2.0
    print(f"Sine Frequency: {args.sine_mhz} MHz")
    mode = args.mode or "normal"
    if mode != "normal":
      print("UART specific eyes need UART data; only the normal eye is generated for a sine wave")
      mode = "normal"
  else:
    bit_rate_mbps = args.bit_rate_mbps
    if bit_rate_mbps is None:
      m = re.search(r"tx(\d+(?:\.\d+)?)", os.path.basename(csv_path))
      if m is None:
        print("Bit rate not given and not found in the file name (tx<N>)")
        exit(1)
      bit_rate_mbps = np.float64(m.group(1))
    print(f"Bit Rate: {bit_rate_mbps} Mbps")
    window_interval_ns = 1.0e+3 / bit_rate_mbps
    mode = args.mode or "all"
  print(f"Window Interval (UI): {window_interval_ns} ns")

  sample_interval_ns = waveform.sample_interval_ns
  samples_per_window = window_interval_ns / sample_interval_ns
  print(f"Samples/Window = {samples_per_window} [samples]")
  os.makedirs(args.outdir, exist_ok=True)

  if mode in ("all", "normal"):
    generate_normal_eye_pattern(csv_name, waveform, window_interval_ns, threshold=args.threshold,
                                sine_freq_mhz=args.sine_mhz, outdir=args.outdir, clock=args.clock)

  if mode in ("all", "uart"):
    data = waveform.data
    alpha = args.alpha
    cwd = os.getcwd()
    os.chdir(args.outdir)
    try:
      generate_simple_eye_pattern(csv_name, bit_rate_mbps, samples_per_window, sample_interval_ns, data, alpha)
      generate_all_channels_overlapped_eye_pattern(csv_name, bit_rate_mbps, samples_per_window, sample_interval_ns, data, alpha)

      max_continuous_bits_length = 10
      continuous_bits_data = collect_continuous_bits_data(max_continuous_bits_length, samples_per_window=samples_per_window, data=data)
      generate_continuous_bits_eye_pattern(csv_name, bit_rate_mbps, samples_per_window, sample_interval_ns, continuous_bits_data, alpha)
      generate_all_channels_overlapped_continuous_bits_eye_pattern(csv_name, bit_rate_mbps, samples_per_window, sample_interval_ns, continuous_bits_data, alpha)
    finally:
      os.chdir(cwd)


if __name__ == "__main__":
  main()
