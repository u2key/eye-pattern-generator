#! /usr/bin/python3

import numpy as np
import matplotlib
matplotlib.interactive(False)
import matplotlib.pyplot as plt
from eye_density import windows_histogram, draw_density
from plot_text import PlotText
from generate_simple_eye_pattern import finish_uart_axes, uart_voltage_edges

X_BINS_PER_UI = 200


def continuous_bits_axes(continuous_bits_data, samples_per_window, sample_interval_ns, a):
  """Bin edges and gauge lines for windows of a + 1 identical bits (+ 1 following bit)."""
  number_of_continuous_bits = a + 1
  ns_per_window = sample_interval_ns * samples_per_window
  window_ns = ns_per_window * (number_of_continuous_bits + 1)
  xedges = np.linspace(0.0, window_ns, X_BINS_PER_UI * (number_of_continuous_bits + 1) + 1)
  if number_of_continuous_bits == 1:
    gauge_time_ns = [ns_per_window * number_of_continuous_bits, ns_per_window * (number_of_continuous_bits + 0.5)]
    gauge_colors  = ["red", "side"]
  else:
    gauge_time_ns = [ns_per_window * (number_of_continuous_bits - 0.5), ns_per_window * number_of_continuous_bits, ns_per_window * (number_of_continuous_bits + 0.5)]
    gauge_colors  = ["side", "red", "side"]
  return xedges, gauge_time_ns, gauge_colors


def all_windows(continuous_bits_data):
  w = [x for runs in continuous_bits_data for channel in runs for x in channel[:20]]
  return np.concatenate(w) if w else np.zeros(1)


def generate_continuous_bits_eye_pattern(csv_name, bit_rate_mbps, samples_per_window, sample_interval_ns, continuous_bits_data, channel_names=None, text=PlotText()):
  print(f"#######################################")
  print(f" Generate Continuous Bits Eye-Pattern")
  print(f"#######################################")
  yedges = uart_voltage_edges(all_windows(continuous_bits_data))
  for a in range(len(continuous_bits_data)):
    number_of_continuous_bits = a + 1
    xedges, gauge_time_ns, gauge_colors = continuous_bits_axes(continuous_bits_data, samples_per_window, sample_interval_ns, a)
    for channel in range(len(continuous_bits_data[a])):
      windows = continuous_bits_data[a][channel]
      name = channel_names[channel] if channel_names else f"ch{channel}"
      hist = windows_histogram(windows, sample_interval_ns, xedges, yedges)
      fig, ax = plt.subplots(figsize=(8, 5))
      draw_density(ax, hist, xedges, yedges)
      for t, c in zip(gauge_time_ns, gauge_colors):
        ax.axvline(t, color="red" if c == "red" else "#cccccc", linewidth=0.8, linestyle="-" if c == "red" else "--")
      ax.set_xlim(xedges[0], xedges[-1])
      finish_uart_axes(ax, text.title(csv_name, channel, name, detail=f" (n = {number_of_continuous_bits})",
                                      info=f": {bit_rate_mbps} Mbps, {len(windows)} edges"), text)
      fig.tight_layout()
      fig.savefig(f"{csv_name}_continuous{number_of_continuous_bits}_ch{channel}.png", dpi=150)
      plt.close(fig)
