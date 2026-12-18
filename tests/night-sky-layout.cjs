// Exercise the installed scripts in isolated contexts with two Wayland tiles.
const assert = require('node:assert/strict');
const {readFileSync} = require('node:fs');
const {join} = require('node:path');
const {test} = require('node:test');
const vm = require('node:vm');
const script = name => readFileSync(join(__dirname, '../local/share/brave-night-sky', name), 'utf8');
const noop = () => {};
const event = {addListener: noop};
const left = {discord:false,active:true,x:3,y:33,width:1016,height:1116,screenWidth:2048,screenHeight:1152,scale:1.25};
const right = {...left,discord:true,active:false,x:1029};

test('the worker separates two equal tiles and preserves custom dimming', async () => {
  let tiles = [left, right], installed, shade = 58;
  const worker = {
    fetch: async () => ({json: async () => tiles}),
    chrome: {
      runtime: {getURL: name => name, onInstalled: {addListener: fn => installed = fn}, onMessage: event},
      windows: {get: async () => ({focused: true})},
      storage: {local: {get: async () => ({shade}), set: value => shade = value.shade}},
      tabs: {onZoomChange: event}
    }
  };
  vm.runInNewContext(script('worker.js'),worker);
  assert.equal(await worker.currentTile(1,false),left);
  assert.equal(await worker.currentTile(2,true),right);
  tiles = [left,{...right,discord:false}];
  assert.equal(await worker.currentTile(1,false),left);
  tiles = [];
  assert.equal(await worker.currentTile(1,false),null);
  for (const value of [58,67]) {
    shade = value;
    installed({previousVersion:'1.0.1'});
    await new Promise(setImmediate);
    assert.equal(shade,value === 58 ? 45 : value);
  }
});

test('the wallpaper remains fixed through a move and browser zoom', async () => {
  const vars = new Map(), events = {};
  let tile = left;
  const root = {dataset:{},style:{setProperty: vars.set.bind(vars), getPropertyValue: vars.get.bind(vars)}};
  const ctx = {
    document:{documentElement:root, body:{matches:()=>false}, contentType:'text/html'},
    location:{hostname:'discord.com',pathname:'/channels/@me'},
    matchMedia:()=>({matches:false,addEventListener:noop}), createSkyContrast:noop, watchDiscordMessages:noop,
    chrome:{
      runtime:{id:'fixture', getURL:name=>name, onMessage:event,
        sendMessage:async msg=> msg === 'night-sky-zoom' ? 1 : tile},
      storage:{local:{get:async defaults=>defaults},onChanged:event}
    },
    innerWidth:856, innerHeight:858, devicePixelRatio:1.484375,
    window:{addEventListener:(event,fn)=>events[event]=fn},
    MutationObserver:class { observe() {} }, setTimeout:noop, clearTimeout:noop
  };
  vm.runInNewContext(script('page.js'),ctx);
  await new Promise(setImmediate);
  const pos = () => vars.get('--ns-pos').split(' ').map(parseFloat);
  const start = pos();
  assert.match(vars.get('--ns-space'),/0 0 0 \/ 0\.45/);
  tile = right;
  events.focus();
  await new Promise(setImmediate);
  const moved = pos();
  assert.ok(Math.abs((start[0]-moved[0])*ctx.devicePixelRatio/left.scale - (right.x-left.x)) < .01);
  assert.equal(start[1],moved[1]);
  const radius = parseFloat(vars.get('--ns-radius'));
  ctx.devicePixelRatio *= 2;
  ctx.innerHeight /= 2;
  events.resize();
  await new Promise(setImmediate);
  assert.deepEqual(pos(),moved.map(n=>n/2));
  assert.equal(parseFloat(vars.get('--ns-radius')),radius/2);
});
