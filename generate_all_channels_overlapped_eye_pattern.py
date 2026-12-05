#! /usr/bin/python3

import numpy as np
import matplotlib
matplotlib.interactive(False)
import matplotlib.pyplot as plt
from eye_density import draw_multi_density, CHANNEL_COLORS
from plot_text import PlotText
from generate_simple_eye_pattern import folded_histogram, finish_uart_axes, uart_voltage_edges, X_BINS_PER_UI


def generate_all_channels_overlapped_eye_pattern(csv_name, bit_rate_mbps, samples_per_window, sample_interval_ns, data, channel_names=None, text=PlotText()):
  print(f"################################################")
  print(f"  Generate All Channels Overlapped Eye-Pattern")
  print(f"################################################")
  number_of_channels = len(data[0])
  if len(CHANNEL_COLORS) < number_of_channels:
    print(f"The data contain {number_of_channels} column, but {len(CHANNEL_COLORS)} colors are specified")
    exit(1)
  names = [text.legend_name(c, channel_names[c] if channel_names else f"ch{c}") for c in range(number_of_channels)]
  bit_middle_ns = samples_per_window / 2 * sample_interval_ns
  print(f"Bit Middle: {bit_middle_ns} ns")
  window_ns = samples_per_window * sample_interval_ns
  xedges = np.linspace(0.0, window_ns, X_BINS_PER_UI + 1)
  yedges = uart_voltage_edges(data)
  hists = [folded_histogram(data[:, c], samples_per_window, sample_interval_ns, xedges, yedges)[0]
           for c in range(number_of_channels)]
  fig, ax = plt.subplots(figsize=(8.5, 5))
  draw_multi_density(ax, hists, xedges, yedges, names)
  ax.axvline(bit_middle_ns, color="red", linewidth=0.8)
  ax.set_xlim(0.0, window_ns)
  finish_uart_axes(ax, text.title(csv_name, info=f": {bit_rate_mbps} Mbps, all channels"), text)
  fig.tight_layout()
  fig.savefig(f"{csv_name}.png", dpi=150)
  plt.close(fig)
