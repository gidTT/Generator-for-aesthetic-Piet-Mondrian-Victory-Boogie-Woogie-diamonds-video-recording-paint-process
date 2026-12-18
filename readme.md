Generator for aesthetic Piet Mondrian's "Victory Boogie Woogie" images - with optional video recording the paint process with in-depth analysis of Piet Mondrian’s work.

Derived from "Processing script by L.M.G Feijs for the "Elegante Algoritme" competition of SETUP Utrecht", modified code from Porcessing 2 to make it compatible with Processing 4, see https://processing.org/, making few changes to get more appealing diamonds.

see README.TXT in <a href="https://github.com/gidTT/Generator-for-aesthetic-Piet-Mondrian-Victory-Boogie-Woogie-diamonds-video-recording-paint-process/tree/master/VBWzeroDotEighteen">VBWzeroDotEighteen</a>

---

Python Version 'mvbw_gen.py'

Also transpiled the Processing 4 sources to 'Monti' Python to be able to run the generator in a shell. Sadly there a little bug creaped into the transpilation with the effect, that the "Victory Boogie Woogies" images are not rendered completely. They remain unfinished - like Piet Mondrian's famous "Victory Boogie Woogie" painting. ;)

The friendly 'beast' who did the transpilaion work refused to continue and asked to pay or to wait for 160 hours to accumulate more tokens.
It might have caught the transpilation error by continuing after reaching the token limit, since it does backtesting. Since I didn't want to wait several days,
I chose an alternative friendly 'beast'* who found and corrected the bug, and backtested the result.

Example usage: 

$ python3 mvbw_gen.py --seed 77777777 --steps 3000 -o 77777777.png

Be patient, caculation takes a few minutes.

Due to the interpretative execution the Python version runs slower than the Processing 4 version (which uses Java/byte code/JVM).

---

*) The Processing 4 sources were transpiled to Python by Gemini (4 Hydrogen · high) (free version).
The resulting Python code rendered incomplete images: growing cells stopped almost immediately, with
no error message. The cause was a transcription error in Cell.bumped_dir():
in the UPWARD and DNWARD cases, six of the twelve corner tests used the
cell's own coordinates instead of the other cell's (for example
self.contains(self.xMin, self.yMin) instead of
self.contains(other.xMin, other.yMin)). Such a test is always true, so every
cell believed it had bumped into a neighbour and could not grow up or down.

The bug was found and fixed by Claude (Anthropic, Claude Sonnet 5.5) (free version) by
comparing the Python line by line with the Processing sources, in December
2026. The same pass added the 1000-retry limit that Mini.pde has in
Mini.setup(), and moved the diagnostic output behind a --debug flag.
core_fix.patch shows only the six corrected terms.

Notes:
- The Python version is slower than Processing, and slower still now that
  cells actually grow: roughly 4-5 minutes for --steps 3000.
- Python's random generator differs from Processing's, so the same seed
  gives a different (but equivalent in style) image than the pde version.
- The fix was verified by reading the logic and by viewing the output,
  not by pixel comparison with the Java version.
