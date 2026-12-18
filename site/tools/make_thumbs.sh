#!/bin/sh
# SPDX-FileCopyrightText: 2026 Matteo Beretta
# SPDX-License-Identifier: GPL-3.0-or-later
#
# The home page's test tiles (home.yaml tests_view: grid): img/TH_<page>.jpg,
# 600 x 400 (3:2), cut from each guide's overview photo. macOS only (sips).
# Run from site/: sh tools/make_thumbs.sh. Rerun after replacing an overview photo,
# and check the crop by eye: the offsets below follow where the object sits.
set -e
cd img
T=$(mktemp -t thumb).jpg
out() { sips -z 400 600 -s format jpeg -s formatOptions 62 "$T" --out "TH_$1.jpg" >/dev/null; }
# crop HEIGHT WIDTH [Y X]: centred unless an offset is given
crop() { if [ -n "$4" ]; then sips -c "$2" "$3" --cropOffset "$4" "$5" "$1" --out "$T" >/dev/null
         else sips -c "$2" "$3" "$1" --out "$T" >/dev/null; fi; }

crop FL_ladder-overview_PETG_VC4.jpg 800 1200;          out first-layer
crop F1_overview_PETG_VC4.jpg 1350 2025 100 188;        out temperature-tower
cp F3_overview_PETG_VC4.jpg "$T";                       out max-flow
crop F2_overview_PETG_VC4.jpg 1100 1650 250 515;         out pressure-advance
crop F4_overview_PETG_VC4.jpg 800 1200;                 out flow
# ironing: the whole 2:1 grid, padded with the photo's black to 3:2
sips -z 300 600 IR_overview_PETG_VC4.jpg --out "$T" >/dev/null
sips --padToHeightWidth 400 600 --padColor 0A0A0A -s format jpeg -s formatOptions 62 "$T" --out TH_ironing.jpg >/dev/null
cp RT_overview_PETG_VC4.jpg "$T";                       out retraction
cp DF_overview_PETG_VC4.jpg "$T";                       out dimensions-fit
crop F7_vernier-station_PETG_VC4.jpg 1000 1500;         out idex-alignment
rm -f "$T"
