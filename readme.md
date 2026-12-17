Generator for aesthetic Piet Mondrian's "Victory Boogie Woogie" images - with optional video recording the paint process with in-depth analysis of Piet Mondrian’s work.

Derived from "Processing script by L.M.G Feijs for the "Elegante Algoritme" competition of SETUP Utrecht", modified code from Porcessing 2 to make it compatible with Processing 4, see https://processing.org/, making few changes to get more appealing diamonds.

see README.TXT in <a href="https://github.com/gidTT/Generator-for-aesthetic-Piet-Mondrian-Victory-Boogie-Woogie-diamonds-video-recording-paint-process/tree/master/VBWzeroDotEighteen">VBWzeroDotEighteen</a>

---

Python Version

Also transpiled the Processing 4 sources to 'Monti' Python to be able to run the generator in a shell. Sadly there a little bug creaped into the transpilation with the effect, that the "Victory Boogie Woogies" images are not rendered completely. They remain unfinished - like Piet Mondrian. ;)

The friendly 'beast' who did the work refused to continue and asked to pay or to wait for 160 hours to accumulate more tokens. I add the unfinished Python code 'mvbw_gen-buggy.py'. 

It's the debugging version which spits out a lot of diagnostics. Thus redirect the log to x.log for example:

$ python3 mvbw_gen.py --seed 77777777 --steps 3000 -o x.png > x.log

Be patient, caculation takes about a minute.

Maybe in the meantime there is someone who has a few tokens to spare and sends me the corrected version. Thank you!

In any case the Python version runs slower than the Processing 4 version (which uses Java byte code/JVM)
