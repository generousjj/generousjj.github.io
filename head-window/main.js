import * as THREE from 'three';
import { RoomEnvironment } from './lib/three/environments/RoomEnvironment.js';
import { HeadTracker, OneEuro } from './tracker.js?v=7';
import { loadTokyo, targets } from './scenes.js?v=7';
import { loadCorridor } from './corridor.js?v=7';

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
// Which way the view swings. -1: lean right to see more of the right, rise to see more above,
// come closer to zoom in.
// 1: the strict geometry of a real window, where leaning right shows more of the left
// and coming closer shows more of everything.
const dir = { x: saved('dirX', -1), y: saved('dirY', -1), z: saved('dirZ', -1) };
let distanceFix = saved('distanceFix', 1);  // corrects for this camera's lens and your eye spacing
const REST_Z = touch ? 32 : 60;            // assumed viewing distance until the camera measures it

const renderer = new THREE.WebGLRenderer({ canvas: $('view'), antialias: true });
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
  const near = eye.z * (lifeSize() ? 0.55 : 0.1), k = near / eye.z;
  camera.position.copy(eye);
  camera.projectionMatrix.makePerspective(
    (-W / 2 - eye.x) * k, (W / 2 - eye.x) * k, (H / 2 - eye.y) * k, (-H / 2 - eye.y) * k, near, eye.z + 4000);
  camera.projectionMatrixInverse.copy(camera.projectionMatrix).invert();
}

/* ---- Scenes ---- */
const scenes = { targets: targets() };
const loaders = {                          // big scenes load the first time they are shown
  corridor: () => loadCorridor(touch ? 0.75 : 1, p => { $('load').value = p; }),
  tokyo: loadTokyo,
};
let current = 'corridor', built = null, life = true;
const lifeSize = () => life && current === 'corridor';
function show(name) {
  current = name;
  document.querySelectorAll('[data-scene]').forEach(o => o.setAttribute('aria-pressed', o.dataset.scene === name));
  recenter(true);
  rebuild();
  refreshBar();
  $('load').hidden = !!scenes[name];
  if (scenes[name] || !loaders[name]) return;
  const loading = loaders[name]();
  delete loaders[name];
  loading.then(s => { scenes[name] = s; if (current === name) { rebuild(); $('load').hidden = true; } })
    .catch(e => { console.error(e); if (current === name) show('targets'); say('That scene could not be loaded.'); });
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
  $('credit').hidden = current !== 'tokyo';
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
const fx = new OneEuro(1.2, 6), fy = new OneEuro(1.2, 6), fz = new OneEuro(0.6, 0.02);

// Where the camera sits left or right of the middle of the screen, in cm.
function cameraX() {
  if (!touch || H > W) return 0;
  return (screen.orientation?.angle === 270 ? 1 : -1) * W / 2;   // a phone on its side
}
function recenter(absolute) {
  neutral = null; warmup = [];
  trueEye = absolute === true;
  if (mode !== 'idle') goal.set(0, 0, mode === 'camera' ? depth() : REST_Z);
}
// The eye's depth. Reversed, it mirrors around the distance you started from, where scale is exact.
const depth = () => dir.z > 0 ? distance : THREE.MathUtils.clamp(rest * rest / distance, 12, 200);
function setGoal(x, y, z) {
  const g = lifeSize() ? 1 : gain;          // exaggeration would break the scale
  goal.set(THREE.MathUtils.clamp(x * g, -5 * W, 5 * W), THREE.MathUtils.clamp(y * g, -5 * H, 5 * H), z);
}

const tracker = new HeadTracker($('video'), (s, now) => {
  drawDots(s);
  if (!s) {
    if (now - lastSeen > 1200) { say('Looking for your face'); goal.set(0, 0, depth()); }
    return;
  }
  if (now - lastSeen > 1200) { fx.reset(); fy.reset(); fz.reset(); }
  lastSeen = now;
  say('');
  const tx = fx.next(s.tx, now), ty = fy.next(s.ty, now);
  distance = THREE.MathUtils.clamp(fz.next(s.z, now) * distanceFix, 12, 200);
  if ($('calibrate').open) $('cm').textContent = Math.round(distance);
  // Camera tilt and placement vary, so wherever you first hold still counts as straight on.
  if (!neutral) {
    warmup.push([s.tx, s.ty]);
    if (warmup.length < 12) return;
    rest = distance;
    neutral = [0, 1].map(i => warmup.reduce((a, p) => a + p[i], 0) / warmup.length);
  }
  // Life size trusts the camera for left and right. Height stays relative: phones and laptops lean back.
  if (lifeSize() && trueEye) return setGoal(dir.x * (cameraX() + tx * distance), dir.y * (ty - neutral[1]) * distance, depth());
  setGoal(dir.x * (tx - neutral[0]) * distance, dir.y * (ty - neutral[1]) * distance, depth());
});

function drawDots(s) {
  const c = $('dots'), x = c.getContext('2d');
  c.width = 208; c.height = 208 * $('video').videoHeight / $('video').videoWidth || 156;
  if (!s) return;
  x.fillStyle = '#d9ff66';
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
  $('cam').hidden = $('showcam').hidden = m !== 'camera';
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
function refreshBar() {
  $('size').hidden = current !== 'corridor';
  $('gainbox').hidden = lifeSize();
  document.querySelectorAll('[data-life]').forEach(b => b.setAttribute('aria-pressed', (b.dataset.life === '1') === life));
}
for (const b of document.querySelectorAll('[data-life]')) b.onclick = () => {
  life = b.dataset.life === '1';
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
for (const [id, axis, key] of [['flipx', 'x', 'dirX'], ['flipy', 'y', 'dirY'], ['flipz', 'z', 'dirZ']]) {
  $(id).checked = dir[axis] > 0;
  $(id).onchange = e => { dir[axis] = e.target.checked ? 1 : -1; save(key, dir[axis]); };
}
$('fix').oninput = e => { distanceFix = +e.target.value; };
$('calibrate').onclose = () => { save('pxPerCm', pxPerCm); save('distanceFix', distanceFix); resize(); autoHide(); };

/* ---- Walk down the corridor (life size) ---- */
const walk = (dx, dz) => { if (lifeSize()) scenes.corridor?.walk(dx, dz); };
$('view').addEventListener('wheel', e => { e.preventDefault(); walk(0, -e.deltaY * 0.003); }, { passive: false });
addEventListener('keydown', e => {
  if ($('calibrate').open || e.target.matches?.('input')) return;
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
for (const b of document.querySelectorAll('[data-scene]')) b.onclick = () => {
  show(b.dataset.scene);
};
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
renderer.setAnimationLoop(() => {
  const now = performance.now(), dt = Math.min((now - last) / 1000, 0.1);
  last = now;
  if (mode === 'camera') tracker.poll(now);
  else if (mode === 'idle' && !still) goal.set(Math.sin(now / 1700) * REST_Z * .28, Math.sin(now / 2600) * REST_Z * .1, REST_Z);
  eye.lerp(goal, 1 - Math.exp(-dt * 22));  // fills in between camera frames
  scenes[current]?.update(dt, mode === 'camera' ? rest : REST_Z);
  applyEye();
  renderer.render(scene, camera);
});

addEventListener('resize', resize);
resize();
show(current);

window.headWindow = { eye, goal, tracker, get mode() { return mode; } };   // handy in the console
