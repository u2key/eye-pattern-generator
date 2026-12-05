#! /usr/bin/python3

import argparse
import os
import re
import sys
import numpy as np
import matplotlib
matplotlib.interactive(False)
import matplotlib.pyplot as plt
from load_data import *
from generate_simple_eye_pattern import *
from generate_all_channels_overlapped_eye_pattern import *
from collect_continuous_bits_data import *
from generate_continuous_bits_eye_pattern import *
from generate_all_channels_overlapped_continuous_bits_eye_pattern import *
from generate_normal_eye_pattern import *
from plot_text import PlotText, extract_channel_options


DESCRIPTION = """\
オシロスコープ (Tektronix) で保存した CSV からアイパターンを生成します。
サンプル間隔・レコード長・チャネル名などは CSV のヘッダーから読み取ります。"""

EPILOG = """\
モード (--mode):
  all     normal と uart の両方 (既定)
  normal  通常のアイパターン。波形からクロックを再生し、2 UI 幅の濃度マップで描画。
          アイ高さ・アイ幅・ジッタも表示
  uart    UART 用の図
            - 単純なアイパターン (サンプル 0 から 1 ビットごとに区切って重ねる)
            - 同じ値の連続数 n ごとのアイパターン (エッジ起点、窓 (n+1)T)
          ※ 送信データを前提とします: 1 フレーム 12 ビット (スタート + データ 8 + 偶数パリティ
             + ストップ 2)、データ値は 1,2,3,... と増加

出力ファイル (--outdir 内、<name> は CSV パスから .csv を除き / を _ に置換したもの):
  normal_eye_<name>_<CH>.png        通常のアイパターン (チャネルごと)
  <name>_ch<N>.png                  単純なアイパターン (チャネルごと)
  <name>.png                        単純なアイパターン (全チャネル重ね描き)
  <name>_continuous<n>_ch<N>.png    連続数 n のアイパターン (チャネルごと)
  <name>_continuous<n>.png          連続数 n のアイパターン (全チャネル重ね描き)

実行例:
  python3 main.py data/tx10-raw_ALL.csv
      ファイル名の tx10 から 10 Mbps とみなし、全種類の図を出力
  python3 main.py data/tx15-equ-adj_ALL.csv --mode normal --outdir out
      通常のアイパターンだけを out/ に出力
  python3 main.py capture.csv 12.5 --mode uart
      ビットレートを 12.5 Mbps と指定して UART 用の図だけを出力
  python3 main.py sine50.csv --sine-mhz 50
      50 MHz のサイン波として通常のアイパターンを出力
  python3 main.py data/tx10-raw_ALL.csv --title "200 m ツイストペア 10 Mbps" \\
      --ch0-suffix " (系統A)" --ch1-suffix " (系統B)" --ch2-suffix " (系統C)" --y-label "電圧 [V]"
      タイトルを「200 m ツイストペア 10 Mbps (系統A)」などにし、縦軸ラベルを変更

タイトルの決まり方:
  チャネルごとの図   --chN-title があればそれ、なければ (--title または自動) + (--chN-suffix または " CH名")
  全チャネルの図     --title、なければ自動
  連続数ごとの図では、ファイルを区別するため常に " (n = 3)" のように連続数を付加します。
  --title を指定した場合、自動タイトルに含まれるビットレートや本数は付きません。"""


def parse_args(argv=None):
  p = argparse.ArgumentParser(description=DESCRIPTION, epilog=EPILOG,
                              formatter_class=argparse.RawDescriptionHelpFormatter)
  p.add_argument("csv_path", metavar="CSV", help="オシロスコープで保存した CSV ファイル")
  p.add_argument("bit_rate_mbps", metavar="BIT_RATE", nargs="?", type=np.float64,
                 help="ビットレート [Mbps]。省略時はファイル名の tx<N> から取得 (例: tx10 → 10 Mbps)")

  g = p.add_argument_group("出力")
  g.add_argument("--mode", choices=["all", "normal", "uart"],
                 help="生成する図の種類 (既定: all、--sine-mhz 指定時は normal)")
  g.add_argument("--outdir", metavar="DIR", default=".", help="出力先ディレクトリ (既定: カレントディレクトリ)")

  g = p.add_argument_group("信号")
  g.add_argument("--sine-mhz", metavar="FREQ", type=np.float64,
                 help="信号を FREQ [MHz] のサイン波として扱う (半周期を 1 UI とする)。BIT_RATE は不要")

  g = p.add_argument_group("通常のアイパターン (--mode normal) の設定")
  g.add_argument("--threshold", metavar="VOLT", type=np.float64,
                 help="エッジ判定のしきい値 [V] (既定: 振幅の中点を自動で使用)")
  g.add_argument("--clock", choices=["auto", "fit", "nominal"], default="auto",
                 help="クロック再生の方法。fit: 周波数も推定、nominal: 指定レートに固定し位相のみ推定、"
                      "auto: fit を試し、ジッタが大きく推定できないときは nominal (既定: auto)")

  g = p.add_argument_group("タイトル・軸ラベル (全種類の図に共通)")
  g.add_argument("--title", metavar="TEXT", help="タイトルのベース文字列 (既定: CSV 名 + ビットレートなど)")
  g.add_argument("--chN-suffix", metavar="TEXT", dest="_doc_suffix",
                 help="チャネル N のタイトルに付ける接尾辞。N は 0 から (ch0 = CSV の最初のチャネル)。"
                      "例: --ch0-suffix \" (系統A)\" (既定: \" CH1\" のように CSV のチャネル名)。"
                      "全チャネルの図の凡例には、前後の空白と括弧を除いた接尾辞 (例: 系統A) を使用")
  g.add_argument("--chN-title", metavar="TEXT", dest="_doc_title",
                 help="チャネル N のタイトル全体を指定 (--title と接尾辞より優先)")
  g.add_argument("--x-label", metavar="TEXT", help="横軸ラベル (既定: \"Time [ns]\" など)")
  g.add_argument("--y-label", metavar="TEXT", help="縦軸ラベル (既定: \"Voltage [V]\")")

  argv = sys.argv[1:] if argv is None else argv
  argv, titles, suffixes = extract_channel_options(p, argv)
  args = p.parse_args(argv)
  if args._doc_suffix is not None or args._doc_title is not None:
    p.error("N をチャネル番号に置き換えて指定してください (例: --ch0-suffix, --ch1-title)")
  args.text = PlotText(base_title=args.title, channel_title=titles, channel_suffix=suffixes,
                       x_label=args.x_label, y_label=args.y_label)
  return args


def main():
  args = parse_args()

  csv_path = args.csv_path
  csv_name = csv_path.replace("/", "_").replace(".csv", "")
  print(f"CSV Name: {csv_name}")
  waveform = load_data(csv_path)
  print(waveform.describe())
  args.text.check_channels(waveform.number_of_channels)

  if args.sine_mhz is not None:
    window_interval_ns = 1.0e+3 / args.sine_mhz / 2.0
    print(f"Sine Frequency: {args.sine_mhz} MHz")
    mode = args.mode or "normal"
    if mode != "normal":
      print("UART specific eyes need UART data; only the normal eye is generated for a sine wave")
      mode = "normal"
  else:
    bit_rate_mbps = args.bit_rate_mbps
    if bit_rate_mbps is None:
      m = re.search(r"tx(\d+(?:\.\d+)?)", os.path.basename(csv_path))
      if m is None:
        print("Bit rate not given and not found in the file name (tx<N>)")
        exit(1)
      bit_rate_mbps = np.float64(m.group(1))
    print(f"Bit Rate: {bit_rate_mbps} Mbps")
    window_interval_ns = 1.0e+3 / bit_rate_mbps
    mode = args.mode or "all"
  print(f"Window Interval (UI): {window_interval_ns} ns")

  sample_interval_ns = waveform.sample_interval_ns
  samples_per_window = window_interval_ns / sample_interval_ns
  print(f"Samples/Window = {samples_per_window} [samples]")
  os.makedirs(args.outdir, exist_ok=True)

  if mode in ("all", "normal"):
    generate_normal_eye_pattern(csv_name, waveform, window_interval_ns, threshold=args.threshold,
                                sine_freq_mhz=args.sine_mhz, outdir=args.outdir, clock=args.clock, text=args.text)

  if mode in ("all", "uart"):
    data = waveform.data
    names = waveform.channel_names
    cwd = os.getcwd()
    os.chdir(args.outdir)
    try:
      generate_simple_eye_pattern(csv_name, bit_rate_mbps, samples_per_window, sample_interval_ns, data, names, args.text)
      generate_all_channels_overlapped_eye_pattern(csv_name, bit_rate_mbps, samples_per_window, sample_interval_ns, data, names, args.text)

      max_continuous_bits_length = 10
      continuous_bits_data = collect_continuous_bits_data(max_continuous_bits_length, samples_per_window=samples_per_window, data=data)
      generate_continuous_bits_eye_pattern(csv_name, bit_rate_mbps, samples_per_window, sample_interval_ns, continuous_bits_data, names, args.text)
      generate_all_channels_overlapped_continuous_bits_eye_pattern(csv_name, bit_rate_mbps, samples_per_window, sample_interval_ns, continuous_bits_data, names, args.text)
    finally:
      os.chdir(cwd)


if __name__ == "__main__":
  main()
