# Head-tracked window

A web page that treats your screen as a window. The camera finds your eyes, and the
3D scene is redrawn from exactly where they are, so you can lean and peer around the edges.
It works on phones and desktops, with no build step and no server code.

## Deploy to GitHub Pages

1. Put these files at the root of a GitHub repository and push.
2. In the repository, open **Settings > Pages**, choose **Deploy from a branch**, then your branch and `/ (root)`.
3. Open the `https://` address it gives you. Browsers only allow the camera on `https://` or `localhost`.

## Run locally

    python3 -m http.server 8000

Then open http://localhost:8000. Opening `index.html` directly will not work.

## How it works

- `tracker.js` runs MediaPipe Face Landmarker on the camera feed. Where your eyes are in the
  picture gives direction; how far apart they look gives distance. A One Euro filter removes jitter.
- `main.js` puts the 3D camera at your eye position and skews its view so the edges of the
  picture always line up with the edges of the screen (an "off-axis projection", in `applyEye`).
- `corridor.js` shows the abandoned corridor. It is real 3D geometry whose sunlight was path-traced
  once in Blender and baked into the textures, so phones only have to draw plain images.
  Puddles are a mirrored copy of the room seen through wet patches of floor.
- `worlds.js` shows the gallery scenes that were converted from Blender files. Each is a mesh whose
  textures already contain its materials and light, seen from around one viewpoint.
- `scenes.js` holds the Tokyo and Targets scenes. It lays scenes out in centimetres. `z = 0` is the glass, negative is behind it, positive sticks out.

To add a world, add a line to `gallery` in `main.js`. For a plain `.glb`, load it in `scenes.js` the way
`loadTokyo` does. For a Blender scene, see *Converting a Blender scene* below.

## Filming it

Open the page on a laptop or desktop, turn on the camera and choose **Follow phone**. The webcam then tracks
the back of the phone you are filming with instead of your face, so the picture is right for the phone's lens.
Hold the phone upright and centred, press **Recenter**, and start recording. The controls hide after 4 seconds;
move the mouse to bring them back. It uses MediaPipe's object detector, which can lose a phone that is mostly
covered by a hand, dark against a dark background, or edge-on. The view then holds still until it is found.

## Things to tune

- After editing any `.js` or `.css`, raise the `?v=` number in `index.html` and at the top of `main.js`.
  GitHub Pages lets browsers cache files for 10 minutes, and this stops old and new files mixing.
- `dir` in `main.js`: which way the view swings. 1 is the strict geometry of a real window (the default
  for left/right and up/down). -1 reverses an axis, like a game camera (the default for closer/farther); the Reverse boxes in Calibrate do the same.
- Delay: the filters near the top of `main.js` smooth out jitter, and `Predictor` (`tracker.js`) carries a
  movement forward to make up for the camera's delay. If the view overshoots, lower the 20, 40 and 130 (ms)
  in the animation loop; if it shakes, lower the filters' second number.
- Life size needs two real measurements: how big the screen is and how far away you are. Browsers
  reveal neither exactly, so `guessPxPerCm` (`main.js`) and `FOCAL` (`tracker.js`) are estimates.
  The Calibrate panel corrects both and remembers the result in that browser.
- Add `?delegate=cpu` to the address if tracking misbehaves on a particular phone.

The illusion is strongest with one eye closed, or filmed by a phone held at your face,
because a flat screen can't show each eye a different picture.

## Rebuilding the corridor

`source/` has the Blender (5.2, `pip install bpy`) scripts, run in this order: `get.py` (downloads materials),
`build.py` + `bake.py` (scene and light), `comp.py` (denoise and tone), `geo.py` (geometry).
They are working scripts with paths from the machine they ran on, so expect to adjust those.

## Converting a Blender scene

`source/worlds/` (needs `pip install bpy embreex xatlas scipy pillow`, and `rast.c` built as a
shared library) works on most scenes without changing them. It keeps only surfaces visible from around a
viewpoint, unwraps them, then renders the textures with a custom Cycles camera that fires each texel's
rays from the eye at that point. `run.sh name scene.blend` does everything; `name.json` holds the settings.

## Credits

- Classroom by Christophe Seux, CC0
- Apartment ("Archiviz") by Marek Moravec, bed model by Lech Sokolowski, CC0
- Lone Monk by Carlo Bergonzini / Monorender, CC BY
- Barcelona Pavilion by Hamza Cheggour / eMirage, base model and textures by Claudio Andres, after
  the building by Ludwig Mies van der Rohe; Creative Commons, free for commercial and personal use
- Wanderer by Daniel Bystedt, CC BY-SA. The converted version in `models/wanderer/` is under the same licence.
- The five worlds above come from the [Blender demo files](https://www.blender.org/download/demo-files/), converted as described above.

- Corridor materials and props from [Poly Haven](https://polyhaven.com), CC0
- [Littlest Tokyo](https://www.artstation.com/glenatron) by Glen Fox, CC BY 4.0
- [three.js](https://threejs.org), MIT. [MediaPipe](https://github.com/google-ai-edge/mediapipe), Apache 2.0
- The effect was popularised by Johnny Chung Lee's 2007 Wii Remote head-tracking demo, which the Targets scene nods to.
