const { test } = require('node:test');
const assert = require('node:assert/strict');
const childProcess = require('node:child_process');
const { createWindow, restartAfterUpdate } = require('./local-transparency.cjs');

const update = { APPIMAGE: '/app/T3-Code.AppImage', T3CODE_DESKTOP_LAUNCHER_PATH: '/bin/launcher' };

test('updated app starts once through the launcher after the old process exits', (t) => {
  const run = t.mock.method(childProcess, 'execFileSync', () => {});
  restartAfterUpdate(update.APPIMAGE, update, () => assert.fail('unexpected stock restart'));
  assert.equal(run.mock.callCount(), 1);
  const [command, args] = run.mock.calls[0].arguments;
  assert.equal(command, '/usr/bin/systemd-run');
  assert.ok(args.includes('--service-type=exec'));
  assert.deepEqual(args.slice(-3), [update.T3CODE_DESKTOP_LAUNCHER_PATH, '--after-update', String(process.pid)]);
});

test('the upstream restart survives a changed destination or unavailable launcher', (t) => {
  const run = t.mock.method(childProcess, 'execFileSync', () => { throw new Error('no service'); });
  t.mock.method(console, 'warn', () => {});
  const stock = t.mock.fn();
  restartAfterUpdate('/different.AppImage', update, stock);
  restartAfterUpdate(update.APPIMAGE, { APPIMAGE: update.APPIMAGE }, stock);
  assert.equal(run.mock.callCount(), 0);
  assert.equal(stock.mock.callCount(), 2);
  restartAfterUpdate(update.APPIMAGE, update, stock);
  assert.equal(run.mock.callCount(), 1);
  assert.equal(stock.mock.callCount(), 3);
});

class Window {
  constructor(options) {
    this.options = options;
    this.background = options.backgroundColor;
    this.webContents = { on() {} };
  }
  setBackgroundColor(color) { this.background = color; }
}

test('main window has native background transparency without changing content opacity', () => {
  const options = { [Symbol.for("t3code.localTransparency")]: true, minWidth: 400, minHeight: 360,
    backgroundColor: '#111111', webPreferences: { preload: 'preload.cjs', sandbox: true } };
  const win = createWindow({ BrowserWindow: Window }, options);
  assert.equal(win.options.transparent, true);
  assert.equal(win.options.backgroundColor, '#00000000');
  assert.equal(win.options.opacity, undefined);
  assert.equal(Object.getOwnPropertySymbols(win.options).length, 0);
  assert.equal(win.options.webPreferences.sandbox, true);
  win.setBackgroundColor('#ffffff');
  assert.equal(win.background, '#00000000');
  assert.equal(options.backgroundColor, '#111111');
});

test('other windows retain their original rendering options', () => {
  const options = { width: 400, height: 300, backgroundColor: '#ffffff' };
  const win = createWindow({ BrowserWindow: Window }, options);
  assert.equal(win.options, options);
  win.setBackgroundColor('#112233');
  assert.equal(win.background, '#112233');
});
