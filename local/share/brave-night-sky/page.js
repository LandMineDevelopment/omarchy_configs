(() => {
  'use strict';
  if (document.contentType !== 'text/html' || !document.body || document.body.matches('body:has(> embed[type="application/pdf"])')) return;
  const root = document.documentElement;
  const forced = matchMedia('(forced-colors: active)');
  const youtube = /(^|\.)youtube\.com$/.test(location.hostname);
  const defaults = { disabled: [], backdrop: 1, shade: 45, convert: true };
  const files = ['', 'primary-space1.jpg', 'primary-space2.png', 'primary-space3.png'];
  // Resolve assets once while the extension context is valid. An old tab may
  // still receive focus/resize events during a browser or extension update.
  const images = files.map(name => name && chrome.runtime.getURL('backgrounds/' + name));
  const sizes = [0, 3440/1440, 3840/2160, 4660/2160];
  let zoom = 1, tile, layoutTimer, layoutGeneration = 0;
  let settings, active = false, converted = false, timer, lastPosition;
  const contrast = createSkyContrast(queue);
  let stopDiscord;
  const marked = new Set();
  const skip = 'picture,video,audio,img,canvas,iframe,embed,object,svg,figure,button,[role=button],[role=img],input,textarea,select,form,[contenteditable=true],dialog,[role=dialog],[role=menu],[role=search],[role=listbox],[role=tooltip],[role=option],[aria-modal=true],[popover],:fullscreen,#movie_player,.html5-video-player,.video-js';
  function tint(color) {
    const match = /^rgba?\((.+)\)$/.exec(color);
    if (!match) return;
    const [r,g,b,a=1] = match[1].split(',').map(Number);
    return {a, light: (r*0.2126 + g*0.7152 + b*0.0722), chroma: Math.max(r,g,b)-Math.min(r,g,b)};
  }
  function nativeDark() {
    const bg = [document.body, root].map(el => tint(getComputedStyle(el).backgroundColor)).find(c => c?.a > .65);
    if (bg) return bg.light < 121;
    const fg = tint(getComputedStyle(document.body).color);
    return fg?.light > 162 || getComputedStyle(root).colorScheme === 'dark';
  }
  function position() {
    const id = files[settings.backdrop] ? Number(settings.backdrop) : 1;
    // The page ends at the bottom of the native window. Working backwards
    // from that edge accounts for toolbars, bookmarks and Discord's app frame.
    const scale = tile ? tile.scale / devicePixelRatio : 1 / (1.1875 * zoom);
    const width = tile ? tile.screenWidth * scale : innerWidth;
    const height = tile ? tile.screenHeight * scale : innerHeight * 1.13;
    const w = Math.max(width, height * sizes[id]);
    const h = w / sizes[id];
    const x = (width - w) / 2 - (tile ? tile.x * scale : 0);
    const y = (height - h) / 2 + innerHeight - (tile ? (tile.y + tile.height) * scale : height);
    const pos = [w,h,x,y,id,settings.shade,scale].join();
    if (pos === lastPosition && root.style.getPropertyValue('--ns-size')) return;
    lastPosition = pos;
    const shade = Math.max(.30,Math.min(.86,settings.shade/100));
    const image = images[id];
    root.style.setProperty('--ns-space', 'linear-gradient(rgb(0 0 0 / '+shade+'),rgb(0 0 0 / '+shade+')), url("'+image+'")');
    root.style.setProperty('--ns-radius', (5 * scale) + 'px');
    root.style.setProperty('--ns-size', w+'px '+h+'px');
    root.style.setProperty('--ns-pos', x+'px '+y+'px');
  }
  function overlay(el) {
    for (let e = el; e && e !== document.body; e = e.parentElement) {
      const css = getComputedStyle(e);
      if (css.position === 'fixed' || css.position === 'sticky' ||
          (css.position !== 'static' && Number(css.zIndex)>1)) return true;
    }
    return false;
  }
  // Discord and other client-rendered apps replace the root style on hydration.
  // Restore only our variables, without overwriting application preferences.
  const rootStyle = new MutationObserver(() => {
    if (active && !root.style.getPropertyValue('--ns-size')) position();
  });
  function sweep() {
    if (!active || document.hidden || !document.body || document.fullscreenElement) return;
    for (const el of marked) if (!el.isConnected) marked.delete(el);
    const candidates = new Set([document.body]);
    // Sample the viewport rather than walking every node on long feeds.
    for (const fx of [.02,.25,.5,.75,.98]) for (const fy of [.08,.48,.88]) {
      for (const el of document.elementsFromPoint(innerWidth*fx,innerHeight*fy)) {
        if (el instanceof HTMLElement && el !== root) candidates.add(el);
      }
    }
    const paint = [];
    for (const el of candidates) {
      if (marked.has(el) || el.closest(skip)) continue;
      const rect = el.getBoundingClientRect();
      if (el !== document.body && (rect.width < innerWidth*.31 || rect.height < innerHeight*.36)) continue;
      const style = getComputedStyle(el);
      if (style.backgroundImage !== 'none' || overlay(el)) continue;
      const c = tint(style.backgroundColor);
      if (!c || c.a < .78 || c.light > 52 || c.chroma > 36) continue;
      const open = el === document.body || (rect.width >= innerWidth*.74 && rect.height >= innerHeight*.58);
      paint.push([el,open ? 'open' : 'panel']);
    }
    contrast.check();
    for (const [el,type] of paint) {
      el.dataset.skySurface = type;
      marked.add(el);
    }
  }
  function queue() {
    if (timer || !active || root.dataset.nightSky === 'discord' || document.hidden) return;
    if (!chrome.runtime?.id) {stop(); return;}
    timer = setTimeout(() => { timer = 0; sweep(); }, 160);
  }
  const observer = new MutationObserver(records => {
    for (const record of records) for (const node of record.addedNodes) contrast.scan(node);
    queue();
  });
  function stop() {
    stopDiscord?.();
    stopDiscord = undefined;
    rootStyle.disconnect();
    observer.disconnect();
    contrast.stop();
    clearTimeout(timer);
    clearTimeout(layoutTimer);
    layoutGeneration++;
    timer = 0;
    active = false;
    lastPosition = '';
    for (const el of marked) delete el.dataset.skySurface;
    marked.clear();
    delete root.dataset.nightSky;
    delete root.dataset.skyCanvas;
    delete root.dataset.skyYoutube;
    delete root.dataset.skySite;
    for (const name of ['--ns-space','--ns-radius','--ns-size','--ns-pos']) root.style.removeProperty(name);
    if (converted) { DarkReader.disable(); converted = false; }
  }
  function start() {
    if (forced.matches || settings.disabled.includes(location.hostname)) return;
    if (location.hostname === 'discord.com' && /^\/(?:channels|login|register|app|invite|settings|store|discovery|quests|activities)(?:\/|$)/.test(location.pathname)) {
      active = true;
      rootStyle.observe(root, {attributes:true,attributeFilter:['style']});
      root.dataset.nightSky = 'discord';
      root.dataset.skyCanvas = '';
      stopDiscord = watchDiscordMessages();
      position();
      return;
    }
    const dark = nativeDark();
    if (!dark && !settings.convert) return;
    if (!dark && (root.hasAttribute('data-darkreader-mode') || document.querySelector('meta[name=darkreader-lock]'))) return;
    if (!dark) {
      DarkReader.setFetchMethod(url => fetch(url,{credentials:'omit',mode:'cors',referrerPolicy:'no-referrer'}));
      DarkReader.enable({
        darkSchemeBackgroundColor: '#080a10', darkSchemeTextColor: '#f2f3f6',
        selectionColor:'#705729', scrollbarColor:'auto'
      }, {
        ignoreImageAnalysis:['*'], ignoreInlineStyle:['video','img','canvas','picture','[role=img]','svg image'],
        disableStyleSheetsProxy:true
      });
      converted = true;
    }
    active = true;
    rootStyle.observe(root, {attributes:true,attributeFilter:['style']});
    root.dataset.nightSky = dark ? 'dark' : 'light';
    if (youtube) root.dataset.skyYoutube = '';
    if (getComputedStyle(root).backgroundImage === 'none') root.dataset.skyCanvas = '';
    const common = ['monkeytype.com','github.com','mail.google.com','calendar.google.com'];
    const sites = converted ? [...common, 'careers.microsoft.com','edx.org','careers.snowflake.com','pandacareers.com','ibm.com','workspace.google.com','www.microsoft.com'] : common;
    const site = sites.find(host => location.hostname===host || location.hostname.endsWith('.'+host));
    if (site && (site !== 'ibm.com' || location.pathname.endsWith('/careers/search'))) root.dataset.skySite = site;
    position();
    contrast.scan(document.body);
    sweep();
    observer.observe(root,{childList:true,subtree:true});
    // Check the settled palette after hydration, late fonts and entrance transitions.
    if (document.fonts) document.fonts.ready.then(queue);
    setTimeout(queue,850);
    queue();
  }
  function apply(next) {
    if (active && settings.convert === next.convert && !forced.matches && !next.disabled.includes(location.hostname)) {
      settings = next;
      position();
      return;
    }
    if (active) stop();
    settings = next;
    try { start(); syncLayout(); } catch (error) { stop(); console.warn('Night Sky skipped this page.',error); }
  }
  // A compositor move may not produce a resize in Wayland. Only visible
  // canvases request their own rectangle. Stale tabs stop after an update.
  async function syncLayout() {
    clearTimeout(layoutTimer);
    const generation = ++layoutGeneration;
    if (!active || document.hidden || !chrome.runtime?.id) return;
    try {
      const result = await chrome.runtime.sendMessage({
        type:'night-sky-layout', discord: root.dataset.nightSky === 'discord'
      });
      if (layoutGeneration !== generation || !active || document.hidden) return;
      tile = result || null;
      position();
      layoutTimer = setTimeout(syncLayout, 1200);
    } catch { /* Extension was unloaded. The next navigation reinjects it. */ }
  }
  function setZoom(value) {
    if (!Number.isFinite(value) || value <= 0 || value === zoom) return;
    zoom = value;
    if (active) position();
  }
  chrome.runtime.sendMessage('night-sky-zoom').then(setZoom, () => setZoom(1));
  chrome.runtime.onMessage.addListener((request, sender, reply) => {
    if (request?.type === 'night-sky-zoom') setZoom(request.zoom);
    if (request === 'night-sky-status') reply({active, forced: forced.matches});
  });
  chrome.storage.local.get(defaults).then(apply);
  chrome.storage.onChanged.addListener((changes,area)=>{
    if (area === 'local') chrome.storage.local.get(defaults).then(apply);
  });
  forced.addEventListener('change',()=>{if (settings) apply(settings)});
  for (const event of ['load','resize','focus','pageshow','visibilitychange','fullscreenchange']) {
    window.addEventListener(event,()=>{ if (active) {position(); queue(); syncLayout();} },true);
  }
  window.addEventListener('scroll',queue,{passive:true,capture:true});
})();
