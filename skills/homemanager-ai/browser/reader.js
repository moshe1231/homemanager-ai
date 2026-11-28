'use strict';

// Chromium serializes this function into the top frame's ISOLATED world. Keep all
// helpers inside it. No installed listener, page globals, DOM writes or follow-up work.
function readVisibleTable(config, atClick) {
  const fail = code => { throw code; };
  const check = (ok, code) => { if (!ok) fail(code); };
  const invisibleChars = /[\u0000-\u001f\u007f-\u009f\u00ad\u061c\u200b-\u200f\u202a-\u202e\u2060-\u206f\ud800-\udfff\ufeff]/u;
  const literal = (s, max) => typeof s === 'string' && s.length > 0 && s.length <= max &&
    s.trim() === s && !invisibleChars.test(s);
  const names = list => Array.isArray(list) && list.length > 0 && list.length <= 16 &&
    Array.from(list).every(s => literal(s, 80)) && new Set(list).size === list.length;
  const inspected = new Set();
  const nativeDisplay = {TABLE: 'table', THEAD: 'table-header-group', TBODY: 'table-row-group',
    TR: 'table-row', TH: 'table-cell', TD: 'table-cell'};

  // Inspect presentation before accessing any text. Reject ambiguous clipping,
  // transparency and custom layouts rather than falling back to textContent.
  function visible(element) {
    for (let e = element, depth = 0; e && !inspected.has(e); e = e.parentElement) {
      check(++depth <= 32, 'LIMIT');
      const s = getComputedStyle(e);
      check(!e.hasAttribute('hidden') && !e.hasAttribute('inert') &&
        e.getAttribute('aria-hidden')?.toLowerCase() !== 'true' &&
        e.checkVisibility({opacityProperty: true, visibilityProperty: true, contentVisibilityAuto: true}) &&
        s.visibility === 'visible' && s.opacity === '1' && s.clip === 'auto' && s.clipPath === 'none' &&
        s.maskImage === 'none' && s.filter === 'none' && s.transform === 'none', 'VISIBILITY');
      if (nativeDisplay[e.tagName]) check(s.display === nativeDisplay[e.tagName] && s.position === 'static', 'LAYOUT');
      inspected.add(e);
    }
  }

  function plain(e, max) {
    visible(e);
    check(e.childNodes.length <= 1 && (!e.childNodes.length || e.childNodes[0].nodeType === 3), 'LAYOUT');
    check(!e.childNodes.length || e.childNodes[0].length <= max, 'LIMIT');
    const s = getComputedStyle(e);
    check(parseFloat(s.fontSize) >= 1 && /^rgb\(/.test(s.color) && /^rgb\(/.test(s.webkitTextFillColor) &&
      s.webkitTextSecurity === 'none' && s.textTransform === 'none' &&
      ['::before', '::after'].every(p => ['none', 'normal'].includes(getComputedStyle(e, p).content)), 'VISIBILITY');
    let background = 'rgb(255, 255, 255)';
    for (let p = e; p; p = p.parentElement) {
      const layer = getComputedStyle(p);
      check(layer.backgroundImage === 'none', 'VISIBILITY');
      if (layer.backgroundColor === 'rgba(0, 0, 0, 0)') continue;
      check(/^rgb\(/.test(layer.backgroundColor), 'VISIBILITY');
      background = layer.backgroundColor;
      break;
    }
    check(background !== s.webkitTextFillColor, 'VISIBILITY');
    const rect = e.getBoundingClientRect();
    check(rect.width > 0 && rect.height > 0 && rect.left >= 0 && rect.top >= 0 &&
      rect.right <= innerWidth && rect.bottom <= innerHeight, 'VISIBILITY');
    const range = document.createRange();
    range.selectNodeContents(e);
    const lines = range.getClientRects();
    check(lines.length <= 32, 'LIMIT');
    check(!e.childNodes.length || lines.length > 0, 'VISIBILITY');
    for (const r of lines) {
      check(r.width > 0 && r.height > 0 && r.left >= rect.left - 1 && r.right <= rect.right + 1 &&
        r.top >= rect.top - 1 && r.bottom <= rect.bottom + 1, 'VISIBILITY');
      for (const x of [r.left + r.width * 0.05, r.left + r.width / 2, r.right - r.width * 0.05]) {
        check(document.elementFromPoint(x, r.top + r.height / 2) === e, 'VISIBILITY');
      }
    }
    const text = e.innerText;
    check(text.length <= max, 'LIMIT');
    check(!invisibleChars.test(text), 'VISIBILITY');
    return text;
  }

  try {
    check(config && literal(config.origin, 255) && literal(config.label, 64) && !config.label.includes(':') &&
      literal(config.target, 128) && names(config.layout) && names(config.columns) &&
      config.columns.every(c => config.layout.includes(c)), 'CONFIG');
    const url = new URL(location.href);
    const dnsLabel = /^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$/;
    check(/^\[[a-f0-9:]+\]$/.test(url.hostname) || url.hostname.split('.').every(s => dnsLabel.test(s)), 'ORIGIN');
    check(url.protocol === 'https:' && !url.username && !url.password && url.origin === config.origin &&
      location.origin === config.origin && !/[?#]/.test(url.href), 'ORIGIN');
    check(window === top && url.href === atClick && document.readyState === 'complete' &&
      document.visibilityState === 'visible' && document.contentType === 'text/html', 'NAVIGATION');
    // Presence only. Never inspect an input, form value, action or frame document.
    check(!/(?:^|[^\p{L}\d])(?:log[ -]?in|sign[ -]?in|authenticate|auth|oauth2?|entrar|senha)(?:$|[^\p{L}\d])/iu.test(decodeURIComponent(url.pathname)) &&
      !document.querySelector('form,input,textarea,select,[contenteditable],[autocomplete],[role="form" i],[role="textbox" i],[role="searchbox" i],iframe,frame,object,embed,meta[http-equiv="refresh" i]'), 'SENSITIVE');

    const headings = document.querySelectorAll('h1,h2,h3,h4,h5,h6');
    check(headings.length <= 32, 'LIMIT');
    const prefix = config.label + ': ';
    let heading, target;
    for (const h of headings) {
      // Never inspect text inside a table to discover the requested report.
      let depth = 0, inTable = false;
      for (let p = h.parentElement; p; p = p.parentElement) {
        check(++depth <= 32, 'LIMIT');
        if (p.tagName === 'TABLE') { inTable = true; break; }
      }
      if (inTable) continue;
      const text = plain(h, 194);
      check(!/^(?:log[ -]?in|sign[ -]?in|entrar|autenticação)(?:\s|:|$)/iu.test(text), 'SENSITIVE');
      const separator = text.indexOf(':');
      if (separator < 0 || text.slice(0, separator).trim() !== config.label) continue;
      check(!heading && text.startsWith(prefix), 'IDENTITY');
      heading = h;
      target = text.slice(prefix.length);
    }
    check(heading && target === config.target, 'IDENTITY');
    const table = heading.nextElementSibling;
    check(table?.tagName === 'TABLE' && /^(BODY|SECTION|MAIN|ARTICLE|DIV)$/.test(heading.parentElement.tagName), 'LAYOUT');
    const siblings = heading.parentElement.children;
    check(siblings.length <= 64, 'LIMIT');
    check(Array.from(siblings).filter(e => e.tagName === 'TABLE').length === 1, 'LAYOUT');
    check(!table.querySelector('table,[role],[aria-owns],[aria-rowspan],[aria-colspan]') && !table.hasAttribute('role'), 'LAYOUT');

    // Native flat HTML only: a single header row, one body, no spans or footers.
    const parts = table.children;
    check(parts.length === 1 || parts.length === 2, 'LAYOUT');
    const body = parts[parts.length - 1];
    check(body.tagName === 'TBODY', 'LAYOUT');
    let header, first;
    if (parts.length === 2) {
      check(parts[0].tagName === 'THEAD' && parts[0].children.length === 1, 'LAYOUT');
      header = parts[0].children[0]; first = 0;
    } else {
      header = body.children[0]; first = 1;
    }
    const count = body.children.length - first;
    check(count > 0 && header?.tagName === 'TR', 'LAYOUT');
    check(count <= 200, 'LIMIT');
    function cells(row, tag) {
      check(row.tagName === 'TR' && row.children.length === config.layout.length, 'LAYOUT');
      for (const e of row.children) {
        check(e.tagName === tag && e.colSpan === 1 && e.rowSpan === 1, 'LAYOUT');
        visible(e);
      }
      return row.children;
    }
    const actual = Array.from(cells(header, 'TH'), e => plain(e, 80));
    check(actual.every((name, i) => name === config.layout[i]), 'HEADERS');
    const indices = config.columns.map(name => actual.indexOf(name));
    const rows = [];
    const seenRows = new Set();
    let units = 0;
    for (let i = first; i < body.children.length; i++) {
      const entries = cells(body.children[i], 'TD');
      const row = indices.map(j => {
        const value = plain(entries[j], 256);
        units += value.length;
        check(units <= 65536, 'LIMIT');
        return value;
      });
      const key = JSON.stringify(row);
      check(!seenRows.has(key), 'ROW_KEY');
      seenRows.add(key);
      rows.push(row);
    }
    return {ok: true, capture: {schema: 1, source: 'visible-table', origin: url.origin, target,
      columns: indices.map(j => actual[j]), rows, captured_at: new Date().toISOString(), capture_id: crypto.randomUUID()}};
  } catch (error) {
    return {ok: false, error: ['CONFIG', 'ORIGIN', 'NAVIGATION', 'SENSITIVE', 'IDENTITY', 'LAYOUT',
      'VISIBILITY', 'HEADERS', 'ROW_KEY', 'LIMIT'].includes(error) ? error : 'UNSUPPORTED'};
  }
}
