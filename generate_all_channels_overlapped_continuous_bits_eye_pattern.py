#! /usr/bin/python3

import numpy as np
import matplotlib
matplotlib.interactive(False)
import matplotlib.pyplot as plt
from eye_density import windows_histogram, draw_multi_density, CHANNEL_COLORS
from plot_text import PlotText
from generate_simple_eye_pattern import finish_uart_axes, uart_voltage_edges
from generate_continuous_bits_eye_pattern import continuous_bits_axes, all_windows


def generate_all_channels_overlapped_continuous_bits_eye_pattern(csv_name, bit_rate_mbps, samples_per_window, sample_interval_ns, continuous_bits_data, channel_names=None, text=PlotText()):
  print(f"###############################################################")
  print(f" Generate All Channels Overlapped Continuous Bits Eye-Pattern")
  print(f"###############################################################")
  yedges = uart_voltage_edges(all_windows(continuous_bits_data))
  for a in range(len(continuous_bits_data)):
    number_of_continuous_bits = a + 1
    number_of_channels = len(continuous_bits_data[a])
    if len(CHANNEL_COLORS) < number_of_channels:
      print(f"The data contain {number_of_channels} column, but {len(CHANNEL_COLORS)} colors are specified")
      exit(1)
    names = [text.legend_name(c, channel_names[c] if channel_names else f"ch{c}") for c in range(number_of_channels)]
    xedges, gauge_time_ns, gauge_colors = continuous_bits_axes(continuous_bits_data, samples_per_window, sample_interval_ns, a)
    hists = [windows_histogram(continuous_bits_data[a][c], sample_interval_ns, xedges, yedges) for c in range(number_of_channels)]
    fig, ax = plt.subplots(figsize=(8.5, 5))
    draw_multi_density(ax, hists, xedges, yedges, names)
    for t, c in zip(gauge_time_ns, gauge_colors):
      ax.axvline(t, color="red" if c == "red" else "#cccccc", linewidth=0.8, linestyle="-" if c == "red" else "--")
    ax.set_xlim(xedges[0], xedges[-1])
    finish_uart_axes(ax, text.title(csv_name, detail=f" (n = {number_of_continuous_bits})",
                                    info=f": {bit_rate_mbps} Mbps, all channels"), text)
    fig.tight_layout()
    fig.savefig(f"{csv_name}_continuous{number_of_continuous_bits}.png", dpi=150)
    plt.close(fig)
