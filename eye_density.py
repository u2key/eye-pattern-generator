#! /usr/bin/python3
"""
Density (2-D histogram) rendering shared by all eye diagrams.

Instead of drawing every trace as a semi-transparent line, the number of traces passing
through each (time, voltage) cell is counted and shown on a log colour scale, like the
persistence display of an oscilloscope. Counts do not saturate and rare traces stay visible.
"""

import numpy as np
from matplotlib.colors import LinearSegmentedColormap, LogNorm, to_rgb
from matplotlib.patches import Patch

# Single-hue sequential ramp (dark -> bright) for one channel on a black background
EYE_CMAP = LinearSegmentedColormap.from_list("eye", ["#06371f", "#1a8f4e", "#5fd38d", "#d9ffe8"])

# Channel identity colours for overlapped plots (validated for CVD separation on a dark surface)
CHANNEL_COLORS = ["#e76624", "#338ced", "#0aac23", "#9887ef"]


def densify(v, ybin, samples_per_xbin):
  """
  Linear interpolation between samples with enough points that consecutive points are at
  most one bin apart, so steep edges are drawn as continuous traces.
  Returns (positions in samples, values).
  """
  if len(v) < 2:
    return np.arange(len(v), dtype=np.float64), np.asarray(v, dtype=np.float64)
  dv = np.abs(np.diff(v))
  k = np.maximum(np.ceil(dv / ybin), np.ceil(1.0 / samples_per_xbin)).astype(np.int64)
  k = np.clip(k, 1, 64)
  start = np.repeat(np.arange(len(v) - 1), k)
  offset = np.arange(k.sum()) - np.repeat(np.cumsum(k) - k, k)
  s = start + offset / np.repeat(k, k)
  s = np.append(s, len(v) - 1)
  return s, np.interp(s, np.arange(len(v)), v)


def voltage_quantum(v):
  """Vertical resolution of the scope (smallest step between distinct values), 0 if unknown."""
  sample = np.asarray(v).ravel()
  if len(sample) > 200000:
    sample = sample[:: len(sample) // 200000]
  steps = np.diff(np.unique(sample))
  steps = steps[steps > 1.0e-12]
  return steps.min() if len(steps) > 0 else 0.0


def voltage_edges(y_range, quantum, target_bins=300):
  """Bin edges covering y_range; widths are a multiple of the scope resolution (no empty stripes)."""
  low, high = y_range
  width = (high - low) / target_bins
  if quantum > 0.0:
    width = max(1, np.round(width / quantum)) * quantum
    low = (np.floor(low / quantum - 0.5) + 0.5) * quantum
  bins = int(np.ceil((high - low) / width))
  return low + np.arange(bins + 1) * width


def windows_histogram(windows, sample_interval_ns, xedges, yedges):
  """Histogram of a list of waveform windows, each starting at t = 0."""
  ybin = yedges[1] - yedges[0]
  samples_per_xbin = (xedges[1] - xedges[0]) / sample_interval_ns
  xs, ys = [], []
  for w in windows:
    s, vs = densify(w, ybin, samples_per_xbin)
    xs.append(s * sample_interval_ns)
    ys.append(vs)
  if len(xs) == 0:
    return np.zeros((len(xedges) - 1, len(yedges) - 1))
  return np.histogram2d(np.concatenate(xs), np.concatenate(ys), bins=[xedges, yedges])[0]


def draw_density(ax, hist, xedges, yedges, colorbar=True):
  """One channel: log-scaled counts on a single-hue ramp."""
  ax.set_facecolor("black")
  if hist.max() <= 0:
    return None
  mesh = ax.pcolormesh(xedges, yedges, np.ma.masked_equal(hist.T, 0), cmap=EYE_CMAP,
                       norm=LogNorm(vmin=1, vmax=hist.max()), shading="flat", rasterized=True)
  if colorbar:
    ax.figure.colorbar(mesh, ax=ax, pad=0.01, label="traces / bin")
  return mesh


def draw_multi_density(ax, hists, xedges, yedges, names, colors=CHANNEL_COLORS):
  """
  Several channels: each channel is a log-scaled intensity layer in its own colour,
  blended additively on black (overlaps mix, nothing hides another channel).
  """
  ax.set_facecolor("black")
  rgb = np.zeros(hists[0].T.shape + (3,))
  for hist, color in zip(hists, colors):
    h = hist.T
    if h.max() <= 0:
      continue
    intensity = np.where(h > 0, 0.25 + 0.75 * np.log(np.maximum(h, 1)) / max(np.log(h.max()), 1.0e-9), 0.0)
    rgb += intensity[..., None] * np.array(to_rgb(color))
  ax.imshow(np.clip(rgb, 0.0, 1.0), origin="lower", aspect="auto", interpolation="nearest",
            extent=[xedges[0], xedges[-1], yedges[0], yedges[-1]])
  handles = [Patch(facecolor=c, label=n) for n, c in zip(names, colors)]
  ax.legend(handles=handles, loc="upper left", bbox_to_anchor=(1.01, 1.0), fontsize=8, frameon=False)
