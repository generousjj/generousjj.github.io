// The gallery: scenes other people made and shared under open licences. Each Blender scene was
// reduced to the surfaces visible from around one viewpoint, with its own materials and lighting
// path-traced into textures (see source/worlds). Units are metres; the origin is the viewpoint.
import * as THREE from 'three';
import { GLTFLoader } from './lib/three/loaders/GLTFLoader.js';
import { DRACOLoader } from './lib/three/loaders/DRACOLoader.js';

const OPENING = 1.5, WIDE = .9, TALL = .65;   // 'fit view': the screen becomes an opening this far ahead, half this wide and high

// scale: real metres per scene unit. tilt, turn: degrees up and to the right that the window faces.
export async function loadWorld(dir, { pages, scale: size = 1, tilt = 0, turn = 0 }, scale, onProgress) {
  let done = 0;
  const tick = p => p.then(v => { onProgress(++done / (pages + 1)); return v; });
  const texture = async i => {
    const r = await fetch(`${dir}${i}.webp`);
    if (!r.ok) throw new Error(`${dir}${i}.webp: ${r.status}`);
    let img = await createImageBitmap(await r.blob());
    if (scale < 1) {
      const small = await createImageBitmap(img, { resizeWidth: img.width * scale, resizeHeight: img.height * scale, resizeQuality: 'high' });
      img.close(); img = small;
    }
    const t = new THREE.Texture(img);
    t.flipY = false; t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 8; t.needsUpdate = true;
    return t;
  };
  const draco = new DRACOLoader().setDecoderPath('./lib/three/draco/');
  const [gltf, ...maps] = await Promise.all([
    tick(new GLTFLoader().setDRACOLoader(draco).loadAsync(dir + 'scene.glb')),
    ...Array.from({ length: pages }, (_, i) => tick(texture(i)))]);
  draco.dispose();
  const room = new THREE.Group();
  room.rotation.set(-tilt * Math.PI / 180, turn * Math.PI / 180, 0);
  gltf.scene.updateMatrixWorld(true);
  gltf.scene.traverse(o => {
    if (!o.isMesh) return;
    const page = +(/^p(\d+)/.exec(o.name) || /^p(\d+)/.exec(o.parent.name))[1];
    o.geometry.applyMatrix4(o.matrixWorld);
    const m = new THREE.Mesh(o.geometry, new THREE.MeshBasicMaterial({ map: maps[page], toneMapped: false, side: THREE.DoubleSide }));
    m.frustumCulled = false; m.userData.keep = true;
    room.add(m);
  });
  const g = new THREE.Group().add(room);
  const at = { x: 0, z: 0 }, to = { x: 0, z: 0 };
  let life = false, k = 100;                    // k: centimetres of screen space per metre of scene
  return {
    build(W, H, px, lifeSize) {
      life = lifeSize;
      k = life ? 100 : Math.max(W / (2 * WIDE), H / (2 * TALL));
      room.scale.setScalar(k * size);
      return g;
    },
    update(dt, rest) {
      const f = 1 - Math.exp(-dt * 7);
      at.x += (to.x - at.x) * f; at.z += (to.z - at.z) * f;
      // Life size: your eye starts where the artist's camera stood. Fit: the screen hangs just ahead of it.
      if (life) room.position.set(-at.x * k, 0, rest + at.z * k);
      else room.position.set(0, 0, OPENING * k);
    },
    walk(dx, dz) {
      to.x = THREE.MathUtils.clamp(to.x + dx, -.5, .5);
      to.z = THREE.MathUtils.clamp(to.z + dz, -.2, .6);
    },
  };
}
