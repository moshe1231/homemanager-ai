'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const {readFileSync} = require('node:fs');
const {join} = require('node:path');
const vm = require('node:vm');
const {webcrypto} = require('node:crypto');
const dir = join(__dirname, '../skills/homemanager-ai/browser');
const file = name => readFileSync(join(dir, name), 'utf8');

test('MV3: popup local, sem autorização permanente', () => {
  const manifest = JSON.parse(file('manifest.json'));
  assert.equal(manifest.manifest_version, 3);
  assert.deepEqual(manifest.permissions.slice().sort(), ['activeTab', 'scripting']);
  assert.deepEqual(manifest.action, {default_popup: 'popup.html'});
  for (const key of ['host_permissions', 'content_scripts', 'background', 'optional_permissions',
    'optional_host_permissions', 'externally_connectable', 'web_accessible_resources']) assert.ok(!(key in manifest));
  assert.match(manifest.content_security_policy.extension_pages, /connect-src 'none'/);
});

const origin = 'https://report.invalid';
const href = origin + '/report';
const config = () => ({origin, label: 'Alvo', target: 'Unidade A',
  layout: ['Chave', 'Ignorar', 'Estado'], columns: ['Estado', 'Chave']});

// Narrow doubles for native observations; no HTML parser, driver or simulated portal.
const box = {left: 10, top: 10, right: 100, bottom: 30, width: 90, height: 20};
function element(tagName, text) {
  return {tagName, children: [], childNodes: text ? [{nodeType: 3, length: text.length}] : [],
    innerText: text ?? '', attrs: {}, rowSpan: 1, colSpan: 1, checkVisibility: () => true,
    getBoundingClientRect: () => box, hasAttribute(k) { return k in this.attrs; },
    getAttribute(k) { return this.attrs[k] ?? null; }, querySelector: () => null};
}
function append(parent, ...children) {
  for (const child of children) {
    if (parent.children.length) parent.children.at(-1).nextElementSibling = child;
    parent.children.push(child);
    child.parentElement = parent;
  }
  return parent;
}
function fixture() {
  const c = config(), heading = element('H1', 'Alvo: Unidade A');
  const headers = c.layout.map(v => element('TH', v));
  const cells = [element('TD', 'A-1'), element('TD'), element('TD', '  sintético  ')];
  Object.defineProperty(cells[1], 'innerText', {get() {throw Error('unselected cell read');}});
  const row = append(element('TR'), ...cells);
  const body = append(element('TBODY'), row);
  const table = append(element('TABLE'), append(element('THEAD'), append(element('TR'), ...headers)), body);
  const scope = append(element('SECTION'), heading, table);
  const page = append(element('HTML'), append(element('BODY'), scope));
  const headings = [heading];
  let hit;
  const doc = {readyState: 'complete', visibilityState: 'visible', contentType: 'text/html',
    querySelector: () => null, querySelectorAll(selector) {
      assert.equal(selector, 'h1,h2,h3,h4,h5,h6'); return headings;
    }, createRange() {return {selectNodeContents(e) {hit = e;}, getClientRects: () => [box]};},
    elementFromPoint: () => hit};
  const style = {display: 'block', visibility: 'visible', opacity: '1', clip: 'auto', clipPath: 'none',
    maskImage: 'none', filter: 'none', transform: 'none', contentVisibility: 'visible',
    backgroundImage: 'none', backgroundColor: 'rgba(0, 0, 0, 0)', position: 'static',
    color: 'rgb(0, 0, 0)', webkitTextFillColor: 'rgb(0, 0, 0)', fontSize: '16px',
    webkitTextSecurity: 'none', textTransform: 'none', content: 'none'};
  const displays = {TABLE:'table', THEAD:'table-header-group', TBODY:'table-row-group', TR:'table-row', TD:'table-cell', TH:'table-cell'};
  const win = {};
  const env = {document: doc, location: {href, origin}, window: win, top: win, URL, crypto: webcrypto,
    innerWidth: 600, innerHeight: 400, getComputedStyle: (e, pseudo) => pseudo ? style : {...style, display:displays[e.tagName] ?? 'block', ...e.style}};
  const run = (cfg = c, atClick = href) => structuredClone(vm.runInNewContext(
    `${file('reader.js')}\nreadVisibleTable(cfg, atClick)`, {...env, cfg, atClick}));
  return {run, c, env, doc, headers, cells, heading, headings, body, row, scope, table, page};
}

test('contrato do comparador, projeção explícita e nova identidade a cada leitura', () => {
  const f = fixture(), a = f.run();
  assert.equal(a.ok, true, JSON.stringify(a));
  const {capture_id, captured_at, ...fields} = a.capture;
  assert.deepEqual(fields, {schema: 1, source: 'visible-table', origin, target: 'Unidade A',
    columns: ['Estado', 'Chave'], rows: [['  sintético  ', 'A-1']]});
  assert.match(capture_id, /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/);
  assert.equal(new Date(captured_at).toISOString(), captured_at);
  assert.notEqual(f.run().capture.capture_id, capture_id);
});

test('não abre outra tabela nem lê um título dentro dela', () => {
  const f = fixture(), other = element('TABLE'), h = element('H2', 'Alvo: Outro');
  append(other, h); append(f.page.children[0], append(element('SECTION'), other));
  Object.defineProperty(h, 'innerText', {get() { throw Error('out of scope'); }});
  Object.defineProperty(other, 'children', {get() { throw Error('out of scope'); }});
  f.headings.push(h);
  assert.equal(f.run().ok, true);
});

test('limite agregado rejeita tudo, mesmo com linhas e células de tamanho válido', () => {
  const f = fixture();
  f.body.children.length = 0;
  for (let i = 0; i < 130; i++) {
    append(f.body, append(element('TR'), element('TD', String(i).padEnd(256, 'x')), element('TD'), element('TD', 'y'.repeat(256))));
  }
  assert.deepEqual(f.run(), {ok:false, error:'LIMIT'});
});

for (const [reason, change, expected, atClick = href] of [
  ['sem campo', f => delete f.c.target, 'CONFIG'],
  ['colunas repetidas', f => f.c.columns.push('Estado'), 'CONFIG'],
  ['campo não permitido', f => f.c.columns.push('Extra'), 'CONFIG'],
  ['HTTP', f => f.env.location.href = 'http://report.invalid/report', 'ORIGIN'],
  ['credencial na URL', f => f.env.location.href = 'https://synthetic@report.invalid/report', 'ORIGIN'],
  ['origem apenas parecida', f => f.c.origin += '.invalid', 'ORIGIN'],
  ['consulta', f => f.env.location.href += '?synthetic', 'ORIGIN'],
  ['redirecionamento na mesma origem', f => f.env.location.href += '/outro', 'NAVIGATION'],
  ['iframe', f => f.env.top = {}, 'NAVIGATION'],
  ['login', f => {f.env.location.href = origin + '/login';}, 'SENSITIVE', origin + '/login'],
  ['campo de formulário até se oculto', f => {f.doc.querySelector = s => s.split(',').includes('input') ? {} : null;}, 'SENSITIVE'],
  ['alias digitado', f => f.heading.innerText = 'Unidade A', 'IDENTITY'],
  ['texto do body não é evidência', f => {f.headings.length = 0; f.doc.body = {innerText: 'Alvo: Unidade A'};}, 'IDENTITY'],
  ['alvo diferente', f => f.c.target = 'Unidade B', 'IDENTITY'],
  ['dois títulos com o mesmo rótulo', f => f.headings.push(f.heading), 'IDENTITY'],
  ['segundo rótulo com separação inválida', f => f.headings.push(element('H2','Alvo:Outra unidade')), 'IDENTITY'],
  ['tabela afastada do título', f => f.heading.nextElementSibling = element('HR'), 'LAYOUT'],
  ['duas tabelas irmãs', f => append(f.scope, element('TABLE')), 'LAYOUT'],
  ['cabeçalho repetido', f => f.headers[0].innerText = 'Estado', 'HEADERS'],
  ['mudança de ordem', f => f.headers.reverse().forEach((e,i) => e.innerText = f.c.layout[i]), 'HEADERS'],
  ['falta célula', f => f.row.children.pop(), 'LAYOUT'],
  ['célula mesclada', f => f.cells[1].rowSpan = 2, 'LAYOUT'],
  ['layout CSS não tabular', f => f.row.style = {display:'flex'}, 'LAYOUT'],
  ['linha oculta', f => f.row.checkVisibility = () => false, 'VISIBILITY'],
  ['aria-hidden no ancestral', f => f.scope.attrs['aria-hidden'] = 'true', 'VISIBILITY'],
  ['título transparente', f => f.heading.style = {opacity:'0'}, 'VISIBILITY'],
  ['cor transparente', f => f.cells[2].style = {webkitTextFillColor:'rgba(0, 0, 0, 0)'}, 'VISIBILITY'],
  ['texto da mesma cor do fundo', f => f.row.style = {backgroundColor:'rgb(0, 0, 0)'}, 'VISIBILITY'],
  ['fora do viewport', f => f.cells[2].getBoundingClientRect = () => ({...box, right: 9999}), 'VISIBILITY'],
  ['oclusão', f => f.doc.elementFromPoint = () => null, 'VISIBILITY'],
  ['filho oculto na célula', f => f.cells[2].childNodes.push({nodeType:1, hidden:true}), 'LAYOUT'],
  ['linhas demais', f => f.body.children.length = 201, 'LIMIT'],
  ['célula grande', f => f.cells[0].childNodes[0].length = 257, 'LIMIT'],
  ['linha projetada duplicada', f => f.body.children.push(f.row), 'ROW_KEY'],
  ['origem fora do contrato do comparador', f => {
    f.c.origin = f.env.location.origin = 'https://report.invalid.'; f.env.location.href = f.c.origin + '/report';
  }, 'ORIGIN', 'https://report.invalid./report'],
  ['Unicode inválido', f => f.cells[0].innerText = '\ud800', 'VISIBILITY'],
]) {
  test(`recusa sem resultado parcial: ${reason}`, () => {
    const f = fixture(); change(f);
    assert.deepEqual(f.run(f.c, atClick), {ok:false, error:expected});
  });
}

test('UI carrega somente os dois scripts locais', () => {
  const html = file('popup.html');
  assert.deepEqual(Array.from(html.matchAll(/<script\b[^>]*\bsrc="([^"]+)"[^>]*><\/script>/gi), m => m[1]), ['reader.js','popup.js']);
  assert.doesNotMatch(html, /\son\w+=|<form\b|<iframe\b/i);
});

function popup(scenario = '') {
  const f = fixture();
  const fields = Object.fromEntries(Object.entries(f.c).map(([k,v]) => [k, {value:[v].flat().join('\n')}]));
  const calls = [], saved = [];
  let handler, blob;
  fields.capture = {addEventListener(type, cb) {assert.equal(type, 'click'); handler = cb;}};
  fields.status = {};
  const document = {getElementById: k => fields[k], createElement(tag) {
    assert.equal(tag, 'a'); return {click() { saved.push(blob); }};
  }};
  class ObjectURL extends URL {
    static createObjectURL(b) { blob = b; return 'blob:synthetic'; }
    static revokeObjectURL() { blob = null; }
  }
  let queries = 0;
  const tab = {id:7, active:true, status:'complete', url:href};
  const chrome = {tabs:{query: async q => {
    assert.deepEqual(structuredClone(q), {active:true, currentWindow:true});
    calls.push('query'); queries++;
    if (scenario === 'pending') return [{...tab, pendingUrl: origin + '/new'}];
    if (scenario === 'credentials') return [{...tab, url:'https://synthetic@report.invalid/report'}];
    if (scenario === 'tab switched' && queries > 1) return [{...tab, id:8}];
    return [tab];
  }}, scripting:{executeScript: async options => {
    calls.push('execute');
    assert.equal(options.world, 'ISOLATED');
    assert.equal(options.target.tabId, tab.id);
    if (scenario === 'revoked') throw Error('private diagnostic - do not echo');
    if (options.target.documentIds) {
      assert.deepEqual(structuredClone(options.target.documentIds), ['synthetic-document']);
      if (scenario === 'document gone') return [];
    } else assert.deepEqual(structuredClone(options.target.frameIds), [0]);
    const result = vm.runInNewContext(`(${options.func})(...args)`, {...f.env, args:options.args});
    return [{frameId:0, documentId:'synthetic-document', result}];
  }}};
  vm.runInNewContext(file('reader.js') + '\n' + file('popup.js'),
    {document, chrome, URL:ObjectURL, Blob, setTimeout: fn => fn()});
  return {calls, saved, fields, click: () => handler()};
}

test('somente o gesto no popup produz um Blob JSON, sem publicar o conteúdo na UI', async () => {
  const p = popup();
  assert.deepEqual(p.calls, []);
  await p.click();
  assert.equal(p.saved.length, 1, p.fields.status.textContent);
  const capture = JSON.parse(await p.saved[0].text());
  assert.equal(capture.target, 'Unidade A'); assert.deepEqual(capture.columns, config().columns);
  assert.doesNotMatch(p.fields.status.textContent, /Unidade A|A-1/);
});
test('bytes do popup → inventário → comparação, sem transcrição ou rede', async () => {
  const fs = require('node:fs'), {tmpdir} = require('node:os');
  const {spawnSync} = require('node:child_process');
  const work = fs.mkdtempSync(join(tmpdir(), 'portal-contract-'));
  try {
    const p = popup(); await p.click();
    assert.equal(p.saved.length, 1);
    fs.writeFileSync(join(work, 'a.json'), Buffer.from(await p.saved[0].arrayBuffer()));
    const cli = (...args) => spawnSync('python3', ['-ISB', join(dir, '../scripts/compare_reads.py'), ...args],
      {cwd: work, encoding: 'utf8', timeout: 10000});
    const inventory = cli('inventory', 'a.json'); assert.equal(inventory.status, 0, inventory.stderr);
    fs.writeFileSync(join(work, 'plan.json'), JSON.stringify({schema:1, before_sha256:JSON.parse(inventory.stdout).sha256,
      key_columns:['Chave'], changes:[]}));
    await p.click(); assert.equal(p.saved.length, 2);
    fs.writeFileSync(join(work, 'b.json'), Buffer.from(await p.saved[1].arrayBuffer()));
    const result = cli('compare','a.json','b.json','plan.json'); assert.equal(result.status, 0, result.stderr);
    assert.deepEqual(JSON.parse(result.stdout), {scope:'visible-table', status:'match', planned_cells:0, preserved_cells:2});
    assert.equal(cli('compare','a.json','a.json','plan.json').status, 2);
  } finally { fs.rmSync(work, {recursive:true, force:true}); }
});
for (const scenario of ['pending','credentials','revoked','document gone','tab switched']) {
  test(`popup não gera arquivo: ${scenario}`, async () => {
    const p = popup(scenario); await p.click();
    assert.deepEqual(p.saved, []);
    assert.ok(p.fields.status.textContent);
    assert.doesNotMatch(p.fields.status.textContent, /synthetic|private diagnostic/);
    if (['pending','credentials'].includes(scenario)) assert.deepEqual(p.calls, ['query']);
  });
}
