#! /usr/bin/python3

import numpy as np
import matplotlib
matplotlib.interactive(False)
import matplotlib.pyplot as plt
from eye_density import densify, voltage_quantum, voltage_edges, draw_density
from plot_text import PlotText

Y_RANGE = (-1.0, 4.0)
X_BINS_PER_UI = 400


def uart_voltage_edges(values):
  return voltage_edges(Y_RANGE, voltage_quantum(values), target_bins=250)


def folded_histogram(v, samples_per_window, sample_interval_ns, xedges, yedges):
  """Cut the waveform every bit time from sample 0 and count the traces per (time, voltage) cell."""
  s, vs = densify(v, yedges[1] - yedges[0], (xedges[1] - xedges[0]) / sample_interval_ns)
  number_of_windows = int((len(v) - 1) // samples_per_window)   # complete windows only
  keep = s < number_of_windows * samples_per_window
  x = np.mod(s[keep], samples_per_window) * sample_interval_ns
  return np.histogram2d(x, vs[keep], bins=[xedges, yedges])[0], number_of_windows


def finish_uart_axes(ax, title, text):
  ax.set_ylim(*Y_RANGE)
  ax.set_yticks([0.0, 3.3])
  ax.yaxis.set_major_formatter(plt.FormatStrFormatter('%.1f'))
  ax.set_title(title, fontsize=10)
  ax.set_xlabel(text.xlabel("Time [ns]"))
  ax.set_ylabel(text.ylabel("Voltage [V]"))


def generate_simple_eye_pattern(csv_name, bit_rate_mbps, samples_per_window, sample_interval_ns, data, channel_names=None, text=PlotText()):
  print(f"###############################")
  print(f"  Generate Simple Eye-Pattern")
  print(f"###############################")
  bit_middle_ns = samples_per_window / 2 * sample_interval_ns
  print(f"Bit Middle: {bit_middle_ns} ns")
  window_ns = samples_per_window * sample_interval_ns
  xedges = np.linspace(0.0, window_ns, X_BINS_PER_UI + 1)
  yedges = uart_voltage_edges(data)
  for channel in range(len(data[0])):
    name = channel_names[channel] if channel_names else f"ch{channel}"
    hist, windows = folded_histogram(data[:, channel], samples_per_window, sample_interval_ns, xedges, yedges)
    fig, ax = plt.subplots(figsize=(8, 5))
    draw_density(ax, hist, xedges, yedges)
    ax.axvline(bit_middle_ns, color="red", linewidth=0.8)
    ax.set_xlim(0.0, window_ns)
    finish_uart_axes(ax, text.title(csv_name, channel, name, info=f": {bit_rate_mbps} Mbps ({windows} bits)"), text)
    fig.tight_layout()
    fig.savefig(f"{csv_name}_ch{channel}.png", dpi=150)
    plt.close(fig)
