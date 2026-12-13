// Optional renderer smoke test. Only local markup is loaded.
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const {chromium} = require("playwright");

(async () => {
  const home = fs.mkdtempSync(path.join(require("node:os").tmpdir(), "codex-test-"));
  let browser;
  try {
    browser = await chromium.launch({
      headless: true,
      executablePath:"/usr/lib/chromium/chromium",
      chromiumSandbox: true,
      env: {HOME:home, TMPDIR:home, PATH:process.env.PATH}
    });
    const page = await browser.newPage({offline:true, colorScheme:"dark"});
    const theme = fs.readFileSync(path.join(__dirname,"dark.css"),"utf8").replace(
      "PRIMARY_SPACE_JPEG",
      "data:image/jpeg;base64," + fs.readFileSync(path.join(__dirname,"primary-space1.jpg")).toString("base64")
    );
    await page.setContent(`<!doctype html>
      <html data-codex-window-type="electron" data-codex-window-chrome="application-menu"
        data-theme="dark" class="electron-opaque">
      <style>
        body, [data-app-shell-frame], [data-app-shell-surface-backing] { background:black; }
        .sidebar-foreground { --color-text:rgba(255,255,255,.5); color:var(--color-text) }
        main { color:var(--app-color-text-foreground); background-color:black }
        .workspace::before { content:""; background-color:black }
        [data-app-shell-main-pane] { background-color:black }
        button { color:var(--app-color-text-button-secondary) }
        small { color:var(--app-color-text-foreground-tertiary) }
        [data-thread-find-target] { --color-codex-description:rgba(255,255,255,.7) }
        .description { color:var(--color-codex-description) }
        [role=menu] { background:#10151e }
        ${theme}
      </style>
      <div data-app-shell-frame data-app-shell-page-surface="true">
        <aside class="sidebar-foreground">Projects</aside>
        <div data-app-shell-surface-backing></div>
        <main data-app-shell-main-surface="default">
          <div class="workspace"><div data-app-shell-main-pane>Thread <small>Metadata</small></div></div>
          <section data-thread-find-target="conversation"><span class="description">Transcript label</span></section>
          <input placeholder="Ask anything"><span class="composer-placeholder" style="opacity:.5">Ask</span><button>Send</button><video></video>
          <div role="menu">Tools</div>
        </main>
      </div>
      </html>`);
    const check = (selector, property, pseudo = null) => page.locator(selector).evaluate(
      (element, [key,pseudo]) => getComputedStyle(element,pseudo)[key],
      [property, pseudo]
    );
    assert((await check("body", "backgroundImage")).includes("data:image/jpeg;base64,"));
    assert.equal(await check("[data-app-shell-frame]", "backgroundImage"), "none");
    assert.match(await check("[data-app-shell-frame]", "backdropFilter"), /^blur\(4\.2px\)/);
    await page.setViewportSize({width:650, height:720});
    assert.match(await check("[data-app-shell-frame]", "backdropFilter"), /^blur\(4\.2px\)/);
    assert.equal(await check("[data-app-shell-surface-backing]","backgroundColor"), "rgba(0, 0, 0, 0)");
    assert.equal(await check(".workspace","backgroundColor","::before"), "rgba(0, 0, 0, 0)");
    assert.equal(await check("[data-app-shell-main-pane]","backgroundColor"), "rgba(0, 0, 0, 0)");
    assert.equal(await check("main","backgroundColor"), "rgba(0, 0, 0, 0)");
    assert.equal(await check("[role=menu]","backgroundColor"), "rgb(16, 21, 30)");
    for (const selector of ["html","body","[data-app-shell-frame]","main","small","aside","button","video"]) {
      assert.equal(await check(selector,"opacity"),"1");
      assert.match(await check(selector,"color"),/^rgb\(/);
    }
    assert.equal(await check("main","color"),"rgb(255, 255, 255)");
    assert.equal(await check("aside","color"),"rgb(240, 242, 247)");
    assert.equal(await check(".description","color"),"rgb(185, 192, 207)");
    assert.equal(await check("small","color"),"rgb(185, 192, 207)");
    assert.equal(await check("input","color","::placeholder"),"rgb(199, 208, 223)");
    assert.equal(await check(".composer-placeholder","opacity"),"1");
    assert.equal(await check(".composer-placeholder","color"),"rgb(199, 208, 223)");
    await page.emulateMedia({forcedColors:"active"});
    assert.equal(await check("body","backgroundImage"),"none");
    await page.emulateMedia({forcedColors:"none"});
    await page.evaluate(() => document.documentElement.dataset.theme = "light");
    assert.equal(await check("body","backgroundImage"),"none");
    console.log("PASS Linux dark, opaque text and media, menu, forced colors, light");
  } finally {
    if (browser) await browser.close();
    fs.rmSync(home,{recursive:true,force:true});
  }
})().catch(e=>{console.error(e);process.exitCode=1});
