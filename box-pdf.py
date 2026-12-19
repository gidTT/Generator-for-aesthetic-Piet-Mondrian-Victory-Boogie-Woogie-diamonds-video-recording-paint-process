import os
import sys
import pymupdf

if len(sys.argv) < 2:
    print("Usage: python box-pdf.py INPUT.pdf [OUTPUT.pdf]")
    sys.exit(1)

src_path = sys.argv[1]
if not os.path.exists(src_path):
    print(f"Missing file: {src_path}")
    sys.exit(1)

if len(sys.argv) >= 3:
    out_path = sys.argv[2]
else:
    base, ext = os.path.splitext(src_path)
    out_path = f"{base}-boxed{ext or '.pdf'}"

doc = pymupdf.open(src_path)
page = doc[0]
page_rect = page.rect
page_area = page_rect.width * page_rect.height

shape = page.new_shape()
boxed_count = 0

for path in page.get_drawings():
    r = path.get("rect")
    if r is None or r.is_empty:
        continue

    # Skip near-full-page background/canvas rects and tiny hairline/degenerate boxes
    area = r.width * r.height
    if area <= 1.0 or area > 0.85 * page_area:
        continue

    fill = path.get("fill")
    # Skip pure/near-white background blocks if desired
    if fill and all(c > 0.98 for c in fill):
        continue

    shape.draw_rect(r)
    boxed_count += 1

# Thin dark stroke so it reads like a crisp outline without overpowering colors
shape.finish(color=(0.08, 0.08, 0.08), fill=None, width=0.5)
shape.commit()

doc.save(out_path)
doc.close()
print(f"Drew {boxed_count} boxes -> {out_path}")
'''
That "accidental" spillover outside the diamond actually turns the piece into a visual diagram of how the underlying grid works vs. how the diamond masks it
.   
What It Tells the Observer

    The hidden rectilinear grid behind the diamond: Mondrian's Victory Boogie Woogie is rotated 45° so the outer boundary reads as a diamond, yet the generative logic underneath is built on orthogonal horizontal/vertical lines and nested squares
    .
    
    Extending the boxes out into the unclipped square space reveals the invisible scaffolding—showing how lines, columns, and nested boxes extend beyond what the diamond silhouette normally shows
    .

    Constraint vs. generative rule: By letting the bounding boxes spill into the white corners while the colored/shaded diamond stays clipped or centered, the observer sees the tension between unbounded rule-driven growth and curated framing (the diamond boundary acts like a window or stage)
    .

    Structural hierarchy & nesting: Seeing empty/wireframe boxes out in the margins alongside dense color blocks inside makes it immediately obvious which elements are nested inner squares, which are wide structural frames, and how dense the rhythmic subdivisions are in each seed
    .

    A subtle "behind-the-scenes" aesthetic: Instead of looking like a flat print, it reads almost like an architectural elevation, CAD/layout overlay, or generative sketch's debug/construction lines elevated into art—which pairs nicely with the rhythmic "boogie-woogie" pulse of the color bands
    .

Keeping the box spillover makes the triptych feel much more intentional and architectural—like the underlying grid is peeking out past the diamond frame rather than being a defect

    . 
Before sending it off for printing or mounting, a quick check of the PDF's physical page size in points/centimeters (and how it looks at 100% zoom in Atril) will confirm that your 90×30 cm dimensions and margins are locked in.   
'''

'''
> the border is ok now. i saw that boxing looks great during paint process but it doesn't write the img with the boxes. make the same three with boxes?

I can't run your Processing sketch or generate those three canvas*.pdf files directly on your machine—so I can't output the rendered triptych files for you here—but we can make sure boxing is actually turned on and captured when the sketch exports or renders.

1. Check Why Boxes Weren't in the Exported Output (VBWzeroDotEighteen.pde)

In VBWzeroDotEighteen.pde, boxing is controlled by a boolean flag (such as boxed / 'b' toggle) and drawn during the display/paint pass. Common reasons it shows on screen during the paint process but doesn't land in the exported PDF/image:

    Flag starts false in batch mode: When launched headlessly via xvfb-run and processing cli, nobody presses 'b' to toggle boxing on unless boxed = true; is set in setup() (or forced on before beginRecord(PDF, ...)).

    Drawn outside the PDF recorder or after endRecord(): If the box overlay is drawn only in a display layer or outside the beginRecord / endRecord block, the PDF won't capture those strokes.

    Cleared or overwritten on later frames: If a redraw/background or later frame pass overwrites an earlier overlay before endRecord() closes, only the final state is recorded.

2. Force Boxing On Before Export in VBWzeroDotEighteen.pde

In setup() (right around where you set your frames >= 1500 export logic), make sure the boxing state is enabled by default so every batch seed exports with boxes:
Java

// In setup() or before your export trigger:
boxed = true;

(If your sketch uses a slightly different variable name than boxed, check your 'b' branch in keyPressed() to see the exact boolean it flips.) Once that's set, re-running your batch loop for 24031979, 1393450531, and 1842094276 (or running those three seeds) and passing them to make-triptych.py will produce the triptych with the sketch's own boxing intact.

3. Optional: Draw Box Frames Directly in make-triptych.py

If you ever want a quick visual "boxed" frame around each panel or around detected vector blocks straight inside make-triptych.py (without touching Processing), we can add a stroke rectangle around dest_rect or around clip_rect in PyMuPDF using page.draw_rect(...).

Do you want to check the exact boxing variable/function in VBWzeroDotEighteen.pde, or add a draw_rect frame option in make-triptych.py?

> draw rect around all elements within the diamond in an existing pdf (or converted to png). then i can combine with triptych.py

You can do this directly on each existing canvas<seed>.pdf with PyMuPDF (fitz) and output a boxed PDF (like canvas<seed>-boxed.pdf) so make-triptych.py can read it straight away—or convert to PNG if you prefer.

Because the Processing sketch rotates the canvas by 45° (PI/4) to form the diamond, each element's axis-aligned PDF rect is rotated relative to the diamond's own edges. Using get_drawings() in PyMuPDF lets you inspect the vector paths on the page, skip background/white fills or outer frame shapes, and stroke rectangles (page.draw_rect(...)) around the drawn elements inside the diamond.
box-pdf.py — Draw Rectangles Around Elements in a PDF

Python

import os
import sys
import pymupdf

if len(sys.argv) < 2:
    print("Usage: python box-pdf.py INPUT.pdf [OUTPUT.pdf]")
    sys.exit(1)

src_path = sys.argv[1]
if not os.path.exists(src_path):
    print(f"Missing file: {src_path}")
    sys.exit(1)

if len(sys.argv) >= 3:
    out_path = sys.argv[2]
else:
    base, ext = os.path.splitext(src_path)
    out_path = f"{base}-boxed{ext or '.pdf'}"

doc = pymupdf.open(src_path)
page = doc[0]
page_rect = page.rect
page_area = page_rect.width * page_rect.height

shape = page.new_shape()
boxed_count = 0

for path in page.get_drawings():
    r = path.get("rect")
    if r is None or r.is_empty:
        continue

    # Skip near-full-page background/canvas rects and tiny hairline/degenerate boxes
    area = r.width * r.height
    if area <= 1.0 or area > 0.85 * page_area:
        continue

    fill = path.get("fill")
    # Skip pure/near-white background blocks if desired
    if fill and all(c > 0.98 for c in fill):
        continue

    shape.draw_rect(r)
    boxed_count += 1

# Thin dark stroke so it reads like a crisp outline without overpowering colors
shape.finish(color=(0.08, 0.08, 0.08), fill=None, width=0.5)
shape.commit()

doc.save(out_path)
doc.close()
print(f"Drew {boxed_count} boxes -> {out_path}")
'''
'''
How to Combine With make-triptych.py

    Option A — Point make-triptych.py at -boxed.pdf files:
    
    In make-triptych.py, change filename = f"canvas{seed}.pdf" to filename = f"canvas{seed}-boxed.pdf" (or add a --boxed flag), generate canvas24031979-boxed.pdf, canvas1393450531-boxed.pdf, and canvas1842094276-boxed.pdf, and run the triptych script as usual.

    Option B — Tune box density:
    
    In VBWzeroDotEighteen.pde, many small cells/segments are drawn as individual paths, so page.get_drawings() may box dozens or hundreds of pieces. If the rectangles look too dense or overlap too much on a given diamond, try:

        Increasing width=0.5 to 0.8 or changing color=(0.08, 0.08, 0.08) to a subtle gray (0.35, 0.35, 0.35).

        Filtering out very small elements (e.g., if r.width < 4 or r.height < 4: continue) so only larger blocks/cells get outlined.

    Option C — PNG route:
    
    If you convert to PNG first (pdftoppm -png -r 300 canvas123.pdf page), you can also detect colored/non-white regions in Python (Pillow / numpy / opencv) and draw ImageDraw.rectangle boxes on the raster image before assembling the triptych—though staying in PDF keeps everything sharp at 300+ DPI when make-triptych.py renders the final poster.

Want to test box-pdf.py on one of your three seeds and adjust the stroke/size filter depending on how busy the boxes look?

'''

