// Compare only the rendered account and author avatars, in memory. Shared
// default avatars and display names cannot reliably identify the sender.
function watchDiscordMessages() {
  const panel = '[class*="panels_"] [class*="avatarWrapper_"]';
  const list = '[data-list-id="chat-messages"]';
  const item = '[id^="chat-messages-"]';
  const avatar = 'img[class*="avatar_"]';
  const relevant = [list, item, panel, avatar, '[id^="message-content-"]', '[id^="message-username-"]'].join(',');
  let frame;

  function owner(image) {
    // Global and per-server avatars have different paths and image hashes.
    const match = image?.src.match(/^https:\/\/(?:cdn\.discordapp\.com|media\.discordapp\.net)\/(?:avatars\/(\d+)|guilds\/\d+\/users\/(\d+)\/avatars)\//);
    return match?.[1] || match?.[2];
  }

  function paint() {
    frame = 0;
    const self = owner(document.querySelector(`#app-mount ${panel} ${avatar}`));
    for (const chat of document.querySelectorAll(`#app-mount ${list}`)) {
      let previous, sent = false;
      for (const row of chat.querySelectorAll(item)) {
        const contents = row.querySelector('[class*="contents_"]');
        const body = contents?.querySelector(':scope > [id^="message-content-"]');
        const author = contents?.querySelector(`:scope > ${avatar}`);
        // Cozy view omits the author from consecutive messages. Do not
        // carry the color across a divider, system event or unloaded header.
        const cozy = '[class*="cozyMessage_"]:not([class*="groupStart_"])';
        const continuation = previous && row.previousElementSibling === previous &&
          !author && !contents?.querySelector('[id^="message-username-"]') &&
          (row.matches(cozy) || row.querySelector(cozy));
        if (!continuation) sent = !!self && owner(author) === self;
        body?.toggleAttribute('data-sky-sent', sent);
        previous = body || author ? row : null;
      }
    }
  }

  // Batch virtualized list changes. Ignore typing, status changes and
  // mutations to our own marker. A new account avatar also repaints old rows.
  const observer = new MutationObserver(records => {
    if (frame) return;
    for (const record of records) {
      const nodes = record.type === 'attributes' ? [record.target] :
        [...record.addedNodes, ...record.removedNodes];
      if (record.target.matches(list) ||
          nodes.some(node => node.nodeType === 1 && (node.matches(relevant) || node.querySelector(relevant)))) {
        frame = requestAnimationFrame(paint);
        return;
      }
    }
  });
  observer.observe(document.body, {childList:true, subtree:true, attributeFilter:['src','id']});
  paint();
  return () => {
    observer.disconnect();
    cancelAnimationFrame(frame);
    for (const body of document.querySelectorAll('[data-sky-sent]')) body.removeAttribute('data-sky-sent');
  };
}
