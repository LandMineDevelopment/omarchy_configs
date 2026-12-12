'use strict';
const defaults = {backdrop:1, shade:58, convert:true};
const get = id => document.getElementById(id);
function show(settings) {
  document.querySelector('input[value="'+settings.backdrop+'"]').checked = true;
  get('shade').value = settings.shade;
  get('value').textContent = settings.shade+'%';
  get('convert').checked = settings.convert;
}
async function setup() {
  const settings = await chrome.storage.local.get({...defaults,disabled:[]});
  show(settings);
  const [tab] = await chrome.tabs.query({active:true,currentWindow:true});
  const host = /^https?:/.test(tab?.url) ? new URL(tab.url).hostname : '';
  const status = get('status');
  const site = get('site');
  async function refresh() {
    if (!host) { status.textContent='Brave manages this page.'; return; }
    const reply = await chrome.tabs.sendMessage(tab.id,'night-sky-status').catch(()=>null);
    status.textContent = !site.checked ? 'Using original colors' :
      !reply ? 'Reload a regular web page to apply.' :
      reply.forced ? 'Using system contrast settings' :
      reply.active ? 'Theme on for this site' : 'Using original colors';
  }
  if (host) {
    get('domain').textContent = host;
    site.disabled = false;
    site.checked = !settings.disabled.includes(host);
    site.onchange = async () => {
      const {disabled} = await chrome.storage.local.get({disabled:[]});
      const updated = new Set(disabled);
      if (site.checked) updated.delete(host);
      else updated.add(host);
      await chrome.storage.local.set({disabled:[...updated]});
      setTimeout(refresh,150);
    };
  }
  get('options').onchange = e => chrome.storage.local.set({backdrop:Number(e.target.value)});
  get('shade').oninput = e => {
    const shade = Number(e.target.value);
    get('value').textContent = shade+'%';
    chrome.storage.local.set({shade});
  };
  get('convert').onchange = async e => {
    await chrome.storage.local.set({convert:e.target.checked});
    setTimeout(refresh,150);
  };
  get('reset').onclick = async () => {
    await chrome.storage.local.set(defaults);
    show(defaults);
    setTimeout(refresh,150);
  };
  await refresh();
}
setup().catch(()=>{get('status').textContent='Reopen Night Sky to try again.'});
