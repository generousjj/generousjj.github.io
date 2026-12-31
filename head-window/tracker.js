// Camera -> where the viewer's eyes are, in centimetres relative to the camera.
const EYE_CORNERS_CM = 8.9;   // average distance between the outer corners of the eyes
const FOCAL = 0.8;            // focal length / long side of the frame, typical of webcams and selfie cameras
const url = p => new URL(p, import.meta.url).href;

async function createLandmarker(delegate) {
  const { FaceLandmarker } = await import('./lib/mediapipe/vision_bundle.mjs');
  return FaceLandmarker.createFromOptions({
    wasmLoaderPath: url('./lib/mediapipe/vision_wasm_internal.js'),
    wasmBinaryPath: url('./lib/mediapipe/vision_wasm_internal.wasm'),
  }, {
    baseOptions: { modelAssetPath: url('./models/face_landmarker.task'), delegate },
    runningMode: 'VIDEO', numFaces: 1,
  });
}

export class HeadTracker {
  constructor(video, onSample) {
    this.video = video;
    this.onSample = onSample;   // called with {tx, ty, z, eyes} or null, once per camera frame
    this.lastTime = -1;
    this.busy = true;
    this.everSeen = false;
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
    let face;
    try {
      face = this.landmarker.detectForVideo(v, now).faceLandmarks[0];
    } catch (e) {
      if (this.delegate === 'GPU') this.useCpu(); else { this.busy = true; console.error(e); }
      return;
    }
    // Some phones accept the GPU path but never find a face. Switch once.
    if (!face && !this.everSeen && this.delegate === 'GPU' && now - this.startedAt > 6000) this.useCpu();
    if (!face) return this.onSample(null, now);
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
    }, now);
  }
}

// One Euro filter: steady when you hold still, quick when you move.
export class OneEuro {
  constructor(minCutoff, beta) { this.min = minCutoff; this.beta = beta; this.reset(); }
  reset() { this.x = null; this.dx = 0; }
  next(x, t) {
    if (this.x === null) { this.x = x; this.t = t; return x; }
    const dt = Math.max((t - this.t) / 1000, 1e-3);
    this.t = t;
    const k = c => 1 / (1 + 1 / (2 * Math.PI * c * dt));
    this.dx += k(1) * ((x - this.x) / dt - this.dx);
    this.x += k(this.min + this.beta * Math.abs(this.dx)) * (x - this.x);
    return this.x;
  }
}
