#! /usr/bin/python3
"""
Plot titles and axis labels given on the command line.

  title of a per-channel plot = (--chN-title)  or  (--title or default base) + (--chN-suffix or " <channel name>")
  title of an all-channel plot = --title or default base
  axis labels                  = --x-label / --y-label (common to all plots)

Plot-specific details that tell the files apart (e.g. "n = 3" of the run-length eyes)
are always appended; the automatic information (bit rate, counts) only to default titles.
"""

import re
from dataclasses import dataclass, field

import matplotlib
from matplotlib import font_manager

JAPANESE_FONTS = ["Noto Sans CJK JP", "IPAexGothic", "IPAGothic", "TakaoGothic", "VL Gothic",
                  "Hiragino Sans", "Yu Gothic", "Meiryo", "MS Gothic", "Noto Sans JP"]

BRACKETS = {("(", ")"), ("（", "）"), ("[", "]"), ("［", "］"), ("「", "」"), ("【", "】"), ("<", ">"), ("〈", "〉")}

CHANNEL_OPTION = re.compile(r"^--ch(\d+)-(title|suffix)(?:=(.*))?$", re.DOTALL)


def enable_japanese_font():
  """Add an installed Japanese font as a fallback so that titles / labels in Japanese are drawn."""
  installed = {f.name for f in font_manager.fontManager.ttflist}
  for name in JAPANESE_FONTS:
    if name in installed:
      # Glyph-level fallback needs an explicit family list: Latin text keeps the default font
      default = font_manager.FontProperties(family=matplotlib.rcParams["font.family"]).get_name()
      matplotlib.rcParams["font.family"] = [default, name]
      return name
  return None


@dataclass
class PlotText:
  base_title: str = None
  channel_title: dict = field(default_factory=dict)    # channel index -> title
  channel_suffix: dict = field(default_factory=dict)   # channel index -> suffix
  x_label: str = None
  y_label: str = None

  @property
  def custom_title(self):
    return self.base_title is not None or len(self.channel_title) > 0

  def title(self, default_base, channel=None, channel_name=None, detail="", info=""):
    """
    default_base : automatic base title (used when --title is not given)
    channel      : channel index for per-channel plots, None for all-channel plots
    detail       : always appended (distinguishes plots, e.g. " (n = 3)")
    info         : appended only to automatic titles (e.g. ": 10 Mbps (192 edges)")
    """
    if channel is not None and channel in self.channel_title:
      return self.channel_title[channel] + detail
    custom = self.base_title is not None
    text = self.base_title if custom else default_base
    if channel is not None:
      text += self.channel_suffix.get(channel, f" {channel_name}")
    return text + detail + ("" if custom else info)

  def legend_name(self, channel, channel_name):
    """Legend entry of a channel: its --chN-suffix without surrounding spaces / brackets, else the channel name."""
    suffix = self.channel_suffix.get(channel, "").strip()
    while len(suffix) >= 2 and (suffix[0], suffix[-1]) in BRACKETS:
      suffix = suffix[1:-1].strip()
    return suffix if suffix else channel_name

  def xlabel(self, default):
    return default if self.x_label is None else self.x_label

  def ylabel(self, default):
    return default if self.y_label is None else self.y_label

  def check_channels(self, number_of_channels):
    for kind, d in (("title", self.channel_title), ("suffix", self.channel_suffix)):
      for ch in d:
        if ch >= number_of_channels:
          print(f"Warning: --ch{ch}-{kind} is ignored (the data have {number_of_channels} channels: ch0-ch{number_of_channels - 1})")
    if any(ord(c) > 127 for c in self.all_text()) and enable_japanese_font() is None:
      print("Warning: no Japanese font found; non-ASCII characters in titles / labels may not be drawn")

  def all_text(self):
    texts = [self.base_title, self.x_label, self.y_label] + list(self.channel_title.values()) + list(self.channel_suffix.values())
    return "".join(t for t in texts if t)


def extract_channel_options(parser, argv):
  """
  Take --chN-title / --chN-suffix (any N) out of argv before argparse sees them
  (their values could otherwise be taken for the optional BIT_RATE positional).
  Returns (remaining argv, titles, suffixes).
  """
  titles, suffixes, remaining = {}, {}, []
  i = 0
  while i < len(argv):
    m = CHANNEL_OPTION.match(argv[i])
    if m is None:
      remaining.append(argv[i])
      i += 1
      continue
    channel, kind, value = int(m.group(1)), m.group(2), m.group(3)
    if value is None:
      if i + 1 >= len(argv):
        parser.error(f"argument {argv[i]}: expected one argument")
      value = argv[i + 1]
      i += 1
    (titles if kind == "title" else suffixes)[channel] = value
    i += 1
  return remaining, titles, suffixes
