// Keep settings private to the local browser profile.
chrome.runtime.onInstalled.addListener(({previousVersion}) => {
  chrome.storage.local.get({disabled: [], backdrop: 1, shade: 45, convert: true})
    .then(settings => {
      if (previousVersion?.startsWith('1.0.') && settings.shade === 58) settings.shade = 45;
      return chrome.storage.local.set(settings);
    });
});

// CSS lengths scale with page zoom. Report only the requesting tab's factor.
chrome.runtime.onMessage.addListener((request, sender, reply) => {
  if (request !== 'night-sky-zoom' || !sender.tab) return;
  chrome.tabs.getZoom(sender.tab.id).then(reply, () => reply(1));
  return true;
});
chrome.tabs.onZoomChange.addListener(({tabId, newZoomFactor}) => {
  // Internal pages and tabs opened before an extension update have no receiver.
  chrome.tabs.sendMessage(tabId, {type:'night-sky-zoom', zoom:newZoomFactor}).catch(() => {});
});

// The unpacked extension can read this local layout without a native host,
// web-accessible resource or extra permissions. Never send other panes.
async function currentTile(windowId, discord) {
  const [win, response] = await Promise.all([
    chrome.windows.get(windowId),
    fetch(chrome.runtime.getURL('tiles.json'), {cache:'no-store'})
  ]);
  const tiles = await response.json();
  const matches = tiles.filter(t => t.discord === discord);
  const candidates = matches.length ? matches : tiles.filter(t => !t.discord);
  if (candidates.length === 1) return candidates[0];
  const focused = candidates.filter(t => t.active === win.focused);
  return focused.length === 1 ? focused[0] : null;
}
chrome.runtime.onMessage.addListener((request, sender, reply) => {
  if (request?.type !== 'night-sky-layout' || !sender.tab) return;
  currentTile(sender.tab.windowId, request.discord).then(reply, () => reply(null));
  return true;
});
