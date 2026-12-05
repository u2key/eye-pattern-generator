#! /usr/bin/python3
"""
Normal (conventional) eye diagram.

  1. Threshold crossings are detected with hysteresis and interpolated to sub-sample precision.
  2. A constant-frequency clock is recovered from the crossings (least-squares fit of
     crossing time vs. UI number), so a small frequency offset between the transmitter
     and the oscilloscope does not smear the eye.
  3. The whole waveform is folded on that clock (2 UI span, eye centred at 0) and drawn
     as a density map (like an oscilloscope's persistence display).

Works for any periodic-clocked signal: NRZ/UART data (UI = 1 / bit rate) or a sine wave
(UI = half the period, i.e. a "1010..." clock pattern).
"""

import numpy as np
import matplotlib
matplotlib.interactive(False)
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap, LogNorm
from edge_detection import find_crossings


def recover_clock(crossings, ui_samples, mode="auto"):
  """
  Ideal clock: crossing = t0 + n * ui.  Returns (t0, ui, ui_numbers, residuals, used_mode) in samples.
    fit     : least-squares fit of both phase and frequency (absorbs TX / scope clock offset)
    nominal : frequency fixed to the given UI, only the phase is estimated
    auto    : fit, but fall back to nominal when the fit is unreliable (eye closed in time)
  """
  def residual(t0, ui):
    n = np.rint((crossings - t0) / ui)
    return n, crossings - (t0 + n * ui)

  def nominal():
    angle = np.angle(np.mean(np.exp(2j * np.pi * crossings / ui_samples)))
    t0 = angle / (2 * np.pi) * ui_samples
    n, res = residual(t0, ui_samples)
    return t0, ui_samples, n, res

  def fit():
    n = np.concatenate([[0.0], np.cumsum(np.rint(np.diff(crossings) / ui_samples))])
    use = np.ones(len(n), dtype=bool)
    for _ in range(5):
      ui, t0 = np.polyfit(n[use], crossings[use], 1)
      n, res = residual(t0, ui)
      use = np.abs(res) < 0.45 * ui
    return t0, ui, n, res

  if mode == "nominal":
    return (*nominal(), "nominal")
  t0, ui, n, res = fit()
  if mode == "fit":
    return t0, ui, n, res, "fit"
  outlier_ratio = np.mean(np.abs(res) >= 0.45 * ui)
  if outlier_ratio > 0.02 or abs(ui / ui_samples - 1.0) > 500.0e-6:
    print(f"  clock fit unreliable (rate offset {(ui_samples / ui - 1.0) * 1.0e+6:+.0f} ppm, "
          f"{outlier_ratio * 100:.1f} % outliers): using the nominal rate")
    return (*nominal(), "nominal")
  return t0, ui, n, res, "fit"


def _densify(v, ybin, samples_per_xbin):
  """Linear interpolation with enough points that consecutive points are <= 1 bin apart."""
  dv = np.abs(np.diff(v))
  k = np.maximum(np.ceil(dv / ybin), np.ceil(1.0 / samples_per_xbin)).astype(np.int64)
  k = np.clip(k, 1, 64)
  start = np.repeat(np.arange(len(v) - 1), k)
  offset = np.arange(k.sum()) - np.repeat(np.cumsum(k) - k, k)
  s = start + offset / np.repeat(k, k)
  return s, np.interp(s, np.arange(len(v)), v)


X_BINS = 600   # over 2 UI


def analyze_channel(v, sample_interval_ns, ui_ns, threshold=None, hysteresis_ratio=0.1, clock="auto"):
  lo, hi = np.percentile(v, [2.0, 98.0])
  if threshold is None:
    threshold = (lo + hi) / 2.0
  hysteresis = (hi - lo) * hysteresis_ratio
  crossings, rising = find_crossings(v, threshold, hysteresis)
  if len(crossings) < 10:
    return None
  ui_samples = ui_ns / sample_interval_ns
  t0, ui_fit, n, residuals, used_clock = recover_clock(crossings, ui_samples, clock)
  inlier = np.abs(residuals) < 0.45 * ui_fit

  # Vertical bins: a multiple of the scope's voltage resolution (avoids empty stripes)
  vmin, vmax = np.percentile(v, [0.01, 99.99])
  pad = (vmax - vmin) * 0.15
  y_range = (vmin - pad, vmax + pad)
  steps = np.diff(np.unique(v))
  quantum = steps.min() if len(steps) > 0 else 0.0
  ybin = (y_range[1] - y_range[0]) / 300.0
  if quantum > 0.0:
    ybin = max(1, np.round(ybin / quantum)) * quantum
    y_range = (np.floor(y_range[0] / quantum - 0.5) * quantum + quantum / 2, y_range[1])
  y_bins = int(np.ceil((y_range[1] - y_range[0]) / ybin))
  y_range = (y_range[0], y_range[0] + y_bins * ybin)

  first, last = int(np.ceil(crossings[0])), int(np.floor(crossings[-1]))
  s, vs = _densify(v[first:last + 1], ybin, ui_fit * 2.0 / X_BINS)
  s = s + first
  phase = (s - t0) / ui_fit          # crossings at integers
  x = np.mod(phase, 1.0) - 0.5        # eye centre at 0, crossings at +-0.5 UI

  # Levels / eye height in the central 10 % of the UI (original samples only)
  xs = np.mod((np.arange(first, last + 1) - t0) / ui_fit, 1.0) - 0.5
  vo = v[first:last + 1]
  centre = np.abs(xs) < 0.05
  ones = vo[centre & (vo >= threshold)]
  zeros = vo[centre & (vo < threshold)]
  metrics = {
    "threshold": threshold,
    "clock": used_clock,
    "ui_ns": ui_fit * sample_interval_ns,
    "nominal_ui_ns": ui_ns,
    "clock_offset_ppm": (ui_ns / (ui_fit * sample_interval_ns) - 1.0) * 1.0e+6,
    "crossings": len(crossings),
    "outliers": int(np.count_nonzero(~inlier)),
    "jitter_rms_ns": np.std(residuals[inlier]) * sample_interval_ns,
    "jitter_pp_ns": np.ptp(residuals[inlier]) * sample_interval_ns,
    "y_range": y_range,
    "y_bins": y_bins,
  }
  if len(ones) > 0 and len(zeros) > 0:
    metrics.update({
      "level_high": np.median(ones),
      "level_low": np.median(zeros),
      "amplitude_pp": np.median(ones) - np.median(zeros),
      "eye_height": np.min(ones) - np.max(zeros),
    })
  metrics["eye_width_ns"] = max(0.0, metrics["ui_ns"] - metrics["jitter_pp_ns"])
  return x, vs, metrics


def format_metrics(m, units="V", sine=False):
  lines = []
  if sine:
    lines.append(f"freq      {1.0e+3 / (2.0 * m['ui_ns']):.4f} MHz")
  else:
    lines.append(f"rate      {1.0e+3 / m['ui_ns']:.4f} Mbps")
  if m["clock"] == "fit":
    lines.append(f"clock     fitted ({m['clock_offset_ppm']:+.0f} ppm vs nominal)")
  else:
    lines.append(f"clock     nominal rate (phase only)")
  if "amplitude_pp" in m:
    lines.append(f"ampl p-p  {m['amplitude_pp']:.3f} {units}")
    lines.append(f"eye H     {m['eye_height']:.3f} {units}")
  lines.append(f"eye W     {m['eye_width_ns']:.2f} ns ({m['eye_width_ns'] / m['ui_ns'] * 100:.0f} %UI)")
  lines.append(f"jitter    {m['jitter_rms_ns']:.3f} ns rms / {m['jitter_pp_ns']:.2f} ns p-p")
  lines.append(f"edges     {m['crossings']} ({m['outliers']} outliers)")
  return "\n".join(lines)


EYE_CMAP = LinearSegmentedColormap.from_list("eye", ["#06371f", "#1a8f4e", "#5fd38d", "#d9ffe8"])


def generate_normal_eye_pattern(csv_name, waveform, ui_ns, threshold=None, sine_freq_mhz=None, outdir=".", clock="auto"):
  print(f"###############################")
  print(f"  Generate Normal Eye-Pattern")
  print(f"###############################")
  sine = sine_freq_mhz is not None
  results = []
  for channel in range(waveform.number_of_channels):
    name = waveform.channel_names[channel]
    units = waveform.vertical_units[channel] if channel < len(waveform.vertical_units) else "V"
    v = waveform.data[:, channel]
    print(f"--- {name}")
    result = analyze_channel(v, waveform.sample_interval_ns, ui_ns, threshold, clock=clock)
    if result is None:
      print(f"{name}: not enough threshold crossings, skipped")
      continue
    x, vs, m = result
    text = format_metrics(m, units, sine)
    print(f"threshold {m['threshold']:.3f} {units}")
    print(text)
    results.append((name, m))

    # Display both neighbouring copies so the 2 UI window is filled
    xx = np.concatenate([x, x - 1.0, x + 1.0])
    yy = np.concatenate([vs, vs, vs])
    y_range = m["y_range"]
    hist, xedges, yedges = np.histogram2d(xx, yy, bins=[X_BINS, m["y_bins"]], range=[[-1.0, 1.0], y_range])

    fig, ax = plt.subplots(figsize=(11, 5))
    ax.set_facecolor("black")
    ax.pcolormesh(xedges * m["ui_ns"], yedges, np.ma.masked_equal(hist.T, 0),
                  cmap=EYE_CMAP, norm=LogNorm(vmin=1, vmax=hist.max()), shading="flat", rasterized=True)
    ax.axhline(m["threshold"], color="#888888", linewidth=0.8, linestyle="--")
    ax.axvline(0.0, color="red", linewidth=0.8)
    for edge in (-0.5, 0.5):
      ax.axvline(edge * m["ui_ns"], color="#888888", linewidth=0.6, linestyle=":")
    ax.text(1.02, 1.0, text, transform=ax.transAxes, va="top", ha="left",
            family="monospace", fontsize=8, color="black",
            bbox=dict(facecolor="white", edgecolor="#bbbbbb"))
    ax.set_xlim(-m["ui_ns"], m["ui_ns"])
    ax.set_ylim(*y_range)
    ax.set_xlabel("Time from eye centre [ns]  (span = 2 UI)")
    ax.set_ylabel(f"Voltage [{units}]")
    if sine:
      ax.set_title(f"{csv_name} {name}: {sine_freq_mhz:g} MHz sine")
    else:
      ax.set_title(f"{csv_name} {name}: {1.0e+3 / ui_ns:g} Mbps")
    fig.tight_layout()
    fig.savefig(f"{outdir}/normal_eye_{csv_name}_{name}.png", dpi=150)
    plt.close(fig)
  return results
