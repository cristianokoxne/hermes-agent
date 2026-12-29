const browser = document.getElementById('browser');
const gate = document.getElementById('gate');
function openBrowser() {
  browser.src = '/browser/vnc.html?autoconnect=true&resize=scale';
  browser.classList.add('shown');
  gate.classList.add('hidden');
}
document.getElementById('reveal').onclick = openBrowser;
document.getElementById('reveal-main').onclick = openBrowser;
