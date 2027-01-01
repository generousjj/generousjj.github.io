// Camera -> where the viewer's eyes are, in centimetres relative to the camera.
const EYE_CORNERS_CM = 8.9;   // average distance between the outer corners of the eyes
const FOCAL = 0.8;            // focal length / long side of the frame, typical of webcams and selfie cameras
const PHONE_CM = 14.9;          // long side of a typical phone
const url = p => new URL(p, import.meta.url).href;

const wasm = {
  wasmLoaderPath: url('./lib/mediapipe/vision_wasm_internal.js'),
  wasmBinaryPath: url('./lib/mediapipe/vision_wasm_internal.wasm'),
};
// Finds the back of a phone. A remote control is the detector's usual second guess for one.
async function createPhoneFinder(delegate) {
  const { ObjectDetector } = await import('./lib/mediapipe/vision_bundle.mjs');
  return ObjectDetector.createFromOptions(wasm, {
    baseOptions: { modelAssetPath: url(delegate === 'GPU' ? './models/phone_gpu.tflite' : './models/phone_cpu.tflite'), delegate },
    runningMode: 'VIDEO', scoreThreshold: 0.2, maxResults: 5, categoryAllowlist: ['cell phone', 'remote'],
  });
}
async function createLandmarker(delegate) {
  const { FaceLandmarker } = await import('./lib/mediapipe/vision_bundle.mjs');
  return FaceLandmarker.createFromOptions(wasm, {
    baseOptions: { modelAssetPath: url('./models/face_landmarker.task'), delegate },
    runningMode: 'VIDEO', numFaces: 1,
  });
}

export class HeadTracker {
  constructor(video, onSample) {
    this.video = video;
    this.onSample = onSample;   // called with {tx, ty, z, eyes or box} or null, once per camera frame
    this.lastTime = -1;
    this.busy = true;
    this.everSeen = false;
    this.target = 'face';       // or 'phone'
  }

  async start() {
    if (!navigator.mediaDevices?.getUserMedia) {
      throw new Error('This browser only allows the camera on https:// or localhost pages.');
    }
    // Load the model while the permission prompt is open.
    const wanted = new URLSearchParams(location.search).get('delegate') === 'cpu' ? 'CPU' : 'GPU';
    this.delegate = wanted;
    const model = createLandmarker(wanted).catch(e => {
      if (wanted === 'CPU') throw e;
      this.delegate = 'CPU';
      return createLandmarker('CPU');
    });
    model.catch(() => {});      // reported by the await below, not as an unhandled rejection
    const stream = await navigator.mediaDevices.getUserMedia({
      audio: false,
      video: { facingMode: 'user', width: { ideal: 640 }, height: { ideal: 480 }, frameRate: { ideal: 60 } },
    });
    this.video.srcObject = stream;
    try {
      await this.video.play();
      this.landmarker = await model;
    } catch (e) {
      stream.getTracks().forEach(t => t.stop());
      throw e;
    }
    this.startedAt = performance.now();
    this.busy = false;
    if (this.video.requestVideoFrameCallback) {
      const note = (now, m) => { this.taken = m.captureTime; this.video.requestVideoFrameCallback(note); };
      this.video.requestVideoFrameCallback(note);
    }
  }

  // Follow a phone instead of a face, for filming the screen with it.
  async follow(target) {
    if (target === 'phone' && !this.phones) {
      this.phoneDelegate = this.delegate;
      this.phones = await createPhoneFinder(this.phoneDelegate).catch(e => {
        if (this.phoneDelegate === 'CPU') throw e;
        return createPhoneFinder(this.phoneDelegate = 'CPU');
      });
    }
    this.target = target;
    this.box = null;
    this.phoneSince = performance.now();
  }

  async phonesOnCpu() {
    this.busy = true;
    this.phoneDelegate = 'CPU';
    try {
      const next = await createPhoneFinder('CPU');
      this.phones.close();
      this.phones = next;
    } catch (e) { console.error('Phone tracking stopped', e); }
    this.busy = false;
  }

  pollPhone(v, now) {
    const w = v.videoWidth, h = v.videoHeight, f = FOCAL * Math.max(w, h);
    // A small phone is easier to find in an enlarged part of the picture: around the last
    // place it was seen or, while it is lost, the middle of every other frame.
    const size = this.box ? Math.min(1, Math.max(.5, 3.2 * Math.max(this.box.w, this.box.h))) : (this.look = !this.look) ? .5 : 1;
    const ox = Math.min(1 - size, Math.max(0, (this.box?.x ?? .5) - size / 2)), oy = Math.min(1 - size, Math.max(0, (this.box?.y ?? .5) - size / 2));
    let image = v;
    if (size < 1) {
      image = this.canvas ??= document.createElement('canvas');
      if (image.width !== w || image.height !== h) { image.width = w; image.height = h; }
      image.getContext('2d').drawImage(v, ox * w, oy * h, size * w, size * h, 0, 0, w, h);
    }
    let found;
    try {
      found = this.phones.detectForVideo(image, now).detections;
    } catch (e) {
      if (this.phoneDelegate === 'GPU') this.phonesOnCpu(); else { this.busy = true; console.error(e); }
      return;
    }
    // Prefer a confident box close to where the phone was a moment ago.
    let best = null, top = 0;
    for (const d of found) {
      const { originX: x, originY: y, width: bw, height: bh } = d.boundingBox;
      const b = { x: ox + size * (x + bw / 2) / w, y: oy + size * (y + bh / 2) / h, w: size * bw / w, h: size * bh / h };
      const near = this.box ? Math.exp(-6 * Math.hypot(b.x - this.box.x, b.y - this.box.y)) : 0.5;
      const score = d.categories[0].score * (0.4 + near);
      if (score > top) { top = score; best = b; }
    }
    if (!best) {
      if (now - this.phoneSince > 1500) this.box = null;      // lost: look everywhere again
      if (!this.phoneSeen && this.phoneDelegate === 'GPU' && now - this.phoneSince > 15000) this.phonesOnCpu();
      return this.onSample(null, now, this.seen);
    }
    this.phoneSeen = true;
    this.phoneSince = now;
    // A phone half out of the picture looks small, so its distance can't be trusted.
    const cut = best.x - best.w / 2 < .01 || best.x + best.w / 2 > .99 || best.y - best.h / 2 < .01 || best.y + best.h / 2 > .99;
    if (!cut || !this.phoneZ) this.phoneZ = PHONE_CM * f / Math.max(best.w * w, best.h * h);
    this.box = best;
    this.onSample({ tx: -(best.x - 0.5) * w / f, ty: -(best.y - 0.5) * h / f, z: this.phoneZ, box: best }, now, this.seen);
  }

  async useCpu() {
    this.busy = true;
    this.delegate = 'CPU';
    try {
      const next = await createLandmarker('CPU');
      this.landmarker.close();
      this.landmarker = next;
      this.busy = false;
    } catch (e) { console.error('Face tracking stopped', e); }
  }

  // Call every animation frame; does work only when the camera has a new image.
  poll(now) {
    const v = this.video;
    if (this.busy || v.readyState < 2 || v.currentTime === this.lastTime) return;
    this.lastTime = v.currentTime;
    const age = now - this.taken;             // not every browser says when a picture was taken
    this.seen = now - (age >= 0 && age < 250 ? age : 50);
    if (this.target === 'phone') return this.pollPhone(v, now);
    let face;
    try {
      face = this.landmarker.detectForVideo(v, now).faceLandmarks[0];
    } catch (e) {
      if (this.delegate === 'GPU') this.useCpu(); else { this.busy = true; console.error(e); }
      return;
    }
    // Some phones accept the GPU path but never find a face. Switch once.
    if (!face && !this.everSeen && this.delegate === 'GPU' && now - this.startedAt > 6000) this.useCpu();
    if (!face) return this.onSample(null, now, this.seen);
    this.everSeen = true;

    const w = v.videoWidth, h = v.videoHeight, f = FOCAL * Math.max(w, h);
    // Include landmark depth, so turning your head does not read as moving away.
    const a = face[33], b = face[263];
    const span = Math.hypot((a.x - b.x) * w, (a.y - b.y) * h, (a.z - b.z) * w);
    const l = face[468], r = face[473];      // iris centres
    this.onSample({
      tx: -((l.x + r.x) / 2 - 0.5) * w / f,  // tangent of the angle; camera sees a mirrored you
      ty: -((l.y + r.y) / 2 - 0.5) * h / f,
      z: EYE_CORNERS_CM * f / span,
      eyes: [l, r],
    }, now, this.seen);
  }
}

// One Euro filter: steady when you hold still, quick when you move.
export class OneEuro {
  constructor(minCutoff, beta, speedCutoff = 1) { this.min = minCutoff; this.beta = beta; this.speed = speedCutoff; this.reset(); }
  reset() { this.x = null; this.dx = 0; }
  next(x, t) {
    if (this.x === null) { this.x = x; this.t = t; return x; }
    const dt = Math.max((t - this.t) / 1000, 1e-3);
    this.t = t;
    const k = c => 1 / (1 + 1 / (2 * Math.PI * c * dt));
    this.dx += k(this.speed) * ((x - this.x) / dt - this.dx);
    this.x += k(this.min + this.beta * Math.abs(this.dx)) * (x - this.x);
    return this.x;
  }
}

// A camera picture is already old when it arrives, and smoothing adds more delay. This carries a steady
// movement forward to the moment the frame will be seen. Slow drift is left alone, so noise is not amplified.
export class Predictor {
  constructor(slow, fast, cutoff = 4) { this.slow = slow; this.fast = fast; this.cutoff = cutoff; this.reset(); }
  reset(x = null) { this.x = x; this.v = 0; this.t = null; }
  push(x, t) {
    if (this.t !== null && t > this.t) {
      const dt = (t - this.t) / 1000;
      if (dt > .25) this.v = 0;
      else this.v += (1 - Math.exp(-2 * Math.PI * this.cutoff * dt)) * ((x - this.x) / dt - this.v);
    }
    this.x = x; this.t = t;
  }
  at(t, extra, longest) {
    if (this.t === null) return this.x;
    const k = Math.min(1, Math.max(0, (Math.abs(this.v) - this.slow) / (this.fast - this.slow)));
    return this.x + this.v * k * k * (3 - 2 * k) * Math.min(longest, Math.max(0, t - this.t + extra)) / 1000;
  }
}
