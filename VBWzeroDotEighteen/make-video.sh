
#!/bin/bash

if [ -z "$1" ]; then
    echo "Usage: ./make-video.sh SEED"
    exit 1
fi

seed="$1"
pdf="canvas${seed}.pdf"
poster_pdf="canvas${seed}-50cm.pdf"
poster_png="cewe-poster-${seed}"

# Create video if frames exist
if compgen -G "frames-${seed}/frame-*.png" > /dev/null; then
    echo "Creating video..."
    ffmpeg -y -framerate 30 \
        -pattern_type glob -i "frames-${seed}/frame-*.png" \
        -c:v libx264 -crf 18 -pix_fmt yuv420p \
        "victory-${seed}.mp4"
else
    echo "No recorded frames for seed $seed; skipping video."
fi

# Check original PDF
if [ ! -f "$pdf" ]; then
    echo "Original PDF not found: $pdf"
    exit 1
fi

# Create 50 x 50 cm PDF if necessary
if [ ! -f "$poster_pdf" ]; then
    echo "Creating 50 x 50 cm PDF..."
    gs -o "$poster_pdf" \
       -sDEVICE=pdfwrite \
       -dDEVICEWIDTHPOINTS=1417.323 \
       -dDEVICEHEIGHTPOINTS=1417.323 \
       -dFIXEDMEDIA \
       -dPDFFitPage \
       "$pdf" || exit 1
fi

# Create CEWE PNG if necessary
if [ ! -f "${poster_png}-1.png" ]; then
    echo "Creating 300 dpi poster PNG..."
    pdftoppm -png -r 300 "$poster_pdf" "$poster_png" || exit 1
fi



echo "Finished seed $seed"

