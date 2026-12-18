// Offline renderer checks. Use the same Playwright install as Codex's style test.
const assert = require('node:assert/strict');
const {before, after, test} = require('node:test');
const {readFileSync} = require('node:fs');
const {join} = require('node:path');
const {chromium} = require('playwright');
const share = join(__dirname, '../local/share');
const sky = join(share, 'brave-night-sky');
const read = name => readFileSync(join(sky, name), 'utf8');
const sent = 'rgb(255, 230, 163)', reply = 'rgb(255, 255, 255)';
const clear = 'rgba(0, 0, 0, 0)';
let browser;
before(async () => {
  browser = await chromium.launch({executablePath: process.env.BROWSER_BIN || '/usr/lib/chromium/chromium',
    chromiumSandbox: true, headless: true});
});
after(async () => browser?.close());

const style = (page, selector, key) => page.locator(selector).evaluate(
  (element, key) => getComputedStyle(element)[key], key);
async function floating(page, selector, color) {
  const actual = await page.locator(selector).evaluate(element => {
    const s = getComputedStyle(element);
    return [s.color, s.opacity, s.backgroundColor, s.backgroundImage, s.boxShadow];
  });
  assert.deepEqual(actual, [color, '1', clear, 'none', 'none'], selector);
}

for (const app of ['codex', 'grok-bot']) {
  test(app + ' clears only dark transcript surfaces', async t => {
    const page = await browser.newPage({offline: true});
    t.after(() => page.close());
    const codex = app === 'codex';
    const theme = codex ? 'dark' : 'cursor-dark';
    await page.setContent(`<!doctype html><html data-codex-window-type="electron" data-theme="${theme}">
      <style>
        .bubble, code, #composer { background:linear-gradient(red,blue) #112233; box-shadow:inset 0 0 1px red }
        [data-markdown-text-tone="user-message"] { color:var(--color-text-user-message, red) }
        [data-markdown-text-tone="tertiary"] { color: #aaa }
        a { color: cyan }
      </style><main data-app-shell-frame data-thread-find-target="conversation">
      ${codex ? `
        <div class="bubble" id="me" data-user-message-bubble>
          <p data-markdown-text-tone="user-message">Sent <a>link</a></p></div>
        <div class="bubble otherUserMessage-example" id="other" data-user-message-bubble>Another person</div>
        <p data-markdown-text-style="assistant-message" id="reply">Reply</p>
        <p data-markdown-text-style="assistant-message" data-markdown-text-tone="tertiary" id="thought">Working</p>` : `
        <div class="bubble sand-message" role="article" id="me" data-role="user"
             style="--sand-transcript-bubble-user-text:red">
          <p class="sand-message-content">Sent <a>link</a></p></div>
        <div class="bubble sand-message" role="article" id="reply" data-role="assistant">
          <p class="sand-message-prose">Reply</p></div>
        <div class="bubble sand-message" role="article" id="activity" data-role="activity">Working</div>`}
      <code>code</code></main><div id="composer" data-user-message-bubble>Draft</div></html>`);
    await page.addStyleTag({path: join(share, app + '-primary-space/dark.css')});
    await page.addStyleTag({content: read('chat.css')});
    for (const width of [460, 1500]) {
      await page.setViewportSize({width, height: 720});
      await floating(page, '#me', sent);
      await floating(page, '#me p', sent);
      await floating(page, '#reply', reply);
      assert.equal(await style(page, 'html', 'backgroundColor'), 'rgba(0, 0, 0, 0.45)');
    }
    if (codex) {
      await floating(page, '#other', reply);
      assert.equal(await style(page, '#thought', 'color'), 'rgb(170, 170, 170)');
    } else {
      await floating(page, '#reply p', reply);
      assert.equal(await style(page, '#activity', 'backgroundColor'), 'rgb(17, 34, 51)');
    }
    assert.equal(await style(page, 'a', 'color'), 'rgb(0, 255, 255)');
    for (const el of ['code', '#composer']) assert.equal(await style(page, el, 'backgroundColor'), 'rgb(17, 34, 51)');
    await page.emulateMedia({forcedColors:'active'});
    assert.notEqual(await style(page, '#me', 'color'), sent);
    await page.emulateMedia({forcedColors:'none'});
    await page.evaluate(() => document.documentElement.dataset.theme = 'light');
    assert.equal(await style(page, '#me', 'backgroundColor'), 'rgb(17, 34, 51)');
  });
}

test('Discord uses only the current author, including grouped and recycled rows', async t => {
  const page = await browser.newPage({offline: true});
  t.after(() => page.close());
  const image = path => `<img class="avatar_example" src="https://cdn.discordapp.com/${path}/icon.png">`;
  const row = (id, author = '', prefix = '') => `
    <li id="chat-messages-${id}"><div class="cozyMessage_example ${author ? 'groupStart_example' : ''}">
      ${prefix}<div class="contents_example">${author}
        <div class="markup_example messageContent_example" id="message-content-${id}">Text</div>
      </div></div></li>`;
  const html = `<!doctype html><style>
    .markup_example { background:#112233; color:#123456 }
    .mentioned { background:#123456 }
    </style><div id="app-mount"><section class="panels_test"><div class="avatarWrapper_example">
    ${image('avatars/111')}</div></section>
    <ol data-list-id="chat-messages">
      ${row(1, image('guilds/42/users/111/avatars'))}${row(2)}
      ${row(3, image('avatars/222'), '<div class="mentioned">' + image('avatars/111') + '</div>')}
      ${row(4)}${row(5, image('embed/avatars'))}
    </ol><div class="channelTextArea_example">Draft</div></div>`;
  // No requests leave the test. Exercise the extension's own start/stop path.
  await page.route('**/*', route => route.request().isNavigationRequest()
    ? route.fulfill({contentType:'text/html', body:html}) : route.abort());
  await page.goto('https://discord.com/channels/@me');
  await page.evaluate(() => {
    const noop = () => {};
    chrome.runtime = {id:'test', getURL:()=>'about:blank', onMessage:{addListener:noop}, sendMessage:async()=>null};
    let disabled = [], changed;
    chrome.storage = {local:{get:async defaults=>({...defaults, disabled})}, onChanged:{addListener:fn => changed=fn}};
    window.toggleSky = enabled => {
      disabled = enabled ? [] : ['discord.com'];
      changed({}, 'local');
    };
  });
  const scripts = JSON.parse(read('manifest.json')).content_scripts;
  for (const phase of ['document_start','document_end']) {
    for (const entry of scripts.filter(s => s.run_at === phase)) {
      for (const name of entry.css) await page.addStyleTag({content: read(name)});
      for (const name of entry.js) await page.addScriptTag({content: read(name)});
    }
  }
  const msg = n => '#message-content-' + n;
  await page.waitForSelector(msg(1) + '[data-sky-sent]');
  for (const n of [1,2]) await floating(page, msg(n), sent);
  for (const n of [3,4,5]) await floating(page, msg(n), reply);
  assert.equal(await style(page, '.mentioned', 'backgroundColor'), 'rgb(18, 52, 86)');
  assert.equal(await style(page, '.channelTextArea_example', 'backgroundColor'), 'rgb(8, 14, 24)');
  await page.evaluate(() => window.toggleSky(false));
  await page.waitForSelector('html:not([data-night-sky])');
  assert.equal(await page.locator('[data-sky-sent]').count(), 0);
  assert.equal(await style(page, msg(1), 'backgroundColor'), 'rgb(17, 34, 51)');
  await page.evaluate(() => window.toggleSky(true));
  await page.waitForSelector(msg(2) + '[data-sky-sent]');
  await page.locator('#chat-messages-1').evaluate(el => el.after(document.createElement('hr')));
  await page.waitForSelector(msg(2) + ':not([data-sky-sent])');
  await page.locator('section img').evaluate(img => img.src = 'https://cdn.discordapp.com/avatars/222/y.png');
  await page.waitForSelector(msg(4) + '[data-sky-sent]');
  await floating(page, msg(1), reply);
  await floating(page, msg(3), sent);
  await page.locator('#chat-messages-3').evaluate(el => el.remove());
  await page.waitForSelector(msg(4) + ':not([data-sky-sent])');
  await page.locator('ol').evaluate((list, row) => list.insertAdjacentHTML('beforeend', row), row(6, image('avatars/222')));
  await page.waitForSelector(msg(6) + '[data-sky-sent]');
  await page.emulateMedia({forcedColors:'active'});
  await page.waitForSelector('html:not([data-night-sky])');
  assert.equal(await page.locator('[data-sky-sent]').count(), 0);
  await page.emulateMedia({forcedColors:'none'});
  await page.waitForSelector(msg(6) + '[data-sky-sent]');
  await page.locator('section img').evaluate(img => img.src = 'https://cdn.discordapp.com/embed/avatars/0.png');
  await page.waitForSelector(msg(6) + ':not([data-sky-sent])');
  assert.equal(await page.locator('[data-sky-sent]').count(), 0);
});
