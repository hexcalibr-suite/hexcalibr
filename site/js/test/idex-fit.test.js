// SPDX-FileCopyrightText: 2026 Matteo Beretta
// SPDX-License-Identifier: GPL-3.0-or-later
//
// Tests for the IDEX card maths (IDEX_FIT in sitegen/render.py). The readings come from the
// geometry of the printed scales, read the way the guide says: the label next to the T0 tick.
//   node hexcalibr/site/js/test/idex-fit.test.js
'use strict';
var assert = require('assert');
var fs = require('fs');
var path = require('path');

var py = fs.readFileSync(path.join(__dirname, '..', '..', 'sitegen', 'render.py'), 'utf8');
var code = /\nIDEX_FIT = """([\s\S]*?)"""/.exec(py)[1].replace(/\\\\/g, '\\');
var FIT = new Function(code + '\nreturn IDEX_FIT;')();

// T0 tick n at n * pitch, T1 tick m at m * (pitch - step) + offset: the label of the best pair
function read(offset, pitch, step, half) {
  var best = null;
  for (var n = -half; n <= half; n++) {
    for (var m = -half; m <= half; m++) {
      var gap = Math.abs(m * (pitch - step) + offset - n * pitch);
      if (!best || gap < best.gap - 1e-9) { best = { gap: gap, n: n }; }
    }
  }
  return best.n * step;
}

var count = 0;
for (var i = -20; i <= 20; i++) {
  if (Math.abs(i) === 11) { continue; }   // 0.55 sits between the two windows: no tick lines up
  var truth = i * 0.05, r = FIT.combine(read(truth, 1.10, 0.05, 10), read(truth, 2.80, 0.20, 5));
  assert(Math.abs(r.v - truth) < 1e-6, 'true ' + truth.toFixed(2) + ' gives ' + r.v);
  assert(!r.warn, 'true ' + truth.toFixed(2) + ' warns');
  count++;
}
assert(Math.abs(read(0.6, 1.10, 0.05, 10) + 0.45) < 1e-9, 'the guide says +0.60 seems to read -0.45');
console.log(count + ' offsets from -1.00 to +1.00: all passed');
