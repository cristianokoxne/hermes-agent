const shell = {
  chat: 'http://127.0.0.1:19119/chat',
  viewer: 'http://127.0.0.1:16080/vnc.html?autoconnect=true&resize=scale',
};

const $ = (id) => document.getElementById(id);
const setText = (id, value) => { $(id).textContent = value; };
const setOnline = (id, online) => $(id).classList.toggle('online', online);
const fontChoices = {
  manrope: 'Manrope',
  'space-mono': 'Space Mono',
  'dm-mono': 'DM Mono',
  fraunces: 'Fraunces',
};

async function request(path, method = 'GET') {
  const response = await fetch(path, { method, cache: 'no-store' });
  const body = await response.json();
  if (!response.ok) throw new Error(body.error || 'Falha de comunicação local');
  return body;
}

function loadFrame(id, placeholderId, url) {
  const frame = $(id);
  if (frame.dataset.loaded === url) return;
  frame.onload = () => { frame.classList.add('ready'); $(placeholderId).hidden = true; };
  frame.src = url;
  frame.dataset.loaded = url;
}

function showStatus(data) {
  const workspace = data.workspace;
  const dashboard = data.dashboard;
  const browserOnline = Boolean(workspace?.running);
  const dashboardOnline = Boolean(dashboard?.running);
  setText('browser-state', browserOnline ? 'online' : 'pausado');
  setText('viewer-status', browserOnline ? 'online' : 'offline');
  setText('system-state', dashboardOnline ? 'online' : 'iniciando');
  setText('dashboard-state', dashboardOnline ? 'Hermes conectado' : 'Dashboard iniciando');
  setText('agent-summary', browserOnline ? 'navegador pronto para trabalhar' : 'aguardando o ambiente');
  setOnline('browser-dot', browserOnline);
  setOnline('dashboard-dot', dashboardOnline);
  if (browserOnline) loadFrame('browser-frame', 'browser-placeholder', workspace.viewer_url || shell.viewer);
  if (dashboardOnline) loadFrame('chat-frame', 'chat-placeholder', dashboard.chat_url || shell.chat);
}

async function refresh() {
  try { showStatus(await request('/api/status')); }
  catch (error) { setText('system-state', 'erro local'); setText('dashboard-state', error.message); }
}

function openBrowser() {
  const overlay = $('browser-overlay');
  overlay.classList.add('visible');
  overlay.setAttribute('aria-hidden', 'false');
}

function closeBrowser() {
  const overlay = $('browser-overlay');
  overlay.classList.remove('visible');
  overlay.setAttribute('aria-hidden', 'true');
}

function applyFont(font) {
  const selected = fontChoices[font] ? font : 'manrope';
  document.documentElement.dataset.font = selected;
  localStorage.setItem('hermes-agent-deck-font', selected);
  setText('type-label', fontChoices[selected]);
  document.querySelectorAll('#type-menu [data-font]').forEach((button) => {
    button.classList.toggle('active', button.dataset.font === selected);
  });
}

function closeTypeMenu() {
  $('type-menu').hidden = true;
  $('toggle-type-menu').setAttribute('aria-expanded', 'false');
}

$('refresh').onclick = () => refresh();
$('toggle-type-menu').onclick = () => {
  const menu = $('type-menu');
  menu.hidden = !menu.hidden;
  $('toggle-type-menu').setAttribute('aria-expanded', String(!menu.hidden));
};
document.querySelectorAll('#type-menu [data-font]').forEach((button) => {
  button.onclick = () => { applyFont(button.dataset.font); closeTypeMenu(); };
});
$('open-browser').onclick = openBrowser;
$('close-browser').onclick = closeBrowser;
$('close-browser-button').onclick = closeBrowser;
$('popout-browser').onclick = () => {
  const url = $('browser-frame').src || shell.viewer;
  window.open(url, '_blank', 'noopener');
};
document.addEventListener('click', (event) => {
  if (!event.target.closest('.type-control')) closeTypeMenu();
});
document.addEventListener('keydown', (event) => { if (event.key === 'Escape') { closeBrowser(); closeTypeMenu(); } });
applyFont(localStorage.getItem('hermes-agent-deck-font') || 'manrope');
refresh();
setInterval(refresh, 5000);
