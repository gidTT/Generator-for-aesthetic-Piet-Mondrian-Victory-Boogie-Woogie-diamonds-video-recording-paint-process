//Copyright (C) <2013> <Loe Feijs and TU/e
import processing.pdf.*;

boolean batch = false; // true = unattended mode: random seed, after 1500 frames (= 3000 growth steps)
                       // write canvas<seed>.pdf and exit; use it with:
                       // for i in $(seq 1 n); do processing cli --sketch="$PWD/VBWzeroDotEighteen" --run; done
int seed = batch ? -1 : 24031979; // -1; //79940250; //choose any positive integer (-1 means random)
int frames = 0;
boolean speedy = false;
boolean recording = false;
int lastCapture = 0;
String frameDir = "";

boolean rontgen = false;
boolean frozen = false; 
boolean oldlook = false;
boolean boxing = false;


Canvas victory;
int s; //seed
void settings(){
     if (displayHeight >= 1080) size(1000,1000); else size(900,900);
}

void setup(){  
     //s = int(random(10000000)); if (seed > 0) s = seed; 
     //randomSeed(s);   print("seed = "); println(s);

//s = seed > 0 ? seed : (int) (System.nanoTime() & 0x7fffffff);
//randomSeed(s);

if (seed > 0) {
    s = seed;
} else {
    s = new java.security.SecureRandom().nextInt(Integer.MAX_VALUE);
}
randomSeed(s);
println("seed = " + s);

     //two-stage random generation supports replay
     victory = new Canvas(width/2,height/2);
     victory.setup();
     frameRate(400);
}

void draw(){
     if (!frozen){ 
         victory.grow(speedy ? 20 : 2);
         victory.draw(false);
     }
     if (rontgen) 
         victory.rontgen();

if (batch) {
    frames++;
    if (frames >= 1500) {
        String file = "canvas" + Integer.toString(s);
        beginRecord(PDF, file + ".pdf");
        victory.draw(true);
        endRecord();
        exit();
    }
}

if (recording && millis() - lastCapture >= 33) {
    saveFrame(frameDir + "/frame-####.png");
    lastCapture = millis();
      }
}

void keyPressed(){
     if (key == 'b')
         boxing = ! boxing;
     if (key == 'c')
         victory.count();
     if (key == 'e')
         exit();
     if (key == 'f')
         frozen = !frozen;
     if (key == 'g'){
         victory.grow(1);
         victory.draw(false);
     }
     if (key == 'o'){
         oldlook = !oldlook;
     }
     if (key == 'p'){
        String file = "canvas" + Integer.toString(s);
        println("printing " + file + ".pdf .."); 
        beginRecord(PDF,file + ".pdf");
        victory.draw(true);
        endRecord();
        println("done");
     }
     if (key == 's')
         speedy = !speedy;
     if (key == 't')
         victory.tell();
     if (key == 'x'){
        rontgen = !rontgen;
        victory.draw();
     }
     if (key == 'z' || key == ' '){
         oldlook = false;
         setup();
     }

if (key == 'r') {
    recording = !recording;

    if (recording) {
        setup();
        frameDir = "frames-" + s;
        new java.io.File(frameDir).mkdirs();
        lastCapture = millis() - 33;
        println("Recording started: " + frameDir);
    } else {
        println("Recording stopped.");

        // Automatically export PDF
        String file = "canvas" + Integer.toString(s);
        println("Printing " + file + ".pdf ...");

        beginRecord(PDF, file + ".pdf");
        victory.draw(true);
        endRecord();

        println("PDF saved: " + file + ".pdf");
    }

}
}
