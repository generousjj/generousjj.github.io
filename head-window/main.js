import * as THREE from 'three';
import { RoomEnvironment } from './lib/three/environments/RoomEnvironment.js';
import { HeadTracker, OneEuro, Predictor } from './tracker.js?v=16';
import { loadTokyo, targets } from './scenes.js?v=16';
import { loadCorridor } from './corridor.js?v=16';
import { loadWorld } from './worlds.js?v=16';

const $ = id => document.getElementById(id);
const touch = matchMedia('(pointer: coarse)').matches;

const saved = (key, or) => { try { return +localStorage.getItem(key) || or; } catch { return or; } };
const save = (key, v) => { try { localStorage.setItem(key, v); } catch { /* private window */ } };

// Browsers don't report physical size, so guess CSS pixels per centimetre from the kind of
// screen. The Calibrate panel measures it properly with a bank card.
function guessPxPerCm() {
  const short = Math.min(screen.width, screen.height), dpr = devicePixelRatio;
  if (touch) {
    if (short >= 744) return short < 768 ? 64 : 52;            // tablets
    if (/iPhone/.test(navigator.userAgent)) return dpr < 3 ? 64 : short === 375 ? 62 : 60.4;
    return 63;
  }
  if (screen.width >= 1280 && screen.width <= 1800) return 50; // laptops at their usual scaling
  return screen.width >= 2300 ? 43 : 37;                       // desktop monitors
}
let pxPerCm = saved('pxPerCm', guessPxPerCm());
// Which way the view swings. 1: the strict geometry of a real window, where leaning right shows
// more of the left and coming closer shows more of everything. -1: the reverse, like a game camera.
// Closer/farther is reversed by default: coming closer zooms in.
const dir = { x: saved('windowX', 1), y: saved('windowY', 1), z: saved('depthDir', -1) };
let distanceFix = saved('distanceFix', 1);  // corrects for this camera's lens and your eye spacing
const REST_Z = touch ? 32 : 60;            // assumed viewing distance until the camera measures it

const renderer = new THREE.WebGLRenderer({ canvas: $('view'), antialias: true, powerPreference: 'high-performance' });
renderer.shadowMap.enabled = true;
renderer.toneMapping = THREE.ACESFilmicToneMapping;
const scene = new THREE.Scene();
scene.background = new THREE.Color('#141815');
scene.environment = new THREE.PMREMGenerator(renderer).fromScene(new RoomEnvironment(), 0.04).texture;
scene.environmentIntensity = 0.6;
const camera = new THREE.PerspectiveCamera();

/* ---- The window -------------------------------------------------------------
   An ordinary 3D camera sits at a fixed spot with a symmetric field of view. Here
   the camera is placed at the viewer's real eye position, always facing straight at
   the screen, and its view pyramid is skewed so that its edges pass exactly through
   the edges of the screen. That skew is what makes the glass seem to stay put.   */
let W = 1, H = 1;                          // screen size, cm
const eye = new THREE.Vector3(0, 0, REST_Z), goal = eye.clone();

function applyEye() {
  const near = eye.z * (lifeSize() ? 0.55 : info().pages ? 0.97 : 0.1), k = near / eye.z;
  camera.position.copy(eye);
  camera.projectionMatrix.makePerspective(
    (-W / 2 - eye.x) * k, (W / 2 - eye.x) * k, (H / 2 - eye.y) * k, (-H / 2 - eye.y) * k, near, info().pages ? 60000 : eye.z + 4000);
  camera.projectionMatrixInverse.copy(camera.projectionMatrix).invert();
}

/* ---- Scenes ---- */
const CC0 = ['CC0', 'https://creativecommons.org/publicdomain/zero/1.0/'], BY = ['CC BY 4.0', 'https://creativecommons.org/licenses/by/4.0/'];
const DEMOS = 'https://www.blender.org/download/demo-files/';
const gallery = [                          // pages: number of baked textures, for scenes converted from Blender
  { id: 'corridor', name: 'Corridor', by: 'made for this page from Poly Haven scans', from: 'https://polyhaven.com', licence: CC0, life: true },
  { id: 'apartment', name: 'Apartment', by: 'Marek Moravec, bed by Lech Sokolowski', from: DEMOS, licence: CC0, pages: 2 },
  { id: 'classroom', name: 'Classroom', by: 'Christophe Seux', from: DEMOS, licence: CC0, pages: 2 },
  { id: 'barcelona', name: 'Barcelona Pavilion', by: 'Hamza Cheggour / eMirage, model by Claudio Andres', from: DEMOS, licence: ['Creative Commons', 'https://www.blender.org/download/demo-files/'], pages: 2 },
  { id: 'monk', name: 'Lone Monk', by: 'Carlo Bergonzini / Monorender', from: DEMOS, licence: BY, pages: 4 },
  { id: 'wanderer', name: 'Wanderer', by: 'Daniel Bystedt', from: 'https://www.artstation.com/artist/dbystedt', licence: ['CC BY-SA 4.0', 'https://creativecommons.org/licenses/by-sa/4.0/'], pages: 2, scale: .2, tilt: 8.5, turn: 4 },
  { id: 'tokyo', name: 'Littlest Tokyo', by: 'Glen Fox', from: 'https://www.artstation.com/glenatron', licence: BY },
  { id: 'targets', name: 'Targets', by: 'after Johnny Lee’s 2007 demo' },
];
const info = () => gallery.find(w => w.id === current);
const scenes = { targets: targets() };
const loaders = {                          // big scenes load the first time they are shown
  corridor: () => loadCorridor(touch ? 0.75 : 1, p => { if (current === 'corridor') $('load').value = p; }),
  tokyo: loadTokyo,
};
for (const w of gallery) if (w.pages) loaders[w.id] = () => loadWorld(`./models/${w.id}/`, w, touch ? 0.75 : 1, p => { if (current === w.id) $('load').value = p; });
let current = 'corridor', built = null, life = true, lifeChosen = false;
const canLife = () => !!(info().life || info().pages);
const lifeSize = () => life && canLife();
function show(name) {
  current = name;
  if (!lifeChosen) life = !(touch && info().pages);   // through a phone-sized hole you would see very little
  document.querySelectorAll('[data-scene]').forEach(o => o.setAttribute('aria-current', o.dataset.scene === name));
  credit();
  $('load').value = 0;
  recenter(true);
  rebuild();
  refreshBar();
  $('load').hidden = !!scenes[name];
  if (scenes[name] || !loaders[name]) return;
  const load = loaders[name], loading = load();
  delete loaders[name];
  loading.then(s => { scenes[name] = s; if (current === name) { rebuild(); $('load').hidden = true; } })
    .catch(e => { console.error(e); loaders[name] = load; if (current === name) show('targets'); say('That scene could not be loaded.'); });
}
function rebuild() {
  if (built) {
    scene.remove(built);
    built.traverse(o => {                  // free what build() made; the Tokyo model itself is reused
      if (o.isDirectionalLight) o.dispose();
      if (o.isMesh && !o.userData.keep) { o.geometry.dispose(); o.material.map?.dispose(); o.material.dispose(); }
    });
    built = null;
  }
  if (scenes[current]) scene.add(built = scenes[current].build(W, H, renderer.domElement.height, life, mode === 'camera' ? rest : REST_Z));
}
// Who made the scene on show, with its licence
function credit() {
  const w = info(), c = $('credit'), a = (text, href) => Object.assign(document.createElement('a'), { textContent: text, href, target: '_blank', rel: 'noopener' });
  c.replaceChildren(w.from ? a(w.name, w.from) : w.name, ` by ${w.by}`.replace('by made', 'made').replace('by after', 'after'));
  if (w.licence) c.append(', ', a(...w.licence));
}
function resize() {
  const w = innerWidth, h = innerHeight, turned = (W > H) !== (w > h);
  W = w / pxPerCm; H = h / pxPerCm;
  renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
  renderer.setSize(w, h, false);
  rebuild();
  if (turned) recenter(trueEye);
}

/* ---- Where the eye is ---- */
let mode = 'idle';                         // idle (slow drift) | camera | manual
let trueEye = true;                         // life size: trust the camera's position until Recenter is pressed
let gain = 1, rest = REST_Z, neutral = null, warmup = [], lastSeen = 0, distance = REST_Z;
const fx = new OneEuro(1.5, 30, 3), fy = new OneEuro(1.5, 30, 3), fz = new OneEuro(.6, .1, 2);
const ahead = { x: new Predictor(3, 12, 5), y: new Predictor(3, 12, 5), z: new Predictor(6, 20, 4) };   // cm per second
let settle = 0;                            // until then, glide: tracking was just lost, found or reset
let following = 'face';                     // or 'phone', when a phone is filming the screen
function setFilters() {                     // a phone's outline is jumpier than a pair of eyes
  const p = following === 'phone';
  fx.min = fy.min = p ? .9 : 1.5; fx.beta = fy.beta = p ? 15 : 30;
  fz.min = p ? .35 : .6; fz.beta = p ? .05 : .1;
  ahead.x.slow = ahead.y.slow = p ? 6 : 3; ahead.x.fast = ahead.y.fast = p ? 20 : 12;
  ahead.z.slow = p ? 12 : 6; ahead.z.fast = p ? 40 : 20;
  fx.reset(); fy.reset(); fz.reset();
}

// Where the camera sits left or right of the middle of the screen, in cm.
function cameraX() {
  if (!touch || H > W) return 0;
  return (screen.orientation?.angle === 270 ? 1 : -1) * W / 2;   // a phone on its side
}
function recenter(absolute) {
  neutral = null; warmup = [];
  glide();
  trueEye = absolute === true;
  if (mode !== 'idle') goal.set(0, 0, mode === 'camera' ? depth() : REST_Z);
}
function glide() {
  settle = performance.now() + 500;
  for (const a in ahead) ahead[a].reset();
}
// The eye's depth. Reversed, it mirrors around the distance you started from, where scale is exact.
const depth = () => dir.z > 0 ? distance : THREE.MathUtils.clamp(rest * rest / distance, 12, 200);
function setGoal(x, y, z) {
  const g = lifeSize() ? 1 : gain;          // exaggeration would break the scale
  goal.set(THREE.MathUtils.clamp(x * g, -5 * W, 5 * W), THREE.MathUtils.clamp(y * g, -5 * H, 5 * H), z);
}

const tracker = new HeadTracker($('video'), (s, now, seen) => {   // seen: when the camera took the picture
  drawDots(s);
  if (!s && following === 'phone') {         // hold the view: a jump would ruin the take
    if (now - lastSeen > 2500) say('Can’t see the phone. Show its back to this camera.');
    return;
  }
  if (!s) {
    if (now - lastSeen > 1200) { say('Looking for your face'); goal.set(0, 0, depth()); glide(); }
    return;
  }
  if (now - lastSeen > 1200) { fx.reset(); fy.reset(); fz.reset(); glide(); }
  lastSeen = now;
  say('');
  const tx = fx.next(s.tx, seen), ty = fy.next(s.ty, seen);
  distance = THREE.MathUtils.clamp(fz.next(s.z, seen) * distanceFix, 12, 200);
  if ($('calibrate').open) $('cm').textContent = Math.round(distance);
  // Camera tilt and placement vary, so wherever you first hold still counts as straight on.
  if (!neutral) {
    warmup.push([s.tx, s.ty]);
    if (warmup.length < 12) return;
    rest = distance;
    neutral = [0, 1].map(i => warmup.reduce((a, p) => a + p[i], 0) / warmup.length);
  }
  // Life size trusts the camera for left and right. Height stays relative: phones and laptops lean back.
  // A phone's lens is off to one side of it, so there the starting point has to be the reference.
  if (lifeSize() && trueEye && following === 'face') setGoal(dir.x * (cameraX() + tx * distance), dir.y * (ty - neutral[1]) * distance, depth());
  else setGoal(dir.x * (tx - neutral[0]) * distance, dir.y * (ty - neutral[1]) * distance, depth());
  for (const a in ahead) ahead[a].push(goal[a], seen);
});

function drawDots(s) {
  const c = $('dots'), x = c.getContext('2d');
  c.width = 208; c.height = 208 * $('video').videoHeight / $('video').videoWidth || 156;
  if (!s) return;
  x.fillStyle = '#d9ff66';
  if (s.box) {
    const b = s.box;
    x.strokeStyle = '#d9ff66'; x.lineWidth = 5;
    x.strokeRect((b.x - b.w / 2) * c.width, (b.y - b.h / 2) * c.height, b.w * c.width, b.h * c.height);
    return;
  }
  for (const p of s.eyes) { x.beginPath(); x.arc(p.x * c.width, p.y * c.height, 7, 0, 7); x.fill(); }
}

let grab = null;
$('view').addEventListener('pointerdown', e => {
  if (mode === 'camera') { grab = { x: e.clientX, y: e.clientY }; $('view').setPointerCapture(e.pointerId); return; }
  if (mode !== 'manual') return;
  grab = { x: e.clientX, y: e.clientY, gx: goal.x / gain, gy: goal.y / gain };
  $('view').setPointerCapture(e.pointerId);
});
for (const t of ['pointerup', 'pointercancel']) $('view').addEventListener(t, () => { grab = null; });
addEventListener('pointermove', e => {
  if (mode === 'camera' && grab) {
    walk((grab.x - e.clientX) * .004, (grab.y - e.clientY) * .012);
    grab.x = e.clientX; grab.y = e.clientY;
  }
  if (mode !== 'manual') return;
  const reach = REST_Z * 0.8;
  if (e.pointerType === 'mouse') {
    setGoal(dir.x * (e.clientX / innerWidth - .5) * reach, dir.y * (.5 - e.clientY / innerHeight) * reach, REST_Z);
  } else if (grab) {
    const s = reach / Math.min(innerWidth, innerHeight);
    setGoal(grab.gx + (e.clientX - grab.x) * s, grab.gy - (e.clientY - grab.y) * s, REST_Z);
  }
});

/* ---- Interface ---- */
function say(text) { if ($('status').textContent !== text) $('status').textContent = text; $('status').hidden = !text; }
function enter(m) {
  mode = m;
  $('intro').hidden = true;
  $('bar').hidden = $('toggle').hidden = false;
  $('cam').hidden = $('showcam').hidden = $('track').hidden = m !== 'camera';
  $('full').hidden = !document.documentElement.requestFullscreen;   // not on iPhone
  recenter(true);
  refreshBar();
  autoHide();
}
$('start').onclick = async () => {
  $('start').disabled = true;
  $('cam').hidden = false;                 // iOS needs the video visible to play it
  say('Starting camera and face tracking (first load is about 7 MB)');
  try {
    await tracker.start();
    lastSeen = performance.now();
    say('');
    enter('camera');
    keepAwake();
  } catch (e) {
    console.error(e);
    $('cam').hidden = true;
    say(e.name === 'NotAllowedError' ? 'Camera access was blocked. Allow it in your browser’s site settings, or use mouse or touch.'
      : e.name === 'NotFoundError' ? 'No camera found. You can use mouse or touch instead.'
      : `Could not start tracking. ${e.message || ''}`);
  }
  $('start').disabled = false;
};
$('manual').onclick = () => { if (!$('start').disabled) { say(''); enter('manual'); } };
$('center').onclick = () => recenter();

/* ---- Filming mode: follow the phone that is recording this screen ---- */
let quiet;
function hush() {                            // nothing but the scene in the shot
  clearTimeout(quiet);
  document.body.classList.remove('clean');
  if (following === 'phone' && mode === 'camera') quiet = setTimeout(() => {
    if ($('calibrate').open || $('gallery').open) return hush();
    if (!$('bar').hidden) $('toggle').click();
    document.body.classList.add('clean');
  }, 4000);
}
for (const t of ['pointermove', 'pointerdown', 'keydown']) addEventListener(t, hush);
for (const b of document.querySelectorAll('[data-track]')) b.onclick = async () => {
  const want = b.dataset.track;
  if (want === following) return;
  say(want === 'phone' ? 'Loading phone tracking (up to 12 MB)' : '');
  document.querySelectorAll('[data-track]').forEach(o => { o.disabled = true; });
  try {
    await tracker.follow(want);
    following = want;
    setFilters(); recenter(true);
    lastSeen = performance.now();
    say('');
    document.querySelectorAll('[data-track]').forEach(o => o.setAttribute('aria-pressed', o === b));
    hush();
  } catch (e) { console.error(e); say('Phone tracking could not be loaded.'); }
  document.querySelectorAll('[data-track]').forEach(o => { o.disabled = false; });
};
function refreshBar() {
  $('size').hidden = !canLife();
  $('gainbox').hidden = lifeSize();
  document.querySelectorAll('[data-life]').forEach(b => b.setAttribute('aria-pressed', (b.dataset.life === '1') === life));
}
for (const b of document.querySelectorAll('[data-life]')) b.onclick = () => {
  life = b.dataset.life === '1'; lifeChosen = true;
  recenter(true); rebuild(); refreshBar();
};

/* ---- Calibrate: real screen size from a bank card, real distance from a tape measure ---- */
function drawCard() {
  $('card').style.width = 5.398 * pxPerCm + 'px';
}
$('tune').onclick = () => {
  clearTimeout(idleTimer);
  $('px').value = pxPerCm; drawCard();
  $('distbox').hidden = mode !== 'camera';
  $('fix').value = distanceFix;
  $('calibrate').showModal();
};
$('px').oninput = e => { pxPerCm = +e.target.value; drawCard(); };
for (const [id, axis, key] of [['flipx', 'x', 'windowX'], ['flipy', 'y', 'windowY'], ['flipz', 'z', 'depthDir']]) {
  $(id).checked = dir[axis] < 0;
  $(id).onchange = e => { dir[axis] = e.target.checked ? -1 : 1; save(key, dir[axis]); };
}
$('fix').oninput = e => { distanceFix = +e.target.value; };
$('calibrate').onclose = () => { save('pxPerCm', pxPerCm); save('distanceFix', distanceFix); resize(); autoHide(); };

/* ---- Walk down the corridor (life size) ---- */
const walk = (dx, dz) => { if (lifeSize()) scenes[current]?.walk(dx, dz); };
$('view').addEventListener('wheel', e => { e.preventDefault(); walk(0, -e.deltaY * 0.003); }, { passive: false });
addEventListener('keydown', e => {
  if ($('calibrate').open || $('gallery').open || e.target.matches?.('input')) return;
  const s = { ArrowUp: [0, .4], ArrowDown: [0, -.4], ArrowLeft: [-.15, 0], ArrowRight: [.15, 0] }[e.key];
  if (s) { e.preventDefault(); walk(...s); }
});
$('gain').oninput = e => { gain = +e.target.value; };
$('showcam').onclick = () => $('showcam').setAttribute('aria-pressed', !$('cam').classList.toggle('off'));
$('full').onclick = () => document.fullscreenElement ? document.exitFullscreen() : document.documentElement.requestFullscreen().catch(() => {});
$('toggle').onclick = () => {
  const open = $('bar').hidden;
  clearTimeout(idleTimer);
  $('bar').hidden = !open;
  $('cam').classList.toggle('off', !open || $('showcam').getAttribute('aria-pressed') !== 'true');
  $('toggle').setAttribute('aria-expanded', open);
  $('toggle').setAttribute('aria-label', open ? 'Hide controls' : 'Show controls');
};
/* ---- Gallery of worlds ---- */
for (const w of gallery) {
  const b = document.createElement('button'), i = new Image(), n = document.createElement('b'), s = document.createElement('span');
  b.type = 'button'; b.dataset.scene = w.id;
  i.alt = ''; i.loading = 'lazy'; i.width = 320; i.height = 200; i.src = `./models/thumbs/${w.id}.webp`;
  n.textContent = w.name; s.textContent = w.licence ? `${w.by} · ${w.licence[0]}` : w.by;
  b.append(i, n, s);
  b.onclick = () => { $('gallery').close(); show(w.id); };
  $('worlds').append(b);
}
$('pick').onclick = () => { clearTimeout(idleTimer); $('gallery').showModal(); };
$('gallery').onclose = () => autoHide();
$('gallery').onclick = e => { if (e.target === $('gallery')) $('gallery').close(); };
// Get the controls out of the way once you are looking around.
let idleTimer;
function autoHide() {
  clearTimeout(idleTimer);
  idleTimer = setTimeout(() => { if (!$('bar').hidden && !$('bar').contains(document.activeElement)) $('toggle').click(); }, 6000);
}
$('bar').addEventListener('pointerdown', () => setTimeout(() => { document.activeElement?.blur(); autoHide(); }, 400));
const keepAwake = () => navigator.wakeLock?.request('screen').catch(() => {});
document.addEventListener('visibilitychange', () => {
  if (!document.hidden && mode === 'camera') { $('video').play().catch(() => {}); keepAwake(); }
});

/* ---- Loop ---- */
let last = performance.now();
const still = matchMedia('(prefers-reduced-motion: reduce)').matches;
const aim = eye.clone();
// A slow frame is a late frame: give up some sharpness when the device can't keep up.
let frames = 0, spent = 0;
function keepUp(dt) {
  if (dt >= .1 || !$('load').hidden) { frames = spent = 0; return; }
  spent += dt;
  if (++frames < 50) return;
  const ratio = renderer.getPixelRatio();
  if (spent / frames > 1 / 45 && ratio > 1) renderer.setPixelRatio(Math.max(1, ratio * .8));
  frames = spent = 0;
}
renderer.setAnimationLoop(() => {
  const now = performance.now(), dt = Math.min((now - last) / 1000, 0.1);
  last = now;
  if (mode === 'camera') tracker.poll(now);
  else if (mode === 'idle' && !still) goal.set(Math.sin(now / 1700) * REST_Z * .28, Math.sin(now / 2600) * REST_Z * .1, REST_Z);
  aim.copy(goal);
  if (mode === 'camera') for (const a in ahead) aim[a] = ahead[a].at(now + 8, a === 'z' ? 40 : 20, 130) ?? goal[a];
  aim.z = Math.max(12, aim.z);
  eye.lerp(aim, 1 - Math.exp(-dt * (now < settle ? 10 : 60)));  // fills in between camera frames
  keepUp(dt);
  scenes[current]?.update(dt, mode === 'camera' ? rest : REST_Z);
  applyEye();
  renderer.render(scene, camera);
});

addEventListener('resize', resize);
resize();
show(current);

window.headWindow = { renderer, eye, goal, tracker, get mode() { return mode; } };   // handy in the console
