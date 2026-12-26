# Low3D: the Sofa Box game engine

`low3d.js` is the engine the box's own page games are built on. It has two ways to draw, for two kinds of game:

- **3D** (`GL`, with a 2D fallback, `Flat`), for open worlds. Tidewing (`tidewing/`), a racer over the sea, is
  drawn this way: light baked into the world's colours, a painted sky, mirror images in the water, everything
  written on the screen drawn in the canvas (see [What costs a Pi 3 time](#what-costs-a-pi-3-time)). Kharrow
  (`wyrd/`), an action-RPG seen from above, is drawn this way too: floors of land with height in chunks, and bodies
  baked a pose at a time, the delver built once and moved between them (see [Bodies, a pose at a
  time](#bodies-a-pose-at-a-time)). Halogen (`halogen/`), street racing through an open city, is drawn this way as
  well: a district made a square at a time, its roads laid on the land (see [Streets](#streets)).
- **Drawn by the processor** (`Ray`), for worlds on a grid: rooms, corridors, doors and floors at any height. It
  looks the same on every box, GPU or not, and the GPU only adds a glow. Ironmaw (`ironmaw/`), an old-style
  shooter, is drawn this way.

It's one file: offline, no libraries, no build step. A game is one page that loads `../pad.js` and then
`../low3d.js`, and adds its own content and rules.

For games in pixels (side-on or from above: platformers, brawlers, tactics, racers seen from the sky) there's a
second file on top of it, **Low2D** (`low2d.js`): see [Low2D: the 2D engine](#low2d-the-2d-engine). Cinder Knight
(`cinder-knight/`), Neon Brawler (`neon-brawler/`), Micro Drifters (`micro-drifters/`), Shadow Heist (`shadow-heist/`), Rune Tactics (`rune-tactics/`), Void Drifter (`void-drifter/`) and Cosmic Cascade (`cosmic-cascade/`) are built on it, and the
box's other small page games move onto it as each is made better.

The engine grows with each game. When a game needs something another game could use, the general part goes
here and the game keeps only what is its own. The maker (`maker/`) is the first page of a game maker on these engines: see
[The maker](#the-maker).

## What it promises every game

- **60 frames a second on a Raspberry Pi 3 (1 GB), a fuller look on a Pi 4 or 5.** At its first start on a box, the
  engine looks at the browser's GPU (`probe()`), runs a ~2 s test (`bench()`) and picks 3D or 2D and a quality rung
  (`plan()`). The result is kept per box and browser. While the game plays, the `Governor` keeps the frame rate
  steady: a rung down when frames run late (a smaller picture: pixels are given up before frames), straight to a
  30 fps rung when the game's own work fills the frame, a rung up when there's been room for a while (never back to
  one that ran late). A Pi keeps to its own kind's rungs whatever the test says: the light look for a Pi 3, the
  full one from a Pi 4.
- **A 2D fallback.** With no WebGL, or a software one (SwiftShader, llvmpipe), the same world is drawn by `Flat`:
  a mode-7 ground from a picture of the world seen from above, a sky with far hills, and sprites `bake()`d once
  from the game's own meshes. It plays the same; it just looks flatter.
- **The controller first.** `Input` reads pad.js (buttons by their place: A/✕ at the bottom) and the keyboard. The
  box also turns controller presses into keys; `Input` drops those echoes, so nothing happens twice. A remote's or
  the phone's keys still come through. Back on the game's top screen is left to the box (it leaves the game);
  Home is always the box's. Every controller is a player of its own, for games with more than one (see Several
  players).
- **Cheap to draw.** WebGL 1 and nothing more (a Pi 3 has no WebGL 2), drawn at the screen's size divided by a whole
  number and shown crisp: every pixel of the picture a square of the screen's. Flat-shaded meshes are built in code;
  a world's still things are merged into chunks with their light baked in. Nothing new is made while a game plays:
  matrices, particles, trails and dynamic meshes are made once and reused, and the frame's own code makes no
  garbage (see [No garbage](#no-garbage)).

## Which way to draw

- Use 3D for big open spaces, for things seen from far off, and for a sea, sky and hills. It's sharp where there's
  a GPU, and the 2D sea where there isn't.
- Use `Ray` for indoor places on a grid, where it's all walls, steps and doors (shooters, dungeon crawlers, mazes,
  tower defence on a grid). A Pi 3 draws it at 320×180 whether or not Chromium gives it the GPU, and every pixel is
  under the game's control.

## What costs a Pi 3 time

A Pi 3's GPU (VC4: OpenGL ES 2.0, so WebGL 1; it sorts triangles into tiles, then draws tile by tile) is not what
makes a page game slow there. Measured with `tools/games-bench.mjs` (below), Tidewing as Sofa Box OS 1.1.60 gave it
to a Pi 3 filled 1.1 screens of a 320×180 picture a frame: 4 megapixels a second at 60, where the browser itself has
to put 124 a second on a 1080p TV just to show the canvas. What cost the time, in the order it mattered:

1. **Anything the page lays over the canvas.** The race's numbers were page elements over the canvas: a layer the
   size of the screen (and the little map), laid over the game by the browser at the TV's full size every frame:
   2.1 megapixels a frame, where the game's own picture was 0.06 (the box's own reports say "drawing" is 82 to 95%
   of a slow moment on this Pi; a menu over the title was another such layer). Now everything written on a
   game is drawn in its canvas (`UI`, one draw call), a menu's blocks are each a small layer of their own with no
   panel behind them, the picture is dimmed behind a menu in the canvas (a 360-line quad, not a 1080-line one), and
   a menu that covers the picture stops the game drawing at all (`draw()` returns false; the governor doesn't judge
   those frames, or it would climb the ladder under a menu and find the top too much when play goes on).
2. **A 30 fps rung.** The Pi 3's rungs were 30 fps by design. Every rung but the lowest two now holds 60; what's
   given up first is pixels (360 lines, 270, 216), then frames at a good picture.
3. **Garbage.** 0.5 to 1.2 MB of script memory a second in a race (1.9 with two players), so the collector stopped
   the game 30 to 67 times a minute (2 to 6 ms each on a fast Mac; several times that on a Pi 3: the stutters). Now
   0.14 to 0.32 MB a second and 7 to 22 times a minute. See [No garbage](#no-garbage).
4. **The first use of a shader in the middle of a game** (a spray of dots, a weather effect): a pause while it's
   made. `GL.warm([...])` makes a game's programs while it loads; a program is asked one question about how it
   went, not three (each waits for the GPU's answer).
5. **Vertices.** A VC4 works on each vertex twice (to sort it into tiles, then to draw it). A still world's light is
   worked out once as it's built and kept in its colours (`Mesh.light`), so its shader only moves and fogs; high
   ground behind its cliffs is big triangles (`Land.inner`, `Land.mesh`'s `coarse`), and nothing is built under
   the water (`under`).

Before and after, Tidewing's Stormwall race (rain, a swell, cliffs: its heaviest water), 1.1.60 as it gave a Pi 3
(rung 1) against this engine as it gives one (rung 4). Measured on a Mac (Apple A18 Pro, Chrome 157 headless, its
own GPU) standing in for a Pi 3; none of it is a Pi's, and the GPU's own time isn't in it at all:

| | 1.1.60 | now |
|---|---|---|
| picture | 320×180, smoothed up | 640×360, each pixel 3 × 3 of the TV's |
| frames a second | 30 (by design) | 60 |
| between frames, ms: median / 95th / 99th / worst | 33.3 / 33.4 / 33.5 / 33.5 | 16.7 / 16.7 / 16.8 / 33.3 |
| the game's work a frame at ×20, ms: median / 95th / 99th | 6.1 / 16.2 / 24.2 | 4 / 8 / 14 |
| page layers over the picture, megapixels a frame | 2.14 | 0 |
| garbage, KB a second · collector pauses a minute | 1238 · 45 | 315 · 22 |
| draw calls · triangles a frame | 25 · 3.7k | 25 · 11.5k |
| fragments a frame, in screens of its own picture (megapixels a second at 60) | 1.17 (4) | 2.62 (36) |

The last two rows went up on purpose: the whole map is drawn, with its mirror image, at four times the pixels. The
browser's own job of showing the canvas on a 1080p TV is 124 megapixels a second at 60, so the bet is that 36 more
at a third of the lines costs a VC4 less than the 2.1-megapixel layer that's gone. Only the box can say (below).

What the picture is made of now, cheapest first: the sky is one painted picture on a dome (`Kit.sky`, `GL.dome`);
the water is one sheet with the world's picture on it, two nets of light drifting across each other, foam that
comes in to the shore, and it's see-through at a glancing angle, so that what's drawn under it shows: the sky and
the near world drawn again upside down (`GL.mirror`), mirror images as old consoles did their floors, with no second
picture to draw into. Every see-through thing (shadows, wakes, flames, sparks, rain) goes into one mesh drawn with
one call (`GL.fx`).

## The rungs (`LADDER`)

| | rung 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 |
|---|---|---|---|---|---|---|---|---|---|
| **3D** lines drawn | 216 | 360 | 216 | 270 | 360 | 540 | 540 | 720 | 1080 |
| frames a second | 30 | 30 | 60 | 60 | 60 | 60 | 60 | 60 | 60 |
| look | light | light | light | light | light | light | full | full | full |
| mirror images | | near | | near | + sky | + sky | + sky | + sky | + sky |
| draw distance (m) | 420 | 560 | 420 | 480 | 560 | 640 | 760 | 900 | 1100 |
| **2D** height drawn | 112 | 135 | 160 | 160 | 200 | 240 | | | |


| | rung 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 |
|---|---|---|---|---|---|---|---|---|---|---|
| **Ray** lines drawn | 108 | 135 | 108 | 120 | 135 | 150 | 180 | 216 | 270 | 360 |
| frames a second | 30 | 30 | 60 | 60 | 60 | 60 | 60 | 60 | 60 | 60 |
| glow (WebGL) | | | | | | | | yes | yes | yes |

The 3D picture's height is the screen's own divided by a whole number, the nearest to the rung's (`wholeSize`):
on a 1080p TV 360 lines is a third, each pixel shown as 3 × 3 of the screen's, crisp; on a 720p TV it's a half.
Where it starts: a Pi 3's GPU (VC4) on 3D rung 4 (up to 5); a Pi 4's (V3D 4.x) on 6 (up to 7); a Pi 5's (V3D 7.x)
on 7; a desktop GPU on 6 and up, from the test. For a Pi the test can only say "less" (it can't see what the browser
spends putting the page together, which is most of a Pi 3's frame); the governor finds the rest while the game
plays, and goes down through the pixels (3, 2) before the frames (1: 360 lines at 30, then 0). Software or no WebGL
means 2D, its rung picked from the test's script time.
A `Ray` game starts from the script time alone (`planRay`): the processor does its drawing. Its ladder gives up
pixels before frames too, in small steps (its picture needn't go into the screen a whole number of times: see "A game
drawn by the processor"). A Pi 3 starts on rung 4 (240×135 at 60) and is held to rung 6 at most (320×180). A game
reads `E.rung` (`h`, `far`, `fps`, `look`, `mirror`, `detail`, `wakes`) and decides what each one means for it.

**Presets for a graphics screen.** `PRESETS` (`low` 4, `medium` 6, `high` 7, `ultra` 8) names a 3D rung for each word
a player knows. Give one as the picture choice (`renderer(…, "medium")`, as `light` or `rich` are given) and the game
starts on that rung, in WebGL, and no higher; the governor can still step down from it on a box that can't keep it.
Next to it a game offers its own switches, each costing nothing when off: how far the player sees, grass, shadows,
the colour grade, wind (Kharrow's Graphics screen).

**Even frames.** A frame that stays on the screen the same time as the last looks smooth; one that stays one refresh
and then two looks worse than a steady 30. So the governor draws a rung's frames the same number of the screen's
refreshes apart, every one: the fewest refreshes that cover the rung's interval less a little slack (4 ms, or 45% of
a refresh on a fast screen), held once chosen, with the refresh learned from every one (`gov.ref`, seeded from the
test's `b.hz`). On a 60 Hz screen that's one refresh at 60 a second and two at 30; on a 120 Hz screen two, three
and four. Counted refreshes per frame drawn, a minute at each rate with the refresh times off by up to 0.3 ms:

| screen | 60 a second | 40 | 30 |
|---|---|---|---|
| 50 Hz | every refresh | (no 40 rung) | every 2 |
| 59.94, 60 Hz | every refresh | (no 40 rung) | every 2 |
| 75 Hz | every refresh | (no 40 rung) | every 3 |
| 120 Hz | every 2 | every 3 | every 4 |
| 144 Hz | every 2 | (no 40 rung) | every 5 |
| 240 Hz | every 4 | every 6 | every 8 |

(1.1.70 drew when the interval less a fixed 4 ms had passed: the same counts up to 120 Hz, but 144 Hz at 40 and every
rate at 240 Hz went three refreshes, four, three.)

**A rung at 40, only where it's even.** 40 a second is three refreshes of a 120 Hz screen (or six of 240), even;
on a 60 Hz screen it can't be. `withForty(lad, hz)` puts a rung at 40 (the best 30's picture, at 40) between a
ladder's 30s and 60s when the screen is a multiple of 40 (`fortyOn`: 80, 120, 160, 240 Hz), and the game's start is
the same picture as without it. A governor too busy for 60 goes to it first, then to 30. A ladder with a rate held
gets none. On every other screen the ladder is the very one it was, so what a box kept for its rungs stays good; on
a 40-capable screen the ladder's line (`ladderSig`) changes, and what was kept there is dropped once.

The game's own line for the report (`ran()`) counts a frame late when it came a refresh or more after its time: a
steady 30 isn't late (it counted every frame of a 30 as late before, anything over 25 ms).

## A new game, from the start

```html
<div id="view">
  <canvas id="gl" class="world hidden"></canvas><canvas id="flat" class="world hidden"></canvas>
  <div id="title" class="screen hidden"><div class="menu"><div class="item" data-do="play">Play</div></div></div>
  <div id="loading"><div class="bar"><i id="loadbar"></i></div><p id="loadtext"></p></div>
  <div id="fps" class="hidden"></div>
</div>
<script src="../pad.js"></script>
<script src="../low3d.js"></script>
<script>
const L3 = Low3D, cam = L3.camera(), synth = new L3.Synth();
const input = new L3.Input({ keys: { Enter: "a", Escape: "back", ArrowUp: "up", ArrowDown: "down", ArrowLeft: "left", ArrowRight: "right" },
  on: (b, how) => { if (how === "press" || how === "repeat") menu.button(b, how); }, top: () => menu.top() });
const menu = new L3.Menu({ top: "title", screens: { title: {} }, sound: n => synth.play(n),
  choose: (el, act) => { if (act === "play") { menu.hide(); /* start */ } } });
const E = L3.game({ id: "my-game", view: view, gl: gl, flat: flat, fps: fps, input,
  loading: { el: loading, bar: loadbar, text: loadtext },
  ready() { menu.show("title"); synth.start(); },
  prepare(E) {          // build what this mode needs: meshes on the GPU (E.g3), or sprites baked for E.flat
  },                    // (and E.g3.warm([...]): the programs it will use, made now)
  update(dt) {          // the game's rules, 60 times a second
  },
  draw(now) {           // each frame drawn (return false: nothing drawn, the last picture stays)
    L3.begin(E, cam);   // GL: g3.dome(sky); g3.mirror(true) … the world again … g3.mirror(false); g3.water(…);
  } });                 //     chunks.draw(…); g3.moved(…); g3.fx(…). 2D: flat.sprite(…), then flat.flush()
E.start();
</script>
```

Copy Tidewing's `<style>` for the view, menus and loading screen (what's written on the game itself goes through
`E.ui`, in the canvas). In the address, `#fps` shows the frame rate
and rung, `#flat` or `#gl` forces a renderer, `#rung=N` holds a rung, and `#test` is for a game's own checks. For
checks: `#slow=N` makes each frame's work take N times as long (a slower processor), and `#threads=N` holds a Ray
game's helpers (0: the page draws it all). Chrome's own CPU slowdown isn't a fair stand-in for a Pi: slowed "10×" it
stretches a short frame's work about 3×, and it doesn't slow web workers at all.

## A game drawn by the processor

`L3.game({ kind: "ray", ... })`: the engine sizes `E.screen` (a picture, `E.screen.u32`) to the rung and calls
`resized(E)`. The game hands that buffer to a `Ray`, draws into it in `draw()`, and the engine shows it each frame.
That's WebGL with a glow on a real GPU, or a 2D canvas otherwise.

**The picture and the canvas are two sizes.** The picture (`E.screen.w` × `h`: the rung's) is what the processor
draws; the canvas (`E.screen.cw` × `ch`) is what it's shown on, and it's the screen's height divided by a whole
number, the nearest to `E.plan.show`: 360 lines on a Pi 3 (and wherever there's no GPU), 540 on a Pi 4, the screen's
own up to 1080 elsewhere. So the browser shows the canvas crisp for nothing, the GPU is asked for one look at the
picture for each of the canvas's pixels (a Pi 3: 0.23 megapixels a frame; the glow is a second shader, used only on
the rungs that have it), and the picture can be any size: the shader shows each of its pixels as a crisp block with
edges one canvas pixel soft, a whole number of times as big or not (`E.screen.crisp = false`: smooth all through).

**What's written on the game is written on the canvas**, not on the picture and not by the page: `E.ui` (see "What's
written on the picture"), built in the canvas's pixels (`E.ui.begin(E.screen.cw, E.screen.ch)`), drawn by the engine
after the picture. So a 240×135 picture has numbers as sharp as a 640×360 one's, and nothing of the page lies over
the game. A flash of colour over the view, frost at its edges, a menu's darkening are see-through blocks in the same
list. `draw()` that returns `false` draws and shows nothing: under a menu, draw the picture once, darkened, and leave it.

**What the player holds.** `tune()` (a game option) returns `{ lines, fps, glow }`: the picture's height, 30 or 60,
and 0 for no glow; 0 or left out is "as the box finds". A size or a rate held makes a ladder of the player's own
(`heldRay`): the size at 30 and at 60 (the governor may still give up the frames), or every size at the rate held.
After changing it, `E.setPicture()`. `E.held` says a ladder is the player's; nothing is remembered from it.

**Far off, a texture goes over to its smaller selves** (`ray.far`, 1; 0: never). Many of a texture's texels fall in
one pixel of a small picture, and which one is drawn changes with every step: floors and ceilings crawl. A texture's
smaller selves are itself in blocks of 2, 4, 8 and 16 texels of one colour (the palette's nearest to the block's own;
a block that's a quarter light or more stays a light), kept at the texture's own size, so the drawing is the same and
costs the same. They're picked once for each cell's floor, ceiling and wall, never for each pixel, and made the first
time a texture is seen far off. Marked faces and see-through walls are drawn as they are.

Ironmaw as a Pi 3 gets it, before and after this (the harness, an Apple A18 Pro standing in: **not a Pi's numbers**;
10 s a scene, garbage after 25 s of play; the collector's pauses are the page's own thread's):

| | 1.1.60 | 1.1.66 |
|---|---|---|
| picture | 320×180, on a 640×360 canvas | 240×135, on a 640×360 canvas |
| frames a second | 30 (by design) | 60 |
| between frames, ms: median / 95th / 99th / worst | 33.3 / 33.4 / 33.5 / 33.5 | 16.7 / 16.7 / 16.8 / 16.8 |
| the game's work a frame at ×20, ms: median / 95th / 99th (a level) | 4.1 / 12.1 / 14.2 | 2.1 / 4.1 / 4.1 |
| the same, the arena with 7 bots | 4.1 / 6.2 / 10 | 2.1 / 4.1 / 6.1 |
| page layers over the picture, megapixels a frame | 2.07 | 0 |
| looks at the picture for each pixel of the canvas | 5 | 1 |
| made on the script's heap, KB a second (a frame): a level · the arena | 1095 (37) · 2064 (69) | 274 (5) · 952 (16) |
| the page's collector, pauses a minute: a level · the arena | 37 · 82 | 22 · 67 |

The governor's ladder is what a Pi will really run on: a fight that fills the page's own frame (the rules for
thirty creatures awake at once) still drops it to 30 a second, as it should. Of five runs of the snow level, three
held 60 with nothing late; two had late frames (11 of 579, 18 of 522).

```js
const pal = new L3.Palette(RAMPS, [14, 15]);     // 16 colour ramps of 16 shades; ramps 14 and 15 glow (never darken)
const ray = new L3.Ray(pal); ray.tex = [L3.Tex.make((u, v) => …), …]; ray.sky = …;
const m = new L3.RayMap(w, h);                   // per cell: solid, wtex (wall), floor/ceil heights, ftex/ctex, light,
                                                  // stex (a step's face), utex (a ceiling's lip, a door); ctex 255: sky
function resized(E) { ray.size(E.screen.w, E.screen.h, E.screen.u32); }
function draw() {
  ray.render(m, { x, y, z: eyeHeight, a: facing, pitch, fov });
  ray.sprite(pal.sprite(L3.bake(mesh, {...})), x, y, z, light);   // things in the world, behind what's nearer
  ray.flush(); ray.blit(gunSprite, w / 2, h, scale, light);       // a weapon in hand
}
```

A door is a cell whose ceiling comes down to its floor, and a lift is a cell whose floor moves. Set `m.ceil[i]` or
`m.floor[i]` each frame and the renderer, the walking (`m.move`, `m.open`), the sight lines (`m.see`, `m.trace`) and
the way-finding (`m.flow`, which can be told which doors walkers may open) all follow. `m.dyn` adds light for a
frame (muzzle flashes, explosions), and `m.seen` marks what's been seen (an automap).

Light can have a colour. `pal.tints([[r, g, b], …])` (then `pal.maps(…)`) gives each tint a colormap of its own, and
a cell's `m.tint[i]` picks one (lava's warm light, ice's cold one, a lamp's); `m.dtint[i]` does it for a frame (an
alarm, a muzzle flash). It costs nothing a pixel: the colormap is picked once a cell. Glowing colours stay as they are.

Walls and floors keep the marks left on them: `new L3.Marks(ray, m, max)`, then `marks.wall(i, face, x, y, z, stamp)`
where a line hit a wall (`m.trace` says which cell and face: `m.hitI`, `m.hitFace`), or `marks.floor(x, y, stamp)`. A
stamp is `{r, kind}`: a rivet hole, scorch, a splat or stain of a colour, frost. Each mark goes into a copy of that
face's or floor's texture, so drawing it costs nothing; the oldest copy is given back when `max` are used.

Some walls you see through: `m.mask[i]` is a texture made with `Tex.mask` (0 where you see past it: bars, a railing,
a window, a fence). It's drawn one cell tall from the floor, over what's behind it; nothing walks through it, but
sight lines and shots pass.

Where the processor has cores to spare (four on every Pi), `ray.threads(n)` has n helpers (web workers) each draw a
strip of the picture at the same time, a frame or two behind the page so the page's work and the drawing overlap
(`planRay` says how many: `E.plan.helpers`). The game's code doesn't change: `render`, `sprite`, `flush` and `blit` work
the same. `ray.prime(list)` sends a level's textures and sprites ahead; give the engine `missed: () =>
ray.takeMissed()` and `helperWork: () => ray.helperMs` so the governor counts the helpers' frames.

A split screen is one `Ray` a view, each with a picture of its own (`r.size(w, h, new Uint32Array(w * h))`), drawn as
usual and put into the screen's with `r.paste(E.screen.u32, E.screen.w, x, y)`; where there are cores to spare each
view can have a helper of its own (`r.threads(1)`). One set of sprites serves every crew: `pal.remap(from, to)` swaps
each ramp in `from` for the one in `to`, shade for shade, and goes as `ray.sprite`'s last argument. Things that walk
can be told what to keep out of: `m.flow(x, y, step, room, through, avoid)` goes round the cells set in `avoid` (fire)
and crosses them only when there's no other way.

## The parts

**Hardware.** `probe()` returns what the browser gives: WebGL 1 and 2, the unmasked GPU name, `family` (pi3, pi4,
pi5, software, mobile, desktop or none), cores, memory and a `key` for saved tuning. `bench(gl, done, step)` is
the ~2 s test. `plan(probe, bench)` returns `{mode, rung, top, why}`. `rows()` and `line()` turn all that into text
for a "This box" screen. `Governor(ladder, rung, top, onChange)` keeps the frame rate steady.

**3D (`GL`).**
- `upload(mesh, dynamic)` puts a mesh on the GPU; `update(handle, mesh)` sends a dynamic one again.
- `begin(eye…, target…, fov, near, far, roll, rect)` starts a frame (rect: `[x, y, w, h]`, one view of a split
  screen), `sees(x, y, z, r)` culls against the view.
- `lit(handle, matrix, r, g, b, glow)` draws a mesh, lit by the sun and fogged.
- `glow(handle, matrix, r, g, b, a, "add" or "mix", pointSize)` draws see-through things: lights, shadows, trails,
  and round particles when given a point size.
- `sea(handle, texture, x0, z0, size, time, waves)` draws a water or ground plane with a picture on it; with
  waves, the facets rise and fall and catch the light (Pi 4 and up).
- `sky(sun)` draws only where nothing else was drawn. `light({sun, sunCol, amb, ground, fog, fogSun, top, horizon,
  near, far})` sets the lighting (`fogSun`: the air's colour towards the sun), and `texture(canvas, mip)` makes a
  texture.
- `can("waves")` and `can("sun")` say what this GPU can do (each program is made the first time it's used).

**3D, the second way** (made for a Pi 3; Tidewing's). A frame, in order:
- `dome(tex, turn)`: the sky, a picture from `Kit.sky` on a dome round the eye (`picture(canvas, {round: true})`).
- `mirror(true)`, then the dome, the near chunks and what moves again, then `mirror(false)`: their mirror images,
  under the water (a rung's `mirror`: 0 none, 1 the world and what moves, 2 the sky too).
- `water(sheet, tex, ripples, x0, z0, size, time, {glint, foam, see, seeMore, lines, foamK, grain, drift, rich})`:
  `tex` the world's picture from above, its alpha how near the shore (`picture(canvas, {alpha: canvas, mip: true})`),
  `ripples` from `picture(null, Kit.ripples(128))`. With `g3.seeUnder` set it's see-through at a glancing angle.
- `still(handle)`: a mesh with its light baked in (`Mesh.light`), or `chunks.draw(…)` for a world of them.
- `moved(handle, matrix, r, g, b, glow, rim)`: a thing that turns, lit as it turns, its edges catching the sky.
- `fx(handle, mesh, points)`: every see-through thing at once, premultiplied: each vertex's alpha is how much of it,
  its spare byte 127 for light added (flames, lamps) or 0 for paint laid over (shadows, foam, rain).
- `shine(r, g, b)` brightens the whole frame (lightning); `warm(names)` makes programs while the game loads.
- `wind(t, reach, gusts)`: from now on the still world's grass and crowns move (`reach`: how far the lightest thing
  is pushed, in metres; 0 stops it). Only what was built to give way moves: `mesh.sway(y0, y1, k)` marks a mesh's
  vertices by their height (none at `y0`, most at `y1`), before it's stamped into the world; `mesh.facing(nx, ny, nz)`
  lights every face as if it faced one way, so a blade isn't bright on one side and black on the other. It's a second
  shader, used only while there's wind; the first is as cheap as it was. For the upper rungs. A still mesh's vertex
  alpha says what each vertex is: 255 stands still, 254 is its own light (until `mesh.light`),
  253 (`Mesh.STONE`) is dressed stone to the deep look (paving over grass wears the sides' relief, not the turf's),
  252 (`Mesh.LAID`) is a shadow laid on the ground by `Kit.cast` and stands still, 251 and less give way. A renderer
  of ours that throws the shadows of what moves reads 252 as ground already in shadow.
- `shadows(o)`, `caster(h, m)`, `shadowsDone()`: the shadows of what moves, thrown on the still world by the sun (the
  still world's own are laid on the ground as it's built, with `Kit.cast`). Each frame, after `begin()` and before the
  still world: `shadows({sun, cap, x, y, z, reach, size, dark})` starts a picture of the movers seen from the sun,
  `caster(h, m)` puts one in (a mesh and its place, as `moved()` takes them; every one near enough, in view or not),
  `shadowsDone()` ends it. The still world drawn after it darkens where they stand between it and the sun, by `dark`
  (0.58, `Kit.cast`'s); never what's laid in shadow already (`Mesh.LAID`), a light of its own, or the movers
  themselves. `cap` (1.15) raises a low sun, the same way round, so a metre of height throws no further than a laid
  shadow does; the shadows fade as the sun goes down. `reach`: how far it covers each way from x z (metres); `size`:
  the picture's side (1024; 512 for less). Four looks into the picture for each pixel of the still world, blended, so
  the edge is soft. `shadows(null)`: none from now on. For the upper rungs; false when the GPU can't.
- `grade({gain, curve, colour, warm, cool, edge})`: the picture so far, graded: brighter or darker, an S through its
  tones, richer or paler, its lights one way and its darks the other, darker towards the corners. One copy of the
  picture and one pass over it: for the upper rungs, after `bloom` and before anything is written on the screen.
- **`deep({top, side, tile, relief, stain, shine, lamps, clouds})`**, each frame before the world is drawn (`deep(null)`: off): the
  top look, for a desktop's GPU. The still world and what moves are lit a pixel at a time. `top` and `side` are reliefs
  from `g3.relief(kind)`, tiling pictures made in code when first wanted (about 0.15 s each on a laptop, so ask while the
  game loads): `"flags"`, `"rock"`, `"earth"`, `"turf"`, laid from above and from the sides, `tile` metres across.
  `relief` is how deep they look, `stain` how much the colour varies, `shine` how smooth it's worn. The light already
  baked into the world is turned by the relief, so nothing is built differently; grass, leaves and what's a light of its
  own have none. `lamps` is an `L3.Lamps`: each frame `lamps.from(x, y, z)` (where the eye looks), then
  `add(x, y, z, reach, colour, strength)` for anything that gives light, and the eight that matter most there are kept.
  Returns false where the GPU can't, and everything is drawn as it was. Kharrow asks for it at 720 lines and up on a
  desktop's GPU, with a switch in Graphics.
  `clouds: {tex, x, z, size, dark}` adds the shadows of clouds going over all of it, ground, walls and bodies: `tex` is
  `g3.picture(null, L3.Kit.clouds())` (one for the whole game), `x` and `z` how far they have drifted, in shares of the
  picture (any number, it tiles), `size` how many metres it covers, `dark` how dark (0: none, and nothing is looked up).
- `bloom({from, to, pure, power, size, wide})`: what's bright in the picture drawn so far, spread as light over it
  (lamps, fires, what's lit by itself). The picture is copied, what's bright in it (by its strongest colour, so a pure
  pink glows as a white would; with `pure`, only colours that pure, so skin and pale stone in the sun don't) kept at a
  quarter of the size, blurred across and down, and added back: four draw calls, three
  small pictures and a copy of the canvas. It's for a GPU with room to spare: a game calls it on its upper rungs only
  (Kharrow: the full look from 720 lines up), after its see-through things and before what's written on the picture, which
  the engine draws after `draw()` and so stays crisp. On a Pi 3's rungs it's never called and costs nothing.
- `hold(k)`: from now on what's lit is held under `k` of full brightness, and what's a light of its own is left as
  it is. Ask for it with `bloom` (its `from` at `k` or above) and only the lights glow: never skin, pale stone or
  leaves in full sun. `hold(0)`: not held (as it is when nobody asks).

**2D (`Flat`).** `size(w, h)`; `ground(canvas, x0, z0, size, outside)` (mip levels made, so far ground doesn't
shimmer); `air({top, horizon, fog, hill, hills, near, far})`; `draw(camera…)`; `project(x, y, z, out)`;
`sprite(s, x, y, z, scale, alpha)` and `poly(12 numbers, color)` queue things, and `flush()` draws them far to near.
`view(rect)` before `draw` puts the next frame in a part of the picture (a split screen's view; `null`: all of it).
`bake(mesh, {yaw, pitch, roll, ppu, light, glow})` draws a mesh once into a sprite, lit the same way as 3D.

**Building things.**
- `Mesh`: `at(x, y, z, yaw, sx, sy, sz, pitch, roll)` sets where the next part goes.
- Parts: `tri`, `quad`, `both` (seen from both sides), `box`, `stack` (rings up an axis: cylinders, cones, rocks,
  hulls), `ico`, `disc` and `ball`. A face is lit flat and faces away from the "outside" point you give.
- `ball(x, y, z, rx, ry, rz, col, n, smooth)`: a low ellipsoid, its middle and its half-sizes in the part's own space,
  n sides round (6 if not given) and n/2 bands pole to pole (3 at the least): 2n(bands - 1) triangles, so n 5: 20,
  6: 24, 7: 28, 8: 48 (n 6 to 8 for a head, 5 or 6 for a hand). With `smooth` each corner faces the way the ellipsoid's
  own surface does there, carried exactly through the frame's turn and uneven size (the frame's inverse-transpose, a
  mirrored frame too), so a head shades round under `g3.light({wrap})`; without, each face is lit flat as `tri` lights
  it. It builds through the frame as it stands and never moves it (safe inside `rig.bind`), and takes `jit`, `glow` and
  `alpha` as `tri` does. Smooth facings are only vertex data: no new GL call, uniform or vertex meaning.
- `mesh.light(L, {shade(x, y, z), sky(x, y, z, ny)})` works its light out now and keeps it in its colours (the sun
  where `shade` says it reaches: shadows; the sky's share from `sky`: darker at the foot of things). What's built
  with `mesh.glow = 127` (or alpha 254) is its own light and stays. `mesh.s[0…2]` then `mesh.v(r, g, b, a, e)`
  writes a vertex without garbage, for meshes built again every frame.
- A painted look, still at no cost a frame: `L.wrap` (0 to 1) lets the light reach round a shape's dark side, soft as
  a brush rather than a hard terminator; `L.mottle` (0 to 0.3) gives each spot its own small shift in brightness and
  hue, fixed by where it is, so a wall or a field looks laid on by hand; `L.warmth` (0 to 1) leans that shift warm
  in the light and cool in the shade; `L.facet` (0 to 0.4) gives each flat face a tone of its own, a little lighter
  or darker and warmer or cooler than the face beside it, the same on every vertex of the face, so a cut stone, a
  plank or a roof reads as laid on stroke by stroke (upright faces take more than floors). All four at 0 is the light
  as it always was, byte for byte. `g3.light({wrap})` gives what moves (`LIT_VS`, `MOVE_VS`: people, foes, what's
  carried) the same soft wrap as the baked world, at no cost a vertex more than the light it had.
- `Mesh.join(list)` merges meshes; each vertex is 20 bytes. `mesh.turn(yaw, pitch, roll, pivot…)` turns all
  that's built about a point. Build a body's parts separately, turn them, and join them: legs that walk, a body
  that leans, falls or lies down.
- Faces made with `m.alpha = 254` glow. `bake()` draws them unlit, and `Palette.sprite` keeps them full-bright
  (eyes, fire, screens).
- `Kit` has ready-made pieces: `palm`, `pine`, `rock`, `columns`, `hut`, `lighthouse`, `buoy`, `shadow`,
  `hills` and `skyline` (far hills for 3D and 2D), and `blob` (a soft 2D spot); `sky({top, mid, horizon, haze, sun,
  clouds, stars, ridges})` paints a sky for the dome (a big low sun cut by bars, clouds lit on their sunward side,
  far ridges, stars), `dome()` is its mesh, and `ripples(n)` the water's nets of light.
- **Trees, grown.** `Kit.tree(mesh, glow, x, y, z, yaw, s, {seed, detail, crown, h, r, cr, ch, lean, trunk, marks,
  leaf, hang, fruit})` grows a tree by rules: a trunk that leans and narrows out of its roots, boughs off it, and a
  crown made of parts, each darker underneath and lighter on top, so it reads as round under a flat light. `crown` is
  `"round"` (clumps on boughs under one at the top), `"tiers"` (a fir's skirts), `"tall"` (clumps up the trunk),
  `"caps"` (flat clumps at the ends of crooked boughs) or `"bare"`. The same seed grows the same tree. `detail` 0 is a
  trunk and a crown in one piece (17 to 62 triangles), 1 is 90 to 220, 2 is 160 to 450: a Pi 3's rungs take 0 or a
  game's own plainer shape, the fuller look 1, a computer 2. `marks` bands the bark (a birch), `hang` hangs strands
  under each clump, `fruit: {col, n, size, gem}` goes into `glow`. It returns its crown as `Kit.cast` wants it thrown:
  `[radius, from, narrowing to, at, tip]`. `Kit.TREES` has five to start from (`fir`, `birch`, `oak`, `crooked`,
  `dead`): `Object.assign({}, Kit.TREES.oak, {seed, detail, leaf})`. Build a few of each kind once and stamp them
  (`Mesh.stamp`), as Kharrow does with five of each; `Mesh.sway` then gives their crowns to the wind. It adds no draw
  call, shader, uniform or vertex byte.
- **A village, and what lies on the ground.** `Kit.house(mesh, glow, x, y, z, yaw, s, {seed, detail, doorAt, plaster,
  timber, stone, roof: [two shades], door, shutter, light})` is a house with a timber frame, made to be seen from above
  and from the south: a stone foot, plastered walls with their beams, a door with its step, shuttered windows that are
  lit (into `glow`), shingles in bands with eaves and a ridge, gables with their boards, a chimney (it returns where
  the chimney ends, for smoke). `detail` 0 has no beams (about 160 triangles), 1 is the house (about 260), 2 adds flower
  boxes and a lantern (about 400); its north wall is left plain. `walls` builds it other ways: `"logs"` (logs laid one
  on another, their ends at the front corners), `"stone"` (courses of dressed stone, quoins at the corners) or
  `"planks"` (boards side by side, two straps across), each under 440 triangles; `stilts` stands it that high on posts
  over wet ground, with a deck before the door and steps down. `Kit.barrel`, `crate`, `woodpile` and `bench` are for its
  yard. `Kit.lay(mesh, [x, z, …], ground, colour, lift, fan)` lays a flat shape just over the ground and lights it with the
  rest (the hull of the points, in two rings so that it follows ground that isn't flat; `fan` for a small one, in a
  third of the triangles): a pool of lamplight, light
  spilled from a window, a flagstone. `Kit.cast(mesh, [x, z, height, …], dx, dz, ground, colour, lift, fan)` is the shadow
  a thing throws, laid the same way: give it the points that stick out (a foot, the eaves, a ridge) and how far a
  metre of height throws; its vertices are marked `Mesh.LAID`. Nothing in them is see-through, so a Pi draws them as it draws the ground, and they're
  made once, as the world is. Give them `land.on` for the ground (below), not `land.at`.
- `Chunks(size, cell)` holds a world's still things: `mesh(x, z, "base" | "detail" | "glow")` to build into,
  `upload(g3)`, then `draw(g3, x, z, far, detail)` each frame (culled, nearest first). `upload(g3, {light, shade,
  sky})` bakes the world's light in and puts each chunk's glowing things in with the rest: one draw call a chunk.
- `Land(size, n, base)` is ground with height: an n × n grid over the world, `fill((x, z) => height)`, then `at(x,
  z)` anywhere (to float on it, or bump into the shore) and `slope(x, z, out)`. `on(x, z)` is the height as the ground
  is drawn (each cell's own two triangles; `at` is smooth between the corners and can lie a hand over or under
  them): for what's laid on the ground. `mesh(chunks, colour(h, steep),
  water, layer, {coarse: land.inner({above, drop}), under})` builds its triangles into chunks where it's near or
  above the water (with `coarse`, high ground with no drop near it as squares of two big triangles; `under`: how far
  below the water still counts); for the 2D renderer, `paint(ctx, k,
  colour, sun, water, shallow, depth)` paints it into the ground's picture (shaded by its slopes, shallows round it)
  and `banks(colour, water)` gives the quads that stand its edge up from the water. Tidewing's cliffs, gorge and
  volcano are made this way.

<a id="a-world-too-big-to-hold"></a>**A world too big to hold at once (`Stream`, `Mesh.stamp`, `Land.part`).** `Chunks` builds
a whole world as a game loads; `Stream` makes a world's still things a chunk at a time as the eye comes near and gives
them back as it leaves, so the memory used is the neighbourhood's, never the world's. Kharrow's open world (780 m across,
676 chunks of 30 m) holds 25 of them: about 2 MB on the GPU in its thickest forest, where the whole would be 55.

```js
const stream = new L3.Stream({ cell: 30, near: 2,          // chunks 30 m a side; two each way from the eye's: a 5 × 5 block
  has: (ix, iz) => inTheWorld(ix, iz),                      // (none are made outside it)
  open(c) { c.data = whatStandsIn(c); },                    // a chunk comes into being: the game's own things for it
  close(c) { forget(c.data); },                             // …and goes
  build(c, base, glow, step) {                              // its meshes, a part a call (a step a frame): true when done
    if (step === 0) { land.part(base, land.cellOf(c.x0), land.cellOf(c.z0), land.cellOf(c.x1), land.cellOf(c.z1), colour); return false; }
    for (const t of c.data.trees) base.stamp(TREE, t.x, t.y, t.z, t.yaw, t.size, t.size, t.shade);
    return true; },
  light: { sun, sunCol, amb, ground }, shade, verts: 900 }); // Mesh.light's; verts: how many vertices are lit a frame
stream.fill(g3, x, z);          // everything near, now (as a world is entered, behind its fade)
stream.update(g3, x, z);        // every step of the game: one step of whatever is being made, and what's far behind given back
stream.draw(g3, x, z, far);     // what's in view, nearest first: one call a chunk
stream.remake(x, z);            // the chunk there is built again (a tree felled): its old mesh is drawn until the new one is ready
```

- A chunk is **one mesh with its light baked in**, built in the two meshes the stream keeps for all of them (`base`, and
  `glow` for what lights itself), so making one allocates nothing but the GPU's copy. Its making is spread over frames:
  the game's `build` a step a call, then its light some vertices a frame, then the upload. No frame carries a whole chunk.
- **`Mesh.stamp(src, x, y, z, yaw, size, sizeY, shade)`** is the engine's instancing: a thing built once about its own
  middle is copied into a mesh wherever one stands, turned and sized, with no vertex worked out twice. What's stamped
  into a chunk is drawn with the chunk's one call. (A Pi 3's GPU has no instanced drawing, and where there is one a
  draw call for each kind of thing would still cost more than a chunk's one.) `Mesh.reset()` empties a mesh and keeps
  its memory; `Mesh.add(src, glowing)` appends another's vertices as they are.
- **`Land.part(mesh, i0, j0, i1, j1, colour)`** builds one part of a land's ground into a mesh (`cellOf(x)` is the cell a
  place is in). The heights of a big world are cheap to keep whole (a number every 2.5 m of Kharrow's is 0.4 MB); it's the
  triangles that are made a chunk at a time.
- **Ground shaded smooth: `Land.part(…, colour, {soft: {steep, jit}})`** (or `soft: true`). The same corners in the same
  places, as many, but each with its own normal (from the heights round it) and its own colour (`colour` at the corner,
  a little uneven by where it is): the light rolls across the ground instead of breaking at every triangle, and two
  chunks that share a corner give it the same light. A triangle steeper than `steep` (0.5) keeps its flat face, so a
  cliff stays cut. Nothing more to draw; to build, one `colour()` a corner instead of one a triangle. `land.norm(x, z,
  out)` is the normal it shades by, anywhere. What's laid on soft ground takes it: `Kit.lay(m, pts, ground, col, lift,
  fan, norm)` and `Kit.cast(…, fan, norm)` then give each corner the ground's normal and its own `col(x, z)`, so a
  patch can fade into the ground (its colour nearer the ground's towards its edge) and is lit as the ground under it.
  Kharrow's open world is built this way.
- `unload()` gives the GPU's side back and keeps the chunks open (the picture is being made anew: another renderer, a
  lost context); `free()` closes them all. With nothing to draw into (`Flat`, or a check that only steps the game) give
  it a stand-in `{ upload: () => null, free() {} }` and a `build` that returns true: the chunks still open and close.
- Walking 400 m across a world in the tests (`TheBigWorld`): never more than 36 chunks held, one step of making a frame,
  the ground under the walker always there, every chunk opened closed again.

<a id="streets"></a>**Streets (`Roads`, `Kit.strip`, `Car`, `Kit.tower`, `Kit.lamp`, `Kit.car`).** What a game on roads needs,
each usable alone. Halogen's city is built from them: 81 junctions, 17.7 km of road and a thousand buildings, held as
numbers (a few hundred KB) and drawn through `Stream` a square of 80 m at a time.

```js
const net = L3.Roads.net({ ni: 10, nj: 10, pitch: 124, warp: 27, seed, keep: (x, z) => dry(x, z), wide: (i, j, along) => 6 });
const roads = new L3.Roads({ nodes: net.nodes, lines: net.lines, height: terrain, ease: 0.1 });   // a line through junctions
land.fill(terrain); roads.grade(land, { side: 5, blend: 14 });      // the land brought level across each road
roads.lay(mesh, x0, z0, x1, z1, { ground: land.on, norm: land.norm, col, mark: 0xd6d0ba, walk: { w: 3.6, col } });   // a chunk's share
roads.near(x, z, out);              // the nearest road: which, how far from its middle and to which side, its height and way
const way = roads.route(roads.find(a, b), { closed: false });       // a Path along the roads, corners cut as a driver cuts them
const pace = way.pace(top, lat, brake);                             // how fast each part of it can be taken
const car = new L3.Car({ mass: 1300, power: 250, top: 65, grip: 1.12, drive: -1 });
car.step(dt, { steer, gas, brake, hand, nitro }, { ground: (x, z) => land.on(x, z), grip: (x, z) => 1 });
```

- **`Kit.strip(mesh, pts, a, b, ground, col, lift, norm, ways)`** lays a ribbon on the ground along a line, as `Kit.lay`
  lays a patch (the same `ground`, `col`, `lift` and `norm`): `a` and `b` are its edges as steps to the left of the line,
  so a road, a pavement beside it and a line down its middle are three calls over the same points. Two triangles a step.
  (`Kit.lay` lays the hull of its points, so a bend would have to go down as short pieces of four triangles each.)
- **`Roads`**: lines (each a `Path`) through junctions; two lines that share a junction cross there. A junction takes
  the land's height and a road runs from one junction's to the next, level for a moment at each (`ease`: 0 as flat
  through a junction as a hill city's streets, 1 straight through). `grade(land)` cuts and fills the land to them, so
  what's laid on it lies flat across; `lay()` builds the surface inside a square (asphalt, a pad where roads cross,
  the middle line's dashes, and when asked an edge line and pavements); `near()`, `on()` and `height()` answer for a
  place without looking at every road (samples kept in squares of 32 m); `find(a, b)` is the short way between two
  junctions and `route(ids)` a `Path` along it; `paint()` draws them from above (a map, the 2D way's ground).
  `Roads.net()` makes a town's net of streets: rows and columns, each junction pushed off its place smoothly, with
  junctions left out where `keep` says (water) and the lines broken there.
- **`Path.pace(top, lat, brake)`**: a speed for every sample of a line: slow enough for each bend, soon enough to have
  braked for it. A rival reads it where it is; so does the driver that plays `#demo`.
- **`Car`**: how a car moves. Two axles, each with a tyre's grip that rises with slip, peaks and falls a little (it
  slides, and can be held sliding); the engine through gears; the weight forward under the brakes and back under
  power; power taking some of the driven axle's hold (`drive`: back wheels, all four or front; `loose`); the handbrake
  taking the back's; the front wheels turning into a slide a little by themselves (`assist`); off the ground where the
  road falls away faster than a thing falls. A car is its spec, every number of it documented in the source: Halogen's
  four differ in a dozen of them and nothing else. Nothing is made as it steps.
- **`Kit.tower`** (a building: walls, a roof, lit windows a storey at a time, a shop front and a sign; `detail` 0 some
  45 triangles, 1 each storey in pieces, 2 windows one by one low down; `kind`: block, tower with its top set back,
  shed), **`Kit.lamp`** (a street lamp, its head lit: made once and stamped) and **`Kit.car`** (a car from a recipe of
  lengths, heights and colours: about 200 triangles, lights lit by themselves).
- **`Trail.stepY` and `ribbonY`** keep each point's height, for tyre marks and tail lights on a hill (`step` and
  `ribbon` keep one height for the whole trail: a wake on water).
- A lamp's light on the road is a patch laid with `Kit.lay` into the chunk's own-light mesh: the road's colour under
  the lamp at its middle, the road's lit colour at its rim, so nothing is blended and a Pi draws it as it draws the road.
- How Halogen runs as a stand-in Pi 3 is given it is in "Checking a game", below.

**Models made elsewhere (`Model`).** `tools/low3d-models.py` (Python alone) packs models into a page, a line each, and
`new L3.Model(line)` unpacks one. It takes two kinds:

- *glTF, in flat colours*: each model's colours, its box, and its points and triangles as bytes, with fewer triangles
  where asked (edges collapsed where that changes the shape least: quadric error, the edges between colours and open
  edges held). Lit flat. Kharrow's props and weapons come in this way.
- *From our Blender scripts* (`tools/blender`: `model_kit.py` is what they share, `wyrd_creatures.py` makes Kharrow's
  creatures, `wyrd_people.py` the parts its people are put together from, a part a joint, `wyrd_heads.py` their faces, hair and
  helms, `wyrd_keepers.py` the powers in its lairs, `wyrd_country.py` its trees and houses, `wyrd_halls.py` the rocks and
  growth its halls are furnished with; all but the creatures and the two powers with shapes carry roles for colours, which the page's `tint` fills in): bodies made of tubes and plates on joints, at their final size, with three things worked out while they
  are made so that they cost nothing to draw. A **shade** for each point (how much of the sky it sees past the rest of
  the body), an **angle** past which an edge stays sharp (gentler than that, the faces shade as one round surface), and
  **shapes**: the same points stood otherwise, by name (`idle0`, `walk0` … `walk3`, `wind`, `strike`, `hurt`, `dead`).

```sh
blender -b --factory-startup -P tools/blender/wyrd_creatures.py -- OUT_DIR spider
python3 tools/low3d-models.py OUT_DIR tools/blender/wyrd_creatures.json --into deploy/sofa-box/games/wyrd/index.html
```

```js
const spider = new L3.Model(MODELS.spider);
m.at(x, y, z, yaw, size); spider.into(m, { shape: "walk1", tint: (c, glow) => c, fine: false });   // one shape, into any mesh
const body = spider.moving({ fine: true }), h = g3.upload(body.mesh, true);                         // one that moves
g3.update(h, body.show("walk1", "walk2", 0.4)); g3.moved(h, M, 1, 1, 1, 0, 0.35);                   // 0.4 of the way between two shapes
```

- `fine: true` makes four triangles of each from the same data: the round parts rounder, the sharp edges where they
  were, no gap between them. For the upper rungs.
- `show(a, b, k, c, d, j, e)`: k of the way from a to b; c, d and j are what showed before, and e how much of that is
  left (1 to 0), so a change of movement is eased. Nothing is made new. Moving a body is a sum for each of its shared
  points (a creature of 450 triangles has about 280), then a copy to its corners.
- A Pi needn't move points: upload a mesh a shape and draw the one for the moment. Kharrow moves the first six in view on
  the plain look and fourteen on the fuller one, and draws the rest that way.

**A body the GPU moves (`g3.body`).** The same movement with nothing worked out or sent a frame: the body's shapes go to the GPU
once, and a frame says only which two it stands between and how far. For bodies of thousands of triangles, and for players that run
a game's script slowly.

```js
const b = g3.body && g3.body(spider, { fine: false, tint: (c, glow) => c });   // null when this GPU can't: then moving(), above
while (g3.sendShape(b)) {}                                                       // while loading: the rest of its shapes, one a call
g3.stand(b, "walk1", "walk2", 0.4); g3.moved(b, M, 1, 1, 1, 0, 0.35);            // and g3.caster(b, M): its shadow stands as it does
const other = g3.body(b);                                                        // another of the same, standing its own way
```

- `only: ["idle0", "walk0", …]` sends just the shapes a game needs. `paint(mesh)` puts the game's own colours on: a `Mesh` of its first
  shape, corners in the triangles' order (with `fine`, four triangles for each). `moved()`'s r, g, b tints one for nothing; another `tint` or `paint`
  is another body, sent whole. A model that's lit flat (no `crease`) takes no notice of `fine`, so a `paint` should go by `mesh.n`.
- It takes 3 × triangles (× 4 with `fine`) × (4 + 16 × shapes) bytes on the GPU: 1.7 MB for 2,500 triangles in 14 shapes. Keep one
  handle a creature, make each one that stands with `g3.body(that)`, and `g3.free` every handle: the last lets go of the memory.
- A shape not sent yet goes when it's first drawn. That can be felt in the middle of play, so send them behind a loading screen or a fade.
- Two shapes at a time: a change of movement goes straight to the new pair. To ease out of the one before (`show`'s other four), use
  `moving()`, as Kharrow does. `lit()` draws a body in the first of its two shapes; `still()`, `glow()` and `fx()` don't draw bodies.
- `g3.warm(["moveTwo"])`, with `"castTwo"` where bodies throw shadows and `"moveTwoDeep"` for the deep look, makes its shaders while loading.
- A Pi 3 is still best with a mesh a shape and the nearer of the two.
- Lowforge from before it knew `g3.body` gives a handle and draws nothing. Don't ship a game that uses it until a Lowforge that draws
  bodies, or answers null, is on Downloads.

<a id="bodies-a-pose-at-a-time"></a>**Bodies, a pose at a time (`Rig`).** A body is parts on a skeleton, each pose's
joints worked out once and every part built where its joint puts it, the whole pose baked into one mesh. A walk is four meshes, a swing three; the frame picks the mesh for the moment and draws it with `moved()`: one
draw call a body, with no work a frame but its matrix. Kharrow's people, the risen dead and the powers are made this way.

```js
const rig = new L3.Rig();                 // Rig.HUMAN: hips, chest, head, each arm in three, each leg in three (15)
const POSES = { walk0: { y: -0.03, chest: [0.12, 0, 0.12], legR: [0.55, 0, 0], armL: [0.55, 0.1, 0] /* … */ } };
function build(m, look, pose) {           // one pose's body into m, standing on y = 0 and facing +z
  rig.pose(POSES[pose], 1, look.bulk);    // each joint: [swing forward, roll out, turn]; y lowers the hips, lean tips the body
  rig.at(m, "chest"); m.box(0, 0, 0, 0.36, 0.5, 0.22, look.cloth);              // a part where its joint is
  rig.attach(m, "handR", 0, -0.09, 0, 0, Math.PI / 2, 0, 1); /* the sword */    // a thing held: placed in the hand's frame
  m.at(0, 0, 0);
}
```

- `new Rig(joints)`: `[name, parent, x, y, z, kind]` each, the parent's number (-1 for the root). A joint of kind
  `"spine"` stands up from its parent and leans forward as it swings; `"arm"` and `"leg"` are set out from the middle by a
  broad body (`bulk`, and its square root for legs); the rest hang down and rise as they swing forward. A name ending in
  R is the right side, its roll and turn mirrored, so a pose reads the same on both sides.
- `pose(P, size, bulk)` works the joints out; `at(m, j)` builds what comes next in `m` where joint `j` is (its name or
  number); `attach(m, j, x, y, z, yaw, pitch, roll, size)` places a thing in that joint's frame; `where(j, out)` is the
  joint's place (for a hit, a spark from a hand, the maker's marker).
- `mirror(P)` is the same pose the other way round (Kharrow's `walk2` is `walk0` mirrored), and `Rig.clips(poses)` groups
  poses by name: `walk0` … `walk3` is the clip `walk`.
- Hands and faces (`Kit.hand`, `Kit.face`) build where the frame already stands (after `rig.at` or `rig.attach`) and
  never call `m.at()`, so a body with them binds and bakes alike. **`Kit.hand(m, s, col, o)`**: a mitten and a thumb,
  shaded round, hanging down -y from the wrist at 0 0 0, about 0.13 long at size `s` 1. `o.side`: 1 the right hand
  (its palm toward +x, the body's middle, the thumb at the front), -1 the left; `o.grip`: the fingers curled round a
  haft along z through 0 -0.09 0, where a thing held is attached (`rig.attach(m, "handR", 0, -0.09, …)`); `o.cuff`: a
  gauntlet's cuff over the wrist in that colour; `o.wide`: broader across; `o.flat`: lit flat. 36 triangles (the
  mitten 20, the thumb 16), 46 with a cuff, open or gripping alike, so every pose of a look builds the same count.
  **`Kit.face(m, o)`**: eyes (a white and a dark pupil), brows and a nose, and if asked a mouth, a moustache and a
  beard, laid on a round head of radius `o.r` (0.15) whose middle is at 0 `o.y` `o.z` (0 0), facing +z; `o.d` how far
  forward the face stands (of r: 1). Colours: `o.eyes` (the pupils), `o.white`, `o.skin` (the nose, shaded), `o.brow`
  (null: none), `o.mouth`, `o.beard` (a beard, and a moustache of the same unless `o.tache` says otherwise; `o.tache:
  false` none), and `o.glow`: eyes that are their own light (`m.glow` 127 while they're built, as it was after), for
  foes, a slanted slit with no white, and no brows unless `o.brow` is given. Triangles: eyes 8 (glowing 4), brows 8,
  nose 3, so 19 for a plain face; a mouth 2, a moustache 4, a beard 4; 29 at the most, 7 for a foe's glowing eyes and
  nose.

```js
rig.at(m, "head"); m.ball(0, 0.13, 0, 0.12, 0.14, 0.12, look.skin, 7, true);      // the skull, round: 28 triangles
rig.attach(m, "head", 0, 0.13, 0); L3.Kit.face(m, { r: 0.12, skin: look.skin, beard: look.beard });
rig.at(m, "handR"); L3.Kit.hand(m, 1, look.gloves, { grip: !!look.weapon, cuff: look.cuff });
rig.at(m, "handL"); L3.Kit.hand(m, 1, look.gloves, { side: -1 });
```

**A body that wears a picture (`g3.wear`).** A model packed with places on a picture can be drawn in the picture's colours
in place of its paint: grain, rust and writing that no triangle is small enough for. It's the same handle, moved the same
way, one draw as before; without the picture it's drawn in its paint, so nothing waits for one.

```js
// the pictures, from the game's files: made once each, let go of when others have been wanted since (a .webp inside: see Packs)
const coats = new L3.Packs({ keep: 4, close: c => g3.unpicture(c.colour), open: async bytes => {
  const i = await createImageBitmap(new Blob([bytes]), { premultiplyAlpha: "none", colorSpaceConversion: "none" });
  const c = { colour: g3.picture(i, { mip: true }) }; i.close(); return c; } });
const b = g3.body(model, {}); while (g3.sendShape(b)) {}                    // as before; its places go up with it
if (g3.can("coat")) coats.load("latch-512.bin").then(([c]) => g3.wear(b, c));  // till it comes: its paint
g3.stand(b, "walk1", "walk2", 0.4); g3.moved(b, M, 1, 1, 1, 0, 0.35);       // nothing else changes, nor does g3.caster
const pale = g3.body(b); g3.wear(pale, paleCoat);                           // another of the same body, in another picture
```

- `wear` says whether the body will be drawn in the picture. It won't on a GPU that can't, with a model that has no places, or
  with a picture whose sides aren't powers of two or are more than the GPU takes: then it stays in its paint, which every
  model should have. `wear(b, null)` puts the paint back. An engine from before this has no `wear`, and its `can("coat")` is false.
- The picture is the surface's own colour, with no light or shade in it. The body's shade, its own light, and `moved()`'s
  r g b, glow and rim go on top as they do on paint; `tint` and `paint` don't show under a picture. (With `hold` on the plain look a
  picture is held a pixel at a time, paint a corner at a time: up to 11 steps of 255 lighter where the light meets the limit.)
- A coat belongs to the handle, a picture to the game. Let go of one with `unpicture`, not `deleteTexture`: whoever still wears it is
  drawn in their paint. `hold` a pack that's being worn.
- The picture's first row is v = 0. In Blender v runs up: `uvs` wants 1 - v (see tools/low3d-models.py), and the picture isn't
  turned over as well. Fill the ground between the picture's pieces outward with their own colours, or its smaller sizes
  mix it in and the seams go dark from far off.
- `moved()` draws the picture, on the plain look and the deep one. `lit()`, `Model.into()`, `moving()` and the 2D way draw the paint.
- To wear a picture a thing that never moves is a model with one shape. The places take 4 bytes a corner once, not once a shape; a picture
  with its smaller sizes takes about 1.4 MB at 512 a side, 5.6 at 1024 and 22 at 2048 (at 4 bytes a pixel): the picture is the cost, not the
  body. Send one at a time behind a fade: it goes up in one go. Warm `"coat"`, and `"coatDeep"` for the deep look. Not for a Pi 3.

**People (Kharrow's, as a measure).** A person is about 1.9 tall: hips at 0.95, the head's joint at 1.57 and the skull's
middle 0.15 over it, 0.34 across and 0.33 high, so the head is near a sixth of the height (a real one is nearer an
eighth): large enough that a face reads from the play camera. The face is laid a little proud of the skull (`o.r` 1.2
times the skull's) and its eyes have no whites. What a body costs, in triangles: the delver with nothing worn 475 at
the most (a head 130 to 155 of it, the hair 35 to 84), in the heaviest gear (any tiers or none, a charm, the
300-triangle blade in hand) 835, with a mastery mantle and weapon 888; a townsperson 324 to 714. Armour replaces what it covers rather than
wrapping it (a closed helm needs no skull, face or hair; a cloak or a mantle hangs where the pack was), and a box a
joint or the body hides is built without those faces. The plain delver in GL is one body moved on the processor each
frame (`bind`, below), so every one of its triangles is three vertices sent each frame; the budget is
`test_wyrds_people_keep_to_their_triangles` (650 bare, 840 geared, 900 with mastery gear, 750 a townsperson).

**Moving between poses (`bind`, `Rig.mix`, `Skin`).** A body that moves through its poses instead of jumping from one
to the next is built once, not a mesh a pose: `rig.bind(m => build(m, look, "idle0"))` builds it as for a pose and
keeps each vertex with its joint and its place in that joint's frame (what's built after a plain `m.at()`, with no
joint, stays where it was built). Each frame, `Rig.mix(A, B, t, out)` is the pose t of the way from A to B (out made
once and used again), `rig.pose(P, size, bulk)` works the joints out, and `skin.pose()` moves the body there in place,
for `update()` to send (upload `skin.mesh` with `upload(mesh, true)` once). Nothing is made a frame; what it costs is
the body's vertices moved and sent each frame (Kharrow's delver: about 1,400 with nothing worn, up to 2,500 in its heaviest gear, 28 to 50 KB). A part that hangs between two
joints (Kharrow's mantles) can't follow one joint, so such a body keeps a mesh a pose. `TheRig` checks that every look
Kharrow marks, built once and moved to each of its 26 poses, stands where its baked pose stands, and that a body with
`ball`, `Kit.hand` and `Kit.face` on its joints, asked for every way, does the same in poses turned hard.

```js
const skin = rig.bind(m => build(m, look, "idle0")), h = gl.upload(skin.mesh, true), P = {};
// a frame: a quarter of the way through the step from walk1 to walk2
rig.pose(L3.Rig.mix(POSES.walk1, POSES.walk2, 0.25, P), 1, look.bulk); skin.pose(); gl.update(h, skin.mesh); gl.moved(h, M);
```

**A body in motion (`Moves`).** One for each body that moves (`new L3.Moves()`). `clip(keys, poses, p)` is a timed movement
p of the way through (0 to 1): `[[when, pose, how], …]`, how it's come to being 0 (eased), 1 (thrown: fast, then slowing: a
blow) or 2 (gathered: slow, then fast). `to(pose, what, now, ease)` is what to show: the pose, or on the way to it from
whatever showed before, when `what` (a word) has just changed. Nothing is made a frame.

```js
const BLOW = [[0, "back"], [0.3, "back"], [0.47, "through", 1], [1, "after"]], M_ = new L3.Moves();
rig.pose(M_.to(hitting ? M_.clip(BLOW, POSES, t / dur) : POSES.idle0, hitting ? "blow" : "idle", now, 0.1)); skin.pose();
```

One built body (`bind`) does for every foe of a look: pose it for each in turn and send it to a buffer of that foe's own
(`upload(skin.mesh, true)` once each, kept in a pool). Kharrow moves 14 a frame on the fuller look and 6 on the plain one.

The maths is Kharrow's, moved into the engine unchanged: its 25 poses of 21 looks, at two sizes, bake to the same bytes as
they did before (1,050 meshes compared).

<a id="the-maker"></a>**The maker** (`maker/`, not on Home). The first page of our game maker, for a computer with a
mouse: from a checkout, `python3 -m http.server -d deploy/sofa-box/games 8770` and then
`http://127.0.0.1:8770/maker/`; on a box, `http://127.0.0.1:8091/box/games/maker/` in its own browser (the box serves
its pages to itself only, so a computer on its network can't open it there yet). It has three screens:

- **Setup**: what kind of game it is, how it looks, players, controls, the weakest box it must run on (the floor) and
  the strongest it should use (the ceiling), the frame rate, where it ships, the camera and the languages. It says what
  the maker makes of the answers (the runtime, the starting page, the rungs from the floor to the ceiling with the
  budget of each that's been measured: so far only a Pi 3's), and writes them into the game as its profile and camera
  blocks. A new game starts from one of two starting pages, Low3D's or Low2D's, with those blocks in it.
- **Poses**: the game's bodies as the game bakes them, their poses turned joint by joint (mirror, revert, clips played
  at a rate, all the bodies in a line-up, the picture a Pi 3 draws, the draw calls and triangles against the floor's
  budget).
- **Kit**: everything the engine's `Kit` builds into a mesh (trees, rocks, houses, a hut, a lighthouse, barrels and
  the rest), one at a time on a ground a metre to a line with someone 1.8 m beside it, under a light you pick (day,
  evening, overcast, night), at each detail it takes and from any seed, or five seeds in a row. Beside it: its
  triangles, its bytes on the GPU, how tall and wide it stands, how much of the floor's frame it takes, and the line a
  game writes to stand one in its world. The list is in the page (`window.MakerKit`); a new `Kit` part goes on it, and
  the tests say so if it doesn't.

Games come from the box's list beside the page, from a games folder on this computer (the one with `low3d.js` in it:
`deploy/sofa-box/games` in a checkout; Chrome and Edge open folders), or from one page file. Saving writes the changed
blocks back into the game's `index.html` and leaves every other byte as it was; a page changed on the computer since
it was opened is never written over. A page file comes back as a download. On a box the maker only shows and tests
games: a page the box serves (`/box/…`) has no saving at all.

A game marks the parts the maker reads and writes, each using only `L3` and the blocks before it; a block the page
doesn't have yet goes at the top of the game's own script, after `"use strict"`:

```js
/* maker: profile */ const PROFILE = { type, look, players, fps, floor, ceiling, controls, targets, languages }; /* maker: end */
/* maker: camera */ const CAMERA = { way: "follow" }; /* maker: end */   // top, follow, chase, orbit, first, flat
/* maker: models */ const MODELS = { … }; /* maker: end */          // models packed by tools/low3d-models.py
/* maker: poses */ const POSES = { … }; /* maker: end */            // each pose on a line of its own: name: { … },
/* maker: bodies rig=RIG build=buildBody looks=FOLK,STYLES */
const RIG = new L3.Rig(); …  function buildBody(mesh, look, pose, size) { … }
/* maker: end */
```

`rig`, `build` and `looks` name what's in the bodies block: the rig, the function that builds one pose of a body, and
the tables of looks to show (each look a body's colours and parts, as `build` takes them). The profile and camera are
data for now: the bench and the cameras take them up as they come. The page is `maker/index.html#<game>` (`#wyrd`
first).

**Moving things.**
- `Path(points, {closed, step})` is a smooth line to race, ride or patrol along. It has `at(s)`, `side(s, off)`,
  `near(x, z, hint)`, `delta(a, b)`, `curve` (how sharply it bends ahead) and `knots` (where the points fall).
- `Trail` makes wakes, light trails and tyre marks: `step(dt, x, z, strength)`, then `ribbon(mesh, …)` or
  `wake(mesh, …)` (two arms that spread, the churn between them) for 3D, or `spots(flat, …)` for 2D.
- `Particles(n)` is a fixed pool: `emit`, `step`, `points(mesh)` for 3D, `sprites(flat)` for 2D.
- Cameras: `camera()`; `chase(cam, thing, dt, dist, height, ahead)`; `orbit(cam, x, z, radius, height, angle)`;
  `new Follow({ eyes, h })` for one on foot seen from above and behind, the player moving the eye up and down between
  `eyes` (rows of `[up, back, aim up, aim ahead, fov, near]` from the feet, highest first; `near`: what's nearer the eye
  is cut away, so a tree beside it can't fill the view) and round it: `steer(dt, x, y)` from a stick (the right one,
  `SofaPad.stick2()`), `to(h)` to glide to a height, `follow(cam, x, y, z, dt, ground)` each frame (`ground(x, z)` keeps
  a lower eye over a rise), `move(x, z)` a push on the screen as a way on the ground (up: away from the eye). Pass
  `cam.near` to `begin()`. A game drawn in 2D keeps one eye: its sprites are baked for it.
  How it goes round is its `mode` (in the options, or `set(mode)` later):
  - `"fixed"` (when none is given): the push is the turning speed, at once, and nothing else moves the eye. As it
    always was.
  - `"orbit"`: the eye circles the one followed and stays where it's left. It never swings by itself. For a game
    played with keys and a mouse as much as a controller, or one where the player wants to study the place.
  - `"action"`: the eye sits behind. Turned by hand it stays for a moment (`rest`, 0.8 s), then, while the one
    followed walks, eases round behind the way they head: call `heading(yaw, speed)` each frame with that way and how
    fast (0 to 1). Quickest when the way is across the view, not at all when it's straight at the eye. `hold(true)`
    while a button is down is free look: nothing eases back until it's let go. `behind(yaw)` puts it there at once
    (a new place). For a game made for a controller, where the right thumb is busy with buttons.

  In orbit and action the turning has weight. A push is cleared of the stick's play (`dead`, 0.1, off the whole push,
  and some of each axis off the other, so a sideways push with a little up in it doesn't lift the eye), curved
  (`curve`, 1.4: small pushes finer), and the turning speed runs up to it and back down by time (`accel`, 14 a second),
  worked out exactly for the frame's length: the same turn at 30 frames a second as at 60. Keys go through `steer()`
  too (a push of 1), so they start and stop the same way. `look(dx, dy)` turns by an amount instead: radians round,
  and of the way between the eyes. `zoom(d)` brings the eye nearer or farther along its own line, a step of an eighth
  at a time within `zooms` (`[0.6, 1.5]`), eased. `mouse(ok)`, called once, listens for a mouse: dragged with a button
  held it looks round (and holds an action eye where it's put), the wheel zooms; `ok()` says when (not in a menu). A
  finger is left to the touch controls, whose `look: true` is the right stick, so touch needs nothing more.
  The eye is pulled in along its line when something is between it and the one followed: the `ground` given to
  `follow()`, or `blocked(x, y, z)` in the options (true inside a wall). In at once, out again slowly, and `near` comes
  in with it so the one followed is never cut away. Six points of the line are tried each frame, and three more to
  place the eye when one is shut. After `follow()`, `eye[0]`, `eye[1]` and `eye[5]` are the eye as pulled and zoomed
  and `k` is how much (1: not at all), for a game that sets its air or its far edge from the eye's distance.
  Which to use: action for a game on foot played from the sofa, orbit as the choice beside it; give the player both in
  the game's options, as Kharrow does. `chase()` stays the one for anything driven, and neither is for first person.
  None of this draws: the renderers get the same camera fields as before.
  `begin(E, cam, near, far, rect)` draws a frame from a camera in whichever renderer the box has. Two players:
  a camera each and a rect each (the screen's top half and bottom half), and the game draws its world twice.

**Pointing.** For a game played with a mouse as well as a controller (click to walk, click to act, a menu on the
right button). Nothing here draws or needs WebGL: it works the same in 2D through the game's own `project`.
- `Pointer({on(button, x, y), ok(), slop, hold, el})` tells a click from a drag (a drag turns the camera, so it isn't
  a click: more than `slop`, 6 px) and from a press held too long (`hold`, 450 ms); `button` 0 is the left, 2 the
  right. It keeps the browser's own menu off the canvas and leaves touch to pad.js. `ok()` says when clicks count
  (not behind a menu). With `touch: true` a tap that misses the drawn controls (pad.js's `onTap`) is a left click,
  `on(0, x, y, {pointerType: "touch"})`; a swipe isn't, and a touch held still for half a second is the right button,
  `on(2, …)`, for the menu of what can be done there. `hover(x, y)` is told where a mouse rests, a tenth of a second
  apart at most (`every`), again every `again` ms while it rests (the world moving under a still mouse), and
  `hover(null)` when it leaves the canvas or the page, the window loses the keyboard, or a button goes down: for the
  name of what's under it and a pointing hand, as Kharrow shows them.
- `Pick.ground(project, ground, x, y, w, h, x0, z0, out, far)` finds the spot on the ground under a point of the
  picture, from the game's own `project(x, y, z, w, h, out)` and `ground(x, z)`: a few steps of Newton's method from
  where the player stands, so hills and the camera's tilt need nothing of their own. `Pick.thing(project, list, x,
  y, w, h, {near, tall, base, ok})` finds the thing nearest the point, each judged by its foot and its height on the
  screen: as far as its drawn height up and down, half that across (a lamp is thin), 20 px at least.
- `Route({cell, reach}).find(walk(x, z), x0, z0, x1, z1)` is a way round what's in the way: A* on a grid of `cell`
  metres, no further than `reach` from the start, corners never cut, then straightened where the way is clear. A goal
  that can't be stood on (a click on water or a wall) becomes the first point short of it that can, on the line back. Its
  arrays are kept between calls, so a click makes no garbage.
- `Popup(parent, className)`: `show(x, y, items, title)`, a small menu of `{name, act}` at a point, kept inside the
  screen; `close()`, `open`. A press anywhere else, or Escape, closes it.

**Drawn by the processor.**
- `Palette(ramps, glowRamps)` has `cmap` (32 light levels × 256), `maps(fog, haze)` for darkness or a coloured
  haze, `near(r, g, b)`, `sprite(canvasOrBake)` (a sprite as indices), and `color(i)`.
- `Tex.make(fn)` makes 64×64 textures (`fn(u, v)` → an index), with `Tex.noise(seed)`, `Tex.fbm` and
  `Tex.shade(ramp, k)` to help.
- `Palette.tints(list)`: coloured light (see above); `Palette.remap(from, to)`: a sprite in other colours.
- `RayMap`: `open`, `move`, `floorAt`, `trace` (and what it hit: `hitI`, `hitFace`), `see`, `flow` (round what to
  `avoid`); per cell `tint`, `dtint`, `mask`, and the marks' `wdec`, `fdec`.
- `Ray`: `render`, `sprite`, `dot` (a speck; none right at the eye), `flush`, `blit`, `project`, `paste` (a view into
  a split screen), and `dim` (light lost with distance), `minL` (the darkest it gets) and `maxD` (how far it looks);
  `threads(n)`, `prime(list)`, `takeMissed()`, `helperMs`.
- `Marks(ray, map, max)`: `wall(i, face, x, y, z, stamp)`, `floor(x, y, stamp)`.
- `Ray` also: `dots(list, idx, size, full)` (a list of `{x, y, z}` specks at once: no number is handed over for each),
  `far` (how soon textures go over to their smaller selves).
- `Screen(canvas2d, canvasGL, useGL)` shows the picture: `size(w, h, cw, ch)`, `present(glow, vig)`, `show(ui)`;
  `planRay(probe, bench)` picks a `Ray` game's starting rung, its canvas (`show`) and its helpers; `heldRay(lines,
  fps)` is the ladder for a size or a rate held.

**The controller (`pad.js`).** Beyond the buttons and the left stick: `SofaPad.stick2()` (the right stick),
`SofaPad.trigger("rt")` (how far a trigger is pulled), `SofaPad.button("left")` (the D-pad itself, not the stick),
and `SofaPad.rumble(strong, weak, ms)`. These follow whichever controller was used last; each player's own are
`SofaPad.player(n)`'s (Several players, below). On a phone or a tablet the controller is drawn on the picture (Touch,
below).

**Smooth letters.** `L3.game({ lettering: { face: '"My Face", system-ui, sans-serif', weight: 700 } })` writes everything on
the picture in that font instead of the 5×7 pixels: each letter is drawn once onto the UI's own sheet (512×256, twice as fine
with WebGL), so it's still one draw call. `k` means the same (capitals 7 k high) and needn't be whole; small letters stay small;
figures are all as wide as each other. Under 480 lines the pixels write instead: a small letter there
is a smudge however it's drawn. The sheet is made again when the page's font has loaded. Shapes, with either lettering:
`panel(x, y, w, h, r, col, a)` round corners, `ring`, `dial(x, y, r0, r1, from, to, col, a)` part of a ring (0 is straight up,
clockwise: a cooldown, a level), `fade(x, y, w, h, col, a, way)` and `halo(x, y, r, col, a)`. Kharrow's HUD uses them all.

**Accents.** Both letterings have the letters of the other languages written in ours: á é í ó ú ü ñ ¿ ¡, ç à â ê and the rest of
Latin-1, with œ and … (curly quotes and long dashes are written as the plain ones). In pixels a mark stands two rows above
the line and its letter gives up its top row for the gap, so leave a line about 10 k. The smooth ones have a second half
of the sheet (512×512), made when the first of them is written: a game in English keeps the small one ("…" is on it too, where the face leaves room). That takes a moment
(3 ms on a fast Mac), so a game that knows its language says `lettering: { …, marks: true }` and has it from the start; twice as
fine, the taller sheet is some 2.7 MB more of the graphics chip's memory. Low2D's letters don't have them yet.

**A text box (`Speech`).** `new L3.Speech({ rows: 3, cps: 45, rest: 0.2, on })` says something a few lines at a time, letter by letter:
`say(text)`, `step(dt)` (true when there's something new to draw), `draw(ui, x, y, w, k, col, a, shade)`, and `press()`, which shows the
rest of this boxful (`"all"`), goes on to the next (`"next"`) or closes it (`"done"`). It waits at a full stop, and half as long at a
comma; `on(letter)` is for its sound; `cps: 0` shows each boxful at once, and `arrow: false` leaves out the arrow that asks
for a press (lines that go on by themselves). Lines break again when the picture's size
changes, and it goes on from the letter it was at. The panel behind it is the game's own; `height(k)` is how high the lines are.
`ui.wrap(s, k, room)` gives the lines of any text.

**What's written on the picture (`UI`, as `E.ui`).** A list of quads in the picture's own pixels, drawn after the
game's `draw()` with one call (through the 2D context where there's no WebGL): `begin(w, h)`, then `rect`, `frame`,
`line`, `disc`, `arrow`, `quad` and `text(s, x, y, k, colour, alpha, align, shade)` (the 5×7 pixel font Low2D
writes with, each of its pixels `k` of the picture's, a whole number: crisp at any size), `end()`. `width(s, k)` is a
line's width, and `fit(s, k, room)` the biggest whole `k`, `k` at most, at which it is no wider than `room`: a banner
crisp on a wide picture and still on the screen of a 4:3 tablet or a 720-line TV (Halogen's ran off both sides). `hold()` keeps
what's in the list so far (a map's lines, a panel) and `rewind()` goes back to there, so only what changes is built
again; build it when it changes (ten times a second is plenty), not every frame.

**Pictures on it (`ui.pictures()`, `pic`).** Icons, portraits, a card's face: coloured pictures on one sheet beside the letters',
drawn in the list's own order and in the same one call. `const P = E.ui.pictures()` (`{ size: 512, pixel: true }`: the sheet's side, a
power of two; hard edges for pixel art), `P.add("fern", canvasOrImage, 64, 64)` puts one there (keep it near the size it's
shown at), and `ui.pic("fern", x, y, w, h, a, flip)` draws it. `P.drop(name)` gives its place back; `add` says false when there's
no room, or the image isn't loaded. Adding is work (that piece is sent to the graphics chip and the sheet's smaller sizes made again), so add behind a fade
(with something in the list, or nothing is sent) or one a frame, and keep what a list shows on the sheet while it shows. A sheet of 512 (the safe size for a phone) is 1 MB here and 1.3 MB on the chip;
without one, a list draws exactly as before. A list that has pictures reads two sheets for each of its pixels.

**A game's own files (`Packs`).** For a game too big to be one page: a region's creatures, a chapter's words, fetched while it plays and
let go of again. `const P = new L3.Packs({ keep: 6, files: { "marsh.bin": { v: "3f9a", bytes: 812344 } }, open(bytes, name), close(value,
name) })`: the files are in `packs/` beside the game's page. `await P.load("marsh.bin", "reeds.bin")` has them open (behind a loading
screen, with `P.progress(…)`), `P.soon("hill.bin")` fetches one while there's time, `P.get(name)` is what `open` made of it (it may answer with a promise: a picture decoded), or null.
Past `keep`, the one used longest ago is closed; `hold(name)` keeps one that's on the screen and `release(name)` lets it go. `close`
gives back what `open` made: buffers on the graphics chip, pictures on a sheet. They open one at a time, a file that
stops coming is tried twice more, and one over 16 MB (`most`) is refused; for the box keep them to 1 MB or less, and name them `.bin` or `.json`.
This is the one place the engine asks for a file, and only for one in the game's own folder on the address the page came
from: it can't name another address, and an answer that sends it elsewhere is refused. A game's page still never asks for one
itself (`tests/test_box_games.py` checks both). Put `v` (the start of the file's sha256) on every file of a game that goes to
the site: a web cache keeps what it had at an address.

**A moment worth marking (`Confetti`, `Banners`).** Both write into `E.ui`, so they are part of the picture's one
call for what's written on it, and a frame of either makes no garbage.
- `new Confetti(n)`: n pieces of paper at most, in the picture's own pixels. `burst(x, y, count, power, colours, size,
  spread)` throws them up from a point in a fan, `rain(w, count, colours, size)` lets them fall from above the picture;
  `step(dt, gravity)` (it returns how many are still in the air), then `draw(ui)`. A piece turns as it falls and
  tumbles, its other side a darker shade.
- `new Banners({gap, on})`: lines that come in one after another, stack down from the top, stay and go. `push({title,
  text, col, hold})`, `step(dt)`, `draw(ui, w, h, k, top)`, `busy`; `on(i, banner)` as each lands (its sound). Big and
  dark-backed on purpose: it has to read from a sofa. Kharrow's level-75 moment is these two, a fanfare, and lights in its
  one mesh of see-through things: no draw call more than a quiet frame.
- `new Emblem(parts, hot)`: one flat mark (a skill's, a clan's) kept as three- and four-cornered pieces on a square
  from -1 to 1, so the same shape goes on a body's cloth (`onto(mesh, place, col, hi, ox, oy, oz)`), on the HUD
  (`draw(ui, x, y, r, col, a)`) and in a menu (`svg(col)`), sharp at any size. A banner takes one (`emblem`), and so
  does a slot of `Slots` (`show()` → `emblem`).

**The rest.**
- `game({...})` sets up the screen (16:9, as big as fits, `--u` a hundredth of its height for CSS), the tuning,
  the loop (fixed 60 steps a second, `wholeSteps`: a frame whose own length is a whole number of steps to within 1.5% takes exactly that many, so a screen that's 60 Hz or nearly (59.94, 59.79, 60.32) runs on its own beat with the same steps every frame (what frames off the beat left carried, it lets go of a twentieth of a step at a time, so a clock that wobbles doesn't build it up into a skip); any other frame's time is carried, never dropped, so a 50, 72, 75 or 144 Hz screen runs at real time, and there a frame that comes within a quarter of a step of a whole number of steps after the last takes exactly that
  many, never none and then two; `E.alpha` says how far into the next step a frame is), `#fps`, and the switch to
  2D if the GPU goes away. It returns `E`, with `mode`, `g3`, `flat`, `ui`, `rung`, `gov`, `rows()`, `retest()`,
  `setPicture()`, `ran()`: how it ran, in one line, and `tell()`: says it to the console (on the box only, once in
  five minutes at most; the engine also says it when the game is left), which is what "Send a report" keeps of a
  page. Call `tell()` at the end of a race or a level.
- `Input` and `Menu`: screens of `.item` elements. A screen can be a list, a `grid` of columns, a `row`, or
  `options` (◀ ▶ to change values).
- `Slots({grid, worn, size, act, items, places, wearing, show})`: what's carried and what's worn, as the elements of a
  `Menu` screen: a grid of slots (each an `.item`, so the arrows, A and B, a remote's keys and a tap all work it as they
  work any menu), and the places a thing is worn beside it. The game says what a slot shows (`show(item)` → title, kind,
  colour, a mark) and its menu's `choose()` what choosing one does; `render()` after anything changes. Kharrow's bag.
  `show()` may also give `pips`: small dots in the slot's lower left corner (the gems set in a thing), each a colour
  (0xrrggbb, or a CSS word or #hex; anything else is the slot's own colour) or `{col, hollow}` (hollow: a ring, an
  empty setting). `icon` (an `Emblem`) puts a picture in the slot instead of the words, which it keeps as its label.
  Pips are `<span class="pips">` with their place and size in their own style, in em so they go with
  the slot's lettering, and the slot is `position: relative` for them: a page needs no CSS. A slot without pips is
  the markup it always was, byte for byte.
- `Synth`: `play(name)` plays effects, `play(name, pan, gain)` from a place (left -1 to right 1, and how loud), and
  `define(name, fn)` adds your own. `song({seed, root, tempo, calm})`
  writes a tune from a seed and plays it. `drone("saw" | "noise")` is a sound that goes on (an engine, the wind),
  changed with `set(pitch, brightness, volume)`. When the page is hidden (another tab, a phone locked) the sound
  stops with the game's loop, and comes back with it: a game does nothing for that. A game with a sound context of its
  own has to do the same (Gloamwell's one line), or its music plays on in a pocket.
- `U` has small tools: `clamp`, `lerp`, `wrap`, `rand(seed)`, colors (`hex`, `shade`, `mix`), `time` and `ord`.

## No garbage

Script memory made while a game plays has to be cleared, and the collector stops the game to do it: a millisecond or
two on a desktop, a dropped frame or several on a Pi 3. `tools/games-bench.mjs --alloc` names the functions that
make it. What it found in Chrome 157 (V8), each measured in a loop of its own on this Mac:

- `Math.hypot(a, b)` makes about 31 bytes a call; `Math.sqrt(a * a + b * b)` makes none.
- `for (const x of list)` in a hot function made about 10 bytes a call, and a closure (`list.forEach(…)`,
  `list.reduce(…)`, an arrow function made inside the frame) is an object each time: Tidewing's `stepRacer` went from
  209 KB a second to 13 with loops by number and no closures.
- An array or object literal (`[w, h]`, `{x, y}`) is an allocation: return into something made once.
- A regular expression written in a loop (`/[quy]/.test(c)`) is a new one each time round: compare the letters.
- A message to a worker copies its typed arrays as it's sent, so the same ones can go again next frame; a `subarray`
  is a new thing each time (540 a frame, copying a picture's strips row by row): copy a pixel at a time.
- A call into a big function (one V8 won't inline) with fractional numbers as arguments makes each number anew on
  the heap: a mesh built again every frame through `put(x, y, z, …)` was 2.4 MB a second. Write the place into a
  typed array (`m.s`) and call with whole numbers only (`m.v(r, g, b, a, e)`): stores into typed arrays make nothing.
- Fields that hold fractions, typed arrays, `Math.sin`, `exp`, `atan2`, `sqrt`, `max`, `min`: none.
- For its first 20 to 30 seconds a game makes several times more (V8 is still compiling its hot code, and what
  isn't compiled yet makes every number anew): the harness waits 25 s before it measures.

## Several players

Every controller is a player, numbered in the order they come: as each one connects, and when several turn up at
once (a browser shows a page every controller at its first press) the one pressed first is player 1. Someone can
join at any time. A player whose controller goes away (switched off, flat) keeps the number, and the first
controller to come back takes the first place free, the same kind of controller first. The one-player calls
(`SofaPad.held`, `input.held`, `input.stick`…) follow whichever controller was used last, so a one-player game
works with any of them.

```js
const input = new L3.Input({ keys: KEYS, top: () => menu.top(),
  on: (b, how, who) => { },      // who: the player whose controller it was (1, 2, …), or 0 for a key (keyboard, remote, phone)
  joined: n => addPlayer(n),      // a controller became player n (someone new, or back)
  left: n => holdPlace(n) });     // player n's controller went away
const p2 = input.player(2);       // the same object for good: it reads nothing until someone is player 2
p2.held("left"); p2.stick(); p2.stick2(); p2.trigger("rt"); p2.button("up"); p2.rumble(0.6, 0.3, 120);
p2.label("a"); p2.kind(); p2.connected(); p2.active();
input.players();                  // the numbers of those who have joined so far
```

Without Low3D it's pad.js alone: `SofaPad.players()`, `SofaPad.player(n)` (with `n` and the same calls, `on(h)`
among them, for that controller's own presses), `SofaPad.on("joined", p => …)` and `SofaPad.on("left", p => …)`;
`SofaPad.on((b, how, p) => …)` hears every controller and says whose it was. The box turns every controller's
presses into keys; while any of them is in use (a direction held included), those keys are dropped as before.

## Touch: phones and tablets

A game opened on a phone or a tablet (the box's page games, and the same pages in the arcade on edgeventure.uk)
notices by itself and is played by touch: a controller drawn on its own picture, read by the game as one more player
under the button names it already reads. Nothing in a game's rules changes for it. It's pad.js's `SofaPad.touch`.

- **When it shows.** On a coarse pointer (a phone's or a tablet's screen) from the start, otherwise at the first touch
  (a laptop's touch screen); a mouse is no touch. A controller picked up or a key pressed hides it again, the next
  touch brings it back. Never in `#demo`, never on a page with no layout (the graphics check).
  While it's in use the page's `<html>` has the class `sofa-fingers`, for a menu's own CSS (rows a finger can hit,
  no line of a controller's buttons).
- **What it is.** A standard gamepad of pad.js's own (`id` "Sofa touch"), joined as a player at the first touch:
  `SofaPad.on`, `held`, `button`, `stick`, `stick2`, `trigger`, `rumble`, `label` and `player(n)` all work for it,
  and Low3D's `Input` and Low2D's `Control` with them. It's no source of the box's echo keys (`SofaPad.real()`: a
  controller of its own), so a keyboard on a tablet isn't held back. Its labels are the letters drawn on it (A, B, X,
  Y, LB … and II for Start), so a game's "A CARRY ON" still says what to press.
- **On the box and on computers nothing changes.** No touch screen: nothing is shown, drawn, joined, stored or
  asked for, and the engines' cost is one call a frame (`touch.frame()` saying no). Nothing of the page is laid over
  the picture on a phone either: the controls are drawn in the game's canvas by whatever owns it, and the only page
  element (the line under a 16:9 picture on a phone held upright) is outside the picture. Measured: pad.js's own
  frame with no controller is about 30 ns before and after (node, two million frames), and `tools/games-bench.mjs --box
  pi3`, before and after taken in turn, gives every game the frame rate, draw calls and triangles it had.

**A game's layout** is data, in a block of its own after the engine's scripts:

```html
<script>/* touch: … */
SofaPad.touch.layout({ stick: "stick", buttons: [["a", "JUMP"], ["x", "STRIKE"], ["b", "DASH"], ["y", "SHIELD"], ["lb", "HEAL"]], tilt: "x" });
</script>
```

- `stick`: `"stick"`, a floating left stick (where the left thumb lands, anywhere on the left half), `"dpad"` (fixed,
  four ways: menus, grids), `"lr"` (◀ and ▶ in the two bottom corners, the buttons over ▶: a game that only steers
  left and right, such as Neon Dodge, keeps them beside its road) or `"none"`. `look: true`: a drag on the right half, off the buttons, is the right
  stick (aiming, turning).
- `buttons`: what each is called in this game, the first the big one in the bottom right corner, up to four round it
  (spread so a thumb finds each), three more on a ring outside those. A thumb rolled from one to the next presses
  that one. `top`: small ones beside the pause button, for what's seldom pressed (Gloamwell's GEAR, Kharrow's BAG), clear
  of the corners where games keep their maps.
- `pause`: the button at the top middle presses Start (`false`: none, for a game that has no pause). `pauseAt`: how far across the top
  it sits, 0 to 1, where the middle is in use (Cosmic Cascade's gems come in there). `column: true`: the buttons one above another,
  for a narrow strip beside the play.
- `tilt`: what tilting moves when the player turns it on: `"x"` (steering), `"xy"`, or `false` (no tilt option).
- `none: true`: nothing drawn (Pair Up's cards are tapped, and the II it draws at the top right pauses).
- `sets` and `touch.use(name)`: other layouts a game switches to.
- `SofaPad.touch.stay = true`: one plays by touch beside another on a controller, so what the controller presses doesn't put the
  controls away (set at the start of such a game, false at the title).

Every game on the box's list has one (`tests/test_box_games.py` checks it, and that the game reads each button it
shows): racers and fighters a stick and four to seven buttons, the puzzles a D-pad, Rune Tactics none (its tiles are
tapped, and a D-pad would cover them), Ironmaw and Void Drifter a right thumb to aim with.

**Drawing it.** `touch.frame(covered)` each frame says whether to draw now (`covered`: a menu is over the picture,
which is tapped instead), then `touch.draw(paint, w, h)` draws through `paint.disc`, `ring`, `bar` and `text` into a
picture `w × h` laid over the element given to `touch.attach(el)`. Low3D adds them to `E.ui` after the game's own
writing on the frames they show and takes them off after, so a game's held list is as it left it (`touchPaint(ui)`;
the UI's sheet has a big disc and a ring for them); Low2D draws them after `hud()` in its letters. A game of its own
calls `touch.draw2d(ctx, w, h, text)` at the end of its frame (Gloamwell).
A game that puts its own words or pictures on the buttons writes on `touch.ctl` (each has its `label`, `word`, `col`, and its
place `x`, `y`, `r`): what's written stays until another layout or set is used.

**Menus take a mouse too.** The `.item` under it is the one chosen, a click takes it as a tap does, and a finger drawn
along a list that scrolls (`overflow-y: auto`) scrolls it; nothing for a game to do but give its long lists that.

**Menus are tapped.** Low3D's: an `.item` tapped is chosen; on an option, the left half of its value goes back one
and the rest on (round from the last to the first); a screen with a way back gets a **◀ Back** at its top left, and a
screen that's worked with another button too names it (`touch: [["x", "Salvage"]]`: a button beside ◀ Back that
presses X a moment, `touch.press("x")`, as Kharrow's bag and saves do). Low2D's:
taller rows where they fit, "TAP TO CHOOSE", a **◀ BACK** at the panel's corner, and a tap outside the panel goes
back. Gloamwell's main menus (the title, the saves, the classes, pause, options) note where their rows are as
they're drawn and have no controls over them (X on the saves would let one go), and a tap on a row is the presses that
would reach it, then A; its other screens are worked with the stick, OK, BACK and the pages (a set of its layout's).
A Low2D game's own screen worked by tapping alone says so with `covered()` (Cosmic Cascade's puzzle map, its pilots, its results).

**A game's own gestures**, where they help: `touch.onTap(fn)` hears a tap or a swipe that missed the controls (page
pixels; true when taken). `touch.onTap(fn, {hold: true})` also hears a hold, `{kind: "hold", x, y}`, a touch still
for half a second, even where the stick or the look would start: taken, that touch steers nothing more and is no
tap when it lifts. `touch.onTap(fn, {mouse: true})` hears a mouse's click as a tap too (Low2D asks for that; Low3D's
menus and pointer have a mouse of their own). Low2D passes them on in the picture's pixels: `tap(x, y, G)` and `swipe(dx, dy, x, y, G)`
in `game({...})`, and `G.press(b)` presses a button for the fixed steps' `take()`. Rune Tactics: a tile in reach
tapped is walked to, a foe tapped is aimed at and tapped again is struck, a finger that slides or rests moves the aim
and strikes as it lifts; it draws three buttons of its own (back, the turn's end, the menu) and has `covered()` true. Cinder Knight: on the road, in the forge
and at a stage's end, what's tapped is chosen and tapped again it's done; `covered()` is true on each. Cosmic Cascade: tap a column (tap it again:
slam), swipe to move, down to slam, up to hold; with two boards there is no D-pad (its set `versus`), its buttons stand in the strip beside them, and what's tapped while the board clears is kept for the next gem. Neon Dodge: a tap goes towards the finger, and a swipe
changes lane as soon as it's plainly one, before the finger lifts.

**Tilt** is off until the player turns it on: **Tilt** in a Low2D game's options (`optionItems()` adds it on a touch
screen with a sensor), a Low3D options screen with `tilt: "Tilt to steer"`, and Gloamwell's options.
`touch.tilt(on)` asks for the sensor where the browser asks (iPhone and iPad: from a tap, so
the option asks as it's tapped; a choice kept from before asks at the next tap) and keeps the choice for that game.
Down, from the device's angles, turned into the screen's own (held either way up, or upright); left and right are
against level, forward and back against how it was held when tilt came on. A thumb on the stick wins over it.

**Vibration** stands in for rumble: `rumble()` on the touch player buzzes (`navigator.vibrate`) as long as the rumble,
a faint one not at all. iPhone Safari has none.

**Screens.** Every page says `viewport-fit=cover`, and the controls keep inside the screen's safe areas (a notch, the
home bar). A 16:9 picture on a phone held upright is letterboxed with a line under it: turn the phone on its side.
The first tap asks for the full screen where the browser gives it (not an iPhone's; once: leaving it is the player's;
never in a frame or an installed app). On a touch screen a page also points at its home-screen app: each game's folder
has `app.webmanifest` (full screen, on its side) and `icon-192.png` / `icon-512.png`, the game's two letters in these
letters over its colour, made from `games.json` by `python3 tools/game-apps.py` (run it after adding a game; `--check`
says what's out of date).

Tried in Chrome's phone and tablet emulation, with touches made by hand: not yet on a real phone or tablet.

## Playing by itself, and the games check

A game opened with `#demo` at the end of its address plays by itself: an attract mode that takes no controller and
keeps nothing (no saves, records or settings), and says so with `window.SofaStats.demo = true`. The games check
uses it to measure each game playing. In a Low3D game the engine sets `E.demo` and makes `window.SofaStats` (its
`ready`, `tier`: the mode and rung, `fps`: frames drawn a second, and `workMs`: its work a frame drawn); the game
sets `demo`. A game of its own sets `window.SofaStats = { demo: true }`, with `tier`, `fps` and `workMs` if it has
them. Tidewing rides behind a rival, Cosmic Cascade drops its own gems, Micro Drifters' car drives itself and
Shadow Heist's thief wanders the level.

The games check is in the graphics check ("Games check", or `probe/#games`; `&run` starts it, `&secs=N` measures N
seconds a game, `&only=id+id` checks those alone). It opens each game in `games.json`'s `games` in turn, in a frame
of its page with `#demo`, lets it settle, and times 15 s from the game's own window: frames a second, late frames
(more than 25 ms apart), the slowest, the game's work each frame (its requestAnimationFrame callbacks), memory
(the box's free memory from the agent, and the page's script memory where the browser gives it exactly: Chromium
can round it and refresh it only every 20 minutes, and the check notices), and what `SofaStats` says. The frame can't take the keys and the game sees no
controller, so B stops the check and nothing starts or saves. On a Pi 3 it is the measure of each game.

## Low2D: the 2D engine

`low2d.js` is loaded after `../pad.js` and `../low3d.js`, and builds on Low3D: its probe and processor test, its
`Input` (the controller first, every controller a player, the box's echo keys dropped), its `Synth`, its `Governor`,
`#demo` and `window.SofaStats`, and `#slow=N`. What it adds is the 2D part, the same for every game on it, so they
all have the same menus, pause, options and saves, the same controller handling, and the same tuning to the box.

### What it promises every game

- **A pixel picture**, 480×270, drawn crisp. On a 1080p TV it's 4 times as big exactly (on 4K, 8); where a whole
  number doesn't fill enough of the screen (a 720p TV: 2.67) it's as big as fits, still without smoothing. The
  screen is measured with the picture folded away (a canvas still 480 pixels wide made a phone held upright lay its
  page out wider than the phone, and the picture ran off its side).
- **Smooth letters**, at the canvas's own sharpness. The world is drawn at 480×270 on a canvas of its own and copied up
  once; the HUD, the touch controls, menus and the fade are drawn straight onto the game's canvas, which has `k` of its
  pixels to one of the picture's (`G.ink.k`; 4 on a 1080p TV, 2 on a box that starts light, a whole number wherever the screen's is). A game changes nothing: it still
  draws in 480×270, and every line is as wide as it was in the pixel letters. A word written in `draw()` is kept and
  written just after the world is copied up, through the camera's zoom and tilt, so it lies over everything `draw()`
  drew: what has to dim or cover words belongs in `hud()`. A canvas of a game's own keeps the pixel letters, and
  `reflect` works in `draw()` only. Pixel letters stay on a picture under about 900 of the screen's pixels wide, where the
  browser draws everything itself, and on a Pi 3 or a board with 1 GB, where nobody has measured them yet: `#letters=smooth` (or
  `game({letters: "smooth"})`) asks for them there, `#letters=pixel` for the others. When frames come late and the
  game's own work isn't why, the letters lose sharpness before the look goes down a rung; after 20 calm seconds a step
  comes back (twice at most), and what they settled at is kept with the box's tuning.
- **A fixed-step loop**: the game's rules run 60 steps a second whatever is drawn. A frame that comes a whole
  number of steps after the last takes exactly that many (no judder at 60 or at 30). `G.stop(ms)` holds the world
  still for a moment (hit-stop) while the picture goes on (a press made meanwhile is as fresh when play goes on: `take`
  goes by `G.clock()`, which stands still too); `G.shake(k)` shakes it, a pixel at the least, where `draw()` adds `G.ox` and `G.oy` to its camera (Options: off, gentle, full; off to
  start with on a device set to reduce motion, and a game with its own shake asks the same).
- **Three looks and two paces, held steady.** A game reads `G.tier` and decides what each means for it:
  - *light*: the light map at a quarter of the screen's size, smoothed; a few coloured glows; fewer particles; two
    background layers;
  - *full*: the light map at half the size in dithered steps (the pixel look); every glow; three layers; depth (a
    block's far face receding into the screen); a layer in front of the camera; reflections in still water;
  - *rich*: as full, with the light at the screen's own size, smooth, and more particles, glows and weather.

  Each is drawn at 60 frames a second or a **steady 30** (a frame on every other refresh, never one late). A steady
  30 is better than an uneven 60, so on its own a box goes rich 60, full 60, light 60, then full at a steady 30 (twice
  the time a frame is room for the full look), then light at 30, and **never below 30**.
- **The box picks.** A Pi 3 (its GPU, or any 1 GB ARM board) starts light at 60 and goes no higher at 60; a slow
  processor (the test, as `#slow` makes it) starts light and may climb to full; a fast one with a real GPU (a
  desktop, a Pi 5) starts rich; the rest start full and may climb. The box's test runs once for every game on the
  engine (kept as `sofa:box`); each game keeps where its own governor settled.
- **The governor steps down before a stutter shows**: it judges each 2 s by the 90th percentile of the frame's own
  work, and goes a rung down when that passes 70% of the frame, or when more than 6% of frames came late. After three
  calm windows (none late, under 35%) it goes a rung up, but never back to a rung that failed twice.
- **Options in every game**: music and sounds, rumble, screen shake, **Look** (for this box, rich, full, light)
  and **Frames** (for this box, smoothest at 60, steady 30). The same choices work in the box's browser, in Sofa, or
  on a website: "for this box" is the auto-detect.

### A new game, from the start

```html
<canvas id="c"></canvas>
<script src="../pad.js"></script><script src="../low3d.js"></script><script src="../low2d.js"></script>
<script>
const L2 = Low2D;
const G = L2.game({ id: "my-game", canvas: document.getElementById("c"),
  keys: { " ": "a", x: "x" }, keyNames: { a: "SPACE" },          // keys beyond Enter, Escape and the arrows
  on(b, how, who) { },                    // presses the menus didn't take (who: the player, 0 for a key)
  ready(G) { menu.show("title"); },       // after the box's tuning
  tier(G, t) { light.size(t.light); },    // the look or the pace changed
  update(dt) { },                         // 60 times a second
  draw(g) { },                            // the world: through the camera's zoom and tilt
  hud(g) { } });                          // over it, never zoomed
const pad = G.control();                  // what a fixed step reads: pad.x(), pad.held("a"), pad.take("a", 120)
const menu = new L2.Menu(G, { top: "title", screens: { title: { items: [{ t: "PLAY", act: "play" }] },
  options: { title: "OPTIONS", back: "title", items: L2.optionItems() } }, choose(it) { } });
G.menu = menu;
G.start();
</script>
```

Cinder Knight keeps its rules (the knight's moves, the stages and what's in them) in a script of their own before
the game's, so the tests can play every stage in node with the game's own physics.

### The parts

- `game(o)` → `G` (`o.tap(x, y, G)` and `o.swipe(dx, dy, x, y, G)`: a touch screen's taps and swipes off the
  controls, in the picture's pixels; `G.press(b)`: a button pressed as if on the controller):
  `g` (the canvas's 2D context), `tier`, `gov`, `control(n)`, `input` (Low3D's), `synth`,
  `shake(k)`, `stop(ms)`, `fade(fn)`, `zoomOn(z, x, y)` and `tiltBy(a)` (the camera's moments: a boss walks in, a
  hard blow; off with screen shake), `rumble(s, w, ms, who)`, `label(b)` (a button as the player knows it: A or ✕,
  or the key's name), `options(o)`, `rows()`, `ran()` (how it ran, in one line) and `tell()` (says that line for the
  box's report: the engine does it every five minutes of play and when the game is left, so a game needn't).
- `Control`: one player's controller and, for player 1 and "anyone", the keys: `x()`, `y()`, `held(b)`, and
  `take(b, ms)`: a press kept a moment, so a fixed step never misses one (and a jump pressed just before landing
  still jumps). `x()` and `y()` lean as far as the stick is pushed, all the way from three quarters. A press the menu
  took is never the game's, and neither is one `on()` answers with `true`. `stick2()` is the right stick.
- `G.sit([pads])`: who's playing (a controller's number, or 0 for the keys, the remote and the phone); the title
  clears it. One player is heard on whatever's in their hand; with more, each has their own, and stays with it while
  another is down or finished. `G.lead`: who pressed or tapped last (who chose to play sits first); `G.pair()`: two to
  play at once from a menu, `[first, second or null]`. `G.joins(who, ms)`, for A on a choosing screen or Start in
  play: the first player's own number when a new player has sat down (give it to them: they may have changed hands),
  or `null` when it's the one already playing, with another thing in hand; give `ms` in play, where someone who goes
  over to a controller and presses Start means to pause. `control.press(b)`: a tap on that player's own part.
  `G.here(n)`: controller n is connected.
- `TileMap(w, h, ts)`: tiles drawn once into 256-pixel chunks and copied after. `paint(g, x, y, kind, map, px, py)`
  draws a tile (it can look at its neighbours); `flags[kind]` says `SOLID`, `ONEWAY` (a ledge you jump up through)
  or `HURT`. A changed tile (a wall broken, a ledge crumbling) is drawn again where it is, not its whole chunk.
  `move(body, dx, dy, drop)` moves a box through it (never through a wall, however fast); `touch`, `ground`,
  `solidAt`. `drawDepth(g, camX, camY, vw, vh, k, colour)` draws the blocks' far faces, each chunk's shape smaller
  towards the middle of the view, so a platform shows its side as the camera passes.
- `art(rows, palette)`, `sheet(frames, palette, {ax, ay})` (each frame facing both ways, with a flash copy),
  `put(g, sheet, frame, x, y, face, flash)`; `flip`, `silhouette`, `outline`. `turn(g, back, front, k, cx, cy, lift,
  dim)` draws a card, a tile or a coin turning over: `k` from 0 (its back up) to 1 (its front up), narrowed as it turns
  in whole columns and lifted a little at the half-way, `dim` darkening the side turning away; nothing made a frame
  (Pair Up turned its cards with it).
- `Layer(w, h, paint, {k, ky, y})`: a strip drawn once that scrolls at its own pace (0 far … 1 the world; over 1, a
  layer in front of the camera). `gradient(w, h, colours)` for a sky.
- `Particles(max, dots(colours))`: a fixed pool drawn from a sheet of dots (each colour at four strengths and three
  sizes); `k` and `cap` follow the look. `emit(x, y, n, {c, v, a, sp, life, g, drag, s, up, bright})`.
- `Light(G)`: the dark with a hole cut for each light (`begin(fill, fresh)`, `cut(x, y, r, k)`, `end(g)`; a see-through
  fill lays over the last frame's dark, so it builds up where no light has been: `fresh` clears it first, so the dark is
  the fill's own), coloured glows
  added on top (`glowOf(r, rgb, a)` once, then `glowBegin`, `glow`, `glowEnd`: as many as the look allows), and
  bursts of light (`pulse(x, y, r, life, glow)`).
- `Shade(G)`: the world lit in colour, for the full and rich looks: a picture of the light at half the screen's size that
  the world is multiplied by. `bake(canvas, w, h, dark, paint)` makes a level's still light once; each frame `begin(base,
  camX, camY, dark)` copies it and gives back a canvas to add what moves to, in world pixels, and `end(g)` lays it over the
  world. `fan(x, y, a, half, range, stop, past)` is how far light gets round a point before a wall stops it, and `pool(g,
  x, y, fan, r, [r, g, b], k)` fills that with light fading out. `corners(g, w, h, a)` darkens the picture's corners a
  little. Keep a fan while what throws it stands still. Shadow Heist, Cinder Knight and Pair Up use them; the light look keeps `Light` or its own.
- `Paint`: pictures painted a pixel at a time, made once: `fill(w, h, (x, y, d) => colour)` a canvas; `board(w, h)` one to paint a few
  lines at a time (`.u` its pixels, `put()` shows them on `.c`). `hex("#rrggbb")` a colour as a number, `hexes("0a1030 1a2a5e")` a ramp of them,
  `tone(ramp, t, d)` a place along it dithered by `d`, `mix(a, b, t)`; `noise(x, y)` smooth, `rnd(i, j)` the same number for the same two;
  `ellipse` and `line` distances, under nought inside. Written only, never read back. Cosmic Cascade's skies and gems are made with it.
- `new Solid(parts, {mats, size, k, n, sun})`: a thing with height, seen from above (a ship, a rock, a machine), made of shapes,
  discs and lines in its own units and painted at `n` angles with the light always from the same side, so that each way it
  turns shows another flank. `step(ms)` works at it for about that long and is true once every angle is there (`step(ms, i)`
  for one); `turn(i)` paints one at once, `draw(g, a, x, y, alpha)` puts it there facing `a`. With `first` and `kept`
  it keeps only that many angles, from that one on (a ship that only sways in a hangar). The parts and materials are
  set out over the function. Void Drifter's ships and foes are made with it.
- `Puffs(max, colours)`: soft smoke, dust and steam (`emit(x, y, {c, r, to, life, vx, vy, a})`, `step`, `draw(g, cx, cy)`,
  `tier(t)`); `new Clouds(seed, cover).draw(g, x, y, a)`: the shadows of clouds over the ground, without a seam.
- `pics({name: "rows"})` gives `pic(g, name, x, y, colour, alpha, scale)`: a HUD's small pictures from rows of characters
  (`c` the colour, `w` white, `d` darker), each made once for each colour.
- `reflect(g, x, y, w, h, alpha, t)`: still water, mirroring what's over it in slices that sway.
- `font` (5×7, with ✕ ○ □ △ ◀ ▶ ♥ ★ in it): `text`, `shadow`, `center`, `width`, `fit(s, sc, room)` (as `UI.fit`),
  `wrap`, `colour(css)`;
  `Label(w)`: a line kept, and drawn once and copied after where letters are pixels; `badge(g, G, b, x, y)`: a button in a little box.
  A new sign needs its rows of pixels and its strokes (`STROKES`); a test holds the strokes inside the pixels' box.
- `Menu(G, {top, screens, choose, changed})`: title, pause, options and the rest in one look, worked with the
  controller (◀ ▶ change an option), the keys, a mouse (over a row, a click), and taps on a touch screen, where its
  rows are 44 of the page's pixels high or as near as the picture has room for (a long list in two columns, where its
  words fit); Back on the top screen is the box's (it leaves the game). `optionItems(extra)` are the engine's options (and Tilt, on a touch screen with a sensor).
- `Store(id, fresh)`: what's kept on the box (`data`, `save()`), never written in `#demo`.

### Checking a 2D game

Every game on Low2D says how it ran, as the 3D games do: `cinder-knight ran: 2D light rung 2 of 4 480x270, 60 fps
over 212 s (wanted 60, lowest second 57), 3 of 12720 frames late, worst 41 ms, work 4.2 ms (most 19); …; letters pixels`. On the box
a page's console errors are what "Send a report" keeps of a page, and that line is the only measure there is of a
real Pi: every five minutes of play and when the game is left, never off the box, never the demo. Gloamwell, which
has an engine of its own, says the same (`gloamwell ran: FX 1 480x270, …`).

All of them as a stand-in Pi 3 (`tools/games-bench.mjs`, an Apple A18 Pro: **not a Pi's numbers**; each game playing
itself for 10 s, its work made 20 times as long). None lays anything of the page over its picture.

| | frames a second | late frames | work a frame at ×20, ms: median / 95th | its picture filled a frame, in screens (calls) |
|---|---|---|---|---|
| Cinder Knight (before it was made over) | 60 | 0 of 602 | 4.1 / 8.1 | 5.26 (49) |
| Cosmic Cascade (before it was made over) | 59 | 1 of 591 | 2.2 / 6.2 | 3.45 (111) |
| Micro Drifters | 60 | 1 of 601 | 2.2 / 6.2 | 2.03 (29) |
| Neon Brawler | 59.3 | 2 of 595 | 4.1 / 6.2 | 3.9 (158) |
| Rune Tactics (before it was made over) | 60 | 0 of 600 | 4 / 8 | 1.59 (107) |
| Shadow Heist | 58.1 | 3 of 581 | 4.1 / 10 | 3.38 (67) |
| Void Drifter | 59.9 | 0 of 600 | 0.1 / 2.2 | 4 (4) |
| Neon Dodge (before it was made again) | 59.9 | 0 of 602 | 0.3 / 0.8 | 2.22 (229) |
| Sky Hop (before it was made again) | 60 | 0 of 601 | 0.2 / 0.6 | 1.56 (127) |
| Gloamwell (its own, before it was made over) | 4 to 20 | nearly all | 38 to 80 / 132 to 1245 | 2.26 (124) |
| Pair Up (before it was made over) | 58.3 to 59 | 4 to 7 of 590 | 2.1 / 4.2 to 6.1 | 1.5 (30 to 38) |

Pair Up came onto Low2D after the rest of the table was made (it was cards on the page before). Its row is from a
busier computer, read twice with Cosmic Cascade between (which read 56.7 a second there, 6 late, against the 59 and 1
above): its late frames are the computer's, and its work a frame is half Cosmic Cascade's.

Gloamwell's row is not like the others, and it doesn't mean Gloamwell is slow. `#slow` in Low2D and Low3D waits out
the script's time; Gloamwell's own `#slow` first makes the browser finish drawing the frame (it reads a pixel back)
and waits that out 20 times over too. Drawing isn't the script's work, a Mac doesn't draw as a Pi does, and the
figure swings from run to run. Without `#slow` its script is 0.5 ms a frame here (1 ms at the 95th), and it fills
fewer screens of its picture than five of the games above it. What the stand-in can't price for any of them is the
drawing itself (the last column): that is for the Pi's own line to say.

**Gloamwell's looks.** It keeps its own loop and takes from the engine only what the computer is (`Low3D.probe` and `bench`), the smooth
letters (`Ink`) and the light (`Low2D.Shade`, `pool`, `fan`, `corners`). `K` is the canvas's pixels to one of its 480x270: 1 on every
Raspberry Pi and wherever no graphics chip is known, and there the picture is drawn as it always was. Where frames come late K goes
down first, then the light, and only then half the frames. `FXQ` goes from 0 to 2 as before, and to 3, light in
colour with walls that stop it, only where the computer was measured quick enough. `#letters=smooth` or `pixel` and `#fx=0` to `3` ask for
one. Its creatures are drawn by code (`FIG`, a pen that shades by the lie of each part) into twelve poses, each made into a picture
before it's wanted. One can take a Pi 3 a tenth of a second, so a worker (`HAND`: the same code, on another core) makes them while you play:
this floor's, then the next guardian's, then the next zone's. Until one is there its nearest pose is drawn. A browser that refuses the
worker has them made between floors and in the menus.
`tests/test_box_gloamwell.py` plays it in node: its rules, a save from before, every zone, guardian and
screen in both looks, and the worker.

`#fps` shows the frame rate, the look, the pace and the work a frame; `#tier=light|full|rich` and `#pace=60|30` hold
them; `#slow=N`, `#demo` and `#test` work as in Low3D. Cinder Knight (made over, on an M4
with a GPU): 0.5 ms a frame on the light look, 0.7 on full; as a stand-in Pi 3 it plays through all four
lands (104 s) on the light look at 60, 6 of 6194 frames late (the page before it 5 of 6207), 4.1 ms of work a frame, 8 at
the 95th (4.1 and 6.2), 5.21 screens filled in 91 calls (5.11 in 57); held at the full look and 30, 8.1 ms and 20 (24 at the
99th, of 33.3). Its longest frames are a stage made behind the fade, 270 ms (183 before). Its figures are drawn as it starts,
about 0.13 s on that computer: longer on a Pi 3, not timed on one. Its worst moments are the bosses: about 0.15 ms of script a frame on the
light look, 0.5 at the 95th. Micro Drifters, racing by itself: 0.16 ms on the light look,
0.25 ms on full and rich; with `#slow=20` it holds 60 on the light look, 3.6 ms of work a frame on a day track,
5.6 ms in the night's storm (lamps and headlights in the light map) and 8.2 ms in the blizzard. A track is painted
as it loads (about 0.1 s here; longer on a Pi 3, not yet timed on one, behind the fade).
Shadow Heist: about 0.45 ms of work a frame here; with `#slow=20` a heist holds the light look at 60 (5.6 ms a
frame). Its light map is worked out a tile at a time when a lamp, a door or smoke changes it, and scaled up once
then, so a frame only copies it (scaling it each frame cost more than the rest of the drawing).
Rune Tactics: 0.31 ms a frame on the light look, 0.47 ms on rich; with `#slow=20` it holds the light look at 60
(4.1 ms a frame, 8.1 at the 95th, 1.42 screens filled in 165 calls). Its field is painted once, a pixel at a
time, behind the fade, and a tile again only when it burns or freezes, twenty rows a frame. A figure is drawn in shades of its
materials and coloured for the land it stands in, twelve poses each way, before the battle opens; what stands in front of it is
copied over it from the painted field. What a blow would do is the rules themselves, played on a copy of the battle (`foresee`).
Pair Up (made over): with `#slow=20` its biggest board, a card turned as often as it can be, holds the light look at 60 (4.1 ms a frame,
6.9 at the 95th; the page before it 3.6 and 6.5); the full look is 6.8 and 11.6. The table, its light and every card at rest are one picture,
drawn again only round a card that's taken up or put down; the board's picture is painted a line or two a step while the first cards are
turned, and whatever a pair will need as it's found is made with the board. Making a board takes up to 0.6 s there, behind the fade.
Void Drifter: 0.1 to 0.5 ms a frame here; with `#slow=20` it holds the light look at 60 (4 ms a frame, 5.3 ms in
the Dreadnought's fight). Its ships are drawn at 32 angles once, from their outlines, a pixel at a time.
Cosmic Cascade (made over): the stand-in Pi 3 holds the light look at 60, 4.1 / 8.1 ms a frame (median and 95th; 4.1 / 8 before), and
draws 1.94 screens a frame where the page before it drew 3.46: the sky, the glass and the frame are one picture there, and the gems at
rest another, mended only at a cell where one comes or goes. A sky is a function of a pixel's place: painted once
behind the fade (about 40 ms on a fast computer) and kept, or a few hundred pixels a step while play goes on under the last one, as the
light look always does. Its board's rules are one block of plain functions (`resolve`, `drop`, in
the page's first script, `CascadeRules`) that the puzzle boards were found with: a search, run once outside the game, kept the
boards that have a way to clear them, and the game's checks solve each one. Its hint is the same search, some drops a step.

## Checking a game

- **`node tools/games-bench.mjs`** (from the repository; node and Chrome, nothing else) opens each scene of each
  game in a Chrome of its own, WebGL 1 only, at the box's screen size (1920×1080, pages at ×2), three times: timed
  as the stand-in box (the game's work made 20 times as long with `#slow=20`, about a Pi 3 B+ against a fast
  desktop core: frames a second, the time between frames at the median, 95th and 99th percentile and the worst,
  the work a frame, draw calls, triangles, vertices, uploads, 2D pixels filled); at the computer's own speed with
  nothing counted (garbage a second, the collector's pauses, the layers lying over the game's picture and their
  pixels; `--alloc` and `--profile` name the functions); and with every fragment shader's output swapped for a
  counter (fragments shaded a frame, opaque and see-through). `--games`, `--scenes`, `--secs`, `--hash rung=4`,
  `--shots DIR`, `--json FILE`, `--root OTHER/deploy/sofa-box` (another checkout: before and after), `--box
  pi3|pi4|pc`. It cannot be a Pi: the GPU is the computer's own, so GPU time isn't measured, only what costs a VC4
  time. Every number it prints is that computer's.
- **`node tools/kit-sheet.mjs`** pictures the kit: every thing on the maker's kit screen, at the details it takes,
  under one light, on one sheet (`--things fir,oak`, `--details`, `--seed`, `--row` for five seeds side by side,
  `--light`, `--root before=… --root after=…` for two checkouts side by side). For looking at the kit after a change
  to it. Like the look bench it is this computer's GPU: what the kit builds, never how fast a box draws it.
- **`node tools/game-art.mjs`** takes each game's pictures for Home and the Games page from the game itself: the one
  behind the page, a row's small copy and a square face (`home/art/games/`, `small/`, `icon/`). A game's moment is its
  recipe in `tools/game-art.json` (playing itself, or stood somewhere with its writing put away; `--try 4,9,15` looks
  for one). A new game needs a recipe, its pictures, and its facts in `games.json` (`kind`, `shelf`, `dim`, `with`,
  `line`); and if it keeps a save, a few lines in `games/shelf.js` so its card can say where it was left.
- **`node tools/look-bench.mjs --game wyrd`** pictures a game rather than timing it: the same places each time
  (`tools/look-places.json`, in sets: Kharrow's `hearthrim` (the square, the well, the smith, a house front, the west
  houses, the Maw's edge), `maw` (two of its floors) and `regions` (each region's camp and its open country); where to
  stand, how long to wait for what streams in), at the rungs asked for, each from a fresh page at the box's screen
  (960 × 540 at twice). `--try label=js` sets a setting beside the others as a column of its own (two camera heights,
  say). With
  this computer's GPU, `--gpu swiftshader` (WebGL on the processor) or `off` (no GPU: the 2D way). `--root before=…
  --root after=…` sets two checkouts side by side; out comes one sheet, a row a place and a column for each checkout
  and rung, with the draw calls and triangles of each picture under it; `--clip place:seconds` also records it
  moving, `--run` tries a setting on every picture, `--stats` says something else under each. What a rung looks like,
  never how fast a box draws it.
- **Halogen as a stand-in box is given it** (`node tools/games-bench.mjs --games halogen`, an Apple A18 Pro: **not a
  Pi's numbers**; 10 s a scene, the driver at the wheel, one run each). As a Pi 3 (the game's work made 20 times as
  long) it held 60 with room and climbed to rung 5 (540 lines). A race of six cars round the towers: none of 600 frames
  late, work a frame 4 / 8 / 12 ms (median, 95th, 99th: the tall ones are a square of city being made), worst 14; 29
  draw calls and 14.5k triangles; nothing of the page over the picture. Flat out down the avenue, the city made ahead
  of the car: none of 600 late, work 4 / 12 / 16, worst 22. As a Pi 4 (work 8 times as long, the fuller look at 720
  lines): 45 draw calls and 42k to 46k triangles, 2 of 599 late in the race and 1 flat out, work 2.6 / 7 / 14 to 17; one
  frame of the race took 46 ms of work. Script memory made: 410 to 560 KB a second, more than Tidewing's 315 (a square's making
  uses closures and small arrays; the frame's own drawing makes none): the next thing to bring down.
- **`node tools/games-play.mjs`**, the play check, plays every game the ways a box's players do, looking for what
  breaks rather than timing it: at a TV's size the keys pressed at random, then the phone controllers of Box 1.1.108
  (pads called "Sofa phone controller N"), one, then three more joining while one holds a button, and the second taken away
  mid-press and brought back, which has to be the same player again; at a phone's size (`--sizes tv,phone,upright,tablet`) the game's own touch controls and
  taps. Each game is brought into play first through its `#test` hooks, and what it kept is read the way the Games
  page reads it (`games/shelf.js`) before and after the page is opened afresh. A line a game and size, a picture at
  each step (`--out`), and it exits 1 when a game said an error. Its frames a second are this computer's.
  `--mins 40 --as play,demo,title,pause,hidden` leaves a game running instead, each way for that long, and says what
  grew: script memory after its garbage is collected, page nodes, listeners, sound nodes, WebGL buffers and textures
  not given back, what's kept in localStorage, Chrome's own processes. Run it on a new game before it's called done.
- **On a real box** the measure is the games check (below), and what a game says when it's left: both now go to the
  console as errors, which is what the box keeps of a page for "Send a report" (lines starting `Graphics check:`,
  `Games check:` and `<game> ran:`). So does a game's handler that fails inside `pad.js` (`pad.js: a game's handler
  failed: …`, the first five of a page): the pad goes on, but the slip is no longer kept quiet.
- In a browser: `python3 deploy/sofa-box/sofa-box-agent.py` with `SOFA_BOX_CONF=<tmp> SOFA_BOX_ICONS=0
  SOFA_BOX_UINPUT=0`, then `http://127.0.0.1:8091/box/games/<id>/#fps`.
- On a box: the graphics check at `http://127.0.0.1:8091/box/games/probe/` (in the box's browser) shows the GPU,
  the test, the rung a game would pick, and a scene drawn that way with its live frame rate. Tidewing's "This box"
  screen shows the same, plus what the governor has done. Its Games check plays every game in turn and shows a
  table of how each one ran.
- `tests/test_box_games.py` (`TheEngine`) checks that games stay offline and on the controller, that every page's
  script parses, and that each kind of box gets the right drawing. `TheEngine2D` checks Low2D's looks and paces,
  its governor, loop, tiles, particles and saves in node; `TheCinderKnight` plays every one of Cinder Knight's stages
  with the moves you'd have by then. `TheTouchScreen` checks the touch controls: the button names they give, hidden
  with no touch screen, tilt and vibration, the engines' taps, and every game's layout and home-screen app.
- **The arcade's copy** on edgeventure.uk: the games and the engine copied side by side as here, then
  `python3 tools/arcade-stamp.py <the copy's play folder>`, which gives every page's `../low3d.js`, `../low2d.js` and
  `../pad.js` a `?v=` of the file's own content, so a web cache can't pair a new page with an old engine however
  the page is reached; `--check` says whether a copy is out of date. The box's own pages stay unstamped.

## Next, as games need it

In Low3D's second way: a full look that earns the name (the water bending what's under it is all `rich` adds so
far; a second picture for the mirror images, ripples on them, detail textures on the land), and draws between
steps (`E.alpha`) for screens that aren't 60 Hz. In `Ray`: sloped floors; and its picture kept a column at a time
(a wall's column is then written in order, and a helper's strip comes back as one copy: putting the strips into the
picture a pixel at a time is the most the page itself spends on a frame now). In Low2D: a 3D backdrop drawn by `GL` behind the pixels on the rich look (a tower that
turns as you climb), split screens for couch play, slopes. Each one comes with the game that first needs it.
In the maker: changes written back into the game's page, the kit of meshes built in code, and the same scene shown as a
Pi 3, a Pi 4, a desktop and a box with no GPU draw it, side by side.
