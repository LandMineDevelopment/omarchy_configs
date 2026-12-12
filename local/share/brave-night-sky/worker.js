// Keep settings private to the local browser profile.
chrome.runtime.onInstalled.addListener(() => {
  chrome.storage.local.get({disabled: [], backdrop: 1, shade: 58, convert: true})
    .then(settings => chrome.storage.local.set(settings));
});
