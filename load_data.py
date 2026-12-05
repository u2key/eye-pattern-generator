#! /usr/bin/python3

import csv
from dataclasses import dataclass, field

import numpy as np


@dataclass
class Waveform:
  """Waveform captured by an oscilloscope and the acquisition settings read from the CSV header."""
  path: str
  model: str
  channel_names: list
  sample_interval_s: np.float64
  record_length: int
  zero_index: np.float64
  vertical_units: list
  data: np.ndarray            # shape = (samples, channels), unit = vertical_units
  header: dict = field(default_factory=dict)

  @property
  def sample_interval_ns(self):
    return self.sample_interval_s * 1.0e+9

  @property
  def sample_rate_gsps(self):
    return 1.0 / self.sample_interval_s * 1.0e-9

  @property
  def number_of_channels(self):
    return self.data.shape[1]

  @property
  def time_ns(self):
    # Tektronix: the sample at "Zero Index" is t = 0 (the trigger point)
    return (np.arange(len(self.data)) - self.zero_index) * self.sample_interval_ns

  def describe(self):
    return (f"Model           : {self.model}\n"
            f"Channels        : {', '.join(self.channel_names)}\n"
            f"Sample Interval : {self.sample_interval_ns:g} ns\n"
            f"Sample Rate     : {self.sample_rate_gsps:g} GS/s\n"
            f"Record Length   : {self.record_length} samples ({self.record_length * self.sample_interval_ns * 1.0e-3:g} us)\n"
            f"Zero Index      : {self.zero_index:g}\n"
            f"Vertical Units  : {', '.join(self.vertical_units)}")


def _parse_header(rows):
  """Header rows look like 'Key,Value,,Key,Value,,...' (one Key/Value pair per channel)."""
  header = {}
  for row in rows:
    for i in range(0, len(row), 3):
      key = row[i].strip()
      if key == "" or i + 1 >= len(row):
        continue
      header.setdefault(key, []).append(row[i + 1].strip())
  return header


def load_data(csv_path):
  # Find the column header line ("TIME,CH1,CH2,...") and read everything above it as the header
  header_rows = []
  with open(csv_path, "r", newline="") as f:
    r = csv.reader(f)
    for row in r:
      if len(row) > 0 and row[0].strip().upper() == "TIME":
        column_names = [c.strip() for c in row[1:] if c.strip() != ""]
        break
      header_rows.append(row)
    else:
      print(f"{csv_path}: column header line (TIME,...) not found")
      exit(1)
  data_start_line = len(header_rows) + 1
  header = _parse_header(header_rows)

  values = np.loadtxt(csv_path, delimiter=",", skiprows=data_start_line, dtype=np.float64, ndmin=2)
  time_s = values[:, 0]
  data = values[:, 1:1 + len(column_names)]

  # Sample interval: header first, TIME column as a fallback / cross-check
  measured_interval_s = np.median(np.diff(time_s)) if len(time_s) > 1 else np.nan
  if "Sample Interval" in header:
    intervals = np.array(header["Sample Interval"], dtype=np.float64)
    if not np.allclose(intervals, intervals[0]):
      print(f"Sample Interval differs between channels: {intervals}")
      exit(1)
    sample_interval_s = intervals[0]
    if np.isfinite(measured_interval_s) and not np.isclose(measured_interval_s, sample_interval_s, rtol=1.0e-3):
      print(f"Warning: Sample Interval in header ({sample_interval_s:g} s) != TIME column step ({measured_interval_s:g} s)")
  elif np.isfinite(measured_interval_s):
    print("Warning: Sample Interval not found in header, using the TIME column step")
    sample_interval_s = measured_interval_s
  else:
    print("Sample Interval not found")
    exit(1)

  record_length = len(data)
  if "Record Length" in header:
    declared = int(float(header["Record Length"][0]))
    if declared != record_length:
      print(f"Warning: Record Length in header ({declared}) != number of data rows ({record_length})")

  if "Zero Index" in header:
    zero_index = np.float64(header["Zero Index"][0])
  else:
    zero_index = -time_s[0] / sample_interval_s

  channel_names = header.get("Channel", column_names)
  if len(channel_names) != data.shape[1]:
    channel_names = column_names
  vertical_units = header.get("Vertical Units", ["V"] * data.shape[1])

  return Waveform(path=csv_path,
                  model=header.get("Model", ["unknown"])[0],
                  channel_names=channel_names,
                  sample_interval_s=np.float64(sample_interval_s),
                  record_length=record_length,
                  zero_index=zero_index,
                  vertical_units=vertical_units,
                  data=data,
                  header=header)
