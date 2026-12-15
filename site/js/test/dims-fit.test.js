// SPDX-FileCopyrightText: 2026 Matteo Beretta
// SPDX-License-Identifier: GPL-3.0-or-later
//
// Tests for the maths of the dimensions-and-fit card (DIMS_FIT in sitegen/render.py).
//   node hexcalibr/site/js/test/dims-fit.test.js
'use strict';
var assert = require('assert');
var fs = require('fs');
var path = require('path');

var py = fs.readFileSync(path.join(__dirname, '..', '..', 'sitegen', 'render.py'), 'utf8');
var code = /\nDIMS_FIT = """([\s\S]*?)"""/.exec(py)[1].replace(/\\\\/g, '\\');
var FIT = new Function(code + '\nreturn DIMS_FIT;')();
var count = 0;

function near(a, b, tol, what) { assert(Math.abs(a - b) < tol, what + ': ' + a + ', expected ' + b); count++; }
function kinds(r) { return r.notes.map(function (n) { return n.k + (n.side || ''); }).join(' '); }

// The printed triangle, as a caliper sees it. The model's side k (unit vector u) comes out as |A u| times
// its length, A = [[1 + ex, g], [0, 1 + ey]] (x' = (1 + ex) x + g y), and every wall face sits `wall` further
// out: outside = 104 |A u| + 2 wall, inside = 96 |A u| - 2 wall.
function print(ex, ey, g, wall) {
  var out = [], inn = [];
  [0, 60, 120].forEach(function (deg) {
    var a = deg * Math.PI / 180, x = (1 + ex) * Math.cos(a) + g * Math.sin(a), y = (1 + ey) * Math.sin(a);
    var k = Math.sqrt(x * x + y * y);
    out.push(104 * k + 2 * wall); inn.push(96 * k - 2 * wall);
  });
  return { out: out, inn: inn };
}
function tri(p, current) { return FIT.triangle({ out: p.out, inn: p.inn, current: current }); }

// 1. exact cases
var r = tri({ out: [104, 104, 104], inn: [96, 96, 96] }, 0);
assert(r.complete); count++;
near(r.mean, 100, 1e-12, 'perfect part: mean');
assert.strictEqual(r.shrink, 0); assert.strictEqual(r.keep, true); assert.strictEqual(r.xy, null);
assert.strictEqual(r.axisShown, false); assert.strictEqual(r.skewShown, false); count += 5;
assert.strictEqual(kinds(r), '', 'a perfect part has no notes'); count++;

// the guide's example: 103.80 and 95.60 on every side
r = tri({ out: [103.8, 103.8, 103.8], inn: [95.6, 95.6, 95.6] }, 0);
near(r.mean, 99.70, 1e-9, 'example: mean');
assert.strictEqual(r.shrink, 0.3); assert.strictEqual(r.keep, false); count += 2;
near(r.wall, 0.056, 1e-9, 'example: wall error');
assert.strictEqual(r.xy, -0.06, 'example: correction'); count++;
// shrinkage does not hide a wall error: 1 % and 0.05 mm still give the correction
r = tri(print(-0.01, -0.01, 0, 0.05), 0);
near(r.wall, 0.05, 1e-9, 'wall error with 1 % of shrinkage'); assert.strictEqual(r.xy, -0.05); count++;

// a wall error alone leaves the mean where it is and comes back with its sign reversed
r = tri(print(0, 0, 0, 0.06), 0);
near(r.mean, 100, 1e-9, 'wall only: mean');
near(r.wall, 0.06, 1e-9, 'wall only: wall error');
assert.strictEqual(r.xy, -0.06); assert.strictEqual(r.shrink, 0); count += 2;
assert.strictEqual(kinds(r), 'xyfit', 'a wall correction warns about the ladder'); count++;
r = tri(print(0, 0, 0, -0.08), 0);
assert.strictEqual(r.xy, 0.08, 'walls too far in: a positive correction'); count++;
// exactly at the limit: 0.05 mm is corrected, 0.0499 is not
assert.strictEqual(tri(print(0, 0, 0, 0.05), 0).xy, -0.05); count++;
assert.strictEqual(tri(print(0, 0, 0, 0.0499), 0).xy, null); count++;

// uniform shrinkage of 0.45 %, nothing in the profile, no value typed: the card assumes 0 and says so
r = tri(print(-0.0045, -0.0045, 0, 0), null);
assert.strictEqual(r.shrink, 0.45); assert.strictEqual(kinds(r), 'current0'); count += 2;
near(r.wall, 0, 1e-9, 'shrinkage alone is no wall error');
assert.strictEqual(r.xy, null); count++;

// a misread side: the owner's first print (PETG, 15 Dec 2026). The first inside reading of side 2 was 0.07 low;
// its wall error stood 0.04 apart from the others and made a skew of -0.13 out of nothing. Measured again, no note.
r = tri({ out: [103.72, 103.86, 103.87], inn: [95.73, 95.70, 95.92] }, 0);
assert.strictEqual(kinds(r), 'spread2', 'the misread side is named'); count++;
assert(r.complete && r.skewShown); count++;                       // the results still show, with the note above them
r = tri({ out: [103.72, 103.86, 103.87], inn: [95.75, 95.77, 95.90] }, 0);
assert.strictEqual(kinds(r), '', 'measured again: no note'); count++;
near(r.shrink, 0.19, 1e-9, 'measured again: shrinkage');
assert.strictEqual(r.skewShown, false); count++;
// skew, X/Y and shrinkage never change the wall error of a side, so they never raise the note
r = tri(print(-0.006, -0.002, 0.004, 0.03), 0);
near(r.spread, 0, 1e-9, 'a sheared, anisotropic part with fat walls: same wall error on every side');
assert.strictEqual(kinds(r).indexOf('spread'), -1); count++;
// the odd side is found wherever it is
[0, 1, 2].forEach(function (k) {
  var p = print(-0.003, -0.003, 0, 0.01);
  p.inn[k] -= 0.2;
  assert.strictEqual(kinds(tri(p, 0)), 'spread' + (k + 1), 'odd side ' + (k + 1)); count++;
});

// 2. the round trip: the filament keeps 99.55 % of its size, whatever the profile holds while printing.
// PrusaSlicer prints the model 100 / (100 - c) times larger; the new value must always be 0.45.
[0, 0.2, 0.45, 0.8, -0.3, 2].forEach(function (c) {
  var k = 0.9955 * 100 / (100 - c) - 1;
  var x = tri(print(k, k, 0, 0.02), c);
  assert.strictEqual(x.shrink, 0.45, 'round trip from ' + c + ' gives ' + x.shrink); count++;
  assert.strictEqual(x.keep, c === 0.45, 'keep only when the profile is already right (' + c + ')'); count++;
});
// and with the new value in the profile the next print measures 100.00
r = tri(print(0.9955 * 100 / (100 - 0.45) - 1, 0.9955 * 100 / (100 - 0.45) - 1, 0, 0), 0.45);
near(r.mean, 100, 1e-9, 'after the correction: mean');

// a part larger than the model: negative value, with a note
r = tri(print(0.002, 0.002, 0, 0), 0);
assert.strictEqual(r.shrink, -0.2); assert.strictEqual(kinds(r), 'negative'); count += 2;

// 3. X against Y and skew: recovered from the three sides, shown only above the noise limit
r = tri(print(-0.002, -0.005, 0, 0.03), 0);
near(r.x, 99.8, 1e-3, 'X scale'); near(r.y, 99.5, 1e-3, 'Y scale'); near(r.axis, 0.3, 1e-3, 'X against Y');
assert.strictEqual(r.axisShown, true); assert.strictEqual(r.skewShown, false); count += 2;
near(r.skew, 0, 1e-9, 'no skew');
near(r.wall, 0.03, 1e-9, 'wall error with a scale error');
r = tri(print(-0.003, -0.003, 0.0009, 0), 0);
assert.strictEqual(r.skewShown, false, '0.09 mm per 100 mm stays hidden'); count++;
assert.strictEqual(r.axisShown, false); count++;
r = tri(print(-0.003, -0.003, 0.0011, 0), 0);
assert.strictEqual(r.skewShown, true, '0.11 mm per 100 mm is shown'); count++;
near(r.skew, 0.11, 1e-3, 'skew in mm per 100 mm');
r = tri(print(0, -0.0009, 0, 0), 0);
assert.strictEqual(r.axisShown, false, '0.09 % of X against Y stays hidden'); count++;
// a caliper that reads 0.03 mm off on one reading must not raise either flag
r = tri({ out: [104.03, 104, 104], inn: [96, 96, 96] }, 0);
assert.strictEqual(r.axisShown, false); assert.strictEqual(r.skewShown, false); count += 2;

// 4. the skew sign and size against Klipper's own calc_skew_factor (klippy/extras/skew_correction.py):
//   def calc_skew_factor(ac, bd, ad):
//       side = math.sqrt(2*ac*ac + 2*bd*bd - 4*ad*ad) / 2.
//       return math.tan(math.pi/2 - math.acos((ac*ac - side*side - ad*ad) / (2*side*ad)))
// Klipper then moves x by -y * factor (calc_skew), so a printer that prints x' = x + g y needs factor = +g.
function calcSkewFactor(ac, bd, ad) {
  var s = Math.sqrt(2 * ac * ac + 2 * bd * bd - 4 * ad * ad) / 2;
  return Math.tan(Math.PI / 2 - Math.acos((ac * ac - s * s - ad * ad) / (2 * s * ad)));
}
// Klipper's test square printed by the same printer: A at the origin, C the opposite corner, and AD either
// the side along X or the side along Y (the docs only ask for corner A towards the origin)
function square(ex, ey, g, alongX) {
  function P(x, y) { return [(1 + ex) * x + g * y, (1 + ey) * y]; }
  function d(p, q) { return Math.sqrt((p[0] - q[0]) * (p[0] - q[0]) + (p[1] - q[1]) * (p[1] - q[1])); }
  var A = P(0, 0), C = P(100, 100), D = alongX ? P(100, 0) : P(0, 100), B = alongX ? P(0, 100) : P(100, 0);
  return calcSkewFactor(d(A, C), d(B, D), d(A, D));
}
[0.003, -0.003, 0.0012, -0.0007, 0.01].forEach(function (g) {
  var x = tri(print(0, 0, g, 0.02), 0);
  [true, false].forEach(function (alongX) {
    var klipper = square(0, 0, g, alongX);
    near(klipper, g, 1e-9, 'Klipper measures the shear it will remove');
    near(x.skew / 100, klipper, 2e-5, 'the triangle and Klipper\'s square agree, sign included (' + g + ')');
  });
  var m = /^SET_SKEW XY=([\d.]+),([\d.]+),([\d.]+)$/.exec(x.setSkew);
  assert(m, 'SET_SKEW line: ' + x.setSkew); count++;
  near(calcSkewFactor(+m[1], +m[2], +m[3]), x.skew / 100, 2e-5, 'the SET_SKEW line gives the same factor back');
  assert.strictEqual(+m[1] > +m[2], g > 0, 'side 2 longer than side 3: AC longer than BD'); count++;
});
// a skew does not disturb shrinkage, and a scale error does not look like skew
r = tri(print(-0.004, -0.004, 0.004, 0), 0);
assert.strictEqual(r.shrink, 0.4); count++;
near(tri(print(-0.002, -0.006, 0.002, 0), 0).skew, 0.2, 2e-3, 'skew with X and Y at different scales');
assert.strictEqual(FIT.setSkew(0), 'SET_SKEW XY=141.421,141.421,100.000'); count++;

// 5. missing readings: nothing is worked out until the six are there, and no blame before
r = FIT.triangle({ out: [null, null, null], inn: [null, null, null], current: null });
assert.strictEqual(r.complete, false); assert.strictEqual(kinds(r), ''); count += 2;
r = FIT.triangle({ out: [103.8, 103.8, null], inn: [95.6, null, null], current: 0 });
assert.strictEqual(r.complete, false); assert.strictEqual(kinds(r), 'missing'); count += 2;
near(r.sides[0].size, 99.7, 1e-9, 'a finished side shows its size');
assert.strictEqual(r.sides[1].note, 'missing'); assert.strictEqual(r.mean, undefined); count += 2;

// 6. implausible readings
r = FIT.triangle({ out: [95.6, 103.8, 103.8], inn: [103.8, 95.6, 95.6], current: 0 });
assert.strictEqual(r.complete, false); assert.strictEqual(kinds(r), 'swapped1'); count += 2;
r = FIT.triangle({ out: [103.8, 108, 103.8], inn: [95.6, 95.6, 90], current: 0 });
assert.strictEqual(kinds(r), 'range_out2 range_in3'); assert.strictEqual(r.complete, false); count += 2;
r = FIT.triangle({ out: [103.8, 103.8, 103.8], inn: [95.6, 103.8, 95.6], current: 0 });
assert.strictEqual(kinds(r), 'range_in2', 'the outside reading typed twice'); count++;
r = FIT.triangle({ out: [103.8, NaN, 103.8], inn: [95.6, 95.6, 95.6], current: 0 });
assert.strictEqual(kinds(r), 'bad2'); count++;
r = tri(print(0, 0, 0, 0), 30);
assert.strictEqual(kinds(r), 'current'); assert.strictEqual(r.complete, false); count += 2;
r = tri(print(0, 0, 0, 0), NaN);
assert.strictEqual(kinds(r), 'current'); count++;

// 7. the fits table. Ladder and thread labels as in hexcalibr-core dimensions_fit.toml
var LADDER = [-10, -5, 0, 5, 10, 15, 20, 30, 40];
function row(res, id) { return res.rows.filter(function (x) { return x.id === id; })[0]; }
var f = FIT.fits({ round: [10, 20], flat: [5, 15], metal: 5, thread: 15, bite: 2.8, pass: 3.4 }, LADDER);
assert.deepStrictEqual(f.notes, []); count++;
near(row(f, 'round_press').side, 0.10, 1e-12, 'round press per side');
near(row(f, 'round_press').dia, 0.20, 1e-12, 'round press on the diameter');
assert.deepStrictEqual(row(f, 'round_slide').labels, [15]); count++;
near(row(f, 'round_slide').dia[0], 0.30, 1e-12, 'round sliding on the diameter');
near(row(f, 'round_free').dia, 0.40, 1e-12, 'round free on the diameter');
assert.deepStrictEqual(row(f, 'flat_slide').labels, [10]); count++;
near(row(f, 'metal').hole, 6.10, 1e-12, 'hole for a 6 mm metal part');
near(row(f, 'thread').side, 0.15, 1e-12, 'thread face offset');
assert.strictEqual(row(f, 'bite').dia, 2.8); assert.strictEqual(row(f, 'pass').dia, 3.4); count += 2;
assert.strictEqual(row(f, 'bite').side, undefined, 'a screw hole is a diameter, not a gap'); count++;
// several places between press and free; none; the same place for both
f = FIT.fits({ round: [5, 30] }, LADDER);
assert.deepStrictEqual(row(f, 'round_slide').labels, [10, 15, 20]); count++;
f = FIT.fits({ round: [15, 20] }, LADDER);
assert.deepStrictEqual(row(f, 'round_slide').labels, []); assert.deepStrictEqual(f.notes, []); count += 2;
f = FIT.fits({ flat: [20, 20] }, LADDER);
assert.deepStrictEqual(f.notes, [{ k: 'same', row: 'flat' }]); count++;
// press larger than free: no sliding row, a note
f = FIT.fits({ round: [30, 10] }, LADDER);
assert.strictEqual(row(f, 'round_slide'), undefined); assert.deepStrictEqual(f.notes, [{ k: 'order', row: 'round' }]); count += 2;
// nothing dropped out, even at 40; only part of the card filled in
f = FIT.fits({ round: [20, 'none'], metal: null, thread: null }, LADDER);
assert.strictEqual(row(f, 'round_free').none, true); assert.strictEqual(row(f, 'round_slide'), undefined);
assert.strictEqual(f.rows.length, 2); count += 3;
assert.deepStrictEqual(FIT.fits({}, LADDER), { rows: [], notes: [] }); count++;
// below zero (v0.1.2): the owner's ladder reprint, PETG, 15 Dec 2026: -10 no, -05 press, 00 slides, 10 free
f = FIT.fits({ round: [-5, 10] }, LADDER);
near(row(f, 'round_press').side, -0.05, 1e-12, 'press at -05: per side');
near(row(f, 'round_press').dia, -0.10, 1e-12, 'press at -05: on the diameter');
assert.deepStrictEqual(row(f, 'round_slide').labels, [0, 5]); count++;
// the screw bites in a larger hole than the one it slides through: a note
assert.deepStrictEqual(FIT.fits({ bite: 3.4, pass: 3.0 }, LADDER).notes, [{ k: 'screw' }]); count++;
assert.deepStrictEqual(FIT.fits({ bite: 3.0, pass: 3.0 }, LADDER).notes, [{ k: 'screw' }]); count++;
// label 00 is a place like the others
near(row(FIT.fits({ round: [0, 10] }, LADDER), 'round_press').dia, 0, 1e-12, 'press at 00');

console.log(count + ' checks: all passed');
