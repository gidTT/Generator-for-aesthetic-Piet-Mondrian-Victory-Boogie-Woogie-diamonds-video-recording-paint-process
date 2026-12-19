'''
Adding Bleed / Wall-Mounting Margin in make-triptych.py

You can keep the 90 cm × 30 cm page size (or expand the page slightly if you want true outer bleed) while inset-scaling each 30 cm × 30 cm panel by a small margin (say 1.5 cm on all sides, or a configurable margin_cm variable) so the artwork has breathing room on every edge:
Python
'''

import os
import subprocess
import sys
import pymupdf

if len(sys.argv) != 4:
    print("Usage: python make-triptych.py SEED1 SEED2 SEED3")
    sys.exit(1)

seeds = sys.argv[1:4]
cm = 72 / 2.54
panel = 30 * cm
margin_cm = 1.5  # adjust e.g. 1.0–2.5 cm for printer trim & wall mounting
margin = margin_cm * cm

output = pymupdf.open()
page = output.new_page(width=90 * cm, height=30 * cm)

for i, seed in enumerate(seeds):
    filename = f"canvas{seed}.pdf"
    if not os.path.exists(filename):
        print(f"Missing file: {filename}")
        output.close()
        sys.exit(1)

    with pymupdf.open(filename) as source:
        src_page = source[0]
        drawn_rect = pymupdf.Rect()
        for path in src_page.get_drawings():
            fill = path.get("fill")
            if fill and all(c > 0.98 for c in fill):
                continue
            r = path.get("rect")
            if r and not r.is_empty:
                drawn_rect |= r

        if not drawn_rect.is_empty and drawn_rect.width > 0 and drawn_rect.height > 0:
            clip_rect = drawn_rect
        else:
            clip_rect = src_page.bound()

        # Inset inside each 30x30 cm panel so tips/edges aren't flush with borders or trim
        panel_left = i * panel
        dest_rect = pymupdf.Rect(
            panel_left + margin,
            margin,
            panel_left + panel - margin,
            panel - margin,
        )
        page.show_pdf_page(
            dest_rect,
            source,
            0,
            clip=clip_rect,
            keep_proportion=True,
        )

seed_label = "-".join(seeds)
poster_pdf = f"victory-triptych-{seed_label}-90x30.pdf"
poster_png = f"victory-triptych-{seed_label}-90x30"

output.save(poster_pdf)
output.close()
print(f"Created {poster_pdf}")

print("Creating 300 dpi poster PNG...")
try:
    subprocess.run(
        ["pdftoppm", "-png", "-r", "300", poster_pdf, poster_png],
        check=True,
    )
except FileNotFoundError:
    print("Error: pdftoppm not found. Install Poppler and ensure it is on your PATH.")
    sys.exit(1)
except subprocess.CalledProcessError:
    sys.exit(1)
'''
Practical Print & Mounting Notes

    Inset margin (margin_cm): With margin_cm = 1.5, each diamond sits inside a 27 cm × 27 cm inner box centered within its 30 cm × 30 cm panel, giving clean white border space top, bottom, left, and right—and slight separation between adjacent diamonds so their points aren't razor-thin at the seam.

    True printer bleed vs. border: If your print shop asks for full bleed (meaning ink must extend past the cut line rather than leaving white paper at the edge), you would instead make the PDF slightly larger than 90 × 30 cm (for example +0.6 cm on each side) and trim afterward, whereas a white margin works great when mounting directly to a wall or framing.
'''
    
'''
What This Fixes

    Equal diamond height across all three panels: get_bbox() measures the actual vector/drawing bounds on each source page instead of trusting raw media/crop boxes that can differ between runs, and clip=clip_rect zooms into that content box.

    Safe fallback & no distortion: If a PDF has an empty/degenerate bbox, it falls back to src_page.rect, and keep_proportion=True keeps every diamond's proportions intact inside each 30 cm × 30 cm slot.
'''

'''
import os
import subprocess
import sys
import pymupdf

if len(sys.argv) != 4:
    print("Usage: python make-triptych.py SEED1 SEED2 SEED3")
    sys.exit(1)

seeds = sys.argv[1:4]
cm = 72 / 2.54
panel = 30 * cm

output = pymupdf.open()
page = output.new_page(width=90 * cm, height=30 * cm)

for i, seed in enumerate(seeds):
    filename = f"canvas{seed}.pdf"
    if not os.path.exists(filename):
        print(f"Missing file: {filename}")
        output.close()
        sys.exit(1)

    with pymupdf.open(filename) as source:
        src_page = source[0]
        # Crop to actual drawn content bounds so differing page boxes don't shrink one panel
        # Union of non-white vector paths so white margins/backgrounds don't pad the box
        #src_page.bound() is the valid PyMuPDF method for page bounds and serves as the fallback if no vector paths are found.
        #
        #Filtering near-white fills avoids letting an invisible/white background rectangle inflate drawn_rect, letting all three diamonds scale to match each other across the 90×30 cm triptych
        drawn_rect = pymupdf.Rect()
        for path in src_page.get_drawings():
            fill = path.get("fill")
            # Skip full-white fills (RGB near (1, 1, 1))
            if fill and all(c > 0.98 for c in fill):
                continue
            r = path.get("rect")
            if r and not r.is_empty:
                drawn_rect |= r

        if not drawn_rect.is_empty and drawn_rect.width > 0 and drawn_rect.height > 0:
            clip_rect = drawn_rect
        else:
            clip_rect = src_page.bound()
            if clip_rect.is_empty or clip_rect.width <= 0 or clip_rect.height <= 0:
                clip_rect = src_page.rect

        dest_rect = pymupdf.Rect(
            i * panel, 0,
            (i + 1) * panel, panel
        )
        page.show_pdf_page(
            dest_rect,
            source,
            0,
            clip=clip_rect,
            keep_proportion=True,
        )

seed_label = "-".join(seeds)
poster_pdf = f"victory-triptych-{seed_label}-90x30.pdf"
poster_png = f"victory-triptych-{seed_label}-90x30"

output.save(poster_pdf)
output.close()
print(f"Created {poster_pdf}")

print("Creating 300 dpi poster PNG...")
try:
    subprocess.run(
        ["pdftoppm", "-png", "-r", "300", poster_pdf, poster_png],
        check=True,
    )
except FileNotFoundError:
    print("Error: pdftoppm not found. Install Poppler and ensure it is on your PATH.")
    sys.exit(1)
except subprocess.CalledProcessError:
    sys.exit(1)
    
'''

'''
A Couple of Things to Check in make-triptych.py

    Indentation & imports: In your pasted snippet, import pymupdf, import sys, import os, and import subprocess are on the same line without spaces (import pymupdfimport sys...), and the code isn't indented—make sure they're properly separated and indented in make-triptych.py.

    Aspect ratio inside each 30×30 cm panel: show_pdf_page(rect, source, 0) scales the source page to fit rect. Since the Processing sketch uses a square canvas (1000x1000 or 900x900) and each panel is square (30 * cm × 30 * cm), proportions match cleanly; if any source PDF ever has a non-square page box, passing keep_proportion=True preserves aspect ratio without stretching.

    pdftoppm output naming: Running pdftoppm -png -r 300 victory-triptych-<seeds>-90x30.pdf victory-triptych-<seeds>-90x30 writes victory-triptych-<seeds>-90x30-1.png (or -01.png for multi-page PDFs).

If you have three candidate seeds from your 680 PDFs—or want to pick three randomly from the canvas*.pdf files in your directory—share the seeds (or let me know if you'd like a quick command to pick three at random) and we can wire up the triptych command.
'''
'''
import pymupdf
import sys
import os
import subprocess

if len(sys.argv) != 4:
    print("Usage: python make-triptych.py SEED1 SEED2 SEED3")
    sys.exit(1)

seeds = sys.argv[1:4]

cm = 72 / 2.54
panel = 30 * cm

output = pymupdf.open()
page = output.new_page(width=90 * cm, height=30 * cm)

for i, seed in enumerate(seeds):
    filename = f"canvas{seed}.pdf"

    if not os.path.exists(filename):
        print(f"Missing file: {filename}")
        output.close()
        sys.exit(1)

    with pymupdf.open(filename) as source:
        rect = pymupdf.Rect(
            i * panel, 0,
            (i + 1) * panel, panel
        )
        page.show_pdf_page(rect, source, 0)

seed_label = "-".join(seeds)
poster_pdf = f"victory-triptych-{seed_label}-90x30.pdf"
poster_png = f"victory-triptych-{seed_label}-90x30"

output.save(poster_pdf)
output.close()

print(f"Created {poster_pdf}")
print("Creating 300 dpi poster PNG...")

try:
    subprocess.run(
        ["pdftoppm", "-png", "-r", "300", poster_pdf, poster_png],
        check=True,
    )
except FileNotFoundError:
    print("Error: pdftoppm not found. Install Poppler and ensure it is on your PATH.")
    sys.exit(1)
except subprocess.CalledProcessError:
    sys.exit(1)
'''
#
