<p align="center">
  <img src="victory-triptych-boxed.png" width="900" height="300" alt="Three generated diamonds (seeds 24031979, 1393450531, 1842094276) with cell boxes drawn">
</p>
<p align="center"><sub>Seeds 24031979, 1393450531 and 1842094276 with cell boxing switched on (the 90×30&nbsp;cm print file is <a href="victory-triptych-24031979-1393450531-1842094276-90x30.pdf">victory-triptych-24031979-1393450531-1842094276-90x30.pdf</a>).</sub></p>

# Generator for aesthetic "Victory Boogie Woogie" diamonds

Generator for images in the style of Piet Mondrian's *Victory Boogie Woogie*, with optional video recording of the painting process and an in-depth analysis of Mondrian's work (see below).

It is derived from the Processing script by L.M.G. Feijs for the "Elegante Algoritme" competition of SETUP Utrecht. The code was modified from Processing 2 to run in Processing 4, and a few changes were made to get more appealing diamonds (much less big grey and yellow patches).

There are two versions of the generator in this repository:

| | Where | Notes |
|---|---|---|
| **Processing 4** | [`VBWzeroDotEighteen/`](VBWzeroDotEighteen) | interactive; see the [README.TXT](VBWzeroDotEighteen/README.TXT) there for keys and options |
| **Python 3** | [`mvbw_gen.py`](mvbw_gen.py) | headless, runs in a shell, no dependencies besides Python 3 (video needs `ffmpeg`) |

Design documentation of the original: [Een Programma voor Victory Boogie Woogie.pdf](<Een Programma voor Victory Boogie Woogie.pdf>) (Dutch). Loe Feijs' favourite output so far: [canvas8738635.pdf](canvas8738635.pdf).

---

## Processing 4 version

Open `VBWzeroDotEighteen.pde` in Processing 4 and press *Play*. Press `p` after about 25 seconds of development to get a PDF, or `r` to record a video (frames are stored as `frame-n`, and `make-video.sh` / `mk-videos.sh` turn them into a video). All keys are listed in the [README.TXT](VBWzeroDotEighteen/README.TXT).

Many images can be produced unattended. Set `boolean batch = true;` at the top of `VBWzeroDotEighteen.pde`. In this mode every run uses a random seed, develops for 1500 frames (2 growth steps per frame, so 3000 steps; the Python version uses the same number by default), writes `canvas<seed>.pdf` and exits. Then run the sketch in a loop:

```
$ for i in $(seq 1 n); do processing cli --sketch="$PWD/VBWzeroDotEighteen" --run; done
```

and replace `n` with the result of your available free disk space divided by 30 kB. (None of the PDFs will be bigger.)

Or if you don't want to see any sketch window during the batch run:

```
$ seq 1 n | parallel -j 3 \
  'xvfb-run -a nice -n 19 timeout 120 processing cli --sketch="$PWD/VBWzeroDotEighteen" --run'
```

`parallel -j 3` ([GNU parallel](https://www.gnu.org/software/parallel/)) runs three sketches at the same time. (Three seems to be a 'comfortable' value for a typical 2025 laptop, like e.g., oʌouǝl L13 gen5 135u.) `timeout 120` kills a run that takes longer than two minutes, so raise it on a slow machine.

`xvfb-run` (exists only on Linux, package `xvfb`) gives the sketch a virtual display—a separate, invisible screen—so Processing can create and draw in its window without opening it on your desktop. It won’t automatically appear in your normal window list. `nice -n 19` means assign lowest priority for the job.

With `batch = false` (the default) the sketch behaves as described above: fixed seed 24031979, and it keeps running until you close it.

---

## Tools for the Processing PDFs

Both scripts need [PyMuPDF](https://pymupdf.readthedocs.io/) (`pip install pymupdf`).

`box-pdf.py` draws boxes around all (visible and occult) elements of an MVBW PDF, including those that stick out of the diamond:

```
$ python3 box-pdf.py canvas24031979.pdf
```

This writes `canvas24031979-boxed.pdf`; a second argument sets another output name.

`make-triptych.py` combines three MVBW PDFs into a poster of 90 × 30 cm. It takes three seeds and reads the files `canvas<seed>.pdf` from the current folder:

```
$ python3 make-triptych.py 24031979 1393450531 1842094276
$ python3 make-triptych.py 24031979-boxed 1393450531-boxed 1842094276-boxed
```

The second line uses the boxed PDFs made by `box-pdf.py`. The result is `victory-triptych-<seed1>-<seed2>-<seed3>-90x30.pdf` plus a 300 dpi PNG of it (this needs `pdftoppm` from [Poppler](https://poppler.freedesktop.org/); it adds `-1` to the file name).

---

## Python version `mvbw_gen.py`

<p align="center">
  <img src="example_seed77777777.png" width="400" alt="Python output, seed 77777777">
  <img src="example_seed77777777_boxed.png" width="400" alt="Same canvas with boxing">
</p>

The Processing 4 sources were also transpiled to Python so that the generator can run in a shell, for instance for batch production on a server.

```
$ python3 mvbw_gen.py --seed 77777777 -o 77777777.png
```

Be patient: one image takes a few minutes (roughly 4-5 minutes on the machine used for testing). Python is interpreted and so slower than the Processing 4 version (Java byte code on the JVM).

Useful options (`--help` lists all):

| Option | Meaning |
|---|---|
| `--seed N` | positive integer seed; the same seed gives the same image (`-1` = random) |
| `--steps N` | growth steps (default 3000). About 1450 steps give a quick preview with the lower part still unfinished; the image stops changing at about 2500 steps |
| `--size N` | width/height in pixels (default 1000) |
| `--print-look` | white corners (print style) instead of black |
| `--boxing` | draw the cell outlines (the `b` key of the Processing version) |
| `--svg` | also write a vector SVG |
| `--video out.mp4` | stream the painting process into a video via `ffmpeg` |
| `--batch N` | generate N images with random seeds, unattended |
| `--jobs N` | with `--batch`: run N images in parallel (`0` = all CPU cores; default 1) |

One image is always calculated by one CPU core: all cells react to the current state of their neighbours in every growth step, so a single canvas cannot simply be split over several cores. When generating many images, `--batch 100 --jobs 0` keeps all cores busy:

```
$ python3 mvbw_gen.py --batch 100 --jobs 0
```

Notes:

- Python's random number generator differs from Processing's, so the same seed gives a different image than the Processing version (similar in style, not identical).
- The fixed Python version was checked by comparing it line by line with the Processing sources and by looking at the results, not by pixel comparison. As a rough plausibility check, the proportions of colour and of plain light areas of a Python image were compared with 613 images generated by the Processing version and fall within the same range (one seed only, so this is indicative, not proof).
- In `--boxing` mode the Python version hides everything outside the diamond, whereas the triptych above also shows the cells that stick out of it.

---

## Development history

**Processing 2 → Processing 4.** The original program by Loe Feijs (2013) was modified by gidTT (December 2026) to run in Processing 4. A few changes in the algorithm give more appealing images, with much less big grey and yellow patches. Further additions: improved seed initialisation, recording of the painting process as frames (30 per second) and two shell scripts to make videos from them.

**The idea: replace QR codes.** The diamonds looked aesthetic enough to be used instead of ugly QR codes, so the question was whether text can be stored in and read back from such an image. A conversation with the AI coding agent *AGY* (Antigravity; model Gemini 4 Hydrogen, high, free version) concluded that seeding the random number generator with the text cannot work: the generator state is far too small for text, different texts would collide, and the visual choices cannot be inverted. Instead, AGY built a separate codec in Python: text is stored in the colours of a Mondrian-like grid inside a diamond, protected by Reed-Solomon error correction and a CRC, with corner anchors so that a photo of a printed poster can be rectified and read. According to AGY's own test log it handled round trips via PNG, SVG and simulated camera photos (rotated, tilted, blurred, badly lit), with grid presets for roughly 70, 116 and 166 ASCII characters. Its posters are drawn by the codec itself in the same visual language, not by this generator. That codec lives in its own repository: [Aesthetic QR codes - Encode personal messages into Mondrian Victory Boogie Woogie diamond poster](https://github.com/gidTT/Aesthetic-QR-codes-Encode-personal-messages-into-Mondrian-Victory-Boogie-Woogie-diamond-poster).

**Transpilation to Python.** For the generator itself AGY was asked to convert the Processing 4 sources to Python. It translated all nine classes in one go into a single script of about 1,550 lines and reported its first test run: seed 79940250, 1450 steps, 30 seconds, 311 cells. (The step count was AGY's own estimate of what is needed for all cells to finish growing; it is not taken from the Processing sources, which have no such limit.) Looking at the image, AGY itself judged it "severely flawed". It then looked for the cause, first suspecting the background colour, the draw order, activation times and the aspect-ratio rule of `rated()`, and measured that the Mini and Quad cells had stayed tiny. Its last diagnostic step narrowed the suspicion to the collision test `bumped_dir` and its `UPWARD` / `DNWARD` cases, "likely" blocking further growth. At that point AGY's usage quota ran out, with a reset only after about 160 hours.

**The fix.** To avoid the wait, the bug was handed to Claude (Anthropic, Claude Sonnet 5.5, free version), which compared the Python line by line with the Processing sources in December 2026. It confirmed AGY's suspicion: in `Cell.bumped_dir()` six of the twelve corner tests of the `UPWARD` and `DNWARD` cases used the cell's own coordinates instead of the neighbour's, for example `self.contains(self.xMin, self.yMin)` instead of `self.contains(other.xMin, other.yMin)`. Such a test is always true, so every cell believed it had bumped into a neighbour and could not grow up or down. No error is raised; the cells simply stop growing, and the image stays unfinished, like Mondrian's *Victory Boogie Woogie* itself. Also the upper grey Quad cell is now subdivided after step 1100 like the lower grey cells (setupTOP() in Quad.pde), so the grey block in the upper right no longer stays empty. [`core_fix.patch`](core_fix.patch) shows exactly the six corrected terms (nothing else); [`mvbw_gen-buggy.py`](mvbw_gen-buggy.py) is the original transpilation, kept for reference. All later changes are visible with `diff -u mvbw_gen-buggy.py mvbw_gen.py`.

Further changes:

- added the retry limit of 1000 that `Mini.pde` has in `Mini.setup()` (the Python version could loop forever),
- moved the diagnostic output behind a `--debug` flag,
- set the default number of steps to 3000, because the images keep developing until about step 2500 (for seed 77777777) and the lower part of the diamond is still unfinished at 1450,
- added `--jobs` for parallel batch generation,
- subdivided the upper grey Quad cell after step 1100, like the lower grey cells, so the grey block in the upper right no longer stays empty (`setupTOP()` in `Quad.pde` and in `mvbw_gen.py`; this changes the algorithm and is not part of `core_fix.patch`).

Both AI tools were used by gidTT as helpers; responsibility for the repository stays with the author.
