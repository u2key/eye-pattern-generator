#! /usr/bin/python3
"""
Cut the waveform into windows that start at an edge, and sort them by how many identical
bits follow that edge (run length) according to the transmitted UART bit sequence.

Each channel is synchronised to the expected bit sequence independently (the channels have
different delays, and a channel may still be idle at the start of the capture), and is
re-synchronised when a glitch or a lost edge breaks the correspondence.
"""

import numpy as np
from get_bit_stream import get_bit_value
from edge_detection import find_crossings

BITS_PER_PATTERN = 12 * 256      # the transmitted data repeat every 256 frames
SYNC_RUNS = 40                   # runs compared when synchronising to the expected sequence
RESYNC_RUNS = 10                 # runs compared when re-synchronising after a mismatch
SYNC_TOLERANCE = 0.3             # max. mean |measured - expected| run length [bits] to accept an alignment
MISMATCH_TOLERANCE = 0.7         # |measured - expected| run length [bits] that triggers a re-sync check


def expected_runs(number_of_bits):
  """Run lengths and values of the transmitted bit sequence."""
  bits = np.array([get_bit_value(a) for a in range(number_of_bits)], dtype=np.int8)
  starts = np.concatenate([[0], np.flatnonzero(bits[1:] != bits[:-1]) + 1])
  lengths = np.diff(np.concatenate([starts, [number_of_bits]]))
  return lengths[:-1], bits[starts][:-1]   # the last run may be truncated


def _alignment_error(measured, measured_value, expected, expected_value, j, i, count):
  count = min(count, len(measured) - j, len(expected) - i)
  if count <= 0 or i < 0:
    return np.inf
  if np.any(measured_value[j:j + count] != expected_value[i:i + count]):
    return np.inf
  return np.mean(np.abs(measured[j:j + count] - expected[i:i + count]))


def _find_alignment(measured, measured_value, expected, expected_value, edge_candidates, run_candidates, count):
  best = (np.inf, None, None)
  for j in edge_candidates:
    for i in run_candidates:
      e = _alignment_error(measured, measured_value, expected, expected_value, j, i, count)
      if e < best[0]:
        best = (e, j, i)
  if best[0] > SYNC_TOLERANCE:
    return None
  return best[1], best[2]


def collect_continuous_bits_data(max_continuous_bits_length, samples_per_window, data, threshold=1.65, hysteresis=0.3):
  number_of_channels = len(data[0])
  continuous_bits_data = [[[] for _ in range(number_of_channels)] for _ in range(max_continuous_bits_length)]
  samples_per_windows = [(samples_per_window * (a + 2.0)) for a in range(max_continuous_bits_length)]

  number_of_bits = BITS_PER_PATTERN + int(len(data) / samples_per_window) + 2 * BITS_PER_PATTERN // 12
  expected, expected_value = expected_runs(number_of_bits)
  pattern_runs = int(np.count_nonzero(np.cumsum(expected) <= BITS_PER_PATTERN))

  for channel in range(number_of_channels):
    crossings, rising = find_crossings(data[:, channel], threshold, hysteresis)
    measured = np.diff(crossings) / samples_per_window       # run length after each edge [bits]
    measured_value = rising[:-1].astype(np.int8)              # level after each edge

    sync = _find_alignment(measured, measured_value, expected, expected_value,
                           range(0, 4), range(0, pattern_runs), SYNC_RUNS)
    if sync is None:
      print(f"Channel {channel}: could not synchronise to the expected bit sequence, skipped")
      continue
    j, i = sync
    print(f"Channel {channel}: synchronised at edge {j} ({crossings[j] * 1.0:.0f} samples), expected run {i}")

    windows = 0
    large_deviation = 0
    resyncs = 0
    skipped_edges = j
    while j < len(measured) and i < len(expected):
      n = int(expected[i])
      deviation = abs(measured[j] - n)
      if deviation > MISMATCH_TOLERANCE or measured_value[j] != expected_value[i]:
        # Distorted but still in step, or out of step (glitch / missed edge)?
        candidates = _find_alignment(measured, measured_value, expected, expected_value,
                                     range(j, min(j + 4, len(measured))), range(max(i - 3, 0), i + 4), RESYNC_RUNS)
        if candidates is None:
          skipped_edges += 1
          j += 1
          i += 1
          continue
        if candidates != (j, i):
          resyncs += 1
          skipped_edges += candidates[0] - j
          j, i = candidates
          continue
        large_deviation += 1
      if n > max_continuous_bits_length:
        print(f"Number of Same bits > Max Continuous Bits Length ({n} > {max_continuous_bits_length})")
      else:
        start = int(np.ceil(crossings[j]))
        end = start + int(samples_per_windows[n - 1])
        if end > len(data):
          break
        continuous_bits_data[n - 1][channel].append(data[start:end, channel].flatten())
        windows += 1
      j += 1
      i += 1
    print(f"  windows: {windows}, run length off by > {MISMATCH_TOLERANCE} bit: {large_deviation}, "
          f"re-synchronised: {resyncs}, skipped edges: {skipped_edges}")
  return continuous_bits_data
