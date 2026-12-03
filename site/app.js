'use strict';

const $ = id => document.getElementById(id);
const DATA = JSON.parse($('data').textContent);
const I18N = JSON.parse($('translations').textContent);
const M = DATA.metrics;
const R = DATA.reports;
const LANGUAGES = ['ko', 'en', 'ja', 'zh-CN'];
const STORAGE_KEY = 'infection-watch.language';
const order = ['호흡기 입원', '장관감염 신고', '기타 신고', '외래 의심환자', '호흡기 검출률', '감시 합계'];
const colors = ['#c45e46', '#22868e', '#6674a8'];
const allowedHost = new Set(['dportal.kdca.go.kr', 'kdca.go.kr', 'www.kdca.go.kr']);
let language = 'ko';

function canonicalLanguage(value) {
  const aliases = {'ko': 'ko', 'ko-kr': 'ko', 'en': 'en', 'en-us': 'en', 'en-gb': 'en', 'ja': 'ja', 'ja-jp': 'ja', 'zh-cn': 'zh-CN', 'zh-hans': 'zh-CN'};
  return aliases[String(value || '').toLowerCase()] || null;
}

function initialLanguage() {
  const requested = new URL(location.href).searchParams.get('lang');
  // An explicit URL choice takes precedence over this device's preference.
  if (requested !== null) return canonicalLanguage(requested) || 'ko';
  try { return canonicalLanguage(localStorage.getItem(STORAGE_KEY)) || 'ko'; }
  catch { return 'ko'; }
}

function dictionary() { return I18N[language] || I18N.ko; }
function t(name, values = {}) {
  const text = dictionary().ui[name] ?? I18N.ko.ui[name] ?? name;
  return text.replace(/\{([a-zA-Z]+)\}/g, (token, key) => values[key] ?? token);
}
function metricName(k) { return dictionary().metrics[k] ?? I18N.ko.metrics[k] ?? M[k].name; }
function groupName(group) { return dictionary().groups[group] ?? I18N.ko.groups[group] ?? group; }
function unit(k) {
  return dictionary().units[M[k].unit === '%' ? 'percent' : M[k].unit === '명/천 명' ? 'per1000' : 'count'];
}
function fmt(n) { return Number(n).toLocaleString(dictionary().locale, {maximumFractionDigits: 2}); }

function dateText(raw) {
  if (!raw) return t('unchecked');
  const hasTime = String(raw).includes('T');
  const date = new Date(hasTime ? raw : raw + 'T00:00:00+09:00');
  if (!Number.isFinite(date.getTime())) return t('unchecked');
  const options = {timeZone: 'Asia/Seoul', year: 'numeric', month: 'short', day: 'numeric'};
  if (hasTime) Object.assign(options, {hour: '2-digit', minute: '2-digit', hourCycle: 'h23'});
  return new Intl.DateTimeFormat(dictionary().locale, options).format(date) + (hasTime ? ' KST' : '');
}

function safeURL(s) {
  try {
    const u = new URL(s);
    return u.protocol === 'https:' && allowedHost.has(u.hostname) ? u.href : '#';
  } catch { return '#'; }
}
function e(tag, text, cls) {
  const el = document.createElement(tag);
  if (text !== undefined) el.textContent = text;
  if (cls) el.className = cls;
  return el;
}
function source(url, label = t('sourceOriginal')) {
  const a = e('a', label);
  a.href = safeURL(url);
  a.target = '_blank';
  a.rel = 'noopener noreferrer';
  a.hreflang = 'ko';
  return a;
}
function key(r) { return `${r.year}-${r.week}`; }
function selectedReport() { return R.find(r => key(r) === $('week').value) || R[0]; }
function weekLabel(r) { return t('weekLabel', {year: r.year, week: r.week}); }
function prevKey(r) {
  if (r.week > 1) return `${r.year}-${r.week - 1}`;
  const candidates = R.filter(x => x.year === r.year - 1);
  return candidates.length ? key(candidates[0]) : '';
}
function series(r, k) {
  const map = new Map();
  for (const p of [...R].reverse()) {
    if (p.year > r.year || (p.year === r.year && p.week > r.week)) continue;
    const val = p.values[k];
    if (val) map.set(key(p), val.value);
    if (val?.series) for (const s of val.series) {
      const year = s.week > p.week ? p.year - 1 : p.year;
      map.set(`${year}-${s.week}`, s.value);
    }
  }
  return [...map].sort((a, b) => compareWeek(a[0], b[0])).slice(-12);
}
function compareWeek(a, b) {
  const [ay, aw] = a.split('-').map(Number), [by, bw] = b.split('-').map(Number);
  return ay - by || aw - bw;
}
function change(r, k) {
  const v = r.values[k];
  if (!v) return null;
  if (v.change !== undefined) return {n: v.change, pp: false, approx: false};
  const old = R.find(x => key(x) === prevKey(r))?.values[k];
  const p = v.previous ?? old?.value;
  if (p === undefined || p === null) return null;
  const pp = M[k].unit === '%';
  if (!pp && p === 0) return v.value === 0 ? {n: 0, pp: false, approx: !!v.approx} : null;
  return {n: pp ? v.value - p : (v.value - p) * 100 / p, pp, approx: v.previous === undefined && (!!v.approx || !!old?.approx)};
}
function changeText(c) {
  if (!c) return '—';
  const n = Math.round(c.n * 10) / 10;
  return `${c.approx ? '≈ ' : ''}${n > 0 ? '▲ ' : n < 0 ? '▼ ' : ''}${fmt(Math.abs(n))}${c.pp ? t('pointSuffix') : '%'}`;
}
function changeClass(c) { return c?.n > 0 ? 'up' : c?.n < 0 ? 'down' : 'muted'; }
function numberText(v) { return `${v.approx ? '≈ ' : ''}${fmt(v.value)}`; }
function valueText(r, k) {
  const v = r.values[k];
  return v ? `${numberText(v)}${M[k].unit === '%' ? '' : ' '}${unit(k)}` : t('unavailable');
}
function valueElement(r, k, tag = 'span', cls = '') {
  const el = e(tag, undefined, cls), v = r.values[k];
  if (!v) { el.textContent = t('unavailable'); return el; }
  el.append(e('span', numberText(v) + (M[k].unit === '%' ? '%' : ''), 'value-number'));
  if (M[k].unit !== '%') el.append(e('span', unit(k), 'value-unit'));
  return el;
}
function startEnd(r) {
  const start = new Date(Date.UTC(r.year, 0, 1));
  start.setUTCDate(start.getUTCDate() - start.getUTCDay() + (r.week - 1) * 7);
  const end = new Date(start);
  end.setUTCDate(end.getUTCDate() + 6);
  return `${dateText(start.toISOString().slice(0, 10))} – ${dateText(end.toISOString().slice(0, 10))}`;
}
function svgEl(tag, attrs = {}) {
  const el = document.createElementNS('http://www.w3.org/2000/svg', tag);
  for (const [k, v] of Object.entries(attrs)) el.setAttribute(k, v);
  return el;
}
function spark(r, k) {
  const s = series(r, k);
  if (s.length < 2) return e('span', '—', 'muted');
  const max = Math.max(...s.map(x => x[1])), min = Math.min(...s.map(x => x[1]));
  const values = s.map(([wk, n]) => {
    const [year, week] = wk.split('-');
    return `${weekLabel({year, week})}: ${fmt(n)} ${unit(k)}`;
  }).join('; ');
  const svg = svgEl('svg', {viewBox: '0 0 90 27', class: 'mini', role: 'img', 'aria-label': t('sparkAria', {metric: metricName(k), values})});
  const points = s.map((p, i) => `${3 + i * 84 / (s.length - 1)},${23 - (p[1] - min) * 19 / (max - min || 1)}`).join(' ');
  svg.append(svgEl('polyline', {points, stroke: '#3b8c94', 'stroke-width': 2, fill: 'none', 'stroke-linejoin': 'round', 'stroke-linecap': 'round'}));
  return svg;
}
function table(r) {
  const q = $('query').value.trim().toLocaleLowerCase(), g = $('group').value, body = $('rows');
  body.replaceChildren();
  let count = 0;
  for (const group of order) {
    if (g !== 'all' && g !== group) continue;
    // Search across the translated names, original names and stable metric IDs.
    const keys = Object.keys(M).filter(k => M[k].group === group &&
      [k, M[k].name, ...LANGUAGES.map(lang => I18N[lang]?.metrics[k] || '')].join(' ').toLocaleLowerCase().includes(q));
    keys.sort((a, b) => (r.values[b]?.value ?? -1) - (r.values[a]?.value ?? -1));
    if (!keys.length) continue;
    const gr = e('tr', undefined, 'group'), heading = e('td', groupName(group));
    heading.colSpan = 5;
    gr.append(heading);
    body.append(gr);
    for (const k of keys) {
      count++;
      const row = e('tr'), v = r.values[k], name = e('td', metricName(k)), c = change(r, k);
      row.dataset.metric = k;
      if (!v) {
        const prev = R.find(p => (p.year < r.year || p.year === r.year && p.week < r.week) && p.values[k]);
        if (prev) name.append(e('small', t('olderValue', {week: weekLabel(prev), value: valueText(prev, k)}), 'previous-value'));
      }
      row.append(name, valueElement(r, k, 'td', 'num'), e('td', changeText(c), 'num ' + changeClass(c)));
      const trend = e('td', undefined, 'num hide-mobile');
      trend.append(spark(r, k));
      row.append(trend);
      const src = e('td', undefined, 'num');
      src.append(v ? source(v.source || r.source, t(v.approx ? 'sourceCalculated' : 'sourceOriginal')) : e('span', '—', 'muted'));
      row.append(src);
      body.append(row);
    }
  }
  if (!count) {
    const row = e('tr'), td = e('td', t('searchEmpty'));
    td.colSpan = 5;
    row.append(td);
    body.append(row);
  }
}
function chart(r) {
  const ks = ['flu_adm', 'rsv_adm', 'covid_adm'], all = ks.map(k => new Map(series(r, k)));
  const weeks = [...new Set(all.flatMap(m => [...m.keys()]))].sort(compareWeek).slice(-12);
  const wrap = $('trend');
  wrap.replaceChildren();
  $('legend').replaceChildren();
  if (weeks.length < 2) { wrap.append(e('div', t('trendEmpty'), 'chart-empty')); return; }
  const max = Math.max(1, ...all.flatMap(m => [...m.values()])), top = Math.ceil(max / 250) * 250;
  const w = 500, h = 240, left = 47, right = 20, topMargin = 18, bottom = 36;
  const svg = svgEl('svg', {viewBox: `0 0 ${w} ${h}`, class: 'chart', role: 'img', 'aria-label': t('trendAria')});
  const x = i => left + i * (w - left - right) / (weeks.length - 1), y = v => h - bottom - v * (h - bottom - topMargin) / top;
  for (let i = 0; i <= 4; i++) {
    const v = top * i / 4;
    svg.append(svgEl('line', {x1: left, x2: w - right, y1: y(v), y2: y(v), stroke: '#9dafb6', 'stroke-opacity': .35}));
    const label = svgEl('text', {x: left - 8, y: y(v) + 4, 'text-anchor': 'end'});
    label.textContent = fmt(v);
    svg.append(label);
  }
  for (let i = 0; i < weeks.length; i++) {
    if (weeks.length > 8 && i % 2 && i !== weeks.length - 1) continue;
    const label = svgEl('text', {x: x(i), y: h - 13, 'text-anchor': 'middle'});
    label.textContent = t('weekShort', {week: weeks[i].split('-')[1]});
    svg.append(label);
  }
  all.forEach((m, j) => {
    let last = null;
    weeks.forEach((wk, i) => {
      if (!m.has(wk)) { last = null; return; }
      const v = m.get(wk), [year, week] = wk.split('-');
      if (last) svg.append(svgEl('line', {x1: last[0], y1: last[1], x2: x(i), y2: y(v), stroke: colors[j], 'stroke-width': 2.5}));
      const c = svgEl('circle', {cx: x(i), cy: y(v), r: 3.5, fill: colors[j]}), title = svgEl('title');
      title.textContent = `${metricName(ks[j])} · ${weekLabel({year, week})} · ${fmt(v)} ${unit(ks[j])}`;
      c.append(title);
      svg.append(c);
      last = [x(i), y(v)];
    });
    const label = e('span'), swatch = e('i', undefined, 'key');
    swatch.style.background = colors[j];
    label.append(swatch, document.createTextNode(metricName(ks[j])));
    $('legend').append(label);
  });
  wrap.append(svg);
}
function bars(r) {
  const wrap = $('bars');
  wrap.replaceChildren();
  const ks = Object.keys(M).filter(k => M[k].group === '호흡기 검출률' && r.values[k]).sort((a, b) => r.values[b].value - r.values[a].value);
  for (const k of ks) {
    const row = e('div', undefined, 'bar-row'), track = e('div', undefined, 'bar-track'), bar = e('div', undefined, 'bar');
    bar.style.width = r.values[k].value + '%';
    track.setAttribute('aria-hidden', 'true');
    track.append(bar);
    row.append(e('span', metricName(k)), track, valueElement(r, k, 'strong', 'num'));
    wrap.append(row);
  }
  if (!ks.length) wrap.append(e('p', t('detectionEmpty'), 'muted'));
}
function render() {
  const r = selectedReport();
  $('period').textContent = t('period', {year: r.year, week: r.week, range: startEnd(r)});
  $('publication').textContent = t('publication', {date: dateText(r.published)}) + (r.revised ? t('revision', {date: dateText(r.revised)}) : '');
  $('checked').textContent = t('checked', {date: dateText(DATA.last_checked)});
  $('report').href = safeURL(r.source);
  $('list').href = safeURL(DATA.bulletin_list);
  const age = Math.floor((Date.now() - Date.parse(R[0].published + 'T00:00:00+09:00')) / 86400000);
  let status = t(DATA.status === 'error' ? 'statusError' : DATA.status === 'seed' ? 'statusSeed' : 'statusOk');
  if (age > 10) status += ' ' + t('statusStale');
  $('status').textContent = status;
  $('status').className = 'status' + (DATA.status === 'error' || age > 10 ? ' warn' : '');
  $('kpis').replaceChildren();
  for (const k of ['ili', 'viral_total', 'rsv_adm', 'gi_total']) {
    const tile = e('div', undefined, 'kpi'), c = change(r, k);
    tile.dataset.metric = k;
    tile.append(e('small', metricName(k)), valueElement(r, k, 'div', 'big'), e('small', t('kpiComparison', {change: changeText(c)}), changeClass(c)));
    if (r.values[k]?.last_year !== undefined) tile.append(e('small', t('lastYear', {value: `${fmt(r.values[k].last_year)} ${unit(k)}`})));
    $('kpis').append(tile);
  }
  table(r);
  chart(r);
  bars(r);
  const child = $('child');
  child.replaceChildren(e('p', t('childHfmd', {value: valueText(r, 'hfmd_child')})));
  const note = DATA.rsv_note;
  if (note && r.year === note.year && r.week === note.week) {
    const p = e('p', t('rsvCurrent', {total: fmt(note.total), child: fmt(note.child), share: fmt(note.share)}));
    p.append(source(note.source, t('pressDate', {date: dateText(note.published)})));
    child.append(p);
  } else if (note) {
    const p = e('p', t('rsvPrevious', {week: weekLabel(note), share: fmt(note.share)}), 'muted');
    p.append(source(note.source));
    child.append(p);
  }
}
function viewURL() {
  const url = new URL(location.href);
  url.searchParams.set('lang', language);
  url.searchParams.set('week', key(selectedReport()));
  return url;
}
function updateURL() {
  try { history.replaceState(null, '', viewURL()); }
  catch { /* Standalone files and restricted frames can still switch language. */ }
}
function applyLanguage(next, {persist = true, update = true} = {}) {
  const reportKey = $('week').value || new URL(location.href).searchParams.get('week');
  const group = $('group').value || 'all';
  language = canonicalLanguage(next) || 'ko';
  document.documentElement.lang = language;
  document.title = dictionary().title;
  document.querySelector('meta[name="description"]').content = dictionary().description;
  $('language').value = language;
  document.querySelectorAll('[data-i18n]').forEach(el => { el.textContent = t(el.dataset.i18n); });
  $('query').placeholder = t('search');
  $('print-language').textContent = `${t('language')}: ${$('language').selectedOptions[0].textContent}`;
  $('toast').textContent = '';
  $('week').replaceChildren();
  for (const r of R) {
    const o = e('option', weekLabel(r));
    o.value = key(r);
    $('week').append(o);
  }
  $('week').value = R.some(r => key(r) === reportKey) ? reportKey : key(R[0]);
  $('group').replaceChildren();
  for (const g of ['all', ...order]) {
    const o = e('option', g === 'all' ? t('allCategories') : groupName(g));
    o.value = g;
    $('group').append(o);
  }
  $('group').value = group;
  if (persist) try { localStorage.setItem(STORAGE_KEY, language); } catch { /* Storage is optional. */ }
  render();
  if (update) updateURL();
}

$('language').addEventListener('change', () => applyLanguage($('language').value));
$('week').addEventListener('change', () => { render(); updateURL(); });
$('group').addEventListener('change', () => table(selectedReport()));
$('query').addEventListener('input', () => table(selectedReport()));
$('print').addEventListener('click', () => window.print());
$('share').addEventListener('click', async () => {
  if (!/^https?:$/.test(location.protocol)) { alert(t('localPreview')); return; }
  const url = viewURL().href;
  try {
    if (navigator.share) await navigator.share({title: document.title, url});
    else if (navigator.clipboard) {
      await navigator.clipboard.writeText(url);
      $('toast').textContent = t('linkCopied');
    } else prompt(t('sharePrompt'), url);
  } catch (err) { if (err.name !== 'AbortError') prompt(t('sharePrompt'), url); }
});
$('csv').addEventListener('click', () => {
  const r = selectedReport(), escape = s => '"' + String(s ?? '').replaceAll('"', '""') + '"';
  const rows = [dictionary().csvHeaders, ...Object.entries(M).map(([k, m]) => [
    r.year, r.week, metricName(k), groupName(m.group), unit(k), r.values[k]?.value ?? '',
    r.values[k]?.approx ? t('approxYes') : '', r.values[k]?.source || r.source
  ])];
  const url = URL.createObjectURL(new Blob(['\uFEFF' + rows.map(row => row.map(escape).join(',')).join('\r\n')], {type: 'text/csv;charset=utf-8'}));
  const a = e('a');
  a.href = url;
  a.download = `infection-watch-${key(r)}-${language}.csv`;
  document.body.append(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
});
window.addEventListener('popstate', () => {
  const reportKey = new URL(location.href).searchParams.get('week');
  $('week').value = R.some(r => key(r) === reportKey) ? reportKey : key(R[0]);
  applyLanguage(initialLanguage(), {persist: false, update: false});
});
applyLanguage(initialLanguage(), {update: false});
