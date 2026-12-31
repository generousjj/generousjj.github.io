// The abandoned corridor: real 3D geometry whose lighting was path-traced once and baked
// into its textures, so it costs a phone almost nothing to draw. Units here are metres;
// the group is scaled so the opening of the corridor exactly fills the screen.
import * as THREE from 'three';
import { GLTFLoader } from './lib/three/loaders/GLTFLoader.js';
import { DRACOLoader } from './lib/three/loaders/DRACOLoader.js';

const DIR = './models/corridor/';
const PARTS = ['wallL', 'wallR', 'floor', 'ceil', 'trim', 'pipes', 'debris', 'props', 'rooms'];
const WINDOWS = [[2.7, 4.7], [7, 9], [11.4, 13.4]];
const VIEW = 5;                       // the composition is designed to be seen from 5 m back

async function texture(name, scale, srgb = true) {
  const blob = await (await fetch(DIR + name + '.webp')).blob();
  let img = await createImageBitmap(blob, { imageOrientation: 'flipY' });
  if (scale < 1) {
    const small = await createImageBitmap(img, { resizeWidth: Math.round(img.width * scale), resizeHeight: Math.round(img.height * scale), resizeQuality: 'high' });
    img.close(); img = small;
  }
  const t = new THREE.Texture(img);
  t.flipY = false;
  t.colorSpace = srgb ? THREE.SRGBColorSpace : THREE.NoColorSpace;
  t.anisotropy = 8;
  t.needsUpdate = true;
  return t;
}

// Baked textures go soft when you stand close, so blend in fine scanned plaster grain by position.
let grain;
function addGrain(m, amount) {
  const prev = m.onBeforeCompile;
  m.onBeforeCompile = s => {
    prev?.call(m, s);
    s.uniforms.grain = { value: grain };
    s.vertexShader = s.vertexShader.replace('#include <common>', '#include <common>\nvarying vec3 vG;')
      .replace('#include <project_vertex>', '#include <project_vertex>\nvG=position;');
    s.fragmentShader = s.fragmentShader.replace('#include <common>', '#include <common>\nvarying vec3 vG;uniform sampler2D grain;')
      .replace('#include <alphamap_fragment>', `#include <alphamap_fragment>
        vec3 gn=abs(cross(dFdx(vG),dFdy(vG)));
        vec2 gp=gn.x>gn.y&&gn.x>gn.z?vG.zy:gn.y>gn.z?vG.xz:vG.xy;
        float gr=(texture2D(grain,gp*1.9).r-.5)+(texture2D(grain,gp.yx*.73+.37).r-.5)*.7;
        diffuseColor.rgb*=1.+gr*${amount.toFixed(2)};`);
  };
  m.customProgramCacheKey = () => 'grain' + amount + (prev ? 'wet' : '');
  return m;
}

// Puddles: the floor turns see-through where it is wet, and a mirrored copy of the room lies beneath.
function floorMaterial(map, mask) {
  const m = new THREE.MeshBasicMaterial({ map, toneMapped: false, transparent: true });
  m.onBeforeCompile = s => {
    s.uniforms.wet = { value: mask };
    s.vertexShader = s.vertexShader.replace('#include <common>', '#include <common>\nvarying vec3 vW;')
      .replace('#include <project_vertex>', '#include <project_vertex>\nvW=(modelMatrix*vec4(transformed,1.)).xyz;');
    s.fragmentShader = s.fragmentShader.replace('#include <common>', '#include <common>\nvarying vec3 vW;uniform sampler2D wet;')
      .replace('#include <map_fragment>', `#include <map_fragment>
        float c=abs(normalize(cameraPosition-vW).y);
        diffuseColor.a=1.-texture2D(wet,vMapUv).r*clamp(.12+1.1*pow(1.-c,3.),0.,.85);`);
  };
  return m;
}

function shafts() {
  const pos = [], uv = [], dir = new THREE.Vector3(-0.80, -0.62, -0.42).normalize().multiplyScalar(2.9);
  for (const [a, b] of WINDOWS) for (let i = 0; i < 9; i++) {
    const z = -(a + (b - a) * (i + 0.5) / 9), p = [[2.0, 0.95], [2.0, 2.35]].map(([x, y]) => new THREE.Vector3(x, y, z));
    const q = p.map(v => v.clone().add(dir));
    for (const [v, u, w] of [[p[0], 0, 0], [q[0], 1, 0], [q[1], 1, 1], [p[0], 0, 0], [q[1], 1, 1], [p[1], 0, 1]]) { pos.push(v.x, v.y, v.z); uv.push(u, w); }
  }
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
  g.setAttribute('uv', new THREE.Float32BufferAttribute(uv, 2));
  return new THREE.Mesh(g, new THREE.ShaderMaterial({
    transparent: true, depthWrite: false, side: THREE.DoubleSide, blending: THREE.AdditiveBlending,
    vertexShader: 'varying vec2 v;void main(){v=uv;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}',
    fragmentShader: `varying vec2 v;void main(){float e=smoothstep(0.,.25,v.y)*smoothstep(1.,.75,v.y);
      gl_FragColor=vec4(vec3(1.,.93,.8)*e*pow(1.-v.x,1.4)*.028,1.);}`,
  }));
}

function dust(count) {
  const p = new Float32Array(count * 3), s = new Float32Array(count);
  for (let i = 0; i < count; i++) {
    p.set([(Math.random() - .5) * 3.8, Math.random() * 2.7, 0.9 - Math.random() ** 1.4 * 14], i * 3);
    s[i] = 0.3 + Math.random();
  }
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.BufferAttribute(p, 3));
  g.setAttribute('s', new THREE.BufferAttribute(s, 1));
  const m = new THREE.ShaderMaterial({
    transparent: true, depthWrite: false, blending: THREE.AdditiveBlending,
    uniforms: { t: { value: 0 }, px: { value: 1 } },
    vertexShader: `attribute float s;uniform float t,px;varying float a;void main(){
      vec3 p=position+vec3(sin(t*.21*s+position.z*3.),sin(t*.13*s+position.x*5.)*.6,cos(t*.17*s+position.y*4.))*.16;
      vec4 q=modelViewMatrix*vec4(p,1.);gl_Position=projectionMatrix*q;
      float d=px*projectionMatrix[1][1]*.0042*s/gl_Position.w;gl_PointSize=max(d,1.5);
      a=min(1.,d/1.5)*(.35+.3*sin(t*.6*s+position.x*9.));}`,
    fragmentShader: `varying float a;void main(){float r=length(gl_PointCoord-.5)*2.;
      gl_FragColor=vec4(vec3(1.,.95,.86)*a*smoothstep(1.,.1,r),1.);}`,
  });
  const o = new THREE.Points(g, m);
  o.frustumCulled = false;
  return o;
}

function title() {
  const c = document.createElement('canvas'), x = c.getContext('2d');
  const font = '800 300px "Helvetica Neue",Helvetica,Inter,Arial,sans-serif';
  x.font = font;
  const w = x.measureText('LEAN IN').width - 6 * 12;
  c.width = Math.ceil(w) + 24; c.height = 250;
  x.font = font; x.fillStyle = '#fff'; x.textBaseline = 'alphabetic';
  let at = 6;                         // tight, poster-like spacing
  for (const ch of 'LEAN IN') { x.fillText(ch, at, 233); at += x.measureText(ch).width - 12; }
  const t = new THREE.CanvasTexture(c);
  t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 8;
  const m = new THREE.Mesh(new THREE.PlaneGeometry(1, c.height / c.width).translate(.5, c.height / c.width / 2, 0),
    new THREE.MeshBasicMaterial({ map: t, transparent: true, alphaTest: .02, toneMapped: false }));
  m.renderOrder = 3;
  return m;
}

export async function loadCorridor(scale, onProgress) {
  let done = 0;
  const tick = p => p.then(v => { onProgress(++done / (PARTS.length + 3)); return v; });
  const draco = new DRACOLoader().setDecoderPath('./lib/three/draco/');
  const [gltf, wet, fine, ...maps] = await Promise.all([
    tick(new GLTFLoader().setDRACOLoader(draco).loadAsync(DIR + 'corridor.glb')),
    tick(texture('puddles', 1, false)), tick(texture('detail', 1, false)), ...PARTS.map(n => tick(texture(n, scale)))]);
  draco.dispose();
  fine.wrapS = fine.wrapT = THREE.RepeatWrapping;
  grain = fine;

  const room = new THREE.Group(), mirror = new THREE.Group();
  PARTS.forEach((n, i) => {
    let src; gltf.scene.traverse(o => { if (o.isMesh && (o.name === n || o.parent?.name === n)) src = o; });
    const mat = n === 'floor' ? floorMaterial(maps[i], wet)
      : new THREE.MeshBasicMaterial({ map: maps[i], toneMapped: false, side: THREE.DoubleSide });
    src.updateWorldMatrix(true, false);
    src.geometry.applyMatrix4(src.matrixWorld);   // the exporter may store a scale here
    const mesh = new THREE.Mesh(src.geometry, n === 'props' ? mat : addGrain(mat, n === 'pipes' ? .5 : .9));
    room.add(mesh);
    if (n === 'floor') mesh.renderOrder = 1;
    else if (n !== 'debris') mirror.add(mesh.clone());
  });
  // Overexposed daylight outside the windows
  const sky = new THREE.MeshBasicMaterial({ color: '#f4f9fb', toneMapped: false, side: THREE.DoubleSide });
  const pane = (w, h, x, y, z, ry) => { const p = new THREE.Mesh(new THREE.PlaneGeometry(w, h), sky); p.position.set(x, y, z); p.rotation.y = ry; return p; };
  for (const g of [room, mirror]) g.add(pane(17, 4, 2.75, 1.6, -8, Math.PI / 2), pane(4, 4, 0, 1.6, -22.5, 0), pane(2.4, 4, -3.75, 1.6, -7.7, 0));
  mirror.scale.y = -1;
  const beams = shafts(), motes = dust(320), word = title();
  beams.renderOrder = motes.renderOrder = 2;
  room.add(mirror, beams, motes, word);
  room.traverse(o => { o.userData.keep = true; });

  const g = new THREE.Group().add(room);
  let k = 1, stretch = 1, time = 0, life = false, height = 1.3;
  const at = { x: 0, z: 0 }, to = { x: 0, z: 0 };   // where the window stands, metres
  return {
    build(W, H, px, lifeSize, eyeCm) {
      life = lifeSize;
      motes.material.uniforms.px.value = px;
      if (life) {
        // One metre is one metre. The screen is a hole of exactly its own size, at standing height.
        k = 0.01;
        height = 1.4;
        const far = 2.6, see = (eyeCm + far * 100) / eyeCm * k;   // how much of the room shows at that depth
        const w = W * see, h = H * see, size = Math.min(w * (w < h ? .8 : .5), 2.2);
        word.scale.setScalar(size);
        word.position.set(w < h ? -size / 2 : -w * .44, height - h * (w < h ? .3 : .36), -far);
        return g;
      }
      // Cover: fill the screen from inside a 3.92 x 2.75 m opening
      k = Math.min(3.92 / W, 2.75 / H);                      // metres per centimetre of screen
      const w = W * k, h = H * k, cy = Math.min(1.375, Math.max(h / 2 + 0.02, 1.3));
      room.position.set(0, -cy / k, 0);
      const tall = w < 2, size = Math.min(w * (tall ? .84 : .46), 1.9);
      word.scale.setScalar(size);
      word.position.set(tall ? -size / 2 : -w / 2 + w * .05, tall ? cy + h * .2 : cy - h / 2 + h * .17, -.25);
      return g;
    },
    // rest = the viewer's usual distance in cm. Depth is stretched so that it looks like VIEW metres.
    update(dt, rest) {
      motes.material.uniforms.t.value = (time += dt);
      if (life) {
        const f = 1 - Math.exp(-dt * 7);
        at.x += (to.x - at.x) * f; at.z += (to.z - at.z) * f;
        stretch = 1;
        room.scale.setScalar(1 / k);
        room.position.set(-at.x / k, -height / k, at.z / k);
        return;
      }
      const want = rest * k / VIEW;
      stretch += (want - stretch) * (1 - Math.exp(-dt * 3));
      room.scale.set(1 / k, 1 / k, stretch / k);
    },
    walk(dx, dz) {
      to.x = THREE.MathUtils.clamp(to.x + dx, -1.3, 1.3);
      to.z = THREE.MathUtils.clamp(to.z + dz, 0, 15);
    },
  };
}
