// Only examine computed paint and geometry. Never read field values or page text.
function createSkyContrast(queue) {
  const fields = 'input:not([type]),input:is([type=text],[type=email],[type=password],[type=tel],[type=search],[type=url],[type=number],[type=date]),select,textarea,[role=textbox],[role=searchbox]';
  const controls = 'button,[role=button],input[type=submit],input[type=button]';
  const watch = fields + ',' + controls + ',a[href],label,h1,h2,h3,h4,p,strong,small,summary,span,td,li';
  const skip = 'video,audio,canvas,svg,#movie_player,.video-js,.html5-video-player,:disabled,[aria-disabled=true],[contenteditable=true],pre,code';
  const visible = new Set();
  const changed = new Set();
  const io = new IntersectionObserver(entries => {
    for (const entry of entries) {
      if (entry.isIntersecting) visible.add(entry.target);
      else visible.delete(entry.target);
    }
    queue();
  });
  function scan(node) {
    if (!(node instanceof HTMLElement) || node.matches('style,script,link')) return;
    if (node.matches(watch)) io.observe(node);
    for (const el of node.querySelectorAll(watch)) io.observe(el);
  }
  function rgba(value) {
    const m = /^rgba?\(([\d., ]+)\)$/.exec(value);
    if (!m) return null;
    const [r,g,b,a=1] = m[1].split(',').map(Number);
    return [r,g,b,a];
  }
  function blend(front,back) {
    return back.map((c,i) => c + front[3]*(front[i]-c));
  }
  function light(rgb) {
    const [r,g,b] = rgb.map(x=>x<=10.3148 ? x/3294.6 : ((x/255+.055)/1.055)**2.4);
    return .2126*r + .7152*g + .0722*b;
  }
  function paint(el,cache) {
    if (cache.has(el)) return cache.get(el);
    const s = getComputedStyle(el);
    const fill = rgba(s.backgroundColor);
    let bg = null;
    if (el === document.documentElement && el.hasAttribute('data-sky-canvas')) bg = [25,25,30];
    else if (s.backgroundImage === 'none' && fill) {
      if (fill[3] === 1) bg = fill.slice(0,3);
      else if (el.parentElement) {
        const parent = paint(el.parentElement,cache);
        if (parent) bg = blend(fill,parent);
      }
    }
    else if (s.backgroundImage.includes('gradient(') && !s.backgroundImage.includes('url(')) {
      const stops = (s.backgroundImage.match(/rgba?\([^)]+\)/g) || []).map(rgba);
      if (stops.length && stops.every(c=>c && c[3]>.95)) {
        const levels = stops.map(light);
        if (Math.max(...levels)<.17 || Math.min(...levels)>.19) bg = stops[0].slice(0,3);
      }
    }
    cache.set(el,bg);
    return bg;
  }
  function set(el,key,value) {
    if (el.dataset[key] === value) return;
    if (value === undefined) delete el.dataset[key];
    else { el.dataset[key] = value; changed.add(el); }
  }
  function check() {
    const cache = new Map(), updates = [];
    for (const el of changed) if (!el.isConnected) changed.delete(el);
    for (const el of visible) {
      if (!el.isConnected) { visible.delete(el); continue; }
      if (el.closest(skip)) continue;
      const field = el.matches(fields);
      const button = el.matches(controls);
      if (!field && !button && !el.matches('a[href]') && !Array.prototype.some.call(el.childNodes,n=>n.nodeType===3)) continue;
      const s = getComputedStyle(el);
      const ink = rgba(s.color);
      if (!ink || ink[3] < .4 || s.visibility !== 'visible' || s.backgroundClip === 'text') continue;
      const bg = paint(el,cache);
      if (!bg) continue;
      const l = light(bg)+.05;
      const target = l > .229 ? 'dark' : 'light';
      const fg = light(blend(ink,bg))+.05;
      const ratio = Math.max(l,fg)/Math.min(l,fg);
      if (ink[3] < 1 || ratio < 4.5 || (el.dataset.skyInk && target !== el.dataset.skyInk)) {
        updates.push([el,'skyInk',target]);
      }
      if (field) {
        // A search component often draws its own enclosing frame.
        const box = el.getBoundingClientRect();
        if (box.width < 32 || box.height < 12) continue;
        const wrapper = el.parentElement;
        const label = wrapper && getComputedStyle(wrapper);
        const framed = label && wrapper.offsetHeight <= box.height + 28 &&
          (parseFloat(label.borderTopWidth)>0 || wrapper.matches('label:has(span)'));
        updates.push([el,'skyField',framed ? 'nested-'+target : target]);
      }
      if (button && !el.dataset.skyButton && parseFloat(s.borderTopWidth) === 0 && s.boxShadow === 'none' && s.backgroundImage === 'none') {
        const rect = el.getBoundingClientRect();
        if (rect.height>=26 && rect.width>=54 && rect.width<440 && rect.height<100 && el.parentElement) {
          const base = paint(el.parentElement,cache);
          if (base && Math.abs(light(base)-l+.05)<.035) updates.push([el,'skyButton',target]);
        }
      }
    }
    for (const update of updates) set(...update);
  }
  function stop() {
    io.disconnect();
    visible.clear();
    for (const el of changed) {
      delete el.dataset.skyInk;
      delete el.dataset.skyField;
      delete el.dataset.skyButton;
    }
    changed.clear();
  }
  return {scan,check,stop};
}
