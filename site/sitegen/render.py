# SPDX-FileCopyrightText: 2026 Matteo Beretta
# SPDX-License-Identifier: GPL-3.0-or-later
"""The pages, as static HTML. Adapted from the author's Wheelly generator
(src/guide/site.py): the same fixed contents with a filter, the same step
layout (picture on the left, a few points beside it), the same EN/IT pill
of real links, hreflang alternates and the same language redirect.

What changed from Wheelly:
  - any number of languages (languages.yaml), not two;
  - English at the root, every other language in /<code>/;
  - the texts come from YAML + PO instead of Python catalogues;
  - point labels, photo placeholders, tables, the scorecard.

No framework, no build step beyond this file. The JavaScript only adds
comfort (contents following the step, the filter, the scorecard's clicks,
"Expand all" for the "More" parts); without it every page still reads and
prints, and every "More" still opens.
"""
import hashlib
import html
import json
import os
import re

from . import markup
from .style import STYLE

_e = lambda t: html.escape(t, quote=True)

# The contents follow the step being read (Wheelly's FOLLOW, unchanged).
FOLLOW = """
(function () {
  var indice = document.getElementById('indice');
  if (indice && window.innerWidth <= 1040) { indice.open = false; }
  var voci = {}, passi = [].slice.call(document.querySelectorAll('.passo'));
  passi.forEach(function (p) {
    var a = document.querySelector('.passi a[href="#' + p.id + '"]');
    if (a) { voci[p.id] = a; }
  });
  if (!passi.length || !('IntersectionObserver' in window)) { return; }
  var visti = {};
  var occhio = new IntersectionObserver(function (righe) {
    righe.forEach(function (r) { visti[r.target.id] = r.isIntersecting; });
    var scelto = passi.filter(function (p) { return visti[p.id]; })[0];
    passi.forEach(function (p) {
      if (voci[p.id]) { voci[p.id].classList.toggle('qui', scelto === p); }
    });
  }, { rootMargin: '-10% 0px -70% 0px' });
  passi.forEach(function (p) { occhio.observe(p); });
})();
"""

# The filter of the contents (Wheelly's FILTER; group headings carry no
# data-cerca, so they hide while filtering).
FILTER = """
(function () {
  var campo = document.getElementById('filtro');
  if (!campo) { return; }
  var indice = document.getElementById('indice');
  var vuoto = document.querySelector('.filtro-vuoto');
  var capi = [].slice.call(document.querySelectorAll('.indice nav > ol > li'));
  function piano(t) {
    return (t || '').normalize('NFD').replace(/[\\u0300-\\u036f]/g, '')
                    .toLowerCase().replace(/_/g, ' ');
  }
  function filtra() {
    var q = piano(campo.value).trim(), trovate = 0;
    indice.classList.toggle('filtrando', q !== '');
    capi.forEach(function (c) {
      if (c.classList.contains('gruppo')) { c.hidden = q !== ''; return; }
      var tutto = q === '' || piano(c.dataset.cerca).indexOf(q) >= 0, qui = 0;
      [].slice.call(c.querySelectorAll('.passi > li')).forEach(function (v) {
        var si = tutto || piano(v.dataset.cerca).indexOf(q) >= 0;
        v.hidden = !si;
        if (si) { qui++; }
      });
      c.hidden = !(tutto || qui > 0);
      if (!c.hidden) { trovate++; }
    });
    vuoto.hidden = trovate > 0;
  }
  campo.addEventListener('input', filtra);
  campo.addEventListener('keydown', function (e) {
    if (e.key === 'Escape') { campo.value = ''; filtra(); }
  });
  // following a match: the words may be inside a closed "More" of that step,
  // so the step opens it (MORE, window.hcTrova) - here, or on the next page
  indice.addEventListener('click', function (e) {
    var a = e.target.closest('.passi a');
    var q = campo.value.trim();
    if (!a || q === '') { return; }
    var id = (a.getAttribute('href') || '').split('#')[1];
    if (!id) { return; }
    if (a.pathname === window.location.pathname && window.hcTrova) {
      setTimeout(function () { window.hcTrova(id, q); }, 0);
    } else {
      try { window.sessionStorage.setItem('hexcalibr-trova', JSON.stringify({ id: id, q: q })); } catch (err) { /* no storage */ }
    }
  });
})();
"""

# The "More" parts (<details class="approfondisci">): native, so they open with
# the keyboard and without JavaScript. This only adds comfort:
#  - "Expand all / Collapse all", remembered per page in localStorage;
#  - a link to an anchor inside a closed "More" opens it;
#  - a step reached from the side filter opens the "More" holding the words;
#  - printing opens every "More" and puts them back afterwards.
MORE = """
(function () {
  var tutti = [].slice.call(document.querySelectorAll('details.approfondisci'));
  if (!tutti.length) { return; }
  var btn = document.getElementById('tutto');
  var KEY = 'hexcalibr-more:' + window.location.pathname.split('/').slice(-2).join('/');
  function piano(t) {
    return (t || '').normalize('NFD').replace(/[\\u0300-\\u036f]/g, '')
                    .toLowerCase().replace(/_/g, ' ').replace(/\\s+/g, ' ');
  }
  function etichetta() {
    if (!btn) { return; }
    var aperti = tutti.every(function (d) { return d.open; });
    btn.textContent = aperti ? btn.dataset.chiudi : btn.dataset.apri;
    btn.setAttribute('aria-pressed', aperti ? 'true' : 'false');
  }
  function tutto(apri) { tutti.forEach(function (d) { d.open = apri; }); etichetta(); }
  if (btn) {
    btn.hidden = false;
    var salvato = null;
    try { salvato = window.localStorage.getItem(KEY); } catch (e) { salvato = null; }
    if (salvato === '1') { tutto(true); }
    btn.addEventListener('click', function () {
      var apri = !tutti.every(function (d) { return d.open; });
      tutto(apri);
      try { window.localStorage.setItem(KEY, apri ? '1' : '0'); } catch (e) { /* no storage */ }
    });
    document.addEventListener('toggle', function (e) {
      if (e.target.classList && e.target.classList.contains('approfondisci')) { etichetta(); }
    }, true);
    etichetta();
  }
  function antenati(el) {
    for (var d = el && el.parentElement; d; d = d.parentElement) {
      if (d.tagName === 'DETAILS') { d.open = true; }
    }
  }
  function alHash() {
    var id = decodeURIComponent(window.location.hash.slice(1));
    var el = id && document.getElementById(id);
    if (el && el.closest('details.approfondisci')) { antenati(el); el.scrollIntoView(); }
  }
  // the side filter found `q` in step `id`: open its "More" if the words are there
  window.hcTrova = function (id, q) {
    var passo = document.getElementById(id);
    if (!passo) { return; }
    q = piano(q);
    [].slice.call(passo.querySelectorAll('details.approfondisci')).forEach(function (d) {
      if (piano(d.textContent).indexOf(q) >= 0) { d.open = true; }
    });
  };
  alHash();
  window.addEventListener('hashchange', alHash);
  try {
    var t = JSON.parse(window.sessionStorage.getItem('hexcalibr-trova') || 'null');
    window.sessionStorage.removeItem('hexcalibr-trova');
    if (t && t.id) { window.hcTrova(t.id, t.q); }
  } catch (e) { /* no storage */ }
  var prima = null;
  window.addEventListener('beforeprint', function () {
    prima = tutti.map(function (d) { return d.open; });
    tutti.forEach(function (d) { d.open = true; });
  });
  window.addEventListener('afterprint', function () {
    if (prima) { tutti.forEach(function (d, i) { d.open = prima[i]; }); prima = null; etichetta(); }
  });
})();
"""

# THE LANGUAGE A VISITOR GETS - Wheelly's rule, generalised to N languages.
# English is the default. A visitor arriving on an English page from OUTSIDE
# the site is sent to the first of their browser languages that the site
# has, unless English comes first in their list. Inside the site the
# referrer says "already here", so a reader who clicked EN stays in English.
# No cookie, no storage. ?lang=xx forces a language. Opened from disk
# (file://) there is no "outside", so only ?lang= redirects there.
REDIRECT = """
(function () {
  var twins = %s;
  var params = new URLSearchParams(window.location.search);
  var pick = params.get('lang');
  var here = false;
  try {
    here = document.referrer !== '' &&
           new URL(document.referrer).origin === window.location.origin;
  } catch (e) { here = false; }
  var target = null;
  if (pick && twins[pick]) { target = pick; }
  else if (pick === null && !here && window.location.protocol !== 'file:') {
    var prefs = navigator.languages && navigator.languages.length ?
                navigator.languages : [navigator.language || ''];
    for (var i = 0; i < prefs.length; i++) {
      var c = (prefs[i] || '').toLowerCase().split('-')[0];
      if (c === 'en') { break; }
      if (twins[c]) { target = c; break; }
    }
  }
  if (target) {
    var url = twins[target];
    if (%s && !here && document.referrer) {
      try { url += '?from=' + encodeURIComponent(new URL(document.referrer).origin); } catch (e) {}
    }
    window.__hcAway = true;
    window.location.replace(url + window.location.hash);
  }
})();
"""

# The privacy page's "Don't count my visits" switch (page kind: privacy). Pressed =
# the flag hexcalibr-nostats is in localStorage and MATOMO stops before loading.
NOSTATS = """
(function () {
  var b = document.getElementById('nostats'), out = document.getElementById('nostats-state');
  if (!b) { return; }
  var KEY = 'hexcalibr-nostats';
  function on() { try { return !!window.localStorage.getItem(KEY); } catch (e) { return false; } }
  function show() {
    var off = on(), dnt = navigator.doNotTrack === '1' || window.doNotTrack === '1';
    b.setAttribute('aria-checked', off ? 'true' : 'false');
    out.textContent = off ? b.dataset.off : (dnt ? b.dataset.dnt : b.dataset.on);
  }
  b.addEventListener('click', function () {
    try {
      if (on()) { window.localStorage.removeItem(KEY); } else { window.localStorage.setItem(KEY, '1'); }
    } catch (e) { out.textContent = b.dataset.nostore; return; }
    show();
  });
  show();
})();
"""

# Visit statistics with our own Matomo (site.yaml matomo): no cookies, no storage,
# no browser features read (screen size, plugins). Nothing is sent when the browser
# sends Do Not Track or when the reader turned on "Don't count my visits" on the
# privacy page (localStorage hexcalibr-nostats, see NOSTATS). Loaded last and async, so a slow
# or blocked Matomo never delays the page; silent on file:// and localhost, and on
# an English page that is already leaving for its twin (REDIRECT sets __hcAway).
# REDIRECT carries the outside origin as ?from= (location.replace would make the
# English page the referrer): accepted only as a bare http(s) origin other than
# this site, given to Matomo as the referrer, then removed from the address bar.
MATOMO = """
(function () {
  if (window.location.hostname !== %s || window.__hcAway) { return; }
  if (navigator.doNotTrack === '1' || window.doNotTrack === '1') { return; }
  try { if (window.localStorage.getItem('hexcalibr-nostats')) { return; } } catch (e) { /* no storage */ }
  var u = %s, _paq = window._paq = window._paq || [];
  _paq.push(['setDoNotTrack', true]);
  _paq.push(['disableCookies']);
  _paq.push(['disableBrowserFeatureDetection']);
  var q = new URLSearchParams(window.location.search), from = q.get('from');
  if (from !== null) {
    q.delete('from');
    var rest = q.toString();
    history.replaceState(history.state, '', window.location.pathname + (rest ? '?' + rest : '') + window.location.hash);
    _paq.push(['setCustomUrl', window.location.href]);
    try {
      var o = new URL(from);
      if (/^https?:$/.test(o.protocol) && o.origin === from && o.origin !== window.location.origin) {
        _paq.push(['setReferrerUrl', o.origin + '/']);
      }
    } catch (e) { /* not a URL: no referrer */ }
  }
  _paq.push(['trackPageView']);
  _paq.push(['enableLinkTracking']);
  _paq.push(['setTrackerUrl', u + 'matomo.php']);
  _paq.push(['setSiteId', '%d']);
  var g = document.createElement('script');
  g.async = true; g.src = u + 'matomo.js';
  document.head.appendChild(g);
}());
"""

# The scorecard: a click cycles a cell blank -> pass -> fail hot -> fail cold
# -> not scored; the passes column and the suggested block are computed with
# the rules written on the page (owner rule C: the gate feature excludes a
# block, then most passes, then fewest failures, then the cooler block).
# Columns of weight "confirms" (data-count="0", the temperature tower's hole)
# cycle like the others but are never counted. Nothing is stored: the card is meant to be
# printed (or screenshotted) and kept with the spool.
SCORE = """
(function () {
  var tab = document.getElementById('scheda');
  if (!tab) { return; }
  var cycle = ['', 'P', 'H', 'C', '-'];
  var words = JSON.parse(tab.dataset.words);
  var gate = tab.dataset.gate;
  var presets = JSON.parse(tab.dataset.presets);
  var rows = [].slice.call(tab.querySelectorAll('tbody tr'));
  function cells(r) { return [].slice.call(r.querySelectorAll('.cella')); }
  function score() {
    var best = null, results = [];
    rows.forEach(function (r, i) {
      var p = 0, hot = 0, cold = 0, any = false, gated = false;
      cells(r).forEach(function (c) {
        var v = c.dataset.v;
        if (c.dataset.count === '0') { return; }
        if (v) { any = true; }
        if (v === 'P') { p++; } else if (v === 'H') { hot++; } else if (v === 'C') { cold++; }
        if (c.dataset.f === gate && (v === 'C' || v === 'H')) { gated = true; }
      });
      r.querySelector('.voto').textContent = any ? (gated ? '\\u2715' : p) : '';
      r.classList.remove('migliore');
      if (any && !gated) { results.push({ i: i, p: p, f: hot + cold, t: r.querySelector('.temp input').value }); }
    });
    var out = document.getElementById('esito');
    if (!results.length) { out.textContent = ''; return; }
    var top = Math.max.apply(null, results.map(function (x) { return x.p; }));
    var tied = results.filter(function (x) { return x.p === top; });
    var fewest = Math.min.apply(null, tied.map(function (x) { return x.f; }));
    tied = tied.filter(function (x) { return x.f === fewest; });
    // still a tie: the cooler block wins. By the temperatures typed in when
    // every tied row has one; otherwise by position (block 1 is the hottest).
    var known = tied.every(function (x) { return x.t !== '' && !isNaN(parseFloat(x.t)); });
    var pick = tied.reduce(function (a, b) {
      if (known) { return parseFloat(b.t) < parseFloat(a.t) ? b : a; }
      return b.i > a.i ? b : a;
    });
    rows[pick.i].classList.add('migliore');
    out.textContent = words.best.replace('%s', pick.t ? pick.t + ' \u00b0C' : words.block + ' ' + (pick.i + 1)) +
                      (tied.length > 1 ? ' ' + words.tie : '');
  }
  tab.addEventListener('click', function (e) {
    var c = e.target.closest('.cella');
    if (!c) { return; }
    var v = cycle[(cycle.indexOf(c.dataset.v) + 1) % cycle.length];
    c.dataset.v = v; c.textContent = v === '-' ? '\\u2013' : (v === 'P' ? '\\u2713' : v);
    c.setAttribute('aria-label', c.dataset.name + ': ' + (words[v] || words.empty));
    score();
  });
  var sel = document.getElementById('preset');
  if (sel) {
    sel.addEventListener('change', function () {
      var t = presets[sel.value] || [];
      rows.forEach(function (r, i) {
        var inp = r.querySelector('.temp input');
        inp.value = t[i] !== undefined ? t[i] : '';
        r.hidden = sel.value !== '' && t[i] === undefined;
      });
      score();
    });
  }
  var clear = document.getElementById('azzera');
  if (clear) {
    clear.addEventListener('click', function () {
      rows.forEach(function (r) { cells(r).forEach(function (c) {
        c.dataset.v = ''; c.textContent = ''; c.setAttribute('aria-label', c.dataset.name + ': ' + words.empty); }); });
      score();
    });
  }
  var pr = document.getElementById('stampa');
  if (pr) { pr.addEventListener('click', function () { window.print(); }); }
})();
"""


# The pressure-advance card (features `scoring: bands`): a click cycles a cell
# blank -> pass -> L too low -> H too high -> not scored. The suggested band
# follows the rule written on the page (docs/dev/pressure-advance-features.md):
# a band qualifies when the 90 degree tips pass, the straights are not too low
# and no counted probe but the seam is too high (retraction and wipe act on the
# seam too: it never rules a band out); an L on the 45 degree tip or the 120
# degree corners does not rule a band out either; the lowest qualifying band wins, unless the band just above also
# qualifies with at least as many passes (tie: lean higher). A band is skipped
# when the one just above is too low on the 90 degree tips or the straights: with
# less PA it cannot be better. An L further up, or an H below the pick, is out of
# order and the card asks to check that mark. Columns of weight
# "confirms" (data-count="0", v1.2.1: the inside corners, always rounded by the
# bead width whatever the PA) cycle like the others but are never counted:
# no passes, no tie-break, no veto. Band 1 or the top band means the range must be shifted. With a
# firmware preset (or typed values) it also suggests the fine-pass command.
SCORE_BANDS = """
(function () {
  var tab = document.getElementById('scheda');
  if (!tab) { return; }
  var cycle = ['', 'P', 'L', 'H', '-'];
  var words = JSON.parse(tab.dataset.words);
  var presets = JSON.parse(tab.dataset.presets);
  var rows = [].slice.call(tab.querySelectorAll('tbody tr'));
  var fw = '', pre = '', vari = '';
  function cells(r) { return [].slice.call(r.querySelectorAll('.cella')); }
  function value(r) { return r.querySelector('.temp input').value.trim().replace(',', '.'); }
  function fmt(x) { return String(parseFloat(x.toFixed(5))); }
  function qualifies(s) {
    return s.tip90 === 'P' && !low(s) && !high(s);
  }
  function low(s) { return s.tip90 === 'L' || s.straight === 'L'; }
  function high(s) {
    for (var k in s) { if (s[k] === 'H' && k !== 'seam') { return true; } }
    return false;
  }
  function score() {
    var info = rows.filter(function (r) { return !r.hidden; }).map(function (r) {
      var s = {}, p = 0, any = false;
      cells(r).forEach(function (c) {
        if (c.dataset.v) { any = true; }
        if (c.dataset.count === '0') { return; }
        s[c.dataset.f] = c.dataset.v;
        if (c.dataset.v === 'P') { p++; }
      });
      r.querySelector('.voto').textContent = any ? p : '';
      r.classList.remove('migliore');
      return { r: r, p: p, any: any, ok: any && qualifies(s), low: low(s), high: high(s) };
    });
    var out = document.getElementById('esito'), fine = document.getElementById('fine');
    out.textContent = ''; fine.textContent = '';
    if (!info.some(function (x) { return x.any; })) { return; }
    function under(i) { return i + 1 < info.length && info[i + 1].low; }
    // skip the bands just under an L, unless nothing else is left: then the card asks to check it
    if (info.some(function (x, i) { return x.ok && !under(i); })) {
      info.forEach(function (x, i) { if (under(i)) { x.ok = false; } });
    }
    var k = -1;
    for (var i = 0; i < info.length; i++) { if (info[i].ok) { k = i; break; } }
    if (k < 0) { out.textContent = words.none; return; }
    var tie = false;
    if (k + 1 < info.length && info[k + 1].ok && info[k + 1].p >= info[k].p) { k++; tie = true; }
    var pick = info[k];
    pick.r.classList.add('migliore');
    var odd = info.filter(function (x, i) { return i > k ? x.low : i < k && x.high; })
                  .map(function (x) { return rows.indexOf(x.r) + 1; });
    var v = value(pick.r);
    // first or last band: what to do next depends on the file (coarse or fine)
    var end = k === 0 ? 'low' : (k === info.length - 1 ? 'high' : '');
    out.textContent = (v ? words.best : words.novalue).replace('%s', rows.indexOf(pick.r) + 1).replace('%s', v) +
                      (tie ? ' ' + words.tie : '') +
                      (end ? ' ' + (words[end + '_' + vari] || words.edge) : '') +
                      (odd.length ? ' ' + words.odd.replace('%s', odd.join(', ')) : '');
    if (!words.fine || !fw || k === 0 || k === info.length - 1) { return; }
    var here = parseFloat(value(pick.r)), below = parseFloat(value(info[k - 1].r));
    var step = here - below;
    if (isNaN(here) || isNaN(below) || step <= 0) { return; }
    // v1.3: after a coarse file, the fine file centred on the pick (the preset's fine step);
    // after a fine file, the same at a quarter of its step
    fine.textContent = words.fine.replace('%s', pre
      ? words.cmd + ' --preset ' + pre + ' --centre ' + fmt(here) +
        (vari === 'coarse' ? '' : ' --step ' + fmt(step / 4))
      : words.cmd + ' --firmware ' + fw +
        ' --start ' + fmt(Math.max(0, here - step)) + ' --end ' + fmt(here + step) + ' --step ' + fmt(step / 4));
  }
  tab.addEventListener('click', function (e) {
    var c = e.target.closest('.cella');
    if (!c) { return; }
    var v = cycle[(cycle.indexOf(c.dataset.v) + 1) % cycle.length];
    c.dataset.v = v; c.textContent = v === '-' ? '\\u2013' : (v === 'P' ? '\\u2713' : v);
    c.setAttribute('aria-label', c.dataset.name + ': ' + (words[v] || words.empty));
    score();
  });
  tab.addEventListener('input', score);
  var sel = document.getElementById('preset');
  if (sel) {
    sel.addEventListener('change', function () {
      var pr = presets[sel.value] || { v: [], fw: '' };
      fw = pr.fw; pre = pr.p || ''; vari = pr["var"] || '';
      rows.forEach(function (r, i) {
        r.querySelector('.temp input').value = pr.v[i] !== undefined ? pr.v[i] : '';
        r.hidden = sel.value !== '' && pr.v[i] === undefined;
      });
      score();
    });
  }
  var clear = document.getElementById('azzera');
  if (clear) {
    clear.addEventListener('click', function () {
      rows.forEach(function (r) { cells(r).forEach(function (c) {
        c.dataset.v = ''; c.textContent = ''; c.setAttribute('aria-label', c.dataset.name + ': ' + words.empty); }); });
      score();
    });
  }
  var pr = document.getElementById('stampa');
  if (pr) { pr.addEventListener('click', function () { window.print(); }); }
})();
"""


# The maximum-flow card (features `scoring: flow`): one wall cell per band that
# cycles blank -> pass -> degrading -> fail -> not scored, and two flags (heater
# sag, extruder clicks) that toggle. The rule is the one written on the page
# (docs/dev/max-flow-features.md §6): the onset is the lowest band whose wall
# fails or that has a flag; the limit is the band below it; the suggestion is
# 85 % of the limit (80 % when the limit band was degrading), with 80/85/90 %
# shown. Nothing is stored.
LADDER = """
(function () {
  var f = document.getElementById('scala-z');
  if (!f) { return; }
  var n = parseInt(f.dataset.count, 10), step = parseFloat(f.dataset.step), up = parseFloat(f.dataset.start);
  var comma = (document.documentElement.lang || 'en').slice(0, 2) !== 'en';
  var now = f.querySelector('#scala-ora'), out = f.querySelector('#scala-esito'), end = f.querySelector('#scala-fine');
  var rows = [].slice.call(f.querySelectorAll('tbody tr'));
  var words = JSON.parse(f.dataset.words);
  function num(s) { var v = parseFloat(String(s).trim().replace(',', '.')); return isNaN(v) ? null : v; }
  function fmt(v) { var t = (v >= 0 ? '+' : '\u2212') + Math.abs(v).toFixed(3); return comma ? t.replace('.', ',') : t; }
  function save() {
    try {
      localStorage.setItem('hexcalibr-scala', JSON.stringify({ now: now.value,
        best: (f.querySelector('input[type=radio]:checked') || {}).value || '' }));
    } catch (e) { /* storage blocked: the form still works */ }
  }
  function update() {
    var z = num(now.value);
    f.querySelector('#scala-via').textContent = z === null ? '\u2013' : fmt(z + up);
    rows.forEach(function (r, i) {
      r.querySelector('.obiettivo').textContent = z === null ? '\u2013' : fmt(z + up - i * step);
    });
    end.textContent = z === null ? '' : words.end.replace('%s', fmt(z + up - (n - 1) * step));
    var b = f.querySelector('input[type=radio]:checked');
    rows.forEach(function (r) { r.classList.toggle('migliore', !!b && r.contains(b)); });
    out.textContent = (!b || z === null) ? words.pick
      : words.save.replace('%s', fmt(z + up - parseInt(b.value, 10) * step));
    save();
  }
  try {
    var st = JSON.parse(localStorage.getItem('hexcalibr-scala') || 'null');
    if (st) {
      now.value = st.now || '';
      if (st.best) { var x = f.querySelector('input[type=radio][value="' + st.best + '"]'); if (x) { x.checked = true; } }
    }
  } catch (e) { /* nothing stored */ }
  rows.forEach(function (r) {
    r.addEventListener('click', function (e) {
      if (e.target.tagName !== 'INPUT') { r.querySelector('input[type=radio]').checked = true; update(); }
    });
  });
  f.addEventListener('input', update);
  f.addEventListener('change', update);
  f.querySelector('#scala-cancella').addEventListener('click', function () {
    now.value = '';
    var b = f.querySelector('input[type=radio]:checked'); if (b) { b.checked = false; }
    update();
  });
  update();
})();
"""


# Flow guide selector (`flowpick:` on a step): tick the best pad of the coarse
# print -> the fine file to print next; tick the best pad of the fine print and
# type the profile's extrusion multiplier -> the new value. State kept in
# localStorage (per viewer convenience only), wrapped in try/catch.
FLOWPICK = """
(function () {
  var f = document.getElementById('flusso-scelta');
  if (!f) { return; }
  var coarse = JSON.parse(f.dataset.coarse), half = parseInt(f.dataset.half, 10), step = parseInt(f.dataset.step, 10);
  var pattern = f.dataset.pattern, words = JSON.parse(f.dataset.words);
  var comma = (document.documentElement.lang || 'en').slice(0, 2) !== 'en';
  var now = f.querySelector('#flusso-ora'), next = f.querySelector('#flusso-file'), out = f.querySelector('#flusso-esito');
  var fineBox = f.querySelector('#flusso-fine'), fineRows = [].slice.call(fineBox.querySelectorAll('tbody tr'));
  var coarseRows = [].slice.call(f.querySelectorAll('#flusso-grosso tbody tr'));
  function num(s) { var v = parseFloat(String(s).trim().replace(',', '.')); return isNaN(v) || v <= 0 ? null : v; }
  function fmt(v) { var t = String(Math.round(v * 1000) / 1000); return comma ? t.replace('.', ',') : t; }
  function checked(name) { var b = f.querySelector('input[name=' + name + ']:checked'); return b ? parseInt(b.value, 10) : null; }
  function save() {
    try {
      localStorage.setItem('hexcalibr-flusso', JSON.stringify({ now: now.value, c: checked('flusso-c'), f: checked('flusso-f') }));
    } catch (e) { /* storage blocked: the form still works */ }
  }
  function update() {
    var c = checked('flusso-c');
    coarseRows.forEach(function (r, i) { r.classList.toggle('migliore', c === i); });
    if (c === null) {
      next.innerHTML = '';
      next.textContent = words.pick_coarse;
      fineBox.hidden = true;
      out.textContent = '';
      save();
      return;
    }
    var centre = coarse[c], lo = centre - half * step, hi = centre + half * step;
    var name = pattern.replace('{a}', lo).replace('{b}', hi);
    next.innerHTML = '';
    next.appendChild(document.createTextNode(words.next.split('%s')[0]));
    var code = document.createElement('code'); code.textContent = name; next.appendChild(code);
    next.appendChild(document.createTextNode(words.next.split('%s')[1] || ''));
    if (c === 0 || c === coarse.length - 1) {
      next.appendChild(document.createElement('br'));
      next.appendChild(document.createTextNode(words.edge_coarse));
    }
    fineBox.hidden = false;
    fineRows.forEach(function (r, i) { r.querySelector('.obiettivo').textContent = (lo + i * step) + ' %'; });
    var fb = checked('flusso-f');
    fineRows.forEach(function (r, i) { r.classList.toggle('migliore', fb === i); });
    var em = num(now.value);
    if (fb === null || em === null) {
      out.textContent = fb === null ? words.pick_fine : words.type_now;
    } else if (em < 0.5 || em > 1.5) {
      out.textContent = words.odd.replace('%s', fmt(em));
    } else if (lo + fb * step === 100) {
      out.textContent = words.perfect.replace('%s', fmt(em));
    } else {
      var t = words.result.replace('%s', fmt(em * (lo + fb * step) / 100));
      if (fb === 0 || fb === fineRows.length - 1) { t += ' ' + words.edge_fine; }
      out.textContent = t;
    }
    save();
  }
  try {
    var st = JSON.parse(localStorage.getItem('hexcalibr-flusso') || 'null');
    if (st) {
      now.value = st.now || '';
      [['flusso-c', st.c], ['flusso-f', st.f]].forEach(function (p) {
        if (p[1] !== null && p[1] !== undefined) {
          var x = f.querySelector('input[name=' + p[0] + '][value="' + p[1] + '"]'); if (x) { x.checked = true; }
        }
      });
    }
  } catch (e) { /* nothing stored */ }
  coarseRows.concat(fineRows).forEach(function (r) {
    r.addEventListener('click', function (e) {
      if (e.target.tagName !== 'INPUT') { r.querySelector('input[type=radio]').checked = true; update(); }
    });
  });
  f.addEventListener('input', update);
  f.addEventListener('change', update);
  f.querySelector('#flusso-cancella').addEventListener('click', function () {
    now.value = '';
    [].slice.call(f.querySelectorAll('input[type=radio]:checked')).forEach(function (b) { b.checked = false; });
    update();
  });
  update();
})();
"""


SCORE_FLOW = """
(function () {
  var tab = document.getElementById('scheda');
  if (!tab) { return; }
  var cycle = ['', 'P', 'D', 'F', '-'];
  var marks = { P: '\\u2713', D: '\\u25d0', F: '\\u2715', '-': '\\u2013', Y: '\\u25cf' };
  var words = JSON.parse(tab.dataset.words);
  var presets = JSON.parse(tab.dataset.presets);
  var rows = [].slice.call(tab.querySelectorAll('tbody tr'));
  function cell(r, f) { return r.querySelector('.cella[data-f="' + f + '"]'); }
  function flow(r) { return parseFloat(r.querySelector('.temp input').value.trim().replace(',', '.')); }
  function down(x) { return String(Math.floor(x * 10 + 1e-9) / 10); }
  function fill(t, a) { a.forEach(function (v) { t = t.replace('%s', v); }); return t; }
  function score() {
    var vis = rows.filter(function (r) { return !r.hidden; });
    var out = document.getElementById('esito'), more = document.getElementById('fine');
    out.textContent = ''; more.textContent = '';
    rows.forEach(function (r) { r.classList.remove('migliore'); });
    var info = vis.map(function (r) {
      var w = cell(r, 'wall').dataset.v, sag = cell(r, 'heater').dataset.v === 'Y',
          clk = cell(r, 'clicks').dataset.v === 'Y';
      return { r: r, w: w, bad: w === 'F' || sag || clk, any: w !== '' || sag || clk };
    });
    if (!info.some(function (x) { return x.any; })) { return; }
    var k = -1;
    for (var i = 0; i < info.length; i++) { if (info[i].bad) { k = i; break; } }
    if (k === 0) { out.textContent = words.first; return; }
    if (k < 0) {
      if (info.every(function (x) { return x.w === 'P' || x.w === 'D'; })) { out.textContent = words.none; }
      return;
    }
    var lim = info[k - 1];
    if (lim.w !== 'P' && lim.w !== 'D') { out.textContent = fill(words.unscored, [rows.indexOf(lim.r) + 1]); return; }
    lim.r.classList.add('migliore');
    var q = flow(lim.r), pct = lim.w === 'D' ? 80 : 85;
    if (isNaN(q)) { out.textContent = fill(words.noflow, [rows.indexOf(lim.r) + 1]); return; }
    out.textContent = fill(words.best, [rows.indexOf(info[k].r) + 1, rows.indexOf(lim.r) + 1, q, down(q * pct / 100), pct]);
    var extra = [fill(words.range, [down(q * 0.8), down(q * 0.85), down(q * 0.9)])];
    if (info.slice(k + 1).some(function (x) { return x.w === 'P'; })) { extra.push(words.noisy); }
    more.textContent = extra.join(' ');
  }
  tab.addEventListener('click', function (e) {
    var c = e.target.closest('.cella');
    if (!c) { return; }
    var v = c.dataset.toggle ? (c.dataset.v === 'Y' ? '' : 'Y') : cycle[(cycle.indexOf(c.dataset.v) + 1) % cycle.length];
    c.dataset.v = v; c.textContent = marks[v] || '';
    c.setAttribute('aria-label', c.dataset.name + ': ' + (words[v] || words.empty));
    score();
  });
  tab.addEventListener('input', score);
  var sel = document.getElementById('preset');
  if (sel) {
    sel.addEventListener('change', function () {
      var t = presets[sel.value] || [];
      rows.forEach(function (r, i) {
        r.querySelector('.temp input').value = t[i] !== undefined ? t[i] : '';
        r.hidden = sel.value !== '' && t[i] === undefined;
      });
      score();
    });
  }
  var clear = document.getElementById('azzera');
  if (clear) {
    clear.addEventListener('click', function () {
      rows.forEach(function (r) { [].slice.call(r.querySelectorAll('.cella')).forEach(function (c) {
        c.dataset.v = ''; c.textContent = ''; c.setAttribute('aria-label', c.dataset.name + ': ' + words.empty); }); });
      score();
    });
  }
  var pr = document.getElementById('stampa');
  if (pr) { pr.addEventListener('click', function () { window.print(); }); }
})();
"""


# The IDEX alignment card (features `scoring: idex`). IDEX_FIT is a line-by-line
# port of calib.py idex-analyze (hexcalibr-core suite/tests/idex_alignment.py:
# combine, fit_plane, analyze, corrections; thresholds from idex_alignment.toml
# [analysis]). Per axis, least squares reading = c0 + cx*x + cy*y over the
# stations' read positions (mm from the bed centre, features/idex-alignment.yaml).
# Kept free of the DOM so it can be checked against the Python analyzer with node
# (the markers below delimit it). Differences: a fine reading outside +-0.50 is
# skipped with a note instead of stopping the whole analysis; -0 prints as 0; the
# thresholds allow 1e-9 of float noise, so an effect of exactly 0.05 mm is always
# "watch"/"fix" (Python can land either side of it, depending on rounding).
IDEX_FIT = """
/*IDEX_FIT*/
var IDEX_FIT = (function () {
  // eps: a reading of exactly 0.05 or 0.10 mm must not flip on float noise ("ok below 0.05")
  // fineRepeat is T1's tick pitch: the label read is T0's (true +0.60 reads -0.45, and -0.45 + 1.05 = 0.60)
  var A = { sigma: 0.025, ok: 0.05, fix: 0.10, fineRepeat: 1.05, fineRange: 0.5, coarseStep: 0.2, eps: 1e-9 };
  function solve(M0, b) {
    var n = b.length, M = M0.map(function (r, i) { return r.slice().concat([b[i]]); }), r, k;
    for (var c = 0; c < n; c++) {
      var piv = c;
      for (r = c + 1; r < n; r++) { if (Math.abs(M[r][c]) > Math.abs(M[piv][c])) { piv = r; } }
      if (Math.abs(M[piv][c]) < 1e-12) { throw new Error('singular'); }
      var t = M[c]; M[c] = M[piv]; M[piv] = t;
      for (r = 0; r < n; r++) {
        if (r !== c) { var f = M[r][c] / M[c][c]; for (k = c; k <= n; k++) { M[r][k] -= f * M[c][k]; } }
      }
    }
    return M.map(function (row, i) { return row[n] / row[i]; });
  }
  function inverse(M) {
    var n = M.length, cols = [];
    for (var j = 0; j < n; j++) {
      var e = []; for (var i = 0; i < n; i++) { e.push(i === j ? 1 : 0); }
      cols.push(solve(M, e));
    }
    return cols[0].map(function (_, i) { return cols.map(function (col) { return col[i]; }); });
  }
  function fitPlane(pts, floor) {
    var n = pts.length, full = n >= 3, c, inv, i, j;
    if (full) {
      var M = [[0, 0, 0], [0, 0, 0], [0, 0, 0]], b = [0, 0, 0];
      pts.forEach(function (p) {
        var r = [1, p[0], p[1]];
        for (i = 0; i < 3; i++) { for (j = 0; j < 3; j++) { M[i][j] += r[i] * r[j]; } b[i] += r[i] * p[2]; }
      });
      try { c = solve(M, b); inv = inverse(M); } catch (e) { full = false; }
    }
    if (!full) {
      var mean = pts.reduce(function (s, p) { return s + p[2]; }, 0) / n;
      c = [mean, 0, 0]; inv = [[1 / n, 0, 0], [0, 0, 0], [0, 0, 0]];
    }
    var pred = pts.map(function (p) { return c[0] + c[1] * p[0] + c[2] * p[1]; });
    var res = pts.map(function (p, k) { return p[2] - pred[k]; });
    var dof = n - (full ? 3 : 1);
    var sres = dof > 0 ? Math.sqrt(res.reduce(function (s, r) { return s + r * r; }, 0) / dof) : 0;
    var sig = Math.max(sres, floor);
    var se = [0, 1, 2].map(function (k) { return sig * Math.sqrt(Math.max(inv[k][k], 0)); });
    return { c: c, se: se, pred: pred, res: res, rms: sres, full: full };
  }
  function r4(v) { return Math.round(v * 1e4) / 1e4; }
  function combine(f, co) {
    if (f == null && co == null) { return null; }
    if (f == null) { return { v: co, shift: 0, warn: false }; }
    if (co == null) { return { v: f, shift: 0, warn: false }; }
    var best = f;
    [-1, 0, 1].map(function (k) { return f + k * A.fineRepeat; }).forEach(function (v, i) {
      if (i === 0 || Math.abs(v - co) < Math.abs(best - co)) { best = v; }
    });
    return { v: r4(best), shift: best - f, warn: Math.abs(best - co) > A.coarseStep + 1e-9 };
  }
  function status(e, se) {
    e = Math.abs(e);
    if (e < A.ok - A.eps || e < 2 * se) { return 'ok'; }
    return e < A.fix - A.eps ? 'watch' : 'fix';
  }
  // bed = {vernier|lite: {span: [x, y], st: {n: [xx, xy, yx, yy]}}}; readings = {n: {x, y, xc, yc}}
  function analyze(bed, variant, readings) {
    var geo = bed[variant], rows = [], notes = [], per = { x: [], y: [] }, byStation = {};
    Object.keys(readings).map(Number).sort(function (a, b) { return a - b; }).forEach(function (st) {
      if (!geo.st[st]) { return; }
      var r = readings[st], row = { station: st };
      ['x', 'y'].forEach(function (ax) {
        var f = r[ax], co = r[ax + 'c'], val;
        if (variant === 'lite') {
          if (f == null) { return; }
          val = f;
        } else {
          if (f != null && Math.abs(f) > A.fineRange + 1e-9) { notes.push({ k: 'range', st: st, ax: ax }); return; }
          var cb = combine(f, co);
          if (!cb) { return; }
          val = cb.v;
          if (Math.abs(cb.shift) > 1e-9) { notes.push({ k: 'unwrapped', st: st, ax: ax, shift: cb.shift }); }
          if (cb.warn) { notes.push({ k: 'disagree', st: st, ax: ax, coarse: co, fine: cb.v }); }
        }
        var p = geo.st[st];
        per[ax].push(ax === 'x' ? [p[0], p[1], val, st] : [p[2], p[3], val, st]);
        row[ax] = val;
      });
      rows.push(row); byStation[st] = row;
    });
    var span = { x: geo.span[0], y: geo.span[1] }, fits = {}, terms = [];
    ['x', 'y'].forEach(function (ax) {
      var pts = per[ax];
      if (!pts.length) { return; }
      var f = fitPlane(pts.map(function (p) { return [p[0], p[1], p[2]]; }), A.sigma);
      fits[ax] = f;
      pts.forEach(function (p, i) {
        byStation[p[3]][ax + '_fit'] = r4(f.pred[i]);
        byStation[p[3]][ax + '_residual'] = r4(f.res[i]);
        if (Math.abs(f.res[i]) > Math.max(A.fix, 3 * A.sigma)) { notes.push({ k: 'outlier', st: p[3], ax: ax, res: f.res[i] }); }
      });
      terms.push({ term: ax + '0', value: f.c[0], se: f.se[0], status: Math.abs(f.c[0]) < A.ok - A.eps ? 'ok' : 'fix' });
      if (f.full) {
        [[1, 'x'], [2, 'y']].forEach(function (q) {
          var eff = f.c[q[0]] * span[q[1]], see = f.se[q[0]] * span[q[1]];
          terms.push({ term: 'd' + ax + '_d' + q[1], slope100: f.c[q[0]] * 100, effect: eff, seEffect: see,
                       status: status(eff, see) });
        });
      } else if (pts.length > 1) { notes.push({ k: 'few', ax: ax }); }
    });
    var out = { stations: rows, terms: terms, notes: notes };
    if (fits.x && fits.y && fits.x.full && fits.y.full) {
      var cxy = fits.x.c[2], cyx = fits.y.c[1], rot = (cyx - cxy) / 2, sh = (cxy + cyx) / 2;
      out.rotation = { mrad: rot * 1000, effect: rot * Math.max(span.x, span.y) };
      out.shear = { per100: sh * 100 };
    }
    out.offset = { x: fits.x ? fits.x.c[0] : 0, y: fits.y ? fits.y.c[0] : 0 };
    return out;
  }
  function sgn(v, d) { var s = v.toFixed(d); return s.charAt(0) === '-' ? s : '+' + s; }
  function g3(v) { var r = Math.round(v * 1000) / 1000; return String(r === 0 ? 0 : r); }
  // new = old + reading everywhere (idex_alignment.toml [[corrections]], tool 1)
  function corrections(dx, dy, cx, cy) {
    return {
      ratos: (cx != null && cy != null) ? 'SAVE_VARIABLE VARIABLE=idex_xoffset VALUE=' + g3(cx + dx) +
             '\\nSAVE_VARIABLE VARIABLE=idex_yoffset VALUE=' + g3(cy + dy) : null,
      prusaslicer: 'X ' + sgn(dx, 3) + ', Y ' + sgn(dy, 3),
      xl: 'X ' + sgn(dx, 2) + ', Y ' + sgn(dy, 2),
      marlin: 'M218 T1 X<current ' + sgn(dx, 3) + '> Y<current ' + sgn(dy, 3) + '>, then M500'
    };
  }
  return { analyze: analyze, corrections: corrections, fitPlane: fitPlane, combine: combine, sgn: sgn };
})();
/*END_IDEX_FIT*/
"""

TOOL_RETRACTION = """
(function () {
  var box = document.getElementById('riscrivi');
  if (!box || !window.HexRetract || !window.HexBgcode) { return; }
  var W = JSON.parse(box.dataset.words);
  var input = document.getElementById('rt-file'), drop = document.getElementById('rt-drop');
  var stato = document.getElementById('rt-stato'), esito = document.getElementById('rt-esito');
  var link = document.getElementById('rt-scarica'), nome = document.getElementById('rt-nome');
  var righe = document.getElementById('rt-righe'), url = null;
  // %s and %d are filled in order, as in the other languages' strings
  function fmt(s) {
    var a = [].slice.call(arguments, 1), i = 0;
    return s.replace(/%[sd]/g, function () { return String(a[i++]); });
  }
  function say(text, bad) { stato.textContent = text; stato.className = 'rt-stato' + (bad ? ' rt-errore' : ''); }
  function message(e) {
    var i = e.info || {};
    switch (e.code) {
      case 'unsupported': return fmt(W.err_unsupported, i.cmd);
      case 'no_ring': return fmt(W.err_no_ring, i.found, i.expected);
      case 'ring_mismatch': return fmt(W.err_ring_mismatch, i.off);
      case 'gap_missed': return fmt(W.err_gap_missed, (i.gaps || []).join(', '));
      default: return W['err_' + e.code] || W.err_internal;
    }
  }
  async function run(file) {
    esito.hidden = true;
    if (url) { URL.revokeObjectURL(url); url = null; }
    say(fmt(W.reading, file.name));
    var bytes = new Uint8Array(await file.arrayBuffer()), text;
    if (bytes[0] === 0x50 && bytes[1] === 0x4b) { say(W.err_3mf, true); return; }
    try {
      text = HexBgcode.isBgcode(bytes) ? await HexBgcode.toAscii(bytes) : new TextDecoder().decode(bytes);
    } catch (e) { say(fmt(W.err_read, e.message), true); return; }
    if (!/^\s*(;|G\d|M\d)/m.test(text.slice(0, 4096))) { say(W.err_type, true); return; }
    say(W.working);
    var res;
    try { res = HexRetract.rewrite(text); } catch (e) {
      if (e.name !== 'RetractError') { console.error(e); }
      say(e.name === 'RetractError' ? message(e) : W.err_internal, true);
      return;
    }
    var s = res.summary, out = HexRetract.outputName(file.name, s.lengths);
    url = URL.createObjectURL(new Blob([res.gcode], { type: 'text/plain' }));
    link.href = url; link.download = out; nome.textContent = out;
    righe.textContent = '';
    s.lengths.forEach(function (len, k) {
      var tr = document.createElement('tr');
      [k + 1, len.toFixed(1), s.perGap[k]]
        .forEach(function (v) { var td = document.createElement('td'); td.textContent = v; tr.appendChild(td); });
      righe.appendChild(tr);
    });
    say(fmt(W.done, s.rewritten, s.lengths.length, s.kept, s.profileLength));
    esito.hidden = false;
  }
  input.addEventListener('change', function () { if (input.files[0]) { run(input.files[0]); } });
  ['dragenter', 'dragover'].forEach(function (t) {
    drop.addEventListener(t, function (e) { e.preventDefault(); drop.classList.add('sopra'); });
  });
  ['dragleave', 'drop'].forEach(function (t) {
    drop.addEventListener(t, function () { drop.classList.remove('sopra'); });
  });
  drop.addEventListener('drop', function (e) {
    e.preventDefault();
    if (e.dataTransfer.files[0]) { run(e.dataTransfer.files[0]); }
  });
})();
"""

# kind: tool pages -> (files from site/js/, page glue)
TOOLS = {"retraction": (("bgcode.js", "retraction.js"), TOOL_RETRACTION)}

SCORE_IDEX = """
(function () {
  var tab = document.getElementById('idex');
  if (!tab) { return; }
  var W = JSON.parse(tab.dataset.words), beds = JSON.parse(tab.dataset.beds), T = JSON.parse(tab.dataset.terms);
  var selBed = document.getElementById('idex-bed'), selVar = document.getElementById('idex-variant');
  var curX = document.getElementById('idex-cx'), curY = document.getElementById('idex-cy');
  var rows = [].slice.call(tab.querySelectorAll('tbody tr'));
  var out = document.getElementById('esito'), KEY = 'hexcalibr-idex-previous', last = null;
  function esc(s) { return String(s).replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); }
  function fill(s) { var a = [].slice.call(arguments, 1); return s.replace(/%s/g, function () { return a.length ? a.shift() : ''; }); }
  function num(s, lite) {
    s = (s || '').trim().replace(',', '.').replace(/\\u2212|\\u2013/g, '-');
    if (s === '') { return null; }
    if (lite) {
      if (s === '+') { return 0.1; }
      if (s === '-') { return -0.1; }
      if (/^ok$/i.test(s)) { return 0; }
    }
    return /^[+-]?(\\d+\\.?\\d*|\\.\\d+)$/.test(s) ? parseFloat(s) : NaN;
  }
  function bed() { for (var i = 0; i < beds.length; i++) { if (beds[i].id === selBed.value) { return beds[i]; } } return null; }
  function loadPrev() { try { return JSON.parse(window.localStorage.getItem(KEY) || 'null'); } catch (e) { return null; } }
  function f3(v) { return IDEX_FIT.sgn(v, 3); }
  function compute() {
    var b = bed(), lite = selVar.value === 'lite', readings = {}, bad = [], any = false;
    rows.forEach(function (r) {
      var st = r.dataset.st, on = !b || !!b[selVar.value].st[st];
      r.hidden = !on;
      r.querySelectorAll('input.c').forEach(function (i) { i.disabled = lite; });
      r.querySelector('.fit').textContent = ''; r.querySelector('.res').textContent = '';
      r.classList.remove('fuori');
      if (!on) { return; }
      var v = {};
      r.querySelectorAll('input').forEach(function (i) {
        if (i.disabled) { return; }
        var x = num(i.value, lite);
        if (x === null) { return; }
        any = true;
        if (isNaN(x)) { bad.push([st, i.dataset.k]); return; }
        v[i.dataset.k] = x;
      });
      if (Object.keys(v).length) { readings[st] = v; }
    });
    last = null;
    if (!any) { out.innerHTML = ''; return; }
    if (!b) { out.innerHTML = '<p>' + esc(W.need_bed) + '</p>'; return; }
    var res = IDEX_FIT.analyze(b, selVar.value, readings);
    res.bed = b.id; res.variant = selVar.value;
    last = res;
    res.stations.forEach(function (s) {
      var r = tab.querySelector('tr[data-st="' + s.station + '"]');
      r.querySelector('.fit').textContent = (s.x_fit !== undefined ? f3(s.x_fit) : '\\u2013') + ' / ' + (s.y_fit !== undefined ? f3(s.y_fit) : '\\u2013');
      r.querySelector('.res').textContent = (s.x_residual !== undefined ? f3(s.x_residual) : '\\u2013') + ' / ' + (s.y_residual !== undefined ? f3(s.y_residual) : '\\u2013');
    });
    var prev = loadPrev();
    if (prev && (prev.bed !== res.bed || prev.variant !== res.variant)) { prev = null; }
    var h = ['<h3>' + esc(W.result) + '</h3>'];
    if (lite) { h.push('<p>' + esc(W.lite_only) + '</p>'); }
    else { h.push('<p class="idex-offset">' + esc(fill(W.offset, f3(res.offset.x), f3(res.offset.y))) + '</p>'); }
    h.push('<div class="tabella"><table class="idex-termini"><thead><tr><th>' + esc(W.term) + '</th><th>' + esc(W.value) + '</th>' +
           (prev ? '<th>' + esc(W.previous) + '</th>' : '') + '<th>' + esc(W.verdict) + '</th><th>' + esc(W.cause) +
           '</th><th>' + esc(W.action) + '</th></tr></thead><tbody>');
    var mech = false;
    function val(t) { return t.value !== undefined ? f3(t.value) + ' mm' : fill(W.slope, f3(t.effect), IDEX_FIT.sgn(t.slope100, 4)); }
    res.terms.forEach(function (t) {
      var d = T[t.term] || {}, p = null;
      if (t.status === 'fix' && t.value === undefined) { mech = true; }
      if (prev) { prev.terms.forEach(function (q) { if (q.term === t.term) { p = q; } }); }
      h.push('<tr class="st-' + t.status + '"><th scope="row">' + esc(d.name || t.term) + ' <code>' + esc(t.term) + '</code></th><td>' +
             esc(val(t)) + '</td>' + (prev ? '<td>' + (p ? esc(val(p)) + ' (' + esc(W[p.status]) + ')' : '') + '</td>' : '') +
             '<td><b class="esito-' + t.status + '">' + esc(W[t.status]) + '</b></td><td>' + (d.cause || '') + '</td><td>' +
             (t.status !== 'ok' ? (d.action || '') + (d.vc4 ? '<br><small>' + d.vc4 + '</small>' : '') : '') + '</td></tr>');
    });
    h.push('</tbody></table></div>');
    if (res.rotation) {
      h.push('<p>' + esc(fill(W.rotation, IDEX_FIT.sgn(res.rotation.mrad, 3), f3(res.rotation.effect), IDEX_FIT.sgn(res.shear.per100, 4))) + '</p>');
    }
    var COL = { x: W.x_fine, xc: W.x_coarse, y: W.y_fine, yc: W.y_coarse };
    var notes = bad.map(function (x) { return fill(W.bad, x[0], COL[x[1]]); });
    res.notes.forEach(function (n) {
      var ax = (n.ax || '').toUpperCase();
      if (n.k === 'outlier') { notes.push(fill(W.outlier, n.st, ax, f3(n.res))); }
      else if (n.k === 'disagree') { notes.push(fill(W.disagree, n.st, ax, f3(n.coarse), f3(n.fine))); }
      else if (n.k === 'unwrapped') { notes.push(fill(W.unwrapped, n.st, ax, IDEX_FIT.sgn(n.shift, 2))); }
      else if (n.k === 'range') { notes.push(fill(W.range, n.st, ax)); }
      else if (n.k === 'few') { notes.push(fill(W.few, ax)); }
    });
    if (mech) { notes.unshift(W.mech_first); }
    if (notes.length) { h.push('<ul class="punti idex-note">' + notes.map(function (n) { return '<li>' + esc(n) + '</li>'; }).join('') + '</ul>'); }
    if (!lite) {
      var cx = num(curX.value, false), cy = num(curY.value, false);
      cx = (cx === null || isNaN(cx)) ? null : cx; cy = (cy === null || isNaN(cy)) ? null : cy;
      var c = IDEX_FIT.corrections(res.offset.x, res.offset.y, cx, cy);
      h.push('<h3>' + esc(W.corr) + '</h3><p><b>RatOS</b></p>');
      h.push(c.ratos ? '<pre class="idex-cmd">' + esc(c.ratos) + '</pre>' : '<p>' + esc(W.ratos_cur) + '</p>');
      h.push('<p>' + esc(W.ps) + ' <code>' + esc(c.prusaslicer) + '</code></p>');
      h.push('<p>' + esc(W.xl) + ' <code>' + esc(c.xl) + '</code></p>');
      h.push('<p>' + esc(W.marlin) + ' <code>' + esc(c.marlin) + '</code></p>');
      h.push('<p class="idex-th1">' + esc(W.th1) + '</p>');
    }
    out.innerHTML = h.join('');
  }
  tab.addEventListener('input', compute);
  [selBed, selVar, curX, curY].forEach(function (el) { el.addEventListener('input', compute); el.addEventListener('change', compute); });
  document.getElementById('azzera').addEventListener('click', function () {
    tab.querySelectorAll('input').forEach(function (i) { i.value = ''; }); compute();
  });
  document.getElementById('stampa').addEventListener('click', function () { window.print(); });
  document.getElementById('idex-ricorda').addEventListener('click', function () {
    if (!last) { return; }
    try { window.localStorage.setItem(KEY, JSON.stringify({ bed: last.bed, variant: last.variant, terms: last.terms })); } catch (e) { return; }
    compute();
  });
  document.getElementById('idex-dimentica').addEventListener('click', function () {
    try { window.localStorage.removeItem(KEY); } catch (e) { /* nothing stored */ }
    compute();
  });
  document.getElementById('idex-copia').addEventListener('click', function () {
    var lines = [selBed.options[selBed.selectedIndex].text + ', ' + selVar.options[selVar.selectedIndex].text];
    rows.forEach(function (r) {
      if (r.hidden) { return; }
      var v = [].slice.call(r.querySelectorAll('input')).map(function (i) { return i.dataset.k + '=' + (i.value || '-'); });
      lines.push(r.dataset.st + ': ' + v.join(' '));
    });
    var text = lines.join('\\n') + '\\n\\n' + out.innerText;
    var done = function () { var b = document.getElementById('idex-copia'), t = b.textContent; b.textContent = W.copied; setTimeout(function () { b.textContent = t; }, 1500); };
    if (navigator.clipboard) { navigator.clipboard.writeText(text).then(done, function () {}); }
  });
  compute();
})();
"""


# The dimensions-and-fit card (features `scoring: dims`). DIMS_FIT holds all of its maths and is kept
# free of the DOM, so node can test it (js/test/dims-fit.test.js; the markers below delimit it).
#
# triangle(): the six caliper readings of the measuring truss (hexcalibr-core dimensions_fit.toml
# [truss]: 104 outside, 96 inside, two walls of 4 mm between them) and the Shrinkage compensation XY
# the filament profile has now. PrusaSlicer scales the model by 100 / (100 - value) (Print.cpp,
# Print::shrinkage_compensation, 2.9.6), so with value c the plastic kept mean / 100 * (100 - c) / 100
# of its size and the new value is 100 - mean / 100 * (100 - c).
# The sides lie at 0, 60 and 120 degrees: with strains ex, ey and shear g (x' = x + g * y),
#   side1 = ex, side2 = ex/4 + 3ey/4 + g*sqrt(3)/4, side3 = ex/4 + 3ey/4 - g*sqrt(3)/4
# so ey = (2*side2 + 2*side3 - side1) / 3 and g = 2/sqrt(3) * (side2 - side3). g > 0 is what Klipper's
# skew_correction calls a positive xy factor (it moves x by -y * factor); the SET_SKEW line gives the
# diagonals AC, BD and the side AD of a 100 mm square sheared by g.
# Limits: a 0.03 mm caliper gives 2 sigma of 0.025 % on the mean, 0.012 mm on the wall error and
# 0.07 on X against Y and on skew (docs/phase2/dimensions-fit-proposal.md, section 2), so X against Y
# and skew are shown from 0.10, the wall correction from 0.05 mm, a new shrinkage from 0.03 % of change.
#
# fits(): the places read on the ladder and on the thread file, as gaps per side and on the diameter.
DIMS_FIT = """
/*DIMS_FIT*/
var DIMS_FIT = (function () {
  var N = { out: 104, inn: 96, walls: 8, span: 3, curMax: 10, shrinkMin: 0.03, wallMin: 0.05,
            axisMin: 0.10, skewMin: 0.10, spreadMax: 0.04, eps: 1e-9 };
  function rnd(v, d) { var p = Math.pow(10, d), x = Math.round(v * p) / p; return x === 0 ? 0 : x; }
  function given(v) { return v !== null && v !== undefined; }
  function ok(v) { return given(v) && !isNaN(v); }
  // one side: {size, wall} or {note: 'missing' | 'bad' | 'swapped' | 'range_out' | 'range_in'}
  function side(o, i) {
    if (!given(o) || !given(i)) { return { note: 'missing' }; }
    if (isNaN(o) || isNaN(i)) { return { note: 'bad' }; }
    if (Math.abs(o - N.inn) < Math.abs(o - N.out) && Math.abs(i - N.out) < Math.abs(i - N.inn)) { return { note: 'swapped' }; }
    if (Math.abs(o - N.out) > N.span) { return { note: 'range_out' }; }
    if (Math.abs(i - N.inn) > N.span) { return { note: 'range_in' }; }
    var size = (o + i) / 2;
    // the two 4 mm walls between the readings shrink with the part: 8 mm x size / 100
    return { size: size, wall: (o - i - N.walls * size / 100) / 4 };
  }
  // q = {out: [3 readings], inn: [3 readings], current: Shrinkage compensation XY now, in % (null = 0)}
  function triangle(q) {
    var sides = [0, 1, 2].map(function (k) { return side(q.out[k], q.inn[k]); }), notes = [];
    sides.forEach(function (s, k) { if (s.note && s.note !== 'missing') { notes.push({ k: s.note, side: k + 1 }); } });
    var res = { sides: sides, notes: notes, complete: false };
    if (sides.some(function (s) { return s.note; })) {
      if (!notes.length && sides.some(function (s) { return !s.note; })) { notes.push({ k: 'missing' }); }
      return res;
    }
    var cur = q.current;
    if (given(cur) && (isNaN(cur) || Math.abs(cur) > N.curMax)) { notes.push({ k: 'current' }); return res; }
    if (!given(cur)) { cur = 0; notes.push({ k: 'current0' }); }
    var s = sides.map(function (x) { return x.size; });
    res.complete = true;
    res.current = cur;
    res.mean = (s[0] + s[1] + s[2]) / 3;
    res.shrink = rnd(100 - res.mean / 100 * (100 - cur), 2);
    res.keep = Math.abs(res.shrink - cur) < N.shrinkMin - N.eps;
    if (!res.keep && res.shrink < 0) { notes.push({ k: 'negative' }); }
    res.wall = (sides[0].wall + sides[1].wall + sides[2].wall) / 3;
    // the walls print alike on all three sides: a side whose wall error stands apart was misread (a jaw on a
    // seam, or not on the far wall of a window). The odd one is the side farthest from the median.
    var w = sides.map(function (x) { return x.wall; }), med = w.slice().sort(function (a, b) { return a - b; })[1];
    res.spread = Math.max.apply(null, w) - Math.min.apply(null, w);
    if (res.spread > N.spreadMax + N.eps) {
      var odd = [0, 1, 2].reduce(function (a, k) { return Math.abs(w[k] - med) > Math.abs(w[a] - med) ? k : a; }, 0);
      notes.push({ k: 'spread', side: odd + 1 });
    }
    res.xy = Math.abs(res.wall) < N.wallMin - N.eps ? null : rnd(-res.wall, 2);
    if (res.xy !== null) { notes.push({ k: 'xyfit' }); }
    res.x = s[0];
    res.y = (2 * s[1] + 2 * s[2] - s[0]) / 3;
    res.axis = res.x - res.y;                              // % (the sides are 100 mm): + = X prints longer than Y
    res.axisShown = Math.abs(res.axis) > N.axisMin - N.eps;
    res.skew = 2 / Math.sqrt(3) * (s[1] - s[2]);           // mm per 100 mm, + = the 60 degree side is the longer one
    res.skewShown = Math.abs(res.skew) > N.skewMin - N.eps;
    res.setSkew = setSkew(res.skew / 100);
    return res;
  }
  // AC, BD, AD of a 100 mm square sheared by `factor` (A at the origin, C opposite): Klipper's own input
  function setSkew(factor) {
    var ac = 100 * Math.sqrt(1 + (1 + factor) * (1 + factor)), bd = 100 * Math.sqrt(1 + (1 - factor) * (1 - factor));
    return 'SET_SKEW XY=' + ac.toFixed(3) + ',' + bd.toFixed(3) + ',100.000';
  }
  // f = {round: [press, free], flat: [press, free], metal, thread, bite, pass}: gap labels in hundredths of a mm
  // per side (bite and pass: hole diameters in mm), null = not read, 'none' = no place did it.
  // ladder = the labels of the ladder, in order. Rows: {id, label, side, dia} with mm values, `none`, or
  // for a sliding fit `labels` (the places between press and free; empty = there is none).
  function fits(f, ladder) {
    var rows = [], notes = [];
    function gap(id, v, extra) {
      if (!given(v)) { return; }
      var r = v === 'none' ? { id: id, none: true } : { id: id, label: v, side: v / 100, dia: v / 50 };
      if (extra && !r.none) { extra(r); }
      rows.push(r);
    }
    [['round', f.round], ['flat', f.flat]].forEach(function (g) {
      var p = (g[1] || [])[0], fr = (g[1] || [])[1];
      gap(g[0] + '_press', p);
      if (given(p) && given(fr) && p !== 'none' && fr !== 'none') {
        if (p > fr) { notes.push({ k: 'order', row: g[0] }); }
        else {
          var between = ladder.filter(function (l) { return l > p && l < fr; });
          rows.push({ id: g[0] + '_slide', labels: between,
                      side: between.map(function (l) { return l / 100; }), dia: between.map(function (l) { return l / 50; }) });
          if (p === fr) { notes.push({ k: 'same', row: g[0] }); }
        }
      }
      gap(g[0] + '_free', fr);
    });
    gap('metal', f.metal, function (r) { r.hole = 6 + r.dia; });
    gap('thread', f.thread);
    [['bite', f.bite], ['pass', f.pass]].forEach(function (g) {
      if (given(g[1])) { rows.push(g[1] === 'none' ? { id: g[0], none: true } : { id: g[0], label: g[1], dia: g[1] }); }
    });
    if (given(f.bite) && given(f.pass) && f.bite !== 'none' && f.pass !== 'none' && f.bite >= f.pass) { notes.push({ k: 'screw' }); }
    return { rows: rows, notes: notes };
  }
  return { triangle: triangle, fits: fits, setSkew: setSkew, limits: N };
})();
/*END_DIMS_FIT*/
"""

SCORE_DIMS = """
(function () {
  var card = document.getElementById('dims');
  if (!card) { return; }
  var W = JSON.parse(card.dataset.words), D = JSON.parse(card.dataset.parts);
  var dec = (1.5).toLocaleString(document.documentElement.lang || 'en').charAt(1) === ',' ? ',' : '.';
  var selFile = document.getElementById('dims-file'), cur = document.getElementById('dims-cur');
  function esc(s) { return String(s).replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); }
  function fill(s) { var a = [].slice.call(arguments, 1); return s.replace(/%s/g, function () { return a.length ? a.shift() : ''; }); }
  function num(s) {
    s = (s || '').trim().replace(',', '.').replace(/\\u2212|\\u2013/g, '-');
    if (s === '') { return null; }
    return /^[+-]?(\\d+\\.?\\d*|\\.\\d+)$/.test(s) ? parseFloat(s) : NaN;
  }
  function f(v, d) { var s = v.toFixed(d); if (parseFloat(s) === 0) { s = (0).toFixed(d); } return s.replace('-', '\\u2212').replace('.', dec); }
  function sg(v, d) { var s = f(v, d); return (s.charAt(0) === '\\u2212' || parseFloat(v.toFixed(d)) === 0) ? s : '+' + s; }
  function two(v) { var a = Math.abs(v); return (v < 0 ? '\\u2212' : '') + (a < 10 ? '0' : '') + a; }
  function q(sel) { return card.querySelector(sel); }
  // "hole = pin + %s mm" with a negative gap reads "hole = pin \u2212 0.10 mm"
  function plus(t, v) { return v < 0 ? fill(t.replace('+ %s', '\u2212 %s'), f(-v, 2)) : fill(t, f(v, 2)); }
  function put(row, cls, text) { var c = q('[data-r="' + row + '"] .' + cls); if (c) { c.textContent = text; } }
  function options(sel, list, fmt) {
    var keep = sel.value;
    sel.innerHTML = '<option value=""></option>' + list.map(function (v) { return '<option value="' + v + '">' + esc(fmt(v)) + '</option>'; }).join('') +
                    '<option value="none">' + esc(W.none) + '</option>';
    sel.value = keep; if (sel.value !== keep) { sel.value = ''; }
  }
  function pick(k) { var v = q('select[data-k="' + k + '"]').value; return v === '' ? null : v === 'none' ? 'none' : parseFloat(v); }
  function thread() { return D.threads[selFile.value]; }
  function setFile() {
    var t = thread();
    options(q('select[data-k="t"]'), t.gaps, two);
    ['b', 'p'].forEach(function (k) { options(q('select[data-k="' + k + '"]'), t.holes, function (v) { return v.toFixed(1); }); });
    [['thread', selFile.value], ['bite', t.screw], ['pass', t.screw]].forEach(function (x) {
      var th = q('[data-r="' + x[0] + '"] th'); th.textContent = fill(th.dataset.name, x[1]);
    });
    card.querySelectorAll('[data-screw]').forEach(function (el) { el.textContent = fill(el.dataset.screw, t.screw); });
    card.querySelectorAll('[data-nut]').forEach(function (el) { el.textContent = fill(el.dataset.nut, selFile.value); });
  }
  function note(n) {
    if (n.k === 'order') { return fill(W.n_order, W[n.row]); }
    if (n.k === 'same') { return fill(W.n_same, W[n.row]); }
    return n.side ? fill(W['n_' + n.k], n.side) : W['n_' + n.k];
  }
  function compute() {
    var out = [], inn = [];
    [1, 2, 3].forEach(function (n) { out.push(num(q('input[data-k="o' + n + '"]').value)); inn.push(num(q('input[data-k="i' + n + '"]').value)); });
    var r = DIMS_FIT.triangle({ out: out, inn: inn, current: num(cur.value) });
    r.sides.forEach(function (s, k) {
      put('s' + (k + 1), 'size', s.note ? '' : f(s.size, 2));
      put('s' + (k + 1), 'wall', s.note ? '' : sg(s.wall, 3));
    });
    put('mean', 'size', r.complete ? f(r.mean, 2) : '');
    put('mean', 'wall', r.complete ? sg(r.wall, 3) : '');
    put('shrink', 'v', !r.complete ? '' : r.keep ? fill(W.v_keep, f(r.current, 2)) : fill(W.v_pct, f(r.shrink, 2)));
    put('wall', 'v', r.complete ? fill(W.v_mm, sg(r.wall, 2)) : '');
    put('xy', 'v', !r.complete ? '' : r.xy === null ? W.v_xy_none : fill(W.v_mm, sg(r.xy, 2)));
    put('axis', 'v', !r.complete ? '' : !r.axisShown ? W.v_axis_none : fill(r.axis > 0 ? W.v_axis_long : W.v_axis_short, f(Math.abs(r.axis), 2)));
    put('skew', 'v', !r.complete ? '' : !r.skewShown ? W.v_skew_none : fill(W.v_skew, sg(r.skew, 2)));
    var k = document.getElementById('dims-klipper');
    k.hidden = !(r.complete && r.skewShown);
    document.getElementById('dims-skew').textContent = r.complete ? r.setSkew : '';
    var typed = out.concat(inn).some(function (v) { return v !== null; });
    document.getElementById('dims-note-t').innerHTML = !typed ? '' :
      r.notes.map(function (n) { return '<li>' + esc(note(n)) + '</li>'; }).join('');
    var t = thread();
    var res = DIMS_FIT.fits({ round: [pick('rp'), pick('rf')], flat: [pick('fp'), pick('ff')], metal: pick('m'),
                              thread: pick('t'), bite: pick('b'), pass: pick('p') }, D.ladder);
    card.querySelectorAll('#dims-c tbody tr').forEach(function (tr) {
      ['l', 's', 'd'].forEach(function (c) { tr.querySelector('.' + c).textContent = ''; });
    });
    res.rows.forEach(function (x) {
      var kind = x.id.split('_')[0], mm = function (v) { return fill(W.v_mm, f(v, 2)); };
      if (x.none) { put(x.id, 'l', W.none); put(x.id, 's', W.cv_none); return; }
      if (x.labels) {
        if (!x.labels.length) { put(x.id, 's', W.cv_between); return; }
        put(x.id, 'l', x.labels.map(two).join(', '));
        put(x.id, 's', x.side.map(mm).join(', '));
        put(x.id, 'd', x.dia.map(function (v) { return plus(kind === 'round' ? W.cv_hole : W.cv_slot, v); }).join(', '));
        return;
      }
      if (x.id === 'bite' || x.id === 'pass') { put(x.id, 'l', x.label.toFixed(1)); put(x.id, 'd', fill(W.cv_dia, f(x.dia, 1))); return; }
      put(x.id, 'l', two(x.label));
      put(x.id, 's', mm(x.side));
      put(x.id, 'd', x.id === 'metal' ? fill(W.cv_metal, f(x.hole, 2)) : x.id === 'thread' ? W.cv_thread :
          plus(kind === 'round' ? W.cv_hole : W.cv_slot, x.dia));
    });
    document.getElementById('dims-note-f').innerHTML = res.notes.map(function (n) { return '<li>' + esc(note(n)) + '</li>'; }).join('');
  }
  card.addEventListener('input', compute);
  card.addEventListener('change', function (e) { if (e.target === selFile) { setFile(); } compute(); });
  document.getElementById('azzera').addEventListener('click', function () {
    card.querySelectorAll('input').forEach(function (i) { i.value = ''; });
    card.querySelectorAll('select[data-k]').forEach(function (s) { s.value = ''; });
    compute();
  });
  document.getElementById('stampa').addEventListener('click', function () { window.print(); });
  // the gaps alone on one A5 page: a sheet built from the table as it is now, printed on its own
  var pdf = document.getElementById('dims-pdf');
  if (pdf) {
    pdf.addEventListener('click', function () {
      var who = {}, sheet = document.createElement('div'), title = document.title;
      card.querySelectorAll('[data-chi]').forEach(function (i) { who[i.dataset.chi] = i.value.trim(); });
      var line = ['printer', 'filament', 'nozzle', 'layer'].map(function (k) {
        return '<span>' + esc(W['c_' + k]) + ': <b>' + (who[k] ? esc(who[k]) : '________') + '</b></span>';
      }).join('') + '<span>' + esc(new Date().toLocaleDateString(document.documentElement.lang || undefined)) + '</span>';
      var notes = document.getElementById('dims-note-f').cloneNode(true);
      notes.removeAttribute('id');
      sheet.id = 'foglio-giochi';
      sheet.innerHTML = '<p class="fg-testa"><b>HexCalibr</b> \u00b7 ' + esc(W.c_sheet_from) + '</p><h1>' + esc(W.c_sheet) +
        '</h1><p class="fg-chi">' + line + '</p>';
      var table = document.getElementById('dims-c').cloneNode(true);
      table.removeAttribute('id');
      sheet.appendChild(table);
      var defs = document.getElementById('dims-def').cloneNode(true);
      defs.removeAttribute('id');
      sheet.appendChild(defs);
      if (notes.children.length) { sheet.appendChild(notes); }
      var foot = document.createElement('p');
      foot.className = 'fg-piede';
      foot.textContent = W.c_sheet_key + ' hexcalibr.ui4.eu';
      sheet.appendChild(foot);
      sheet.querySelectorAll('tbody tr').forEach(function (tr) {           // only the fits that have a value
        if (!tr.querySelector('.l').textContent && !tr.querySelector('.s').textContent) { tr.parentNode.removeChild(tr); }
      });
      var page = document.createElement('style');                         // A5 for this print only
      page.textContent = '@page { size: A5 landscape; margin: 9mm; }';
      document.head.appendChild(page);
      document.body.appendChild(sheet);
      document.documentElement.classList.add('stampa-giochi');
      document.title = 'HexCalibr ' + W.c_sheet + (who.filament ? ' - ' + who.filament : '');
      var done = function () {
        window.removeEventListener('afterprint', done);
        document.documentElement.classList.remove('stampa-giochi');
        if (sheet.parentNode) { sheet.parentNode.removeChild(sheet); }
        if (page.parentNode) { page.parentNode.removeChild(page); }
        document.title = title;
      };
      window.addEventListener('afterprint', done);
      window.print();
    });
  }
  setFile();
  compute();
})();
"""


def versioned(name):
    """A stylesheet or script address that changes with its content
    (guide.css?v=1a2b3c4d): browsers keep these files for a while, and a new
    page with the old stylesheet is unreadable (the lettered drawing, 2026-12-14)."""
    if name == "guide.css":
        data = STYLE.encode("utf-8")
    else:
        with open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), name), "rb") as f:
            data = f.read()
    return "%s?v=%s" % (name, hashlib.sha1(data).hexdigest()[:8])


def page_file(pid):
    return "index.html" if pid == "home" else pid + ".html"


class Site:
    """One language's view of the site: translated sources plus the helpers
    every page needs."""

    def __init__(self, src, lang, langs, photos_dir, values):
        self.src, self.lang, self.langs = src, lang, langs
        self.site, self.ui, self.pages = src["site"], src["ui"], src["pages"]
        self.features = src["features"]
        self.photos_dir = photos_dir
        # photographer briefs: off on the published site, HEXCALIBR_BRIEFS=1 for the owner's local builds
        self.briefs = bool(self.site.get("show_photo_briefs")) or os.environ.get("HEXCALIBR_BRIEFS") == "1"
        # {{TBD}} marks: dropped on the public site, highlighted in drafts (HEXCALIBR_TBD=1)
        tbd = bool(self.site.get("show_tbd")) or os.environ.get("HEXCALIBR_TBD") == "1"
        # the model generator (calib.py) lives in a private repository: while it is,
        # the points that tell readers to run it are left out (generator_public: true
        # in site.yaml brings them back), and the PA card does not print a command
        self.generator = bool(self.site.get("generator_public"))
        self.values = dict(values, _tbd=tbd, _pending=self.ui["link_pending"])
        self.root = "" if lang == "en" else "../"
        self.base = (self.site.get("base_url") or "").rstrip("/")
        self.order = [e["page"] for g in self.site["contents"] for e in g["entries"]
                      if "page" in e]
        self.photos_used = []

    # ------------------------------------------------------------- helpers
    def T(self, key):
        return self.ui[key]

    def md(self, text):
        return markup.inline(text, self.values, self.resolve)

    def paras(self, text):
        return markup.paragraphs(text, self.values, self.resolve)

    def plain(self, text):
        return markup.plain(text, self.values)

    def resolve(self, target):
        """page:<id>[#anchor] -> a relative URL in this language;
        link:<name> -> the address in site.yaml `links:` ("#" while unknown)."""
        if target.startswith("link:"):
            name = target[len("link:"):]
            links = self.site.get("links") or {}
            if name not in links:
                raise SystemExit("link to an unknown address: link:%s (add it to site.yaml links:)" % name)
            addr = links[name]
            if isinstance(addr, dict):   # one address per language, e.g. a local Amazon store
                addr = addr.get(self.lang) or addr.get("default") or addr.get("en") or ""
            return addr or ""   # empty: markup shows the words greyed, "coming soon"
        target = target[len("page:"):]
        pid, _, anchor = target.partition("#")
        if pid not in self.pages:
            raise SystemExit("link to an unknown page: page:%s" % target)
        return page_file(pid) + ("#" + anchor if anchor else "")

    def twin(self, pid, towards):
        """Relative URL of page `pid` in language `towards`, from this page."""
        f = page_file(pid)
        if towards == self.lang:
            return f
        if self.lang == "en":
            return "%s/%s" % (towards, f)
        return ("../" + f) if towards == "en" else ("../%s/%s" % (towards, f))

    def absolute(self, pid, towards):
        rel = page_file(pid) if towards == "en" else "%s/%s" % (towards, page_file(pid))
        if self.base:
            return self.base + "/" + (rel if rel != "index.html" else "").replace("/index.html", "/")
        return self.twin(pid, towards)

    # ---------------------------------------------------------------- head
    def head(self, pid, title, description):
        r = ["<!doctype html>", "<html lang=\"%s\">" % self.lang, "<head>",
             "<meta charset=\"utf-8\">",
             "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">",
             "<meta name=\"color-scheme\" content=\"light dark\">",
             "<title>%s</title>" % _e(title),
             # Printables app ownership (site.yaml printables_app): checked daily, keep it on every page
             *(["<meta name=\"printables:app\" content=\"%s\">" % _e(self.site["printables_app"])]
               if self.site.get("printables_app") else []),
             "<meta name=\"description\" content=\"%s\">" % _e(description),
             "<link rel=\"canonical\" href=\"%s\">" % self.absolute(pid, self.lang)]
        for code in self.langs:
            r.append("<link rel=\"alternate\" hreflang=\"%s\" href=\"%s\">"
                     % (code, self.absolute(pid, code)))
        r.append("<link rel=\"alternate\" hreflang=\"x-default\" href=\"%s\">"
                 % self.absolute(pid, "en"))
        if self.lang == "en" and len(self.langs) > 1:
            twins = {c: self.twin(pid, c) for c in self.langs if c != "en"}
            r.append("<script>%s</script>" % (REDIRECT % (json.dumps(twins), "true" if self.site.get("matomo") else "false")))
        if self.base:   # link previews (Printables, forums, chats): the brand card
            r += ["<meta property=\"og:type\" content=\"website\">",
                  "<meta property=\"og:title\" content=\"%s\">" % _e(title),
                  "<meta property=\"og:description\" content=\"%s\">" % _e(description),
                  "<meta property=\"og:url\" content=\"%s\">" % self.absolute(pid, self.lang),
                  "<meta property=\"og:image\" content=\"%s/og-image.png\">" % self.base,
                  "<meta name=\"twitter:card\" content=\"summary_large_image\">"]
        r += ["<link rel=\"icon\" type=\"image/svg+xml\" href=\"%sfavicon.svg\">" % self.root,
              "<link rel=\"apple-touch-icon\" href=\"%sicon-256.png\">" % self.root,
              "<link rel=\"preconnect\" href=\"https://fonts.googleapis.com\">",
              "<link rel=\"preconnect\" href=\"https://fonts.gstatic.com\" crossorigin>",
              "<link rel=\"stylesheet\" href=\"https://fonts.googleapis.com/css2?"
              "family=Fredoka:wght@500;600&family=Sora:wght@400;700&display=swap\">",
              "<link rel=\"stylesheet\" href=\"%s%s\">" % (self.root, versioned("guide.css")),
              "</head>", "<body>",
              "<a class=\"salta\" href=\"#contenuto\">%s</a>" % _e(self.T("skip_to_content")),
              "<div class=\"pagina\">"]
        return "\n".join(r)

    def language_switch(self, pid, expand=False):
        r = ["<div class=\"testata\">"]
        if expand:
            # shown by MORE (hidden without JavaScript, where it could do nothing)
            r.append("<button type=\"button\" class=\"tutto\" id=\"tutto\" hidden aria-pressed=\"false\" "
                     "data-apri=\"%s\" data-chiudi=\"%s\">%s</button>"
                     % (_e(self.T("more_expand_all")), _e(self.T("more_collapse_all")),
                        _e(self.T("more_expand_all"))))
        r.append("<nav class=\"lang-switch\" aria-label=\"%s\">" % _e(self.T("language")))
        for code, info in self.langs.items():
            active = code == self.lang
            r.append("<a class=\"lang-btn%s\"%s href=\"%s\" hreflang=\"%s\" lang=\"%s\" "
                     "aria-label=\"%s\">%s</a>"
                     % (" is-active" if active else "",
                        " aria-current=\"page\"" if active else "",
                        self.twin(pid, code), code, code, _e(info["name"]),
                        _e(code.upper())))
        r.append("</nav></div>")
        return "".join(r)

    # ------------------------------------------------------------ contents
    def numbering(self):
        """{page id or planned title: number} - only groups marked numbered,
        counted across groups so IDEX tests continue the sequence."""
        n, out = 0, {}
        for g in self.site["contents"]:
            if not g.get("numbered"):
                continue
            for e in g["entries"]:
                n += 1
                out[e.get("page") or e["planned"]] = n
        return out

    def steps_of(self, p):
        """(id, title, search text, is part heading) of a page's steps,
        feature steps expanded."""
        out = []
        for st in p.get("steps", []):
            if "part" in st:
                out.append((None, st["part"], st["part"], True))
            elif "features" in st:
                for x in self.features[st["features"]]["features"]:
                    words = [x.get(k, "") for k in ("name", "what", "pass", "fail_hot", "fail_cold",
                                                    "fail_low", "fail_high")]
                    out.append((x["id"], x["name"], " ".join(
                        self.plain(w) for w in words + self.texts(x) + self.texts(x.get("more", {}))), False))
            else:
                words = [st["title"]] + self.texts(st) + self.texts(st.get("more", {}))
                out.append((st["id"], st["title"], " ".join(self.plain(w) for w in words), False))
        return out

    def texts(self, st):
        """The searchable words of a step body or of its "More" part."""
        out = [st[k] for k in ("intro", "after") if isinstance(st.get(k), str)]
        out += [pt if isinstance(pt, str) else list(pt.values())[0] for pt in st.get("points", [])
                if self.shown(pt)]
        for box in st.get("callouts", []):
            out += [box.get("title", ""), box.get("text", "")] + list(box.get("items", []))
        tab = st.get("table")
        if tab:
            out += [str(c) for row in tab["rows"] for c in row]
        return out

    def side_contents(self, current):
        nums = self.numbering()
        r = ["<details class=\"indice\" id=\"indice\" open>",
             "<summary>%s</summary>" % _e(self.T("contents")),
             "<a class=\"marchio\" href=\"index.html\">"
             "<picture><source srcset=\"%slogo-dark.svg\" media=\"(prefers-color-scheme: dark)\">"
             "<img class=\"logo\" src=\"%slogo.svg\" alt=\"\" width=\"48\" height=\"64\"></picture>"
             "<span><span class=\"parola\">%s</span><span class=\"sotto\">%s</span></span></a>"
             % (self.root, self.root, wordmark(self.values["suite"]), _e(self.site["tagline"])),
             "<div class=\"filtro\"><input type=\"search\" id=\"filtro\" placeholder=\"%s\" "
             "aria-label=\"%s\" autocomplete=\"off\" spellcheck=\"false\"></div>"
             "<p class=\"filtro-vuoto\" hidden>%s</p>"
             % (_e(self.T("filter")), _e(self.T("filter")), _e(self.T("filter_empty"))),
             "<nav aria-label=\"%s\"><ol>" % _e(self.T("contents"))]
        for g in self.site["contents"]:
            r.append("<li class=\"gruppo\">%s</li>" % _e(g["group"]))
            for e in g["entries"]:
                num = nums.get(e.get("page") or e.get("planned"))
                numhtml = "<span class=\"num\">%s</span>" % (num if num else "")
                if "planned" in e:
                    r.append("<li class=\"manca\" data-cerca=\"%s\"><a>%s<span>%s</span></a></li>"
                             % (_e(e["planned"]), numhtml, _e(e["planned"])))
                    continue
                p = self.pages[e["page"]]
                here = p["id"] == current
                label = p.get("nav_title", p["title"])
                r.append("<li class=\"cap%s\" data-cerca=\"%s\"><a href=\"%s\"%s>%s<span>%s</span></a>"
                         % (" attuale" if here else "", _e(label + " " + self.plain(p.get("intro", ""))[:300]),
                            page_file(p["id"]), " aria-current=\"page\"" if here else "",
                            numhtml, _e(label)))
                steps = self.steps_of(p)
                if steps:
                    r.append("<ol class=\"passi%s\">" % ("" if here else " altrove"))
                    for sid, title, words, part in steps:
                        if part:
                            r.append("<li class=\"parte-voce\" data-cerca=\"%s\">%s</li>"
                                     % (_e(words), _e(title)))
                        else:
                            r.append("<li data-cerca=\"%s\"><a href=\"%s#%s\"><span>%s</span></a></li>"
                                     % (_e(words), "" if here else page_file(p["id"]), sid, _e(title)))
                    r.append("</ol>")
                r.append("</li>")
        r.append("</ol></nav></details>")
        return "\n".join(r)

    # --------------------------------------------------------------- parts
    @staticmethod
    def ratio(path):
        """Width / height of a PNG, JPEG or SVG file, or None. For renders and drawings, which must
        never lose an edge to the photo box."""
        try:
            with open(path, "rb") as f:
                head = f.read(65536)
        except OSError:
            return None
        if head[:8] == b"\x89PNG\r\n\x1a\n":
            w, h = int.from_bytes(head[16:20], "big"), int.from_bytes(head[20:24], "big")
            return w / h if h else None
        if head[:2] == b"\xff\xd8":
            i = 2
            while i + 9 < len(head):
                if head[i] != 0xFF:
                    i += 1
                    continue
                m, ln = head[i + 1], int.from_bytes(head[i + 2:i + 4], "big")
                if m in (0xC0, 0xC1, 0xC2):
                    h, w = int.from_bytes(head[i + 5:i + 7], "big"), int.from_bytes(head[i + 7:i + 9], "big")
                    return w / h if h else None
                i += 2 + ln
            return None
        m = re.search(rb'viewBox="\s*[-\d.]+[ ,]+[-\d.]+[ ,]+([\d.]+)[ ,]+([\d.]+)', head)
        return float(m.group(1)) / float(m.group(2)) if m and float(m.group(2)) else None

    @staticmethod
    def box(ph, default="4/3"):
        """The photo's fixed box: `aspect:` ("3/2", "1/1", "3/4"; default 4/3,
        16/9 for videos) and `focus:` (object-position, e.g. "50% 30%"). The
        image covers the box: cropped, never letterboxed (style.py)."""
        a, b = str(ph.get("aspect") or default).split("/")
        style = "aspect-ratio: %s / %s" % (a.strip(), b.strip())
        if ph.get("focus"):
            style += "; object-position: %s" % ph["focus"]
        return " style=\"%s\"" % _e(style)

    def photo(self, ph):
        self.photos_used.append(ph)
        if ph.get("kind") == "video":
            return self.video(ph)
        # An image with words in it has one file per language: <id>.<lang>.<ext>,
        # with <id>.<ext> (English) for the others.
        found = None
        names = [ph["id"] + ext for ext in (".jpg", ".jpeg", ".png", ".webp", ".svg")]
        if self.lang != "en":
            names = [n.replace(ph["id"], "%s.%s" % (ph["id"], self.lang), 1) for n in names] + names
        for name in names:
            if os.path.exists(os.path.join(self.photos_dir, name)):
                found = name
                break
        cap = self.md(ph["caption"]) if ph.get("caption") else ""
        if ph.get("credit"):   # community photo: "Name" or {name, url}
            cr = ph["credit"] if isinstance(ph["credit"], dict) else {"name": ph["credit"]}
            who = ("<a href=\"%s\" rel=\"noopener\">%s</a>" % (_e(cr["url"]), _e(cr["name"]))) if cr.get("url") else _e(cr["name"])
            cap += " <span class=\"credito\">%s</span>" % (_e(self.T("photo_by")) % who if "%s" in self.T("photo_by") else who)
        cap = "<figcaption>%s</figcaption>" % cap if cap else ""
        if found:
            src = "%simg/%s" % (self.root, found)
            box, cls = ph, ""
            if ph["id"].endswith("_render"):
                cls = " class=\"render\""          # contain, not cover: see style.py
            if ph["id"].endswith("_render") and not ph.get("aspect"):
                # a render or drawing keeps its own proportions: the box crops photos, never diagrams
                r = self.ratio(os.path.join(self.photos_dir, found))
                if r:
                    box = dict(ph, aspect="%d/1000" % round(r * 1000))
            return ("<figure><a href=\"%s\"><img src=\"%s\" alt=\"%s\" loading=\"lazy\"%s%s></a>%s</figure>"
                    % (src, src, _e(self.plain(ph["alt"])), cls, self.box(box), cap))
        brief = ""
        if self.briefs and ph.get("shot"):
            brief = ("<details class=\"brief\"><summary>%s</summary><p>%s</p></details>"
                     % (_e(self.T("photo_brief")), self.md(ph["shot"])))
        # A stand-in: an existing photo that fills the slot until the real one is
        # taken (img/<id>.standin.jpg). It has its own alt and caption, says it is
        # provisional, and the shot list marks it as still to redo.
        si = ph.get("stand_in")
        if si and os.path.exists(os.path.join(self.photos_dir, ph["id"] + ".standin.jpg")):
            src = "%simg/%s.standin.jpg" % (self.root, ph["id"])
            if self.briefs and si.get("redo"):
                brief += ("<details class=\"brief\"><summary>%s</summary><p>%s</p></details>"
                          % (_e(self.T("photo_redo")), self.md(si["redo"])))
            return ("<figure class=\"provvisoria\"><a href=\"%s\"><img src=\"%s\" alt=\"%s\" loading=\"lazy\"%s></a>"
                    "<figcaption><span class=\"etichetta\">%s</span> %s</figcaption>%s</figure>"
                    % (src, src, _e(self.plain(si["alt"])), self.box(dict(ph, aspect=si.get("aspect") or ph.get("aspect"))),
                       _e(self.T("photo_provisional")), self.md(si["caption"]), brief))
        return ("<figure class=\"foto-manca\"><div class=\"segnaposto\" role=\"img\" aria-label=\"%s\"%s>"
                "<strong>%s</strong>%s</div>%s%s</figure>"
                % (_e(self.plain(ph["alt"])), self.box(ph), _e(self.T("photo_to_come")),
                   "<code>%s</code>" % _e(ph["id"]) if self.briefs else "", cap, brief))

    def video(self, ph):
        """A short silent clip (e.g. nozzle cam): img/<id>.webm and/or .mp4, optional
        poster img/<id>.jpg. `youtube: <video id>` embeds a longer video instead."""
        cap = "<figcaption>%s</figcaption>" % self.md(ph["caption"]) if ph.get("caption") else ""
        alt = _e(self.plain(ph["alt"]))
        if ph.get("youtube"):
            return ("<figure class=\"video\"><iframe src=\"https://www.youtube-nocookie.com/embed/%s\" title=\"%s\" "
                    "loading=\"lazy\" allow=\"encrypted-media; picture-in-picture\" allowfullscreen%s></iframe>%s</figure>"
                    % (_e(ph["youtube"]), alt, self.box(ph, "16/9"), cap))
        sources = [(ext, mime) for ext, mime in ((".webm", "video/webm"), (".mp4", "video/mp4"))
                   if os.path.exists(os.path.join(self.photos_dir, ph["id"] + ext))]
        if sources:
            poster = ""
            for ext in (".jpg", ".jpeg", ".png", ".webp"):
                if os.path.exists(os.path.join(self.photos_dir, ph["id"] + ext)):
                    poster = " poster=\"%simg/%s%s\"" % (self.root, ph["id"], ext)
                    break
            srcs = "".join("<source src=\"%simg/%s%s\" type=\"%s\">" % (self.root, ph["id"], ext, mime)
                           for ext, mime in sources)
            return ("<figure class=\"video\"><video muted loop playsinline controls preload=\"metadata\"%s "
                    "aria-label=\"%s\"%s>%s</video>%s</figure>" % (poster, alt, self.box(ph, "16/9"), srcs, cap))
        brief = ""
        if self.briefs and ph.get("shot"):
            brief = ("<details class=\"brief\"><summary>%s</summary><p>%s</p></details>"
                     % (_e(self.T("photo_brief")), self.md(ph["shot"])))
        return ("<figure class=\"foto-manca\"><div class=\"segnaposto\" role=\"img\" aria-label=\"%s\"%s>"
                "<strong>%s</strong>%s</div>%s%s</figure>"
                % (alt, self.box(ph, "16/9"), _e(self.T("video_to_come")),
                   "<code>%s</code>" % _e(ph["id"]) if self.briefs else "", cap, brief))

    def callout(self, c):
        """A boxed warning or note, at the top of a page or of a step."""
        inner = []
        if c.get("title"):
            inner.append("<p class=\"avviso-titolo\"><strong>%s</strong></p>" % self.md(c["title"]))
        if c.get("text"):
            inner.append("<p>%s</p>" % self.md(c["text"]))
        if c.get("items"):
            inner.append("<ul>%s</ul>" % "".join("<li>%s</li>" % self.md(x) for x in c["items"]))
        return ("<div class=\"avviso %s\" role=\"note\"><div>%s</div></div>"
                % (_e(c.get("kind", "info")), "".join(inner)))

    GENERATOR = re.compile(r"calib\.py|`--[a-z]")

    def shown(self, pt):
        """False for a point that needs the (still private) generator."""
        text = pt if isinstance(pt, str) else next(iter(pt.values()))
        return self.generator or not self.GENERATOR.search(text)

    def printables(self, name):
        """The download box of a guide (`printables: <link name>` on a step):
        a button to the test's Printables page and a link to the whole
        collection; before upload, a disabled "Coming to Printables"."""
        links = self.site.get("links") or {}
        for n in (name, "printables-collection"):
            if n not in links:
                raise SystemExit("printables: unknown address %s (add it to site.yaml links:)" % n)
        url, hub = links[name], links["printables-collection"]
        r = ["<div class=\"scarica\">"]
        if url:
            label = (self.T("printables_collection") % self.values["suite"] if name == "printables-collection"
                     else self.T("download_printables"))
            r.append("<a class=\"bottone\" href=\"%s\" rel=\"noopener\">%s</a>" % (_e(url), _e(label)))
        else:
            r.append("<span class=\"bottone spento\" aria-disabled=\"true\">%s</span>" % _e(self.T("coming_to_printables")))
        if hub and name != "printables-collection":
            r.append("<a href=\"%s\" rel=\"noopener\">%s</a>" % (_e(hub), _e(self.T("printables_collection") % self.values["suite"])))
        r.append("</div>")
        return "".join(r)

    def points(self, pts):
        r = ["<ul class=\"punti\">"]
        for pt in pts:
            if not self.shown(pt):
                continue
            if isinstance(pt, str):
                r.append("<li>%s</li>" % self.md(pt))
                continue
            (kind, text), = pt.items()
            if kind == "warn":
                r.append("<li class=\"attenzione\">%s</li>" % self.md(text))
            else:
                r.append("<li class=\"k-%s\"><span class=\"etichetta\">%s</span>%s</li>"
                         % (kind, _e(self.T("kind_" + kind)), self.md(text)))
        r.append("</ul>")
        return "".join(r)

    def more(self, m):
        """The collapsed part of a step, a feature or a page intro: a native
        <details>, closed; never holds a warning (content.validate)."""
        if not m:
            return ""
        inner = []
        if m.get("intro"):
            inner.append("<div class=\"attacco\">%s</div>" % self.paras(m["intro"]))
        inner += [self.callout(c) for c in m.get("callouts", [])]
        if m.get("table"):
            inner.append(self.table(m["table"]))
        if m.get("points"):
            inner.append(self.points(m["points"]))
        if m.get("after"):
            inner.append("<div class=\"dopo\">%s</div>" % self.paras(m["after"]))
        if m.get("photos"):
            inner.append("<div class=\"foto foto-extra\">%s</div>" % "".join(self.photo(ph) for ph in m["photos"]))
        return ("<details class=\"approfondisci\"><summary>%s</summary><div class=\"approfondisci-corpo\">%s</div></details>"
                % (_e(self.T("more")), "".join(inner)))

    def cell(self, text):
        """A table cell: one line per "\\n"; lines starting with "- " make a
        bulleted list, lines starting with "1. ", "2. "... a numbered one. A
        .3mf file name in `code` keeps its words together and may wrap only
        once, before its numbers."""
        out, items, kind = [], [], None

        def flush():
            if items:
                out.append("<%s class=\"cella-punti\">%s</%s>" % (kind, "".join(items), kind))
                items.clear()

        for line in text.split("\n"):
            m = re.match(r"(- |\d+\. )", line)
            if m:
                k = "ul" if m.group(1) == "- " else "ol"
                if k != kind:
                    flush()
                kind = k
                items.append("<li>%s</li>" % self.md(line[m.end():]))
                continue
            flush()
            out.append(self.md(line))
        flush()
        html = ""
        for i, x in enumerate(out):
            lst = ("<ul", "<ol")
            if i and not x.startswith(lst) and not out[i - 1].startswith(lst):
                html += "<br>"
            html += x

        def file_name(m):
            name = m.group(1)
            if not name.endswith(".3mf"):
                return m.group(0)
            parts = re.split(r"(?<=_)(?=\d)", name, maxsplit=1)
            return "<code class=\"file\">%s</code>" % "<wbr>".join("<span>%s</span>" % x for x in parts)
        return re.sub(r"<code>(.*?)</code>", file_name, html)

    def table(self, tab):
        r = ["<div class=\"tabella\"><table><thead><tr>"]
        r += ["<th scope=\"col\">%s</th>" % self.md(h) for h in tab["head"]]
        r.append("</tr></thead><tbody>")
        for row in tab["rows"]:
            r.append("<tr>%s</tr>" % "".join("<td>%s</td>" % self.cell(str(c)) for c in row))
        r.append("</tbody></table></div>")
        return "".join(r)

    def _signed(self, v):
        """+0.075 style, with the language's decimal comma where it has one."""
        t = ("%+.3f" % v).rstrip("0").rstrip(".").replace("-", "\u2212")
        return t.replace(".", ",") if self.lang != "en" else t

    def ladder(self, lad):
        """The first-layer ladder form (`ladder: {count, step, start}` on a step): the user types the
        Z offset shown before the print; the table fills with the value to set at each hexagon, says
        what the printer must show at the end (a missed click shows up there), and the hexagon
        ticked as best gives the value to save. Nothing to type while the nozzle is moving."""
        n, step, start = int(lad["count"]), float(lad["step"]), float(lad["start"])
        words = {"pick": self.T("ladder_pick"), "save": self.T("ladder_save"), "end": self.T("ladder_end")}
        r = ["<form class=\"scala-z\" id=\"scala-z\" data-count=\"%d\" data-step=\"%g\" data-start=\"%g\" "
             "data-words=\"%s\" onsubmit=\"return false\">" % (n, step, start, _e(json.dumps(words))),
             "<p><label for=\"scala-ora\">%s</label> <input id=\"scala-ora\" type=\"text\" inputmode=\"decimal\" "
             "size=\"7\" placeholder=\"0.000\"> <span class=\"scala-via\">%s <b id=\"scala-via\">\u2013</b></span></p>"
             % (_e(self.T("ladder_now")), _e(self.T("ladder_start") % self._signed(start))),
             "<div class=\"tabella\"><table><thead><tr><th scope=\"col\">%s</th><th scope=\"col\">%s</th>"
             "<th scope=\"col\">%s</th></tr></thead><tbody>"
             % tuple(_e(self.T(k)) for k in ("ladder_hex", "ladder_target", "ladder_best"))]
        for i in range(n):
            r.append("<tr><td><b>%d</b></td><td class=\"obiettivo\">\u2013</td>"
                     "<td><input type=\"radio\" name=\"scala-best\" value=\"%d\" aria-label=\"%s %d\"></td></tr>"
                     % (i + 1, i, _e(self.T("ladder_best")), i + 1))
        r.append("</tbody></table></div>")
        r.append("<p class=\"scala-fine\" id=\"scala-fine\"></p>"
                 "<p class=\"scala-esito\" id=\"scala-esito\" aria-live=\"polite\"></p>"
                 "<p><button type=\"button\" id=\"scala-cancella\">%s</button></p></form>" % _e(self.T("ladder_clear")))
        return "".join(r)

    def flowpick(self, fp):
        """The flow guide's selector (`flowpick: {coarse: [..], half, step, pattern}`): tick the best
        coarse pad -> the fine file to print; tick the best fine pad and type the extrusion
        multiplier now in the filament profile -> the new value (now x percent / 100)."""
        coarse = [int(v) for v in fp["coarse"]]
        half, step = int(fp["half"]), int(fp.get("step", 1))
        words = {k: self.T("flow_" + k) for k in ("pick_coarse", "next", "edge_coarse", "pick_fine", "type_now",
                                                 "result", "edge_fine", "perfect", "odd")}
        head = "<thead><tr><th scope=\"col\">%s</th><th scope=\"col\">%s</th><th scope=\"col\">%s</th></tr></thead>" \
            % tuple(_e(self.T(k)) for k in ("flow_pad", "flow_value", "ladder_best"))
        r = ["<form class=\"scala-z flusso\" id=\"flusso-scelta\" data-coarse=\"%s\" data-half=\"%d\" "
             "data-step=\"%d\" data-pattern=\"%s\" data-words=\"%s\" onsubmit=\"return false\">"
             % (_e(json.dumps(coarse)), half, step, _e(fp["pattern"]), _e(json.dumps(words))),
             "<p><b>%s</b></p>" % _e(self.T("flow_coarse_title")),
             "<div class=\"tabella\" id=\"flusso-grosso\"><table>%s<tbody>" % head]
        for i, v in enumerate(coarse):
            r.append("<tr><td><b>%d</b></td><td>%d %%</td><td><input type=\"radio\" name=\"flusso-c\" value=\"%d\" "
                     "aria-label=\"%s %d\"></td></tr>" % (i + 1, v, i, _e(self.T("ladder_best")), i + 1))
        r.append("</tbody></table></div>")
        r.append("<p class=\"scala-esito\" id=\"flusso-file\" aria-live=\"polite\"></p>")
        r.append("<div id=\"flusso-fine\" hidden><p><b>%s</b></p><div class=\"tabella\"><table>%s<tbody>"
                 % (_e(self.T("flow_fine_title")), head))
        for i in range(2 * half + 1):
            r.append("<tr><td><b>%d</b></td><td class=\"obiettivo\">\u2013</td><td><input type=\"radio\" "
                     "name=\"flusso-f\" value=\"%d\" aria-label=\"%s %d\"></td></tr>"
                     % (i + 1, i, _e(self.T("ladder_best")), i + 1))
        r.append("</tbody></table></div>")
        r.append("<p><label for=\"flusso-ora\">%s</label> <input id=\"flusso-ora\" type=\"text\" "
                 "inputmode=\"decimal\" size=\"7\" placeholder=\"1.00\"></p>" % _e(self.T("flow_now")))
        r.append("<p class=\"scala-esito\" id=\"flusso-esito\" aria-live=\"polite\"></p></div>")
        r.append("<p><button type=\"button\" id=\"flusso-cancella\">%s</button></p></form>" % _e(self.T("ladder_clear")))
        return "".join(r)

    def step(self, sid, title, number, body_html, photos, top="", bottom=""):
        """`top`: html at full width under the title, above the photos and the text; `bottom`: at
        full width under them (a wide table)."""
        r = ["<section class=\"passo\" id=\"%s\">" % sid,
             "<h2>%s<a class=\"ancora\" href=\"#%s\">%s</a></h2>"
             % ("<span class=\"numero\">%s</span> " % _e(self.T("step_n") % number) if number else "",
                sid, _e(title)),
             top, "<div class=\"corpo%s\">" % ("" if photos else " solo-testo")]
        if photos:
            r.append("<div class=\"foto\">%s</div>" % "".join(self.photo(ph) for ph in photos))
        r.append("<div>%s</div></div>%s</section>" % (body_html, bottom))
        return "\n".join(r)

    def feature_steps(self, fid, start):
        fs = self.features[fid]
        out, n = [], start
        for x in fs["features"]:
            n += 1 if start else 0
            body = []
            if x.get("weight"):
                # pressure advance: "primary" probes decide, "check" probes confirm
                body.append("<p class=\"peso peso-%s\">%s</p>"
                            % (_e(x["weight"]), _e(self.T("weight_" + x["weight"]))))
            if x.get("what"):
                body.append("<p class=\"attacco\">%s</p>" % self.md(x["what"]))
            body.append("<div class=\"esiti\">")
            for key, cls, label in (("pass", "ok", "state_pass"), ("fail", "caldo", "state_fail"),
                                    ("fail_hot", "caldo", "state_hot"),
                                    ("fail_cold", "freddo", "state_cold"), ("fail_low", "caldo", "state_low"),
                                    ("fail_high", "freddo", "state_high")):
                if x.get(key):
                    body.append("<div class=\"%s\"><b class=\"lab\">%s</b>%s</div>"
                                % (cls, _e(self.T(label)), self.md(x[key])))
            body.append("</div>")
            if x.get("points"):
                body.append(self.points(x["points"]))
            body.append(self.more(x.get("more")))
            title = "%s · %s" % (x["letter"], x["name"]) if x.get("letter") else x["name"]
            out.append(self.step(x["id"], title, n if start else None, "".join(body),
                                 x.get("photos", [])))
        return out, n

    def sketch(self, rel):
        """A page's pencil sketch (`sketch:`, under img/), inlined so its
        stroke="currentColor" follows the theme. Decorative: hidden from
        screen readers, its <title> dropped (no hover tooltip)."""
        with open(os.path.join(self.photos_dir, rel), encoding="utf-8") as f:
            svg = f.read().strip()
        svg = re.sub(r"<\?xml[^>]*>\s*", "", svg)
        svg = re.sub(r"<title>.*?</title>", "", svg, flags=re.S)
        svg = svg.replace("<svg ", "<svg focusable=\"false\" ", 1)
        return "<div class=\"schizzo\" aria-hidden=\"true\">%s</div>" % svg

    def map(self, fs):
        """The lettered top view of a tower (`map:` of a features file): one letter
        per scorecard column (`letter:`). Inlined from img/, so that its colours
        follow the theme and its words ({0}, {1}...) the language."""
        m = fs["map"]
        with open(os.path.join(self.photos_dir, m["svg"]), encoding="utf-8") as f:
            svg = f.read().strip()
        for i, text in enumerate(m["labels"]):
            svg = svg.replace("{%d}" % i, _e(self.plain(text)))
        svg = svg.replace("<svg ", "<svg focusable=\"false\" role=\"img\" aria-label=\"%s\" " % _e(self.plain(m["alt"])), 1)
        return "<figure class=\"mappa\">%s<figcaption>%s</figcaption></figure>" % (svg, self.md(m["caption"]))

    def drawing(self, ref):
        """A lettered drawing of a test's parts (`maps: {name: {svg, alt, caption}}` in a features
        file; a step asks for it with `map: <features id>/<name>`). Inlined like the map, but with
        every colour and size written in the SVG itself: no rule of the stylesheet touches it."""
        fid, name = ref.split("/", 1)
        m = self.features[fid]["maps"][name]
        with open(os.path.join(self.photos_dir, m["svg"]), encoding="utf-8") as f:
            svg = f.read().strip()
        svg = svg.replace("<svg ", "<svg focusable=\"false\" role=\"img\" aria-label=\"%s\" " % _e(self.plain(m["alt"])), 1)
        return ("<figure class=\"disegno disegno-%s\">%s<figcaption>%s</figcaption></figure>"
                % (_e(name), svg, self.md(m["caption"])))

    @staticmethod
    def column(x):
        """A scorecard column head: its letter on the drawing, then its short name."""
        short = _e(x.get("short", x["name"]))
        return "<b class=\"lettera\">%s</b> %s" % (_e(x["letter"]), short) if x.get("letter") else short

    # ---------------------------------------------------------------- pages
    def page(self, pid):
        p = self.pages[pid]
        nums = self.numbering()
        title = p["title"]
        full_title = (self.T("page_title") % (self.plain(title), self.values["suite"])
                      if pid != "home" else "%s — %s" % (self.values["suite"], self.plain(title)))
        head = self.head(pid, full_title, self.plain(p.get("description", p.get("intro", "")))[:160])
        if p.get("kind") == "scorecard":
            # the card has one column per feature: it needs the long side of the sheet
            head = head.replace("</head>", "<style>@page { size: A4 portrait; margin: 12mm; }</style>\n</head>")
        has_more = p.get("kind") != "scorecard" and (
            "more" in p or any("more" in st for st in p.get("steps", []))
            or any("more" in x for st in p.get("steps", []) if "features" in st
                   for x in self.features[st["features"]]["features"]))
        r = [head,
             self.side_contents(pid),
             "<main id=\"contenuto\">",
             self.language_switch(pid, expand=has_more)]
        crumb = (self.T("test_n") % nums[pid]) if pid in nums else p.get("breadcrumb", "")
        if crumb:
            r.append("<p class=\"briciole\">%s</p>" % _e(crumb))
        r.append("<h1>%s</h1>" % self.md(title))
        sketch = self.sketch(p["sketch"]) if p.get("sketch") else ""
        if sketch:
            r.append("<div class=\"apertura\">" + sketch)
        if p.get("intro") and p.get("kind") == "privacy":
            # a legal text: plain paragraphs, the switch, then the rest
            r.append("<div class=\"prosa\">%s</div>" % self.paras(p["intro"]))
            r.append(self.nostats_switch())
            if p.get("after"):
                r.append("<div class=\"prosa\">%s</div>" % self.paras(p["after"]))
        elif p.get("intro"):
            r.append("<div class=\"occhiello\">%s</div>" % self.paras(p["intro"]))
        if p.get("more"):
            r.append("<div class=\"occhiello-piu\">%s</div>" % self.more(p["more"]))
        if sketch:
            r.append("</div>")
        for c in p.get("callouts", []):
            r.append(self.callout(c))
        if p.get("need"):
            need = p["need"]
            r.append("<section class=\"serve\"><h2>%s</h2><div class=\"due\">" % _e(need["title"]))
            for col in need["columns"]:
                r.append("<div><h3>%s</h3><ul>%s</ul></div>"
                         % (_e(col["title"]), "".join("<li>%s</li>" % self.md(i) for i in col["items"])))
            r.append("</div></section>")
        if p.get("show_tests"):
            # tests_view (home.yaml): "list" (default), "grid", or "grid+list"
            view = p.get("tests_view", "list")
            if "grid" in view:
                r.append(self.tests_grid())
            if "list" in view:
                r.append(self.tests_list())
        if p.get("kind") == "scorecard":
            r.append(self.scorecard(p))
        if p.get("kind") == "tool":
            r.append(self.tool(p))
        n = 0
        numbered = p.get("numbered", False)
        for st in p.get("steps", []):
            if "part" in st:
                r.append("<h2 class=\"parte\">%s</h2>" % _e(st["part"]))
                continue
            if "features" in st:
                html_steps, n = self.feature_steps(st["features"], n if numbered else 0)
                r += html_steps
                continue
            if numbered:
                n += 1
            body = [self.callout(c) for c in st.get("callouts", [])]
            if st.get("intro"):
                body.append("<div class=\"attacco\">%s</div>" % self.paras(st["intro"]))
            wide = ""
            if st.get("table"):
                # beside photos a table of 5+ columns is too narrow to read: full width under them
                if st.get("photos") and len(st["table"]["head"]) >= 5:
                    wide = "<div class=\"tabella-larga\">%s</div>" % self.table(st["table"])
                else:
                    body.append(self.table(st["table"]))
            if st.get("points"):
                body.append(self.points(st["points"]))
            if st.get("scorecard"):
                body.append("<div class=\"scarica\"><a class=\"bottone\" href=\"%s\">%s</a></div>"
                            % (page_file(st["scorecard"]), _e(self.T("open_scorecard"))))
            top = []
            for ref in ([st["map"]] if isinstance(st.get("map"), str) else st.get("map") or []):
                if "/" not in ref:
                    body.append(self.map(self.features[ref]))
                else:      # beside photos the column is too narrow to read a drawing
                    (top if st.get("photos") else body).append(self.drawing(ref))
            if st.get("ladder"):
                body.append(self.ladder(st["ladder"]))
            if st.get("flowpick"):
                body.append(self.flowpick(st["flowpick"]))
            if st.get("printables"):
                body.append(self.printables(st["printables"]))
            if st.get("translators"):
                names = ["<li><b>%s</b>: %s</li>" % (_e(info["name"]), _e(", ".join(info["translators"])))
                         for code, info in self.langs.items() if info.get("translators")]
                if names:
                    body.append("<ul class=\"punti\">%s</ul>" % "".join(names))
            if st.get("after"):
                body.append("<div class=\"dopo\">%s</div>" % self.paras(st["after"]))
            body.append(self.more(st.get("more")))
            r.append(self.step(st["id"], st["title"], n if numbered else None, "".join(body),
                               st.get("photos", []), "".join(top), wide))
        i = self.order.index(pid)
        before = self.order[i - 1] if i else None
        after = self.order[i + 1] if i + 1 < len(self.order) else None
        if before or after:
            r.append("<nav class=\"avanti\" aria-label=\"%s\">" % _e(self.T("pages_nav")))
            r.append(self.shortcut(before, "previous", "") if before else "<span></span>")
            r.append(self.shortcut(after, "next", " dopo-link") if after else "<span></span>")
            r.append("</nav>")
        score = ""
        if p.get("kind") == "scorecard":
            mode = self.features[p["features"]].get("scoring")
            score = {"bands": SCORE_BANDS, "idex": IDEX_FIT + SCORE_IDEX, "flow": SCORE_FLOW,
                     "dims": DIMS_FIT + SCORE_DIMS}.get(mode, SCORE)
        if any(st.get("ladder") for st in p.get("steps", [])):
            score += LADDER
        if any(st.get("flowpick") for st in p.get("steps", [])):
            score += FLOWPICK
        if p.get("kind") == "tool":
            # the tool's own files (site/js/, copied by build) and the page glue
            r.append("".join("<script src=\"%s%s\"></script>" % (self.root, versioned("js/" + f)) for f in TOOLS[p["tool"]][0]))
            score += TOOLS[p["tool"]][1]
        if p.get("kind") == "privacy":
            score += NOSTATS
        if "privacy" in self.pages and pid != "privacy":
            r.append("<footer class=\"piede\"><a href=\"%s\">%s</a></footer>"
                     % (page_file("privacy"), _e(self.T("privacy_link"))))
        r.append("</main></div>\n<script>%s%s%s%s</script>\n%s</body>\n</html>\n"
                 % (FOLLOW, FILTER, MORE if has_more else "", score, self.statistics()))
        return "\n".join(r)

    def nostats_switch(self):
        """The "Don't count my visits" switch of the privacy page (NOSTATS)."""
        return ("<div class=\"interruttore\"><button type=\"button\" id=\"nostats\" role=\"switch\" aria-checked=\"false\" "
                "data-on=\"%s\" data-off=\"%s\" data-dnt=\"%s\" data-nostore=\"%s\"><span class=\"leva\" aria-hidden=\"true\"></span>%s</button>"
                "<p id=\"nostats-state\" class=\"stato\" aria-live=\"polite\"></p></div>"
                % tuple(_e(self.T(k)) for k in ("nostats_on", "nostats_off", "nostats_dnt", "nostats_nostore", "nostats_label")))

    def statistics(self):
        """The Matomo snippet (site.yaml matomo), or nothing."""
        m = self.site.get("matomo")
        if not m:
            return ""
        return "<script>%s</script>\n" % (MATOMO % (json.dumps(m["host"]), json.dumps(m["url"]), int(m["site"])))

    def shortcut(self, pid, label, cls):
        p = self.pages[pid]
        return ("<a class=\"%s\" href=\"%s\"><span>%s</span>%s</a>"
                % (cls.strip(), page_file(pid), _e(self.T(label)), _e(p.get("nav_title", p["title"]))))

    def tests_list(self):
        nums = self.numbering()
        r = ["<ul class=\"capitoli\">"]
        for g in self.site["contents"]:
            if not g.get("numbered"):
                continue
            r.append("<li class=\"gruppo\">%s</li>" % _e(g["group"]))
            for e in g["entries"]:
                note = e.get("note")
                if "planned" in e:
                    r.append("<li><span class=\"vuoto\"><span class=\"num\">%d</span>"
                             "<span><b>%s</b> <em>— %s</em></span></span></li>"
                             % (nums[e["planned"]], _e(e["planned"]),
                                self.md(note) + " · " + _e(self.T("not_written_yet")) if note
                                else _e(self.T("not_written_yet"))))
                else:
                    p = self.pages[e["page"]]
                    r.append("<li><a href=\"%s\"><span class=\"num\">%d</span>"
                             "<span><b>%s</b>%s</span></a></li>"
                             % (page_file(p["id"]), nums[p["id"]], _e(p.get("nav_title", p["title"])),
                                (" <em>— %s</em>" % self.md(note)) if note else ""))
        r.append("</ul>")
        return "\n".join(r)

    def tests_grid(self):
        """The numbered tests as a grid of photo tiles, in the recommended order:
        img/TH_<page>.jpg (600 x 400, made from each guide's overview photo, see
        tools/make_thumbs.sh), the number, the name and the contents note."""
        nums = self.numbering()
        groups = [g for g in self.site["contents"] if g.get("numbered")]
        r = ["<h2 class=\"tessere-titolo\">%s</h2><div class=\"tessere\">" % _e(groups[0]["group"])]
        for g in groups:
            for e in g["entries"]:
                if "planned" in e:
                    continue
                p = self.pages[e["page"]]
                th = "TH_%s.jpg" % p["id"]
                img = ("<img src=\"%simg/%s\" alt=\"\" loading=\"lazy\" width=\"600\" height=\"400\">" % (self.root, th)
                       if os.path.exists(os.path.join(self.photos_dir, th)) else "<span class=\"senza\"></span>")
                r.append("<a class=\"tessera\" href=\"%s\">%s<span class=\"testo\">"
                         "<span class=\"titolo\"><span class=\"num\">%d</span><b>%s</b></span>%s</span></a>"
                         % (page_file(p["id"]), img, nums[p["id"]],
                            _e(p.get("nav_title", p["title"])),
                            ("<em>%s</em>" % self.md(e["note"])) if e.get("note") else ""))
        r.append("</div>")
        return "\n".join(r)

    def tool(self, p):
        """A page tool that works on a file the reader drops (kind: tool). Only
        `retraction` for now: the G-code rewriter (site/js/retraction.js, with
        site/js/bgcode.js for binary G-code). Everything runs in the browser."""
        if p.get("tool") != "retraction":
            raise SystemExit("%s: unknown tool %r" % (p["id"], p.get("tool")))
        keys = ("rt_reading", "rt_working", "rt_done", "rt_err_type", "rt_err_3mf", "rt_err_read",
                "rt_err_no_marker", "rt_err_bad_marker", "rt_err_already", "rt_err_firmware_retraction",
                "rt_err_unsupported", "rt_err_no_ring", "rt_err_ring_mismatch", "rt_err_no_retracts",
                "rt_err_no_gap_travels", "rt_err_gap_missed", "rt_err_internal")
        words = {k[3:]: self.T(k) for k in keys}
        return ("<section class=\"strumento\" id=\"riscrivi\" data-words=\"%s\">"
                "<label class=\"rt-drop\" id=\"rt-drop\"><span>%s</span>"
                "<input type=\"file\" id=\"rt-file\" accept=\".gcode,.bgcode,.gco,.g\">"
                "<span class=\"rt-scegli\">%s</span></label>"
                "<p class=\"rt-stato\" id=\"rt-stato\" role=\"status\" aria-live=\"polite\"></p>"
                "<div id=\"rt-esito\" hidden>"
                "<p><a class=\"rt-scarica matomo_ignore\" id=\"rt-scarica\" href=\"#\">%s</a> <code id=\"rt-nome\"></code></p>"
                "<p class=\"rt-nota\">%s</p>"
                "<table class=\"rt-gap\"><thead><tr><th scope=\"col\">%s</th><th scope=\"col\">%s</th>"
                "<th scope=\"col\">%s</th></tr></thead><tbody id=\"rt-righe\"></tbody></table>"
                "</div></section>"
                % (_e(json.dumps(words, ensure_ascii=False)), _e(self.T("rt_drop")), _e(self.T("rt_choose")),
                   _e(self.T("rt_download")), _e(self.T("rt_note")), _e(self.T("rt_gap")),
                   _e(self.T("rt_length")), _e(self.T("rt_travels"))))

    def scorecard(self, p):
        fs = self.features[p["features"]]
        if fs.get("scoring") == "bands":
            return self.scorecard_bands(fs)
        if fs.get("scoring") == "idex":
            return self.scorecard_idex(fs)
        if fs.get("scoring") == "flow":
            return self.scorecard_flow(fs)
        if fs.get("scoring") == "dims":
            return self.scorecard_dims(p, fs)
        feats = fs["features"]
        nblocks = fs.get("blocks_max", 9)
        presets = {m["name"]: m["temps"] for m in fs.get("presets", [])}
        words = {"P": self.T("state_pass"), "H": self.T("state_hot"), "C": self.T("state_cold"),
                 "-": self.T("state_na"), "empty": self.T("state_empty"),
                 "best": self.T("score_best"), "tie": self.T("score_tie"),
                 "block": self.T("block")}
        r = ["<section class=\"scorecard\">"]
        if fs.get("rules"):
            r.append("<h2>%s</h2><ol class=\"regole\">%s</ol>"
                     % (_e(fs.get("rule_title", "")), "".join("<li>%s</li>" % self.md(x) for x in fs["rules"])))
        r.append("<div class=\"scheda-strumenti\">")
        if presets:
            r.append("<label>%s <select id=\"preset\"><option value=\"\">%s</option>%s</select></label>"
                     % (_e(self.T("score_material")), _e(self.T("score_material_none")),
                        "".join("<option value=\"%s\">%s</option>" % (_e(k), _e(k)) for k in presets)))
        r.append("<button type=\"button\" id=\"azzera\">%s</button>" % _e(self.T("score_clear")))
        r.append("<button type=\"button\" id=\"stampa\">%s</button>" % _e(self.T("score_print")))
        r.append("</div>")
        # weight "confirms": shown and marked, never counted (passes, tie-break, gate)
        nc = [x for x in feats if x.get("weight") == "confirms"]
        r.append("<p class=\"legenda\"><span><b class=\"P\">✓</b>%s</span><span><b class=\"H\">H</b>%s</span>"
                 "<span><b class=\"C\">C</b>%s</span><span><b>–</b>%s</span>%s</p>"
                 % (_e(self.T("state_pass")), _e(self.T("state_hot")), _e(self.T("state_cold")),
                    _e(self.T("state_na")),
                    "".join("<span class=\"nc\"><i>%s</i>: %s</span>"
                            % (_e(x.get("short", x["name"])), _e(self.T("score_not_counted"))) for x in nc)))
        r.append("<div class=\"scheda-wrap\"><table class=\"scheda\" id=\"scheda\" data-words=\"%s\" "
                 "data-gate=\"%s\" data-presets=\"%s\">"
                 % (_e(json.dumps(words, ensure_ascii=False)), _e(fs.get("gate", "")),
                    _e(json.dumps(presets))))
        r.append("<thead><tr><th scope=\"col\">%s</th><th scope=\"col\">°C</th>" % _e(self.T("block")))
        for x in feats:
            if x in nc:
                r.append("<th scope=\"col\" class=\"nc\" title=\"%s – %s\">%s</th>"
                         % (_e(self.plain(x["name"])), _e(self.T("score_not_counted")), _e(x.get("short", x["name"]))))
            else:
                r.append("<th scope=\"col\" title=\"%s\">%s</th>" % (_e(self.plain(x["name"])), _e(x.get("short", x["name"]))))
        r.append("<th scope=\"col\">%s</th><th scope=\"col\">%s</th></tr></thead><tbody>"
                 % (_e(self.T("score_passes")), _e(self.T("score_notes"))))
        for b in range(1, nblocks + 1):
            r.append("<tr><th scope=\"row\">%d</th><td class=\"temp\"><input type=\"text\" "
                     "inputmode=\"numeric\" aria-label=\"%s %d °C\" placeholder=\"____\"></td>"
                     % (b, _e(self.T("block")), b))
            for x in feats:
                name = self.plain(x.get("short", x["name"]))
                if x in nc:
                    name += " (%s)" % self.T("score_not_counted")
                r.append("<td%s><button type=\"button\" class=\"cella\" data-v=\"\" data-f=\"%s\"%s "
                         "data-name=\"%s %d, %s\" aria-label=\"%s %d, %s: %s\"></button></td>"
                         % (" class=\"nc\"" if x in nc else "", x["id"], " data-count=\"0\"" if x in nc else "",
                            _e(self.T("block")), b, _e(name),
                            _e(self.T("block")), b, _e(name), _e(self.T("state_empty"))))
            r.append("<td class=\"voto\"></td><td class=\"note\"></td></tr>")
        r.append("</tbody></table></div>")
        r.append("<p class=\"esito-scheda\" id=\"esito\" aria-live=\"polite\"></p>")
        r.append("<p class=\"nota\">%s</p>" % self.md(self.T("score_footer")))
        r.append("</section>")
        return "\n".join(r)

    def scorecard_bands(self, fs):
        """The pressure-advance card: one row per band with its PA value
        (filled from the firmware menu, or typed), states pass / L too low /
        H too high / not scored, and the band picked by the rule (SCORE_BANDS)."""
        feats = fs["features"]
        nbands = fs.get("blocks_max", 9)
        presets = {m["name"]: {"v": m["temps"], "fw": m.get("firmware", ""), "p": m.get("preset", ""),
                               "var": m.get("variant", "")} for m in fs.get("presets", [])}
        words = {"P": self.T("state_pass"), "L": self.T("state_low"), "H": self.T("state_high"),
                 "-": self.T("state_na"), "empty": self.T("state_empty"),
                 "best": self.T("score_band_best"), "tie": self.T("score_band_tie"),
                 "edge": self.T("score_band_edge"), "none": self.T("score_band_none"),
                 "odd": self.T("score_band_odd"), "novalue": self.T("score_band_novalue"),
                 "low_fine": self.T("score_band_low_fine"), "low_coarse": self.T("score_band_low_coarse"),
                 "high_fine": self.T("score_band_high_fine"), "high_coarse": self.T("score_band_high_coarse"),
                 "fine": self.T("score_band_fine") if self.generator else "",
                 # the command stays out of the page while the generator is private
                 "cmd": "python3 -I calib.py pressure-advance" if self.generator else ""}
        r = ["<section class=\"scorecard\">"]
        if fs.get("rules"):
            r.append("<h2>%s</h2><ol class=\"regole\">%s</ol>"
                     % (_e(fs.get("rule_title", "")), "".join("<li>%s</li>" % self.md(x) for x in fs["rules"])))
        r.append("<div class=\"scheda-strumenti\">")
        if presets:
            r.append("<label>%s <select id=\"preset\"><option value=\"\">%s</option>%s</select></label>"
                     % (_e(self.T("score_firmware")), _e(self.T("score_firmware_none")),
                        "".join("<option value=\"%s\">%s</option>" % (_e(k), _e(k)) for k in presets)))
        r.append("<button type=\"button\" id=\"azzera\">%s</button>" % _e(self.T("score_clear")))
        r.append("<button type=\"button\" id=\"stampa\">%s</button>" % _e(self.T("score_print")))
        r.append("</div>")
        # weight "confirms" (the inside corners): shown and marked, never counted
        nc = [x for x in feats if x.get("weight") == "confirms"]
        r.append("<p class=\"legenda legenda-pa\"><span><b class=\"P\">✓</b>%s</span><span><b class=\"L\">L</b>%s</span>"
                 "<span><b class=\"H\">H</b>%s</span><span><b>–</b>%s</span>%s</p>"
                 % (_e(self.T("state_pass")), _e(self.T("state_low")), _e(self.T("state_high")),
                    _e(self.T("state_na")),
                    "".join("<span class=\"nc\"><i>%s</i>: %s</span>"
                            % (_e(x.get("short", x["name"])), _e(self.T("score_not_counted"))) for x in nc)))
        if fs.get("map"):
            r.append(self.map(fs))
        r.append("<div class=\"scheda-wrap\"><table class=\"scheda scheda-pa\" id=\"scheda\" data-words=\"%s\" "
                 "data-presets=\"%s\">"
                 % (_e(json.dumps(words, ensure_ascii=False)), _e(json.dumps(presets))))
        r.append("<thead><tr><th scope=\"col\">%s</th><th scope=\"col\">PA</th>" % _e(self.T("band")))
        for x in feats:
            if x in nc:
                r.append("<th scope=\"col\" class=\"nc\" title=\"%s – %s\">%s</th>"
                         % (_e(self.plain(x["name"])), _e(self.T("score_not_counted")), self.column(x)))
            else:
                r.append("<th scope=\"col\" title=\"%s\" class=\"%s\">%s</th>"
                         % (_e(self.plain(x["name"])), "secondaria" if x.get("weight") == "check" else "",
                            self.column(x)))
        r.append("<th scope=\"col\">%s</th><th scope=\"col\">%s</th></tr></thead><tbody>"
                 % (_e(self.T("score_passes")), _e(self.T("score_notes"))))
        # band 1 is the bottom of the tower: the card lists it at the top, like the scoring order
        for b in range(1, nbands + 1):
            r.append("<tr><th scope=\"row\">%d</th><td class=\"temp\"><input type=\"text\" "
                     "inputmode=\"decimal\" aria-label=\"%s %d PA\" placeholder=\"%s\"></td>"
                     % (b, _e(self.T("band")), b, "0" if b == 1 else "_____"))
            for x in feats:
                name = self.plain(x.get("short", x["name"]))
                if x in nc:
                    name += " (%s)" % self.T("score_not_counted")
                r.append("<td%s><button type=\"button\" class=\"cella\" data-v=\"\" data-f=\"%s\"%s "
                         "data-name=\"%s %d, %s\" aria-label=\"%s %d, %s: %s\"></button></td>"
                         % (" class=\"nc\"" if x in nc else "", x["id"], " data-count=\"0\"" if x in nc else "",
                            _e(self.T("band")), b, _e(name),
                            _e(self.T("band")), b, _e(name), _e(self.T("state_empty"))))
            r.append("<td class=\"voto\"></td><td class=\"note\"></td></tr>")
        r.append("</tbody></table></div>")
        r.append("<p class=\"esito-scheda\" id=\"esito\" aria-live=\"polite\"></p>")
        r.append("<p class=\"esito-fine\" id=\"fine\"></p>")
        r.append("<p class=\"nota\">%s</p>" % self.md(self.T("score_band_footer")))
        r.append("</section>")
        return "\n".join(r)



    def scorecard_flow(self, fs):
        """The maximum-flow card: one row per band with its flow (filled from
        the file menu, or typed), the wall state pass / degrading / fail / not
        scored, the heater-sag and clicks flags, and the suggested max
        volumetric speed (SCORE_FLOW)."""
        nbands = fs.get("blocks_max", 16)
        presets = {m["name"]: m["flows"] for m in fs.get("presets", [])}
        words = {"P": self.T("state_pass"), "D": self.T("state_degrading"), "F": self.T("state_fail"),
                 "-": self.T("state_na"), "Y": self.T("state_yes"), "empty": self.T("state_empty"),
                 "best": self.T("score_flow_best"), "range": self.T("score_flow_range"),
                 "first": self.T("score_flow_first"), "none": self.T("score_flow_none"),
                 "unscored": self.T("score_flow_unscored"), "noflow": self.T("score_flow_noflow"),
                 "noisy": self.T("score_flow_noisy")}
        cols = (("wall", self.T("score_flow_wall"), False), ("heater", self.T("score_flow_heater"), True),
                ("clicks", self.T("score_flow_clicks"), True))
        r = ["<section class=\"scorecard\">"]
        if fs.get("rules"):
            r.append("<h2>%s</h2><ol class=\"regole\">%s</ol>"
                     % (_e(fs.get("rule_title", "")), "".join("<li>%s</li>" % self.md(x) for x in fs["rules"])))
        r.append("<div class=\"scheda-strumenti\">")
        if presets:
            r.append("<label>%s <select id=\"preset\"><option value=\"\">%s</option>%s</select></label>"
                     % (_e(self.T("score_file")), _e(self.T("score_file_none")),
                        "".join("<option value=\"%s\">%s</option>" % (_e(k), _e(k)) for k in presets)))
        r.append("<button type=\"button\" id=\"azzera\">%s</button>" % _e(self.T("score_clear")))
        r.append("<button type=\"button\" id=\"stampa\">%s</button>" % _e(self.T("score_print")))
        r.append("</div>")
        r.append("<p class=\"legenda legenda-flow\"><span><b class=\"P\">✓</b>%s</span><span><b class=\"D\">◐</b>%s</span>"
                 "<span><b class=\"F\">✕</b>%s</span><span><b>–</b>%s</span><span><b class=\"Y\">●</b>%s</span></p>"
                 % (_e(self.T("state_pass")), _e(self.T("state_degrading")), _e(self.T("state_fail")),
                    _e(self.T("state_na")), _e(self.T("score_flow_flag"))))
        r.append("<div class=\"scheda-wrap\"><table class=\"scheda scheda-flow\" id=\"scheda\" data-words=\"%s\" "
                 "data-presets=\"%s\">" % (_e(json.dumps(words, ensure_ascii=False)), _e(json.dumps(presets))))
        r.append("<thead><tr><th scope=\"col\">%s</th><th scope=\"col\">mm³/s</th>" % _e(self.T("band")))
        for _, name, flag in cols:
            r.append("<th scope=\"col\"%s>%s</th>" % (" class=\"secondaria\"" if flag else "", _e(name)))
        r.append("<th scope=\"col\">%s</th></tr></thead><tbody>" % _e(self.T("score_notes")))
        for b in range(1, nbands + 1):
            r.append("<tr><th scope=\"row\">%d</th><td class=\"temp\"><input type=\"text\" "
                     "inputmode=\"decimal\" aria-label=\"%s %d mm³/s\" placeholder=\"____\"></td>"
                     % (b, _e(self.T("band")), b))
            for fid, name, flag in cols:
                r.append("<td><button type=\"button\" class=\"cella\" data-v=\"\" data-f=\"%s\"%s "
                         "data-name=\"%s %d, %s\" aria-label=\"%s %d, %s: %s\"></button></td>"
                         % (fid, " data-toggle=\"1\"" if flag else "", _e(self.T("band")), b, _e(name),
                            _e(self.T("band")), b, _e(name), _e(self.T("state_empty"))))
            r.append("<td class=\"note\"></td></tr>")
        r.append("</tbody></table></div>")
        r.append("<p class=\"esito-scheda\" id=\"esito\" aria-live=\"polite\"></p>")
        r.append("<p class=\"esito-fine esito-flow\" id=\"fine\"></p>")
        r.append("<p class=\"nota\">%s</p>" % self.md(self.T("score_flow_footer")))
        r.append("</section>")
        return "\n".join(r)

    def scorecard_idex(self, fs):
        """The IDEX alignment card: one row per station (keypad numbering), X and
        Y fine and coarse readings, the fit of calib.py idex-analyze (IDEX_FIT),
        verdicts, diagnosis and firmware lines (SCORE_IDEX)."""
        words = {k[len("idex_"):]: self.T(k) for k in self.ui if k.startswith("idex_")}
        beds = [{"id": str(b["id"]), "name": b["name"], "vernier": b["vernier"], "lite": b["lite"]}
                for b in fs["beds"]]
        terms = {x["id"]: {"name": self.plain(x["name"]), "cause": self.md(x["cause"]),
                           "action": self.md(x["action"]), "vc4": self.md(x["vc4"]) if x.get("vc4") else ""}
                 for x in fs["features"]}
        r = ["<section class=\"scorecard scorecard-idex\">"]
        if fs.get("rules"):
            r.append("<h2>%s</h2><ol class=\"regole\">%s</ol>"
                     % (_e(fs.get("rule_title", "")), "".join("<li>%s</li>" % self.md(x) for x in fs["rules"])))
        r.append("<div class=\"scheda-strumenti\">")
        r.append("<label>%s <select id=\"idex-bed\"><option value=\"\">%s</option>%s</select></label>"
                 % (_e(words["bed"]), _e(words["bed_none"]),
                    "".join("<option value=\"%s\">%s</option>" % (_e(b["id"]), _e(b["name"])) for b in beds)))
        r.append("<label>%s <select id=\"idex-variant\"><option value=\"vernier\">%s</option>"
                 "<option value=\"lite\">%s</option></select></label>"
                 % (_e(words["variant"]), _e(words["vernier"]), _e(words["lite"])))
        r.append("<label>%s <input id=\"idex-cx\" class=\"idex-cur\" inputmode=\"decimal\" placeholder=\"X\" "
                 "aria-label=\"idex_xoffset\"> <input id=\"idex-cy\" class=\"idex-cur\" inputmode=\"decimal\" "
                 "placeholder=\"Y\" aria-label=\"idex_yoffset\"></label>" % _e(words["current"]))
        for bid, key in (("azzera", None), ("stampa", None), ("idex-ricorda", "remember"),
                         ("idex-dimentica", "forget"), ("idex-copia", "copy")):
            label = self.T("score_clear") if bid == "azzera" else self.T("score_print") if bid == "stampa" else words[key]
            r.append("<button type=\"button\" id=\"%s\">%s</button>" % (bid, _e(label)))
        r.append("</div>")
        r.append("<p class=\"legenda\">%s</p>" % _e(words["legend"]))
        r.append("<p class=\"solo-stampa\">%s</p>" % _e(words["paper"]))
        r.append("<div class=\"scheda-wrap\"><table class=\"scheda scheda-idex\" id=\"idex\" data-words=\"%s\" "
                 "data-beds=\"%s\" data-terms=\"%s\">"
                 % (_e(json.dumps(words, ensure_ascii=False)), _e(json.dumps(beds, separators=(",", ":"))),
                    _e(json.dumps(terms, ensure_ascii=False))))
        cols = (("x", "x_fine"), ("xc", "x_coarse"), ("y", "y_fine"), ("yc", "y_coarse"))
        r.append("<thead><tr><th scope=\"col\">%s</th>%s<th scope=\"col\">%s</th><th scope=\"col\">%s</th>"
                 "<th scope=\"col\">%s</th></tr></thead><tbody>"
                 % (_e(words["station"]), "".join("<th scope=\"col\">%s</th>" % _e(words[w]) for _, w in cols),
                    _e(words["fit"]), _e(words["resid"]), _e(self.T("score_notes"))))
        for n in range(1, 10):
            name = words["s%d" % n]
            r.append("<tr data-st=\"%d\"><th scope=\"row\"><span class=\"idex-n\">%d</span> %s</th>" % (n, n, _e(name)))
            for k, w in cols:
                r.append("<td class=\"temp\"><input type=\"text\" inputmode=\"decimal\" data-k=\"%s\" class=\"%s\" "
                         "aria-label=\"%s %d, %s\" placeholder=\"____\"></td>"
                         % (k, "c" if k.endswith("c") else "f", _e(words["station"]), n, _e(words[w])))
            r.append("<td class=\"fit\"></td><td class=\"res\"></td><td class=\"note\"></td></tr>")
        r.append("</tbody></table></div>")
        r.append("<div class=\"idex-esito\" id=\"esito\" aria-live=\"polite\"></div>")
        r.append("<p class=\"nota\">%s</p>" % self.md(words["footer"]))
        r.append("</section>")
        return "\n".join(r)

    def scorecard_dims(self, p, fs):
        """The dimensions-and-fit card: six caliper readings of the triangle and the profile's
        shrinkage value in; the new shrinkage, the wall error and its correction, X against Y and
        skew out (DIMS_FIT.triangle). Then the places read by hand on the ladder and on the thread
        file, and the table of gaps to keep (DIMS_FIT.fits). The result cells are in the page from
        the start, empty: on paper they are filled in by hand."""
        words = {k[len("dims_"):]: self.T(k) for k in self.ui if k.startswith("dims_")}
        parts = {"ladder": fs["ladder"], "threads": fs["threads"]}
        first = next(iter(fs["threads"]))
        t0 = fs["threads"][first]
        two = lambda v: ("\u2212" if v < 0 else "") + "%02d" % abs(v)

        def select(k, values, fmt, label):
            return ("<select data-k=\"%s\" aria-label=\"%s\"><option value=\"\"></option>%s<option value=\"none\">%s</option></select>"
                    % (k, _e(label), "".join("<option value=\"%s\">%s</option>" % (v, fmt(v)) for v in values),
                       _e(words["none"])))

        def number(k, label):
            return ("<td class=\"temp\"><input type=\"text\" inputmode=\"decimal\" data-k=\"%s\" aria-label=\"%s\" "
                    "placeholder=\"____\"></td>" % (k, _e(label)))

        r = ["<section class=\"scorecard scorecard-dims\">"]
        if fs.get("rules"):
            r.append("<h2>%s</h2><ol class=\"regole\">%s</ol>"
                     % (_e(fs.get("rule_title", "")), "".join("<li>%s</li>" % self.md(x) for x in fs["rules"])))
        r.append("<div class=\"scheda-strumenti\"><button type=\"button\" id=\"azzera\">%s</button>"
                 "<button type=\"button\" id=\"stampa\">%s</button></div>"
                 % (_e(self.T("score_clear")), _e(self.T("score_print"))))
        r.append("<div id=\"dims\" data-words=\"%s\" data-parts=\"%s\">"
                 % (_e(json.dumps(words, ensure_ascii=False)), _e(json.dumps(parts, separators=(",", ":")))))
        r.append("<p class=\"solo-stampa\">%s</p>" % _e(words["paper"]))

        # 1. the triangle
        r.append("<h2 class=\"dims-parte\">%s</h2>" % _e(words["t_title"]))
        r.append("<div class=\"dims-due\">%s<div>" % self.drawing(p["features"] + "/jaws"))
        r.append("<div class=\"scheda-wrap\"><table class=\"scheda scheda-dims\"><thead><tr><th scope=\"col\">%s</th>"
                 "<th scope=\"col\">%s</th><th scope=\"col\">%s</th><th scope=\"col\">%s</th><th scope=\"col\">%s</th>"
                 "</tr></thead><tbody>"
                 % tuple(_e(words[k]) for k in ("side", "out", "in", "size", "wall")))
        for n in (1, 2, 3):
            r.append("<tr data-r=\"s%d\"><th scope=\"row\">%d</th>%s%s<td class=\"size\"></td><td class=\"wall\"></td></tr>"
                     % (n, n, number("o%d" % n, "%s %d, %s" % (words["side"], n, words["out"])),
                        number("i%d" % n, "%s %d, %s" % (words["side"], n, words["in"]))))
        r.append("<tr data-r=\"mean\" class=\"dims-media\"><th scope=\"row\" colspan=\"3\">%s</th>"
                 "<td class=\"size\"></td><td class=\"wall\"></td></tr></tbody></table></div>" % _e(words["mean"]))
        r.append("<p class=\"dims-ora\"><label>%s <input id=\"dims-cur\" class=\"idex-cur\" inputmode=\"decimal\" "
                 "placeholder=\"0\"></label></p></div></div>" % _e(words["cur"]))
        r.append("<div class=\"tabella\"><table class=\"dims-esiti\"><tbody>")
        for k in ("shrink", "wall", "xy", "axis", "skew"):
            r.append("<tr data-r=\"%s\"><th scope=\"row\">%s</th><td class=\"v\"></td><td class=\"w\">%s</td></tr>"
                     % (k, _e(words["r_" + k]), self.md(words["w_" + k])))
        r.append("</tbody></table></div>")
        r.append("<p id=\"dims-klipper\" hidden>%s <code id=\"dims-skew\"></code></p>" % self.md(words["klipper"]))
        r.append("<ul class=\"punti dims-note\" id=\"dims-note-t\" aria-live=\"polite\"></ul>")

        # 2. ladder and key, 3. thread file
        r.append("<h2 class=\"dims-parte dims-pagina\">%s</h2>" % _e(words["f_title"]))
        r.append("<div class=\"scheda-wrap\"><table class=\"scheda scheda-dims scheda-prove\"><thead><tr><th scope=\"col\"></th>"
                 "<th scope=\"col\">%s</th><th scope=\"col\">%s</th></tr></thead><tbody>"
                 % (_e(words["press"]), _e(words["free"])))
        for key, a, b in (("round", "rp", "rf"), ("flat", "fp", "ff")):
            r.append("<tr><th scope=\"row\">%s</th><td>%s</td><td>%s</td></tr>"
                     % (_e(words[key]), select(a, fs["ladder"], two, "%s, %s" % (words[key], words["press"])),
                        select(b, fs["ladder"], two, "%s, %s" % (words[key], words["free"]))))
        r.append("<tr><th scope=\"row\">%s</th><td>%s</td><td class=\"vuota\"></td></tr></tbody></table></div>"
                 % (_e(words["metal"]), select("m", fs["ladder"], two, words["metal"])))
        r.append("<h2 class=\"dims-parte\">%s</h2>" % _e(words["th_title"]))
        r.append("<p class=\"dims-ora\"><label>%s <select id=\"dims-file\">%s</select></label></p>"
                 % (_e(words["file"]),
                    "".join("<option value=\"%s\">%s</option>" % (_e(k), _e(v["name"])) for k, v in fs["threads"].items())))
        r.append("<div class=\"scheda-wrap\"><table class=\"scheda scheda-dims scheda-prove\"><tbody>")
        for k, word, attr, arg, values, fmt in (("t", "thread", "nut", first, t0["gaps"], two),
                                                ("b", "bite", "screw", t0["screw"], t0["holes"], lambda v: "%.1f" % v),
                                                ("p", "pass", "screw", t0["screw"], t0["holes"], lambda v: "%.1f" % v)):
            r.append("<tr><th scope=\"row\" data-%s=\"%s\">%s</th><td>%s</td></tr>"
                     % (attr, _e(words[word]), _e(words[word].replace("%s", arg)),
                        select(k, values, fmt, words[word].replace("%s", arg))))
        r.append("</tbody></table></div>")

        # 4. the gaps to keep
        r.append("<h2 class=\"dims-parte\">%s</h2>" % _e(words["c_title"]))
        r.append("<div class=\"scheda-wrap\"><table class=\"scheda scheda-dims scheda-giochi\" id=\"dims-c\"><thead><tr>"
                 "<th scope=\"col\">%s</th><th scope=\"col\">%s</th><th scope=\"col\">%s</th><th scope=\"col\">%s</th>"
                 "</tr></thead><tbody>" % tuple(_e(words[k]) for k in ("c_fit", "c_label", "c_side", "c_dia")))
        for rid in ("round_press", "round_slide", "round_free", "flat_press", "flat_slide", "flat_free",
                    "metal", "thread", "bite", "pass"):
            name = words["c_" + rid]
            arg = first if rid == "thread" else t0["screw"]
            r.append("<tr data-r=\"%s\"><th scope=\"row\" data-name=\"%s\">%s</th><td class=\"l\"></td><td class=\"s\"></td>"
                     "<td class=\"d\"></td></tr>" % (rid, _e(name), _e(name.replace("%s", arg))))
        r.append("</tbody></table></div>")
        r.append("<ul class=\"dims-def\" id=\"dims-def\">%s</ul>"
                 % "".join("<li>%s</li>" % self.md(words["c_def_" + k]) for k in ("press", "slide", "free", "kind")))
        r.append("<ul class=\"punti dims-note\" id=\"dims-note-f\" aria-live=\"polite\"></ul>")
        # the gaps alone on one A5 page, to keep by the printer (SCORE_DIMS builds #foglio-giochi)
        r.append("<div class=\"dims-pdf non-stampa\"><p class=\"dims-chi\">%s</p>"
                 "<p><button type=\"button\" id=\"dims-pdf\">%s</button> <span class=\"dims-pdf-nota\">%s</span></p></div>"
                 % ("".join("<label>%s <input type=\"text\" data-chi=\"%s\" autocomplete=\"off\"></label>" % (_e(words["c_" + k]), k)
                            for k in ("printer", "filament", "nozzle", "layer")),
                    _e(words["c_pdf"]), _e(words["c_pdf_hint"])))
        r.append("</div>")
        r.append("<p class=\"nota\">%s</p>" % self.md(words["footer"]))
        r.append("</section>")
        return "\n".join(r)


def wordmark(name):
    """'HexCalibr' -> <b>Hex</b>Calibr, as in the logo."""
    if name.startswith("Hex"):
        return "<b>Hex</b>%s" % _e(name[3:])
    return _e(name)


FAVICON_FALLBACK = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32">
<rect x="9" y="3" width="14" height="26" rx="3" fill="#16191d"/>
<rect x="11" y="6" width="10" height="4" rx="1" fill="#f7f6f3"/>
<rect x="11" y="12" width="10" height="4" rx="1" fill="#efa00b"/>
<rect x="11" y="18" width="10" height="4" rx="1" fill="#f7f6f3"/>
</svg>
"""
