// SPDX-FileCopyrightText: 2026 Matteo Beretta
// SPDX-License-Identifier: GPL-3.0-or-later
//
// Tests for the pressure-advance scorecard rule (SCORE_BANDS in sitegen/render.py), run on the
// real script with a minimal stand-in for the page. Run:
//   node hexcalibr/site/js/test/score-bands.test.js
'use strict';
var fs = require('fs');
var path = require('path');

var py = fs.readFileSync(path.join(__dirname, '..', '..', 'sitegen', 'render.py'), 'utf8');
var code = /\nSCORE_BANDS = """([\s\S]*?)"""/.exec(py)[1].replace(/\\\\/g, '\\');
var COLS = ['tip90', 'tip45', 'inner', 'straight', 'seam', 'hex120'];   // the card's column order
var failures = 0;

function element() {
  var on = {};
  return { textContent: '', dataset: {}, hidden: false, value: '',
    addEventListener: function (t, f) { on[t] = f; }, fire: function (t, e) { on[t](e); },
    setAttribute: function () {}, classList: { s: {}, add: function (c) { this.s[c] = 1; },
      remove: function (c) { delete this.s[c]; } } };
}

// rows: one string per band in COLS order: P pass, L low, H high, - not scored, . blank
function pick(rows, variant, typed) {
  var ids = { preset: element(), esito: element(), fine: element(), scheda: element() };
  var tr = rows.map(function (marks, i) {
    var r = element(), vote = element(), input = element();
    input.value = typed === false ? '' : (i * 0.02).toFixed(3);
    var cells = COLS.map(function (f, j) {
      var c = element(), m = marks[j];
      c.dataset = { f: f, v: m === '.' ? '' : m };
      if (f === 'inner') { c.dataset.count = '0'; }
      return c;
    });
    r.querySelectorAll = function () { return cells; };
    r.querySelector = function (q) { return q === '.voto' ? vote : input; };
    return r;
  });
  ids.scheda.dataset = { words: JSON.stringify({ best: 'band %s PA %s', tie: 'tie', novalue: 'band %s, no file', edge: 'edge', low_fine: 'low fine', low_coarse: 'low coarse',
    high_fine: 'high fine', high_coarse: 'high coarse', none: 'none', odd: 'check %s', fine: '' }),
    presets: JSON.stringify({ f: { v: rows.map(function (x, i) { return (i * 0.02).toFixed(3); }), fw: 'klipper', 'var': variant } }) };
  ids.scheda.querySelectorAll = function () { return tr; };
  new Function('document', 'window', code)({ getElementById: function (id) { return ids[id] || null; } }, {});
  if (variant) { ids.preset.value = 'f'; ids.preset.fire('change'); }
  ids.scheda.fire('input');
  var best = tr.findIndex(function (r) { return r.classList.s.migliore; }) + 1;
  return { band: best, text: ids.esito.textContent };
}

function check(name, rows, band, text, variant, typed) {
  var got = pick(rows, variant, typed), good = got.band === band && (text === undefined || got.text === text);
  if (!good) { failures++; }
  console.log((good ? 'ok   ' : 'FAIL ') + name + ' -> band ' + got.band + ' "' + got.text + '"');
}

//                                       90 45 in st se 120
check('a user card, 2026-12-13: L on the straights of bands 1-2',
  ['PL.L..', 'PL.L-.', 'PP....', '.P....', '......', 'L.....', '......', '......', '......'], 3, 'band 3 PA 0.040 check 6');
check('the owner\'s card, 2026-12-14: a band just below an L is skipped',
  ['PPLPL.', 'PP.L..', 'PPPPPP', '......'], 3, 'band 3 PA 0.040');
check('an H below the pick is reported', ['PP.H..', 'PP.P..', 'H.....'], 2, 'band 2 PA 0.020 check 1');
check('L on the 45 degree tip alone does not rule a band out',
  ['LL.L..', 'PL.P..', 'H.....'], 2, 'band 2 PA 0.020');
check('a blank or not-scored straight does not rule a band out',
  ['L.....', 'PP.-..', 'H.....'], 2);
check('tie: the band above with as many passes wins',
  ['L.....', 'PP.P..', 'PP.P..', 'H.....'], 3, 'band 3 PA 0.040 tie');
check('only a band under an L is left: suggested, with a warning',
  ['L.....', 'P..P..', 'PP.LP.', 'H.....'], 2, 'band 2 PA 0.020 check 3');
check('H on a counted probe rules a band out', ['PP.H..', 'PP.P..', 'H.....'], 2);
check('H on the seam does not rule a band out', ['L.....', 'PP.PH.', 'H.....'], 2);
check('H on the 120 degree corners rules a band out', ['PP.P.H', 'PP.P..', 'H.....'], 2);
check('the inside corners never count', ['L.....', 'P.HP..', 'H.....'], 2);
check('L on the straights of every band: none', ['P..L..', 'P..L..', 'P..L..'], 0, 'none');
var BOTTOM = ['PP.P..', 'H.....', 'H.....'], TOP = ['L.....', 'L.....', 'PP.P..'];
check('band 1 of the fine file', BOTTOM, 1, 'band 1 PA 0.000 low fine', 'fine');
check('band 1 of the coarse file', BOTTOM, 1, 'band 1 PA 0.000 low coarse', 'coarse');
check('top band of the fine file', TOP, 3, 'band 3 PA 0.040 high fine', 'fine');
check('top band of the coarse file', TOP, 3, 'band 3 PA 0.040 high coarse', 'coarse');
check('typed values: the general edge note', TOP, 3, 'band 3 PA 0.040 edge');
check('no file chosen', ['L.....', 'PP.P..', 'H.....'], 2, 'band 2, no file', '', false);

console.log(failures ? failures + ' failure(s)' : 'all passed');
process.exit(failures ? 1 : 0);
