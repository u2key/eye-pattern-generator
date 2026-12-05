#! /usr/bin/python3

import numpy as np


def find_crossings(v, threshold, hysteresis):
  """Return (crossing positions in samples, rising flags). Noise inside +-hysteresis is ignored."""
  state = np.full(len(v), -1, dtype=np.int8)
  state[v > threshold + hysteresis] = 1
  state[v < threshold - hysteresis] = 0
  last_defined = np.where(state >= 0, np.arange(len(v)), 0)
  np.maximum.accumulate(last_defined, out=last_defined)
  filled = state[last_defined]
  change = np.flatnonzero((filled[1:] != filled[:-1]) & (filled[:-1] >= 0)) + 1

  above = v >= threshold
  raw = np.flatnonzero(above[1:] != above[:-1])      # crossing between raw[k] and raw[k]+1
  pos = np.searchsorted(raw, change, side="left") - 1  # last raw crossing before the state change
  valid = pos >= 0
  i = raw[pos[valid]]
  frac = (threshold - v[i]) / (v[i + 1] - v[i])
  return i + frac, filled[change[valid]] == 1
