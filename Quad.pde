//Copyright (C) <2013> <Loe Feijs and TU/e
class Quad extends Cell{

      //The lower faux quadruple subdivides its grey and yellow payload cells,
      //the upper quadruple only its right-hand grey cell.
      boolean fillGrey = false;
      boolean fillYellow = false;

      //CONCEPTION
      Quad(Cell parent){
           type = "Quad";
           this.parent = parent;
           clr = parent.clr;
           hori = true;
           verti = true;
           stoppi = true;
           ratio = .75;
           activation = 0;
           midlifetrigger = 100;
      }
      void setxy(int x, int y, int hsize, int vsize){
           xMin = x - hsize/2;
           xMax = x + hsize/2;
           yMin = y - vsize/2;
           yMax = y + vsize/2;
      }

      //COMPOSITION
      void setup(boolean faux){
           //Compose a quadruple white/gris configuration, two whites (diagonally),
           //two gris's. The carrier is later removed and its four cells released.
           setxy(xCtr(),yCtr(),100,100);
           cells = new Cell[4];
           for (int i = 0; i < 4; i++){
                int x = xCtr();
                int y = yCtr();
                Quad c = new Quad(this);
                c.setxy(xCtr(),yCtr());
                c.clr = new Color(i == 1 ? WHITE : i == 2 ? WHITE : GRIS);
                c.hori = c.verti = (i!=1);
                x += (i>1) ? 11 : 0;
                y += (i%2==1) ? 9 : 0;
                c.setxy(x,y,10,8);
                insert(c);
           }
           if (faux) setupBIS(); else setupTOP();
      }

      void setupTOP(){
           //The upper quadruple: its right-hand grey cell (cells[3]) grows into a big block
           //that used to stay empty. Mark it for delayed subdivision, like the lower grey cells.
           //(To fill the left-hand grey cell too, repeat these two lines for cells[0].)
           ((Quad)cells[3]).fillGrey = true;
           cells[3].midlifetrigger = 1100;
      }

      void setupBIS(){
           //The lower faux quadruple: two yellow cells and two grey cells.
           int offset = RAND(50);
           cells[1].clr = new Color(YELLOW);
           cells[1].xMin -= offset;
           cells[1].xMax -= offset;
           cells[1].hori = true;
           cells[2].clr = new Color(YELLOW);

           //Mark the grey and yellow payload cells for delayed subdivision.
           //The delay lets the carrier release them and lets them grow in the canvas.
           ((Quad)cells[0]).fillGrey = true;
           ((Quad)cells[3]).fillGrey = true;
           ((Quad)cells[1]).fillYellow = true;
           ((Quad)cells[2]).fillYellow = true;
           cells[0].midlifetrigger = 1100;
           cells[3].midlifetrigger = 1100;
           //cells[1].midlifetrigger = 1100;
           //cells[2].midlifetrigger = 1100;
cells[1].midlifetrigger = 400;
cells[2].midlifetrigger = 400;
      }

      //Release the four payload cells and remove the carrier.
      void shrapnel(){
           if (cells != null)
               for (int i = 0; i < cells.length; i++){
                    cells[i].verti = cells[i].hori;
                    cells[i].parent = parent;
                    parent.insert(cells[i]);
               }
           if (cells != null) finishCell();
      }

      //Fill a grown grey payload cell with the existing Mini composition system.
      void subdivideGrey(){
           int w = xMax - xMin;
           int h = yMax - yMin;

           //Avoid constructing a Mini in a region too small to subdivide safely.
           if (w < 12 || h < 12) return;

           cells = new Cell[1];
           Mini m = new Mini(this);
           m.xMin = xMin;
           m.xMax = xMax;
           m.yMin = yMin;
           m.yMax = yMax;
           m.clr = new Color(GRIS);
           m.hori = false;
           m.verti = false;
           insert(m);

           //Use Feijs's probabilistic Mini rules. If they choose the
           //no-subdivision rule, use the existing 2x2 Mini pattern instead
           //so the grey region does not remain completely empty.
           m.setup();
           if (m.cells == null)
                m.setup2x2();
      }

      //Fill a grown yellow payload cell using the existing Mini composition rules.
      //The Mini starts yellow, so yellow remains the dominant colour of the region.
      void subdivideYellow(){
           int w = xMax - xMin;
           int h = yMax - yMin;

           //Avoid constructing a Mini in a region too small to subdivide safely.
           if (w < 12 || h < 12) return;

           cells = new Cell[1];
           Mini m = new Mini(this);
           m.xMin = xMin;
           m.xMax = xMax;
           m.yMin = yMin;
           m.yMax = yMax;
           m.clr = new Color(YELLOW);
           m.hori = false;
           m.verti = false;
           insert(m);

           //Use the existing Mini rules. If they choose no subdivision,
           //fall back to the existing 2x2 pattern.
           m.setup();
           if (m.cells == null)
                m.setup2x2();
      }

      //TRIGGERED ACTION
      void trigger(){
           if (fillGrey){
                fillGrey = false;
                subdivideGrey();
           } else if (fillYellow){
                fillYellow = false;
                subdivideYellow();
           } else {
                shrapnel();
           }
      }
}//end class
