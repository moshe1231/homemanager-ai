'use strict';

const byId = id => document.getElementById(id);
const button = byId('capture');
const statusLine = byId('status');
const messages = Object.freeze({
  CONFIG: 'Informe origem, rótulo, identificador, layout e colunas exatas; não repita cabeçalhos.',
  ORIGIN: 'Use a origem HTTPS exata do relatório, sem credenciais. Não são aceitas páginas com consulta ou fragmento.',
  NAVIGATION: 'A aba ou o documento mudou, não está visível ou ainda está carregando. Confira o relatório antes de reler.',
  SENSITIVE: 'Página de acesso, formulário, documento incorporado ou redirecionamento não permitido.',
  IDENTITY: 'O título visível não identifica exatamente um alvo com o rótulo e o valor informados.',
  LAYOUT: 'Estrutura não suportada ou ambígua. É necessária uma tabela plana imediatamente após o título.',
  VISIBILITY: 'Texto, célula ou título não está inteiramente visível no formato suportado.',
  HEADERS: 'Os cabeçalhos não correspondem exatamente ao layout declarado, inclusive a ordem.',
  ROW_KEY: 'Há linhas idênticas na projeção. Inclua uma chave estável autorizada.',
  LIMIT: 'O relatório excede os limites da leitura. Não foi exportada uma amostra parcial.',
  UNSUPPORTED: 'Não foi possível verificar a leitura com este navegador ou documento.',
  ACCESS: 'Acesso à aba indisponível. Use somente o relatório autorizado e reabra o popup.',
});

async function activeReport(origin) {
  const tabs = await chrome.tabs.query({active: true, currentWindow: true});
  const tab = tabs[0];
  if (tabs.length !== 1 || !Number.isInteger(tab.id) || !tab.active || tab.status !== 'complete' || tab.pendingUrl) throw 'NAVIGATION';
  if (!tab.url) throw 'ACCESS';
  const url = new URL(tab.url);
  if (url.protocol !== 'https:' || url.origin !== origin || url.username || url.password || /[?#]/.test(url.href)) throw 'ORIGIN';
  return {id: tab.id, href: url.href};
}

button.addEventListener('click', async () => {
  if (button.disabled) return;
  button.disabled = true;
  statusLine.textContent = 'Verificando o relatório…';
  try {
    const config = {origin: byId('origin').value, label: byId('label').value, target: byId('target').value,
      layout: byId('layout').value.split('\n'), columns: byId('columns').value.split('\n')};
    if (!config.origin || !config.label || !config.target || !config.layout.every(Boolean) || !config.columns.every(Boolean)) throw 'CONFIG';
    const tab = await activeReport(config.origin);
    // Bind the read to a specific document, not just a tab ID (which survives reloads).
    const probe = await chrome.scripting.executeScript({target: {tabId: tab.id, frameIds: [0]}, world: 'ISOLATED',
      func: href => location.href === href && document.readyState === 'complete' && document.visibilityState === 'visible',
      args: [tab.href]});
    if (probe.length !== 1 || probe[0].frameId !== 0 || !probe[0].documentId || probe[0].result !== true) throw 'NAVIGATION';
    const documentId = probe[0].documentId;
    const response = await chrome.scripting.executeScript({target: {tabId: tab.id, documentIds: [documentId]},
      world: 'ISOLATED', func: readVisibleTable, args: [config, tab.href]});
    if (response.length !== 1 || response[0].frameId !== 0 || response[0].documentId !== documentId) throw 'NAVIGATION';
    const result = response[0].result;
    if (result?.ok !== true) throw result?.error ?? 'UNSUPPORTED';
    const after = await activeReport(config.origin);
    if (tab.id !== after.id || tab.href !== after.href) throw 'NAVIGATION';

    const blob = new Blob([JSON.stringify(result.capture)], {type: 'application/json;charset=utf-8'});
    const url = URL.createObjectURL(blob);
    try {
      const link = document.createElement('a'); // Extension document only; never the report.
      link.href = url;
      link.download = `leitura-${result.capture.capture_id}.json`;
      link.click();
    } finally {
      setTimeout(() => URL.revokeObjectURL(url), 1000);
    }
    statusLine.textContent = 'Arquivo local solicitado ao navegador. Nenhum dado foi enviado ao agente.';
  } catch (err) {
    const code = typeof err === 'string' && Object.hasOwn(messages, err) ? err : 'ACCESS';
    statusLine.textContent = `${code}: ${messages[code]}`;
  } finally {
    button.disabled = false;
  }
});
