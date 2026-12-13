// Keep settings private to the local browser profile.
chrome.runtime.onInstalled.addListener(() => {
  chrome.storage.local.get({disabled: [], backdrop: 1, shade: 58, convert: true})
    .then(settings => chrome.storage.local.set(settings));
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
