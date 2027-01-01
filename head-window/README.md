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
- `scenes.js` holds the Tokyo and Targets scenes. It lays scenes out in centimetres. `z = 0` is the glass, negative is behind it, positive sticks out.

To add a world, load another `.glb` in `scenes.js` the way `loadTokyo` does.

## Things to tune

- After editing any `.js` or `.css`, raise the `?v=` number in `index.html` and at the top of `main.js`.
  GitHub Pages lets browsers cache files for 10 minutes, and this stops old and new files mixing.
- `dir` in `main.js`: which way the view swings. All three axes default to "lean towards what you want to see".
  Set them to 1 (or tick the Reverse boxes in Calibrate) for the strict geometry of a real window.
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

## Credits

- Corridor materials and props from [Poly Haven](https://polyhaven.com), CC0
- [Littlest Tokyo](https://www.artstation.com/glenatron) by Glen Fox, CC BY 4.0
- [three.js](https://threejs.org), MIT. [MediaPipe](https://github.com/google-ai-edge/mediapipe), Apache 2.0
- The effect was popularised by Johnny Chung Lee's 2007 Wii Remote head-tracking demo, which the Targets scene nods to.
