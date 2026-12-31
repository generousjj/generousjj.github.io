// Scenes are laid out in centimetres. The screen is the plane z = 0; negative z is
// behind the glass, positive z comes out towards the viewer.
import * as THREE from 'three';
import { GLTFLoader } from './lib/three/loaders/GLTFLoader.js';
import { DRACOLoader } from './lib/three/loaders/DRACOLoader.js';

function room(W, H, D, material) {
  const g = new THREE.Group();
  const wall = (w, h, pos, rot) => {
    const m = new THREE.Mesh(new THREE.PlaneGeometry(w, h), material(w, h));
    m.position.set(...pos); m.rotation.set(...rot); m.receiveShadow = true;
    g.add(m);
  };
  const q = Math.PI / 2;
  wall(W, H, [0, 0, -D], [0, 0, 0]);
  wall(W, D, [0, -H / 2, -D / 2], [-q, 0, 0]);
  wall(W, D, [0, H / 2, -D / 2], [q, 0, 0]);
  wall(D, H, [-W / 2, 0, -D / 2], [0, q, 0]);
  wall(D, H, [W / 2, 0, -D / 2], [0, -q, 0]);
  return g;
}

function sun(W, H, D) {
  const s = Math.max(W, H, D), g = new THREE.Group();
  const l = new THREE.DirectionalLight('#fff0dc', 2.6);
  l.position.set(-0.35 * s, 0.9 * s, 0.9 * s);
  l.target.position.set(0, -H * 0.2, -D / 2);
  l.castShadow = true;
  l.shadow.mapSize.set(1024, 1024);
  Object.assign(l.shadow.camera, { left: -s, right: s, top: s, bottom: -s, near: 0.1, far: 4 * s });
  l.shadow.normalBias = s * 0.004;
  l.shadow.radius = 5;
  g.add(l, l.target);
  return g;
}

export async function loadTokyo() {
  const draco = new DRACOLoader().setDecoderPath('./lib/three/draco/');
  const gltf = await new GLTFLoader().setDRACOLoader(draco).loadAsync('./models/LittlestTokyo.glb');
  draco.dispose();
  const model = gltf.scene;
  model.traverse(o => { if (o.isMesh) o.castShadow = o.receiveShadow = o.userData.keep = true; });
  const box = new THREE.Box3().setFromObject(model);
  const size = box.getSize(new THREE.Vector3());
  model.position.sub(box.getCenter(new THREE.Vector3()));   // centre on the origin
  const holder = new THREE.Group().add(model);
  const mixer = new THREE.AnimationMixer(model);
  mixer.clipAction(gltf.animations[0]).play();

  return {
    update: dt => mixer.update(dt),
    build(W, H) {
      const g = new THREE.Group();
      const k = Math.min(W * 1.0 / size.x, H * 0.86 / size.y);
      const w = size.x * k, h = size.y * k, d = size.z * k, D = d * 1.2;
      holder.scale.setScalar(k);
      // On tall screens a plinth lifts the model towards the middle.
      const lift = Math.max(0, (H - h) * 0.42);
      holder.position.set(0, -H / 2 + lift + h / 2, -D * 0.5);
      g.add(holder);
      if (lift > 0.01 * H) {
        const p = new THREE.Mesh(new THREE.BoxGeometry(w * 0.8, lift, d * 0.8),
          new THREE.MeshStandardMaterial({ color: '#a8394a', roughness: 0.9 }));
        p.position.set(0, -H / 2 + lift / 2, -D * 0.5);
        p.castShadow = p.receiveShadow = true;
        g.add(p);
      }
      g.add(room(W, H, D, () => new THREE.MeshStandardMaterial({ color: '#ee8a72', roughness: 1 })), sun(W, H, D));
      return g;
    },
  };
}

function gridMaterial(cell) {
  const c = document.createElement('canvas');
  c.width = c.height = 128;
  const x = c.getContext('2d');
  x.fillStyle = '#12304f'; x.fillRect(0, 0, 128, 128);
  x.strokeStyle = '#8fd6ff'; x.lineWidth = 5; x.strokeRect(0, 0, 128, 128);
  return (w, h) => {
    const t = new THREE.CanvasTexture(c);
    t.colorSpace = THREE.SRGBColorSpace;
    t.wrapS = t.wrapT = THREE.RepeatWrapping;
    t.repeat.set(Math.max(1, Math.round(w / cell)), Math.max(1, Math.round(h / cell)));
    t.anisotropy = 8;
    return new THREE.MeshStandardMaterial({ map: t, roughness: 1 });
  };
}

// The classic head-tracking test card: targets on rods at different depths, some in front of the glass.
export function targets() {
  // x, y as a fraction of the half window; z as a fraction of the short side; radius likewise
  const spots = [[-.55, .5, -1.5, .13], [.5, .62, -1.1, .12], [.1, .12, -.75, .13], [-.5, -.3, -.35, .11],
    [.55, -.15, -.1, .1], [-.12, -.55, .3, .09], [.2, .42, .55, .07], [.62, -.65, -1.3, .14]];
  return {
    update() {},
    build(W, H) {
      const g = new THREE.Group(), S = Math.min(W, H), D = S * 2;
      g.add(room(W, H, D, gridMaterial(S / 5)), sun(W, H, D));
      const face = r => new THREE.CylinderGeometry(r, r, S * 0.012, 48).rotateX(Math.PI / 2);
      const red = new THREE.MeshStandardMaterial({ color: '#c40d22', roughness: 0.6 });
      const white = new THREE.MeshStandardMaterial({ color: '#ffffff', roughness: 0.6 });
      for (const [x, y, z, r] of spots) {
        const t = new THREE.Group();
        [1, .75, .5, .25].forEach((s, i) => {
          const m = new THREE.Mesh(face(r * S * s), i % 2 ? white : red);
          m.position.z = i * S * 0.006; m.castShadow = true;
          t.add(m);
        });
        const len = z * S + D;
        const rod = new THREE.Mesh(new THREE.CylinderGeometry(S * .006, S * .006, len, 8).rotateX(Math.PI / 2), white);
        rod.position.z = -len / 2; rod.castShadow = true;
        t.add(rod);
        t.position.set(x * W / 2, y * H / 2, z * S);
        g.add(t);
      }
      return g;
    },
  };
}
