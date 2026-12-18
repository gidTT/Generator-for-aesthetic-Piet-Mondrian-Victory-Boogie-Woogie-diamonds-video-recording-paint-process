#!/usr/bin/env python3
"""Python port of Loe Feijs's Victory Boogie Woogie (VBW) generative program.

Faithful, standalone Python 3 port of the Processing 4 fork (with subdivided
grey/yellow lower Quad enhancements, headless PNG/SVG export, batch generation,
and optional MP4 time-lapse video output via ffmpeg).

Original algorithm Copyright (C) 2013 Loe Feijs and TU/e.
"""

from __future__ import annotations

import argparse
import math
import os
import random
import secrets
import shutil
import struct
import subprocess
import zlib
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

# Color labels (order matches Color.pde fresh() logic: RED=0 .. GRIS=5)
RED = 0
BLUE = 1
YELLOW = 2
BLACK = 3
WHITE = 4
GRIS = 5
NAVY = 6

LEFT__ = 0
RIGHT_ = 1
UPWARD = 2
DNWARD = 3


DEBUG = False


def dbg(*args, **kwargs) -> None:
    """Diagnostics; only printed with --debug."""
    if DEBUG:
        print(*args, **kwargs)


def clamp_byte(v: float) -> int:
    return max(0, min(255, int(round(v))))


class Color:
    def __init__(self, rng: random.Random, *labels: int) -> None:
        self._rng = rng
        if len(labels) == 1:
            label = labels[0]
        else:
            # Sequential equal-probability cascade matching Color.pde constructors
            n = len(labels)
            chosen = labels[-1]
            for idx in range(n - 1):
                p = 1.0 / float(n - idx)
                if rng.random() < p:
                    chosen = labels[idx]
                    break
            label = chosen

        self.label = label
        dm = rng.randint(-8, 8)
        da = rng.randint(-6, 6)
        ds = rng.randint(-4, 4)
        dt = rng.randint(-4, 4)
        if label == RED:
            self.clr = (clamp_byte(225 + dm), clamp_byte(15 + ds), clamp_byte(8 + dt))
        elif label == BLUE:
            self.clr = (clamp_byte(30 + dm), clamp_byte(60 + ds), clamp_byte(141 + dt))
        elif label == YELLOW:
            self.clr = (clamp_byte(238 + dm), clamp_byte(176 + da), clamp_byte(14 + dt))
        elif label == BLACK:
            self.clr = (10, 10, 10)
        elif label == WHITE:
            w = int(rng.uniform(215, 250))
            self.clr = (w, w, w)
        elif label == GRIS:
            w = int(rng.uniform(140, 180))
            self.clr = (w, w, w)
        elif label == NAVY:
            self.clr = (15, 20, int(rng.uniform(70, 100)))
        else:
            self.clr = (0, 0, 0)

    def darker(self) -> Color:
        n = Color(self._rng, self.label)
        n.clr = tuple(max(0, c - 10) for c in self.clr)  # type: ignore[assignment]
        return n

    def lighter(self) -> Color:
        n = Color(self._rng, self.label)
        n.clr = tuple(min(255, c + 10) for c in self.clr)  # type: ignore[assignment]
        return n

    def complementary(self) -> Color:
        rng = self._rng
        if self.label == RED:
            return Color(rng, GRIS)
        if self.label == BLUE:
            return Color(rng, YELLOW) if rng.random() < 0.9 else Color(rng, RED)
        if self.label == YELLOW:
            return Color(rng, BLUE)
        if self.label == BLACK:
            return Color(rng, WHITE)
        if self.label == WHITE:
            return Color(rng, BLACK)
        if self.label == GRIS:
            return Color(rng, RED) if rng.random() < 0.5 else Color(rng, WHITE)
        if self.label == NAVY:
            return Color(rng, RED)
        return Color(rng, BLACK)

    def fresh(self, *excludes: int) -> Color:
        f = self.label
        excl = set(excludes)
        while f == self.label or f in excl:
            f = self._rng.randint(RED, GRIS)
        return Color(self._rng, f)

    def is_same_label(self, other: Color) -> bool:
        return self.label == other.label


class Cell:
    DT = 50

    def __init__(self, rng: random.Random) -> None:
        self._rng = rng
        self.type = "Cell"
        self.parent: Cell | None = None
        self.coparent: Cell | None = None
        self.xMin = 0
        self.xMax = 0
        self.yMin = 0
        self.yMax = 0
        self.clr: Color = Color(rng, WHITE)
        self.hori = False
        self.verti = False
        self.stoppi = False
        self.ratio = -1.0
        self.age = 0
        self.epsilon = 0
        self.activation = 0
        self.midlifetrigger = 0
        self.cells: list[Cell | None] | None = None
        self.bours: list[Cell | None] | None = None

    def xCtr(self) -> int:
        return int((self.xMin + self.xMax) / 2)

    def yCtr(self) -> int:
        return int((self.yMin + self.yMax) / 2)

    def area(self) -> int:
        return (self.xMax - self.xMin) * (self.yMax - self.yMin)

    def dydx(self) -> float:
        return float(self.yMax - self.yMin) / max(0.1, float(self.xMax - self.xMin))

    def nesting(self) -> int:
        return 0 if self.parent is None else 1 + self.parent.nesting()

    def biparental(self) -> bool:
        return self.parent is not None and self.coparent is not None

    def setxy(self, x: int, y: int) -> None:
        self.xMin = x - 1
        self.xMax = x + 1
        self.yMin = y - 1
        self.yMax = y + 1

    def copy(self, dst: Cell) -> None:
        dst.type = self.type
        dst.parent = self.parent
        dst.coparent = self.coparent
        dst.xMin = self.xMin
        dst.xMax = self.xMax
        dst.yMin = self.yMin
        dst.yMax = self.yMax
        dst.clr = self.clr
        dst.hori = self.hori
        dst.verti = self.verti
        dst.stoppi = self.stoppi
        dst.ratio = self.ratio
        dst.age = self.age
        dst.epsilon = self.epsilon
        dst.activation = self.activation
        dst.midlifetrigger = self.midlifetrigger
        if self.cells is not None:
            dst.cells = [None] * len(self.cells)
            for i, c in enumerate(self.cells):
                if c is not None:
                    nc = Cell(self._rng)
                    c.copy(nc)
                    dst.cells[i] = nc

    def insert(self, c: Cell) -> None:
        if self.cells is not None:
            for i, slot in enumerate(self.cells):
                if slot is None:
                    self.cells[i] = c
                    return
            self.cells.append(c)

    def insertUnique(self, c: Cell) -> None:
        if self.cells is not None:
            cx, cy = c.xCtr(), c.yCtr()
            for slot in self.cells:
                if slot is not None and slot.xCtr() == cx and slot.yCtr() == cy:
                    return
        self.insert(c)

    def compress(self) -> None:
        if self.cells is not None:
            self.cells = [c for c in self.cells if c is not None]
            for c in self.cells:
                c.compress()

    def contains(self, x_other: int, y_other: int, eps: int) -> bool:
        return (self.xMin - eps <= x_other <= self.xMax + eps) and (
            self.yMin - eps <= y_other <= self.yMax + eps
        )

    def paboxed(self) -> bool:
        assert self.parent is not None
        return (
            self.xMin >= self.parent.xMin
            and self.xMax <= self.parent.xMax
            and self.yMin >= self.parent.yMin
            and self.yMax <= self.parent.yMax
        )

    def coboxed(self) -> bool:
        assert self.coparent is not None
        return (
            self.xMin >= self.coparent.xMin
            and self.xMax <= self.coparent.xMax
            and self.yMin >= self.coparent.yMin
            and self.yMax <= self.coparent.yMax
        )

    def paboxedXL(self, xl: int) -> bool:
        assert self.parent is not None
        if self.parent.hori:
            return (
                self.xMin >= self.parent.xMin - xl
                and self.xMax <= self.parent.xMax + xl
                and self.yMin >= self.parent.yMin
                and self.yMax <= self.parent.yMax
            )
        if self.parent.verti:
            return (
                self.xMin >= self.parent.xMin
                and self.xMax <= self.parent.xMax
                and self.yMin >= self.parent.yMin - xl
                and self.yMax <= self.parent.yMax + xl
            )
        return False

    def coboxedXL(self, xl: int) -> bool:
        assert self.coparent is not None
        if self.coparent.hori:
            return (
                self.xMin >= self.coparent.xMin - xl
                and self.xMax <= self.coparent.xMax + xl
                and self.yMin >= self.coparent.yMin
                and self.yMax <= self.coparent.yMax
            )
        if self.coparent.verti:
            return (
                self.xMin >= self.coparent.xMin
                and self.xMax <= self.coparent.xMax
                and self.yMin >= self.coparent.yMin - xl
                and self.yMax <= self.coparent.yMax + xl
            )
        return False

    def boxed(self) -> bool:
        if self.coparent is None:
            return self.paboxed()
        return (
            (self.paboxed() and self.coboxed())
            or (self.paboxedXL(150) and self.coboxed())
            or (self.paboxed() and self.coboxedXL(150))
        )

    def bumped_other(self, other: Cell, eps: int) -> bool:
        return (
            self.contains(other.xMin, other.yMin, eps)
            or self.contains(other.xMin, other.yMax, eps)
            or self.contains(other.xMax, other.yMin, eps)
            or self.contains(other.xMax, other.yMax, eps)
        )

    def bumped_dir(self, other: Cell, eps: int, richting: int) -> bool:
        if (other.xMax - other.xMin) * (other.yMax - other.yMin) <= 25:
            return False
        x_mid = int((self.xMin + self.xMax) / 2)
        y_mid = int((self.yMin + self.yMax) / 2)
        ox_mid = int((other.xMin + other.xMax) / 2)
        oy_mid = int((other.yMin + other.yMax) / 2)
        if richting == LEFT__:
            b = (
                other.contains(self.xMin, self.yMin, eps)
                or self.contains(other.xMax, other.yMin, eps)
                or other.contains(self.xMin, y_mid, eps)
                or self.contains(other.xMax, oy_mid, eps)
                or other.contains(self.xMin, self.yMax, eps)
                or self.contains(other.xMax, other.yMax, eps)
            )
        elif richting == RIGHT_:
            b = (
                other.contains(self.xMax, self.yMin, eps)
                or self.contains(other.xMin, other.yMin, eps)
                or other.contains(self.xMax, y_mid, eps)
                or self.contains(other.xMin, oy_mid, eps)
                or other.contains(self.xMax, self.yMax, eps)
                or self.contains(other.xMin, other.yMax, eps)
            )
        elif richting == UPWARD:
            b = (
                other.contains(self.xMin, self.yMax, eps)
                or self.contains(other.xMin, other.yMin, eps)
                or other.contains(x_mid, self.yMax, eps)
                or self.contains(ox_mid, other.yMin, eps)
                or other.contains(self.xMax, self.yMax, eps)
                or self.contains(other.xMax, other.yMin, eps)
            )
        elif richting == DNWARD:
            b = (
                other.contains(self.xMin, self.yMin, eps)
                or self.contains(other.xMin, other.yMax, eps)
                or other.contains(x_mid, self.yMin, eps)
                or self.contains(ox_mid, other.yMax, eps)
                or other.contains(self.xMax, self.yMin, eps)
                or self.contains(other.xMax, other.yMax, eps)
            )
        else:
            b = False
        return b

    def bumped_any(self, others: list[Cell | None], eps: int, richting: int) -> bool:
        for o in others:
            if o is not None and o is not self:
                if self.bumped_dir(o, eps, richting):
                    return True
        return False

    def rated(self) -> bool:
        dx = max(0.01, float(self.xMax - self.xMin))
        dy = float(self.yMax - self.yMin)
        return (
            self.ratio < 0
            or (dx < 5 and dy < 5)
            or (0.8 * self.ratio <= dy / dx <= 1.2 * self.ratio)
        )

    def twin(self, other: Cell) -> bool:
        return (
            self.xCtr() == other.xCtr()
            and self.xMin == other.xMin
            and self.xMax == other.xMax
        )

    def PROB(self, p: float) -> bool:
        return self._rng.random() < p

    def RAND(self, a: int, b: int | None = None) -> int:
        if b is None:
            return self._rng.randint(0, a)
        return self._rng.randint(a, b)

    def mindist(self, c: Cell, d: Cell) -> int:
        return min(
            abs(c.xMin - d.xMin),
            abs(c.xMin - d.xMax),
            abs(c.xMax - d.xMin),
            abs(c.xMax - d.xMax),
            abs(c.yMin - d.yMin),
            abs(c.yMin - d.yMax),
            abs(c.yMax - d.yMin),
            abs(c.yMax - d.yMax),
        )

    def newbours(self, dt: int) -> None:
        if self.cells is not None:
            twodx = 2 * dt
            self.bours = [c for c in self.cells if c is not None and self.mindist(self, c) <= twodx]
        else:
            self.bours = None

    def grow4self(self) -> None:
        assert self.parent is not None and self.parent.cells is not None
        others = self.parent.cells
        step = 1
        if self.verti:
            self.yMin -= step
            if (self.stoppi and self.bumped_any(others, self.epsilon, DNWARD)) or not self.boxed() or not self.rated():
                self.yMin += step
            self.yMax += step
            if (self.stoppi and self.bumped_any(others, self.epsilon, UPWARD)) or not self.boxed() or not self.rated():
                self.yMax -= step
        if self.hori:
            self.xMin -= step
            if (self.stoppi and self.bumped_any(others, self.epsilon, LEFT__)) or not self.boxed() or not self.rated():
                self.xMin += step
            self.xMax += step
            if (self.stoppi and self.bumped_any(others, self.epsilon, RIGHT_)) or not self.boxed() or not self.rated():
                self.xMax -= step

    
    def grow4rec(self) -> None:
        assert self.cells is not None
        for c in self.cells:
            if c is not None:
                c.grow()

    def grow(self, steps: int | None = None) -> None:
        if self.age in (1000, 1300, 1500, 2000, 3000):
            if self.cells is not None:
                active = sum(c is not None for c in self.cells)
            else:
                active = 0
            if active:
                dbg(
                    "ACTIVE:",
                    self.type,
                    "id:", id(self),
                    "age:", self.age,
                    "activation:", self.activation,
                    "trigger:", self.midlifetrigger,
                    "children:", active
        )
        
        if steps is not None:
            for _ in range(steps):
                self.grow()
            return
        if self.age % self.DT == 0:
            self.newbours(self.DT)
        if self.age > self.activation:
            if self.parent is not None and self.parent.cells is not None:
                self.grow4self()
            if self.cells is not None:
                self.grow4rec()
        if self.age == self.midlifetrigger:
            dbg(
                "TRIGGER:",
                self.type,
                "id:", id(self),
                "age:", self.age,
                "children:", sum(c is not None for c in self.cells)
                if self.cells is not None else 0
            )

            self.trigger()
            self.newbours(self.DT)
        self.age += 1

    def nogrow(self) -> None:
        self.hori = False
        self.verti = False

    def finishCell(self, reason="unknown") -> None:
        if self.parent is not None and self.parent.cells is not None:
            for i, c in enumerate(self.parent.cells):
                if c is self:
                    self.parent.cells[i] = None
                    dbg("REMOVED:", reason, "age:", self.age, "type:", self.type)
                    return
                               
    def exitIfOutLier(self, canvas: Canvas) -> None:
        yc = self.yCtr()
        if self.xMax < canvas.xMin_at(yc) or self.xMin > canvas.xMax_at(yc):
            self.finishCell("outlier")

    def trigger(self) -> None:
        pass

    def collect_rects(
        self,
        out: list[tuple[int, int, int, int, tuple[int, int, int], tuple[int, int, int]]],
        boxing: bool = False,
    ) -> None:
        if self.xMax - self.xMin > 4 and self.yMax - self.yMin > 4:
            stroke_clr = (10, 10, 10) if boxing else self.clr.clr
            out.append((self.xMin, self.yMin, self.xMax, self.yMax, self.clr.clr, stroke_clr))
        if self.cells is not None:
            for c in reversed(self.cells):
                if c is not None:
                    c.collect_rects(out, boxing=boxing)

    def count(self) -> int:
        n = 1
        if self.cells is not None:
            for c in self.cells:
                if c is not None:
                    n += c.count()
        return n


class Atom(Cell):
    def __init__(self, parent: Cell, coparent: Cell | None = None) -> None:
        super().__init__(parent._rng)
        self.type = "Atom"
        self.hori = True
        self.verti = True
        self.stoppi = True
        self.ratio = 1.0
        self.parent = parent
        if coparent is None:
            self.clr = Color(self._rng, RED, YELLOW, BLUE, WHITE, GRIS, BLACK)
        else:
            self.coparent = coparent
            self.midlifetrigger = 500
            self.clr = Color(self._rng, RED, NAVY, WHITE)

    def trigger(self) -> None:
        if self.parent is not None and self.coparent is not None:
            if self.PROB(0.3):
                self.split()

    def split(self) -> None:
        self.cells = [None, None]
        for i in range(2):
            a = Atom(self)
            a.ratio = -1.0
            a.clr = self.clr if i == 0 else self.clr.complementary()
            a.setxy(self.xCtr() + (4 if i == 0 else -4), self.yCtr())
            self.cells[i] = a


class HLine(Cell):
    NRINTERSECTS = 25
    NRRHYTHMPLANES = 200
    NRATOMS = NRINTERSECTS + NRRHYTHMPLANES

    def __init__(self, parent: Cell) -> None:
        super().__init__(parent._rng)
        self.type = "HLine"
        self.parent = parent
        if parent.type == "Canvas":
            self.setxy(
                self.RAND(parent.xMin + 100, parent.xMax - 100),
                self.RAND(parent.yMin + 100, parent.yMax - 100),
            )
        else:
            self.setxy(
                self.RAND(parent.xMin + 10, parent.xMax - 10),
                self.RAND(parent.yMin + 10, parent.yMax - 10),
            )
        self.clr = Color(self._rng, YELLOW)
        self.hori = True
        self.stoppi = (abs(self.yCtr() - parent.yCtr()) < 50) or self.PROB(0.7)
        self.midlifetrigger = self.activation + 1000
        self.cells = [None] * self.NRATOMS

    def setxy(self, x: int, y: int) -> None:
        self.xMin = x - 1
        self.xMax = x + 1
        self.yMin = y - 6 - int(self._rng.uniform(0, 3))
        self.yMax = y + 5 + int(self._rng.uniform(0, 4))

    def setup(self) -> None:
        assert self.parent is not None and self.parent.cells is not None
        for cj in self.parent.cells:
            if cj is not self and cj is not None and cj.type == "VLine":
                a = Atom(self, cj)
                cj.insert(a)
                a.xMin = cj.xCtr() - 1
                a.xMax = cj.xCtr() + 1
                a.yMin = self.yCtr() - 1
                a.yMax = self.yCtr() + 1
                a.ratio = -1.0
                self.insertUnique(a)
        for _ in range(self.NRRHYTHMPLANES):
            a = Atom(self)
            a.clr = Color(self._rng, RED, BLUE, WHITE, GRIS, NAVY)
            x = int(self._rng.uniform(self.parent.xMin, self.parent.xMax))
            y = self.yCtr()
            a.xMin = x - 1
            a.xMax = x + 1
            a.yMin = y - 2
            a.yMax = y + 2
            a.hori = True
            a.verti = True
            a.stoppi = True
            a.epsilon = int((self.yMax - self.yMin) / 6)
            a.ratio = 2.0
            self.insert(a)
        self.purge1()
        self.purge2()

    def purge1(self) -> None:
        assert self.cells is not None
        for i in range(len(self.cells)):
            for j in range(len(self.cells)):
                ci = self.cells[i]
                cj = self.cells[j]
                if i != j and ci is not None and cj is not None:
                    assert cj.coparent is not None or not cj.biparental()
                    cond1 = (not cj.biparental()) and abs(ci.xCtr() - cj.xCtr()) < ci.epsilon + cj.epsilon
                    cond2 = cj.biparental() and abs(ci.xCtr() - cj.xCtr()) < (cj.coparent.xMax - cj.coparent.xMin) + ci.epsilon  # type: ignore[union-attr]
                    if cond1 or cond2:
                        if not ci.biparental():
                            self.cells[i] = None

    def purge2(self) -> None:
        if self.parent is not None and self.parent.type == "Canvas" and self.cells is not None:
            canvas: Canvas = self.parent  # type: ignore[assignment]
            for i, c in enumerate(self.cells):
                if c is not None:
                    yc = c.yCtr()
                    if c.xMax < canvas.xMin_at(yc) or c.xMin > canvas.xMax_at(yc):
                        self.cells[i] = None

    def purge3(self) -> None:
        assert self.cells is not None
        total = self.yMax - self.yMin
        before = sum(c is not None for c in self.cells)
        removed = 0
    
        for i, c in enumerate(self.cells):
            if c is None:
                continue
    
            span = c.yMax - c.yMin + 1
            coparent_ok = (
                c.coparent is None
                or span < 0.90 * (c.coparent.yMax - c.coparent.yMin)
            )
            should_remove = span < 0.90 * total and coparent_ok
    
            if should_remove:
                self.cells[i] = None
                removed += 1
    
        after = sum(c is not None for c in self.cells)
        dbg("HLine PURGE:", id(self), "before:", before, "removed:", removed, "after:", after)
                
    def trigger(self) -> None:
        self.purge3()
        self.compress()


class VLine(Cell):
    NRINTERSECTS = 25
    NRRHYTHMPLANES = 200
    NRATOMS = NRINTERSECTS + NRRHYTHMPLANES

    def __init__(self, parent: Cell) -> None:
        super().__init__(parent._rng)
        self.type = "VLine"
        self.parent = parent
        x = int(self._rng.uniform(parent.xMin + 5, parent.xMax - 5))
        if parent.type == "Canvas":
            canvas: Canvas = parent  # type: ignore[assignment]
            y = int(self._rng.uniform(canvas.yMin_at(x) + 5, canvas.yMax_at(x) - 5))
        else:
            y = int(self._rng.uniform(parent.yMin + 5, parent.yMax - 5))
        self.xMin = x - 5 - int(self._rng.uniform(0, 5))
        self.xMax = x + 4 + int(self._rng.uniform(0, 6))
        if self.PROB(0.05):
            self.xMin -= int(self._rng.uniform(8, 15))
            self.xMax += int(self._rng.uniform(8, 15))
        self.yMin = y - 1
        self.yMax = y + 1
        self.clr = Color(self._rng, YELLOW)
        self.hori = False
        self.verti = True
        self.stoppi = self.PROB(0.80)
        self.epsilon = 0
        self.age = 0
        self.activation = 300
        self.midlifetrigger = self.activation + 1000

    def setxy(self, x: int, y: int) -> None:
        self.xMin = x - 8 - int(self._rng.uniform(0, 4))
        self.xMax = x + 7 + int(self._rng.uniform(0, 4))
        self.yMin = y - 1
        self.yMax = y + 1

    def prep(self) -> None:
        self.cells = [None] * self.NRATOMS

    def setup(self) -> None:
        assert self.parent is not None
        for _ in range(self.NRRHYTHMPLANES):
            a = Atom(self)
            a.clr = Color(self._rng, RED, YELLOW, BLUE, WHITE, GRIS, NAVY)
            a.xMin = self.xCtr() - 2
            a.xMax = self.xCtr() + 3
            y = int(self._rng.uniform(self.parent.yMin + 1, self.parent.yMax - 1))
            a.yMin = y - 1
            a.yMax = y + 1
            a.hori = True
            a.verti = True
            a.stoppi = True
            a.epsilon = int((self.xMax - self.xMin) / 7)
            a.ratio = 0.5
            self.insert(a)
        self.purge1()
        self.purge2()
        dbg("MINI SETUP RESULT:", id(self), "bounds:", (self.xMin, self.xMax, self.yMin, self.yMax), "children:", 0 if self.cells is None else sum(c is not None for c in self.cells))

    def purge1(self) -> None:
        assert self.cells is not None
        for i in range(len(self.cells)):
            for j in range(len(self.cells)):
                ci = self.cells[i]
                cj = self.cells[j]
                if i != j and ci is not None and cj is not None:
                    cond1 = (not cj.biparental()) and abs(ci.yCtr() - cj.yCtr()) < ci.epsilon + cj.epsilon
                    cond2 = cj.biparental() and abs(ci.yCtr() - cj.yCtr()) < (cj.coparent.yMax - cj.coparent.yMin) + ci.epsilon  # type: ignore[union-attr]
                    if cond1 or cond2:
                        if not ci.biparental():
                            self.cells[i] = None

    def purge2(self) -> None:
        if self.parent is not None and self.parent.type == "Canvas" and self.cells is not None:
            canvas: Canvas = self.parent  # type: ignore[assignment]
            for i, c in enumerate(self.cells):
                if c is not None:
                    yc = c.yCtr()
                    if c.xMax < canvas.xMin_at(yc) or c.xMin > canvas.xMax_at(yc):
                        self.cells[i] = None

    def purge3(self) -> None:
        assert self.cells is not None
        total = self.xMax - self.xMin
        before = sum(c is not None for c in self.cells)
        removed = 0
    
        for i, c in enumerate(self.cells):
            if c is None:
                continue
    
            span = c.xMax - c.xMin + 1
            coparent_ok = (
                c.coparent is None
                or span < 0.90 * (c.coparent.xMax - c.coparent.xMin)
            )
            should_remove = span < 0.90 * total and coparent_ok
    
            if should_remove:
                self.cells[i] = None
                removed += 1
    
        after = sum(c is not None for c in self.cells)
        dbg("VLine PURGE:", id(self), "before:", before, "removed:", removed, "after:", after)
                
    def trigger(self) -> None:
        dbg("PURGE ENTRY:", self.type, "id:", id(self), "cells:", "None" if self.cells is None else f"slots={len(self.cells)}, non-None={sum(c is not None for c in self.cells)}")
        self.purge3()
        self.compress()
        


class Mini(Cell):
    INF = 1000000

    def __init__(self, parent: Cell) -> None:
        super().__init__(parent._rng)
        self.type = "Mini"
        self.parent = parent
        if self.PROB(0.25):
            dx, dy = 5, 3
        elif self.PROB(0.50):
            dx, dy = 3, 5
        else:
            dx, dy = 2, 2
        x = dx + int(self._rng.uniform(parent.xMin, max(parent.xMin, parent.xMax - dx)))
        y = dy + int(self._rng.uniform(parent.yMin, max(parent.yMin, parent.yMax - dy)))
        self.xMin = x
        self.xMax = x + dx
        self.yMin = y
        self.yMax = y + dy
        self.clr = Color(self._rng, GRIS, RED, BLUE, WHITE, YELLOW)
        self.hori = True
        self.verti = True
        self.stoppi = True
        self.ratio = float(dy) / float(dx) if self.PROB(0.75) else -1.0
        self.activation = 800 + self.RAND(200)
        self.midlifetrigger = self.activation + 200

    def fast(self) -> None:
        self.activation = 50
        self.midlifetrigger = self.activation + 200

    def done(self) -> None:
        self.midlifetrigger = -1

    def fuzzy(self, a: float, lo1: float, lo2: float, hi1: float, hi2: float) -> float:
        f1 = max(0.0, min(1.0, (a - lo1) / max(0.01, lo2 - lo1)))
        f2 = max(0.0, min(1.0, 1.0 - (a - hi1) / max(0.01, hi2 - hi1)))
        return f1 * f2

    def tiny(self) -> float:
        return self.fuzzy(self.area(), 0, 0, 1000, 2000)

    def small(self) -> float:
        return self.fuzzy(self.area(), 1000, 2000, 3000, 4000)

    def medium(self) -> float:
        return self.fuzzy(self.area(), 3000, 4000, 6000, 8000)

    def large(self) -> float:
        return self.fuzzy(self.area(), 6000, 8000, self.INF, self.INF)

    def hstretched(self) -> float:
        return self.fuzzy(self.dydx(), 0.00, 0.00, 0.66, 1.50)

    def squarish(self) -> float:
        return self.fuzzy(self.dydx(), 0.66, 0.80, 1.25, 1.50)

    def square(self) -> float:
        return self.fuzzy(self.dydx(), 0.75, 0.90, 1.10, 1.25)

    def vstretched(self) -> float:
        return self.fuzzy(self.dydx(), 0.66, 1.50, self.INF, self.INF)

    def recursible(self) -> float:
        return self.fuzzy(self.nesting(), 0.00, 0.00, 0.80, 3.20)

    def P(self, p: float) -> bool:
        return self._rng.random() < p

    def setup(self) -> None:
        self.nogrow()
        retry = 0
        finished = (self.cells is not None) or (self.type == "Atom")
        dbg("MINI INITIAL:", id(self), "type:", self.type, "cells:", self.cells, "finished:", finished)
        while not finished:
            retry += 1
            if retry > 1000:
                finished = True  # as in Mini.pde: give up after 1000 retries
                dbg("MINI RETRY LIMIT:", "bounds:", (self.xMin, self.xMax, self.yMin, self.yMax), "area:", self.area(), "ratio:", self.dydx(), "nesting:", self.nesting(), "recursible:", self.recursible(), "tiny:", self.tiny(), "hstretched:", self.hstretched())
            num = math.floor(self._rng.uniform(0, 22))
            if num == 0 and self.P(self.recursible()) and self.P(self.hstretched()) and self.P(self.tiny()):
                self.setupH2(); finished = True
            elif num == 1 and self.P(self.recursible()) and self.P(self.hstretched()) and self.P(self.small()):
                self.setupG(); finished = True
            elif num == 2 and self.P(self.recursible()) and self.P(self.hstretched()) and self.P(self.medium()):
                self.setupHN(); finished = True
            elif num == 3 and self.P(self.recursible()) and self.P(self.hstretched()) and self.P(self.large()):
                self.setupHN(); finished = True
            elif num == 4 and self.P(self.vstretched()) and self.P(self.tiny()):
                self.setupA(); finished = True
            elif num == 5 and self.P(self.vstretched()) and self.P(self.small()):
                self.setupG(); finished = True
            elif num == 6 and self.P(self.recursible()) and self.P(self.vstretched()) and self.P(self.medium()):
                self.setupVNL(); finished = True
            elif num == 7 and self.P(self.vstretched()) and self.P(self.medium()):
                self.setupG(); finished = True
            elif num == 8 and self.P(self.recursible()) and self.P(self.vstretched()) and self.P(self.large()):
                self.setupVNU(); finished = True
            elif num == 9 and self.P(self.recursible()) and self.P(self.vstretched()) and self.P(self.large()):
                self.setupVNL(); finished = True
            elif num == 10 and self.P(self.squarish()) and self.P(self.tiny()):
                self.setupA(); finished = True
            elif num == 11 and self.P(self.recursible()) and self.P(self.squarish()) and self.P(self.small()):
                self.setupNxN(); finished = True
            elif num == 12 and self.P(self.recursible()) and self.P(self.squarish()) and self.P(self.small()):
                self.setupG(); finished = True
            elif num == 13 and self.P(self.squarish()) and self.P(self.small()):
                self.setup2x2(); finished = True
            elif num == 14 and self.P(self.recursible()) and self.P(self.squarish()) and self.P(self.small()):
                self.setup2x2(); finished = True
            elif num == 15 and self.P(self.recursible()) and self.P(self.squarish()) and self.P(self.medium()):
                self.setupG(); finished = True
            elif num == 16 and self.P(self.recursible()) and self.P(self.square()) and self.P(self.tiny()):
                self.setup2x2(); finished = True
            elif num == 17 and self.P(self.recursible()) and self.P(self.square()) and self.P(self.small()):
                self.setupG(); finished = True
            elif num == 18 and self.P(self.recursible()) and self.P(self.square()) and self.P(self.small()):
                self.setup2x2(); finished = True
            elif num == 19 and self.P(self.recursible()) and self.P(self.square()) and self.P(self.medium()):
                self.setup2x2(); finished = True
            elif num == 20 and self.P(self.recursible()) and self.P(self.square()) and self.P(self.medium()):
                self.setupG(); finished = True
            elif num == 21 and self.P(0.01):
                self.setupA(); finished = True
            dbg("MINI ATTEMPT:", id(self), "num:", num, "cells:", None if self.cells is None else sum(c is not None for c in self.cells))
        dbg("AFTER MINI SETUP:", id(self), "cells:", None if self.cells is None else sum(c is not None for c in self.cells), "retry:", retry)

    def setupA(self) -> None:
        self.done()

    def setup2x2(self) -> None:
        dx = self.xMax - self.xMin
        dy = self.yMax - self.yMin
        c0, c1, c2, c3 = Atom(self), Atom(self), Atom(self), Atom(self)
        hx, hy = int(dx / 2), int(dy / 2)
        c0.xMin, c0.xMax, c0.yMin, c0.yMax = self.xMin, self.xMin + hx, self.yMin, self.yMin + hy
        c1.xMin, c1.xMax, c1.yMin, c1.yMax = self.xMin + hx, self.xMax, self.yMin, self.yMin + hy
        c2.xMin, c2.xMax, c2.yMin, c2.yMax = self.xMin, self.xMin + hx, self.yMin + hy, self.yMax
        c3.xMin, c3.xMax, c3.yMin, c3.yMax = self.xMin + hx, self.xMax, self.yMin + hy, self.yMax
        for c in (c0, c1, c2, c3):
            c.hori = False
            c.verti = False
        c1.clr = c0.clr.fresh()
        c2.clr = c1.clr
        c3.clr = c0.clr
        self.cells = [c0, c1, c2, c3]
        self.done()

    def setupG(self) -> None:
        x = int((self.xMin + self.xMax) / 2)
        y = int((self.yMin + self.yMax) / 2)
        if self.PROB(0.90):
            self.cells = [None]
            a = Atom(self)
            span = min(self.xMax - self.xMin, self.yMax - self.yMin)
            var = self.RAND(9, 13) if (self.xMax - self.xMin > 50 and self.yMax - self.yMin > 50) else self.RAND(5, max(5, int(span / 4)))
            a.xMin = x - var
            a.xMax = x + var
            a.yMin = y - var
            a.yMax = y + var
            a.clr = self.clr.complementary()
            a.hori = False
            a.verti = False
            if a.boxed():
                self.insert(a)
        self.done()

    def setupNxN(self) -> None:
        dx = float(self.xMax - self.xMin)
        dy = float(self.yMax - self.yMin)
        nx = max(1, round(dx / 10.0))
        ny = max(1, round(dy / 10.0))
        x_step = dx / nx
        y_step = dy / ny
        self.cells = [None] * ((nx + 2) * (ny + 2))
        prevs: list[list[Color | None]] = [[None] * (ny + 1) for _ in range(nx + 1)]
        for i in range(nx):
            for j in range(ny):
                a = Atom(self)
                a.xMin = int(self.xMin + i * x_step)
                a.xMax = int(self.xMin + (i + 1) * x_step)
                a.yMin = int(self.yMin + j * y_step)
                a.yMax = int(self.yMin + (j + 1) * y_step)
                a.clr = Color(self._rng, RED, BLUE, YELLOW, BLACK, WHITE, GRIS)
                while (i > 0 and prevs[i - 1][j] is not None and a.clr.is_same_label(prevs[i - 1][j])) or (
                    j > 0 and prevs[i][j - 1] is not None and a.clr.is_same_label(prevs[i][j - 1])
                ):
                    a.clr = Color(self._rng, RED, BLUE, YELLOW, BLACK, WHITE, GRIS)
                a.hori = False
                a.verti = False
                a.stoppi = True
                a.activation = 100
                prevs[i][j] = a.clr
                self.insert(a)
        self.done()

    def setupVNU(self) -> None:
        if self.dydx() > 3:
            n = 5
        elif self.dydx() > 2:
            n = 4
        else:
            n = 3
        self.cells = [None] * n
        prevs: list[Color | None] = [None] * n
        h = HLine(self)
        h.setxy(int((self.xMin + self.xMax) / 2), self.yMin + 4 + self.RAND(4))
        h.clr = Color(self._rng, WHITE)
        h.setup()
        h.yMin = self.yMin
        h.yMax = self.yMin + 2 * (h.yCtr() - self.yMin)
        self.insert(h)
        y_begin = float(h.yMax)
        y_step = (self.yMax - y_begin) / float(n - 1)
        a = Mini(self)
        y_begin += y_step / 2.0
        a.setxy(int((self.xMax + self.xMin) / 2), int(y_begin))
        a.clr = Color(self._rng, GRIS, RED, BLUE, YELLOW)
        a.ratio = -1.0
        a.fast()
        prevs[1] = a.clr
        self.insert(a)
        for i in range(2, n):
            b = Mini(self)
            y_begin += y_step
            b.setxy(int((self.xMax + self.xMin) / 2), int(y_begin))
            b.clr = Color(self._rng, GRIS, RED, BLUE, YELLOW)
            while prevs[i - 1] is not None and b.clr.is_same_label(prevs[i - 1]):
                b.clr = Color(self._rng, GRIS, RED, BLUE, YELLOW)
            b.ratio = -1.0
            b.fast()
            prevs[i] = b.clr
            self.insert(b)
        self.done()

    def setupVNL(self) -> None:
        if self.dydx() > 3:
            n = 5
        elif self.dydx() > 2:
            n = 4
        else:
            n = 3
        self.cells = [None] * n
        prevs: list[Color | None] = [None] * n
        h = HLine(self)
        h.setxy(int((self.xMin + self.xMax) / 2), self.yMax - 4 - self.RAND(4))
        h.clr = Color(self._rng, WHITE)
        h.setup()
        h.yMax = self.yMax
        h.yMin = self.yMax - 2 * (self.yMax - h.yCtr())
        self.insert(h)
        y_end = float(h.yMin)
        y_step = (y_end - self.yMin) / float(n - 1)
        a = Mini(self)
        y_begin = self.yMin + y_step / 2.0
        a.setxy(int((self.xMax + self.xMin) / 2), int(y_begin))
        a.clr = Color(self._rng, GRIS, RED, BLUE, YELLOW, WHITE)
        a.ratio = -1.0
        a.fast()
        prevs[1] = a.clr
        self.insert(a)
        for i in range(2, n):
            b = Mini(self)
            y_begin += y_step
            b.setxy(int((self.xMax + self.xMin) / 2), int(y_begin))
            b.clr = Color(self._rng, GRIS, RED, BLUE, YELLOW, WHITE)
            while prevs[i - 1] is not None and b.clr.is_same_label(prevs[i - 1]):
                b.clr = Color(self._rng, GRIS, RED, BLUE, YELLOW, GRIS)
            b.ratio = -1.0
            b.fast()
            prevs[i] = b.clr
            self.insert(b)
        self.done()

    def setupH2(self) -> None:
        self.setupHN(2)

    def setupHN(self, n: int | None = None) -> None:
        if n is None:
            if self.dydx() < 0.33:
                n = 5
            elif self.dydx() < 0.50:
                n = 4
            else:
                n = 3
        self.cells = [None] * n
        prevs: list[Color | None] = [None] * n
        x_begin = float(self.xMin)
        x_step = (self.xMax - x_begin) / float(n)
        a = Mini(self)
        x_begin += x_step / 2.0
        a.setxy(int(x_begin), int((self.yMax + self.yMin) / 2))
        a.clr = Color(self._rng, GRIS, RED, BLUE, YELLOW, WHITE)
        a.ratio = -1.0
        a.fast()
        prevs[0] = a.clr
        self.insert(a)
        for i in range(1, n):
            b = Mini(self)
            x_begin += x_step
            half_step = int(x_step / 2.0)
            b.setxy(int(x_begin) + self.RAND(-half_step, half_step), int((self.yMax + self.yMin) / 2))
            b.clr = Color(self._rng, GRIS, RED, BLUE, YELLOW, WHITE)
            while prevs[i - 1] is not None and b.clr.is_same_label(prevs[i - 1]):
                b.clr = Color(self._rng, GRIS, RED, BLUE, YELLOW)
            b.ratio = -1.0
            b.fast()
            prevs[i] = b.clr
            self.insert(b)
        self.done()

    def trigger(self) -> None:
        dbg("BEFORE MINI SETUP:", id(self), "bounds:", (self.xMin, self.xMax, self.yMin, self.yMax), "cells:", self.cells)
        dbg("MINI TRIGGER:", (self.xMin, self.xMax, self.yMin, self.yMax), "age:", self.age, "id:", id(self))    
        dbg("MINI TRIGGER:", "bounds:", (self.xMin, self.xMax, self.yMin, self.yMax), "age:", self.age)
        dbg("PURGE ENTRY:", self.type, "id:", id(self), "cells:", "None" if self.cells is None else f"slots={len(self.cells)}, non-None={sum(c is not None for c in self.cells)}")
        self.setup()
        self.done()


class Micro(Cell):
    def __init__(self, parent: Cell) -> None:
        super().__init__(parent._rng)
        self.type = "Micro"
        self.parent = parent
        y = parent.yCtr() + self.RAND(-75, 75)
        x = (parent.xMin + self.RAND(75)) if self.PROB(0.5) else (parent.xMax - self.RAND(75))
        self.setxy(x, y)
        self.hori = True
        self.verti = True
        self.stoppi = True
        self.ratio = 1.0
        self.clr = parent.clr
        self.epsilon = 10
        self.activation = 10
        self.midlifetrigger = self.activation + 50

    def setup(self) -> None:
        self.hori = False
        self.verti = False
        if self.largeEnough():
            self.cells = [None]
            a = Micro(self)
            a.xMin = self.xCtr() - int(self._rng.uniform(10, 15))
            a.xMax = self.xCtr() + int(self._rng.uniform(10, 15))
            a.yMin = self.yCtr() - int(self._rng.uniform(15, 20))
            a.yMax = self.yCtr() + int(self._rng.uniform(15, 20))
            a.hori = False
            a.verti = False
            a.clr = Color(self._rng, YELLOW)
            self.insert(a)
            a.cells = [None]
            b = Atom(a)
            b.xMax = a.xMax
            b.yMax = a.yMax
            b.xMin = a.xMin + int((a.xMax - a.xMin) / 3)
            b.yMin = a.yMin + int((a.yMax - a.yMin) / 3)
            b.hori = False
            b.verti = False
            b.clr = Color(self._rng, GRIS) if self.PROB(0.6) else Color(self._rng, BLACK)
            a.insert(b)
        else:
            self.finishCell("toosmall")

    def largeEnough(self) -> bool:
        return (self.xMax - self.xMin > 40) or (self.yMax - self.yMin > 40)

    def trigger(self) -> None:
        if self.parent is not None and self.parent.type == "Canvas":
            self.setup()
            dbg("MINI AFTER SETUP:", id(self), "bounds:", (self.xMin, self.xMax, self.yMin, self.yMax), "children:", 0 if self.cells is None else sum(c is not None for c in self.cells))


class Quad(Cell):
    def __init__(self, parent: Cell) -> None:
        super().__init__(parent._rng)
        self.type = "Quad"
        self.parent = parent
        self.clr = parent.clr
        self.hori = True
        self.verti = True
        self.stoppi = True
        self.ratio = 0.75
        self.activation = 0
        self.midlifetrigger = 100
        self.fillGrey = False
        self.fillYellow = False

    def setxy_sized(self, x: int, y: int, hsize: int, vsize: int) -> None:
        self.xMin = x - int(hsize / 2)
        self.xMax = x + int(hsize / 2)
        self.yMin = y - int(vsize / 2)
        self.yMax = y + int(vsize / 2)

    def setup(self, faux: bool) -> None:
        self.setxy_sized(self.xCtr(), self.yCtr(), 100, 100)
        self.cells = [None] * 4
        for i in range(4):
            x = self.xCtr()
            y = self.yCtr()
            c = Quad(self)
            c.setxy(self.xCtr(), self.yCtr())
            c.clr = Color(self._rng, WHITE if i in (1, 2) else GRIS)
            c.hori = c.verti = (i != 1)
            x += 11 if i > 1 else 0
            y += 9 if (i % 2 == 1) else 0
            c.setxy_sized(x, y, 10, 8)
            self.insert(c)
        if faux:
            self.setupBIS()
        else:
            self.setupTOP()

    def setupTOP(self) -> None:
        # The upper quadruple: its right-hand grey cell (cells[3]) grows into a big block
        # that used to stay empty. Mark it for delayed subdivision, like the lower grey cells.
        assert self.cells is not None
        c3: Quad = self.cells[3]  # type: ignore[assignment]
        c3.fillGrey = True
        c3.midlifetrigger = 1100

    def setupBIS(self) -> None:
        assert self.cells is not None
        offset = self.RAND(50)
        c0: Quad = self.cells[0]  # type: ignore[assignment]
        c1: Quad = self.cells[1]  # type: ignore[assignment]
        c2: Quad = self.cells[2]  # type: ignore[assignment]
        c3: Quad = self.cells[3]  # type: ignore[assignment]
        c1.clr = Color(self._rng, YELLOW)
        c1.xMin -= offset
        c1.xMax -= offset
        c1.hori = True
        c2.clr = Color(self._rng, YELLOW)
        c0.fillGrey = True
        c3.fillGrey = True
        c1.fillYellow = True
        c2.fillYellow = True
        c0.midlifetrigger = 1100
        c3.midlifetrigger = 1100
        c1.midlifetrigger = 400
        c2.midlifetrigger = 400

    def shrapnel(self) -> None:
        if self.cells is not None and self.parent is not None:
            for c in self.cells:
                if c is not None:
                    c.verti = c.hori
                    c.parent = self.parent
                    self.parent.insert(c)
            self.finishCell("shrapnel")

    def _subdivide_with_color(self, label: int) -> None:
        w = self.xMax - self.xMin
        h = self.yMax - self.yMin
        dbg("SUBDIVIDE ENTRY:", label, "w:", w, "h:", h)
        if w < 12 or h < 12:
           return
        
        self.cells = [None]
        m = Mini(self)
        m.xMin, m.xMax, m.yMin, m.yMax = self.xMin, self.xMax, self.yMin, self.yMax
        m.clr = Color(self._rng, label)
        m.hori = False
        m.verti = False
        self.insert(m)
        
        m.setup()
        for c in m.cells or []: dbg("FILL MINI:", c.xMin, c.xMax, c.yMin, c.yMax, "age:", c.age, "cells:", None if c.cells is None else len(c.cells), "non-None:", 0 if c.cells is None else sum(x is not None for x in c.cells)) if c is not None else None
                
        for c in m.cells or []: dbg("FILL CHILD:", type(c).__name__, "id:", id(c), "bounds:", (c.xMin, c.xMax, c.yMin, c.yMax), "activation:", c.activation, "trigger:", c.trigger) if c is not None else None
        n = 0 if m.cells is None else sum(c is not None for c in m.cells)

        dbg("QUAD FILL:", label, "cells:", None if m.cells is None else len(m.cells))
        if m.cells is None:
            dbg("  >>> 2x2 FALLBACK")
            m.setup2x2()

    def trigger(self) -> None:
        dbg("QUAD TRIGGER:", self.age, "bounds:", self.xMin, self.xMax, self.yMin, self.yMax, "size:", self.xMax-self.xMin, self.yMax-self.yMin)
        if self.fillGrey:
            self.fillGrey = False
            self._subdivide_with_color(GRIS)
        elif self.fillYellow:
            self.fillYellow = False
            self._subdivide_with_color(YELLOW)
        else:
            self.shrapnel()

class Canvas(Cell):
    MAXX = int(1270.0 / math.sqrt(2))  # 898 px
    MAXY = int(1270.0 / math.sqrt(2))  # 898 px

    def __init__(self, rng: random.Random, cx: int, cy: int) -> None:
        super().__init__(rng)
        self.type = "Canvas"
        self.xMin = cx - int(self.MAXX / 2)
        self.xMax = cx + int(self.MAXX / 2)
        self.yMin = cy - int(self.MAXY / 2)
        self.yMax = cy + int(self.MAXY / 2)
        self.parent = None
        self.age = 0
        self.midlifetrigger = 110

    def xMin_at(self, y: int) -> int:
        yc = self.yCtr()
        return self.xMin + ((yc - y) if y < yc else (y - yc))

    def xMax_at(self, y: int) -> int:
        yc = self.yCtr()
        return self.xMax - ((yc - y) if y < yc else (y - yc))

    def yMin_at(self, x: int) -> int:
        xc = self.xCtr()
        return self.yMin + ((xc - x) if x < xc else (x - xc))

    def yMax_at(self, x: int) -> int:
        xc = self.xCtr()
        return self.yMax - ((xc - x) if x < xc else (x - xc))

    def setup(self) -> None:
        self.clr = Color(self._rng, WHITE)
        NRQUADS, NRHLINES, NRVLINES, NRMINIS, NRMICROS = 2, 15, 30, 75, 20
        self.cells = [None] * (4 * NRQUADS + NRHLINES + 2 * NRVLINES + NRMINIS + NRMICROS)
        self.midlifetrigger = 500

        qy = int(self._rng.uniform(self.yMin + 50, self.yMin + 125))
        qx = int(self._rng.uniform(self.xMin_at(qy) + 10, self.xMax_at(qy) - 10))
        q = Quad(self)
        q.setxy(qx, qy)
        q.setup(False)
        self.insert(q)

        q2 = Quad(self)
        q2.setxy(self.xCtr(), self.yMax - self.RAND(150, 220))
        q2.setup(True)
        self.insert(q2)

        for _ in range(NRHLINES):
            self.insert(HLine(self))

        for _ in range(NRVLINES):
            v = VLine(self)
            self.insert(v)
            v.prep()
            if v.stoppi:
                twin = VLine(self)
                v.copy(twin)
                y = int(6 * self.yMax / 7) if (v.yCtr() < int(self.yMax / 2)) else int(self.yMax / 3)
                twin.yMin = y
                twin.yMax = y
                twin.prep()
                self.insert(twin)

        self.purge1()

        for c in self.cells:
            if c is not None and c.type == "HLine":
                c.setup()  # type: ignore[attr-defined]
        for c in self.cells:
            if c is not None and c.type == "VLine":
                c.setup()  # type: ignore[attr-defined]
        for _ in range(NRMINIS):
            self.insert(Mini(self))
        for _ in range(NRMICROS):
            self.insert(Micro(self))

        self.purge2()
        self.purge3()

    def purge1(self) -> None:
        assert self.cells is not None
        for i in range(len(self.cells)):
            for j in range(len(self.cells)):
                ci = self.cells[i]
                cj = self.cells[j]
                if i != j and ci is not None and cj is not None and not ci.twin(cj):
                    hit = (
                        (ci.type == "Micro" and cj.type == "Micro" and abs(ci.xCtr() - cj.xCtr()) < 30 and abs(ci.yCtr() - cj.yCtr()) < 30)
                        or (
                            ci.type == "Mini"
                            and cj.type == "Mini"
                            and (
                                (abs(ci.xCtr() - cj.xCtr()) < 30 and abs(ci.yCtr() - cj.yCtr()) < 30)
                                or ci.bumped_other(cj, 0)
                            )
                        )
                        or (
                            ci.type == "HLine"
                            and cj.type == "HLine"
                            and abs(ci.yCtr() - cj.yCtr()) <= 3 + int((ci.yMax - ci.yMin) / 2) + int((cj.yMax - cj.yMin) / 2)
                        )
                        or (
                            ci.type == "VLine"
                            and cj.type == "VLine"
                            and abs(ci.xCtr() - cj.xCtr()) <= 3 + int((ci.xMax - ci.xMin) / 2) + int((cj.xMax - cj.xMin) / 2)
                        )
                    )
                    if hit:
                        self.cells[i] = None

    def purge2(self) -> None:
        if self.cells is not None:
            for c in list(self.cells):
                if c is not None:
                    c.exitIfOutLier(self)

    def purge3(self) -> None:
        before = sum(c is not None for c in self.cells)

        assert self.cells is not None
        for i, c in enumerate(self.cells):
            if c is None:
                continue
            if c.type == "HLine" and (c.yCtr() < self.yMin + 50 or c.yCtr() > self.yMax - 50):
                self.cells[i] = None
            elif c.type == "VLine" and (c.xCtr() < self.xMin + 75 or c.xCtr() > self.xMax - 75):
                self.cells[i] = None
            elif c.type == "Mini" and (
                c.xCtr() < self.xMin + 100 or c.xCtr() > self.xMin + 800 or c.yCtr() < self.yMin + 100
            ):
                self.cells[i] = None
        after = sum(c is not None for c in self.cells)
        dbg(
            "PURGE3:",
            self.type,
            "age:", self.age,
            "before:", before,
            "after:", after,
            "removed:", before - after
        )
        dbg("PURGE EXIT:", self.type, "id:", id(self), "non-None:", sum(c is not None for c in self.cells))

    def trigger(self) -> None:
        self.compress()


# --- Headless Rasterization (PNG / PPM / SVG) ---

def _lozenge_bounds(width: int, height: int) -> tuple[int, int, int, int, int, int]:
    x_min = int((width - Canvas.MAXX) / 2)
    x_max = int((width + Canvas.MAXX) / 2) + 1
    x_ctr = int(width / 2)
    y_min = int((height - Canvas.MAXY) / 2)
    y_max = int((height + Canvas.MAXY) / 2) + 1
    y_ctr = int(height / 2)
    return x_min, x_max, x_ctr, y_min, y_max, y_ctr


def render_frame_rgb(
    canvas: Canvas,
    width: int = 1000,
    height: int = 1000,
    printing: bool = False,
    boxing: bool = False,
) -> bytearray:
    """Rasterize the Canvas + lozenge mask into an 8-bit RGB buffer."""
    bg = (255, 255, 255) if printing else (0, 0, 0)
    buf = bytearray(bg) * (width * height)

    rects: list[tuple[int, int, int, int, tuple[int, int, int], tuple[int, int, int]]] = []
    canvas.collect_rects(rects, boxing=boxing)

    for x0, y0, x1, y1, fill_c, stroke_c in rects:
        rx0 = max(0, x0)
        rx1 = min(width, x1)
        ry0 = max(0, y0)
        ry1 = min(height, y1)
        if rx1 <= rx0 or ry1 <= ry0:
            continue
        fill_row = bytes(fill_c) * (rx1 - rx0)
        for y in range(ry0, ry1):
            off = (y * width + rx0) * 3
            buf[off: off + len(fill_row)] = fill_row
        if boxing:
            sr, sg, sb = stroke_c
            s_row = bytes(stroke_c) * (rx1 - rx0)
            if 0 <= y0 < height:
                off = (y0 * width + rx0) * 3
                buf[off: off + len(s_row)] = s_row
            if 0 <= y1 - 1 < height:
                off = ((y1 - 1) * width + rx0) * 3
                buf[off: off + len(s_row)] = s_row
            for y in range(ry0, ry1):
                if 0 <= x0 < width:
                    i0 = (y * width + x0) * 3
                    buf[i0], buf[i0 + 1], buf[i0 + 2] = sr, sg, sb
                if 0 <= x1 - 1 < width:
                    i1 = (y * width + (x1 - 1)) * 3
                    buf[i1], buf[i1 + 1], buf[i1 + 2] = sr, sg, sb

    # Mask outside the 45-degree lozenge and draw border line
    x_min, x_max, x_ctr, y_min, y_max, y_ctr = _lozenge_bounds(width, height)
    half_x = (x_max - x_min) / 2.0
    half_y = (y_max - y_min) / 2.0
    br, bg_c, bb = bg
    for y in range(height):
        dy = abs(y - y_ctr) / max(1.0, half_y)
        row_off = y * width
        if dy >= 1.0:
            row_bytes = bytes(bg) * width
            buf[row_off * 3: (row_off + width) * 3] = row_bytes
            continue
        max_dx = half_x * (1.0 - dy)
        lx = int(math.floor(x_ctr - max_dx))
        rx = int(math.ceil(x_ctr + max_dx))
        if lx > 0:
            left_n = min(width, lx)
            buf[row_off * 3: (row_off + left_n) * 3] = bytes(bg) * left_n
        if rx < width:
            rx0 = max(0, rx)
            buf[(row_off + rx0) * 3: (row_off + width) * 3] = bytes(bg) * (width - rx0)
        for bx in (lx, rx - 1):
            if 0 <= bx < width:
                bi = (row_off + bx) * 3
                buf[bi], buf[bi + 1], buf[bi + 2] = 180, 180, 180

    return buf


def write_png_rgb(path: Path, width: int, height: int, rgb_bytes: bytes | bytearray) -> None:
    def chunk(tag: bytes, data: bytes) -> bytes:
        body = tag + data
        return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF)

    stride = width * 3
    raw = bytearray()
    for y in range(height):
        raw.append(0)
        start = y * stride
        raw.extend(rgb_bytes[start: start + stride])

    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    compressed = zlib.compress(bytes(raw), level=6)
    path.write_bytes(
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", ihdr)
        + chunk(b"IDAT", compressed)
        + chunk(b"IEND", b"")
    )


def render_svg(
    canvas: Canvas,
    width: int = 1000,
    height: int = 1000,
    printing: bool = True,
    boxing: bool = False,
) -> str:
    bg_hex = "#ffffff" if printing else "#000000"
    x_min, x_max, x_ctr, y_min, y_max, y_ctr = _lozenge_bounds(width, height)
    poly_pts = f"{x_ctr},{y_min} {x_max},{y_ctr} {x_ctr},{y_max} {x_min},{y_ctr}"

    rects: list[tuple[int, int, int, int, tuple[int, int, int], tuple[int, int, int]]] = []
    canvas.collect_rects(rects, boxing=boxing)

    lines = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
        f'  <rect width="{width}" height="{height}" fill="{bg_hex}"/>',
        '  <defs><clipPath id="lozenge">',
        f'    <polygon points="{poly_pts}"/>',
        '  </clipPath></defs>',
        '  <g clip-path="url(#lozenge)">',
    ]
    for x0, y0, x1, y1, fill_c, stroke_c in rects:
        w = x1 - x0
        h = y1 - y0
        stroke_attr = f' stroke="rgb({stroke_c[0]},{stroke_c[1]},{stroke_c[2]})"' if boxing else ""
        lines.append(
            f'    <rect x="{x0}" y="{y0}" width="{w}" height="{h}" '
            f'fill="rgb({fill_c[0]},{fill_c[1]},{fill_c[2]})"{stroke_attr}/>'
        )
    lines.append("  </g>")
    lines.append(f'  <polygon points="{poly_pts}" fill="none" stroke="rgb(180,180,180)" stroke-width="1"/>')
    lines.append("</svg>")
    return "\n".join(lines)


def generate_one(
    seed: int,
    steps: int,
    size: int,
    out_png: Path | None,
    out_svg: Path | None,
    printing: bool,
    boxing: bool,
    video_path: Path | None = None,
    fps: int = 30,
    frame_step: int = 2,
    frames_dir: Path | None = None,
) -> int:
    rng = random.Random(seed)
    canvas = Canvas(rng, int(size / 2), int(size / 2))
    canvas.setup()

    ff_proc: subprocess.Popen[bytes] | None = None
    if video_path is not None:
        ff_bin = shutil.which("ffmpeg")
        if ff_bin is None:
            raise RuntimeError("ffmpeg not found in PATH; cannot encode MP4 video.")
        ff_proc = subprocess.Popen(
            [
                ff_bin,
                "-y",
                "-f", "rawvideo",
                "-pixel_format", "rgb24",
                "-video_size", f"{size}x{size}",
                "-framerate", str(fps),
                "-i", "-",
                "-c:v", "libx264",
                "-pix_fmt", "yuv420p",
                "-crf", "18",
                str(video_path),
            ],
            stdin=subprocess.PIPE,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
        )

    if frames_dir is not None:
        frames_dir.mkdir(parents=True, exist_ok=True)

    frame_idx = 0
    for step in range(steps):
        canvas.grow()
        if step in (0, 99, 499, 999, 1999, 2999):
            dbg(
            step + 1,
            "age:", canvas.age,
            "cells:", canvas.count()
        )
        if step in (999, 1099, 1199, 1299, 1399, 1499, 1599, 1699, 1799, 1899, 1999):
            dbg(step + 1, canvas.count())
        if (video_path is not None or frames_dir is not None) and (step % frame_step == 0):
            buf = render_frame_rgb(canvas, size, size, printing=printing, boxing=boxing)
            if ff_proc is not None and ff_proc.stdin is not None:
                ff_proc.stdin.write(buf)
            if frames_dir is not None:
                write_png_rgb(frames_dir / f"frame-{frame_idx:04d}.png", size, size, buf)
            frame_idx += 1

    if ff_proc is not None:
        assert ff_proc.stdin is not None
        ff_proc.stdin.close()
        _, err = ff_proc.communicate()
        if ff_proc.returncode != 0:
            raise RuntimeError(f"ffmpeg failed: {err.decode('utf-8', errors='replace')}")

    if out_png is not None:
        buf = render_frame_rgb(canvas, size, size, printing=printing, boxing=boxing)
        write_png_rgb(out_png, size, size, buf)
    if out_svg is not None:
        out_svg.write_text(
            render_svg(canvas, size, size, printing=printing, boxing=boxing),
            encoding="utf-8",
        )
    return canvas.count()


def _init_worker(debug: bool) -> None:
    """Make --debug effective in worker processes (needed with the spawn start method)."""
    global DEBUG
    DEBUG = debug


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Headless Python port of Loe Feijs's Victory Boogie Woogie (VBW) generator."
    )
    parser.add_argument("--seed", type=int, default=-1, help="Positive integer seed (-1 = random).")
    parser.add_argument("--steps", type=int, default=3000, help="Growth steps to run (default: 3000; the image stops changing at about 2500).")
    parser.add_argument("--size", type=int, default=1000, help="Canvas width/height in px (default: 1000).")
    parser.add_argument("-o", "--output", default=None, help="Output PNG path (default: canvas<seed>.png).")
    parser.add_argument(
        "--svg",
        nargs="?",
        const="__AUTO__",
        default=None,
        help="Export SVG vector poster (pass --svg alone to derive from PNG name).",
    )
    parser.add_argument("--print-look", action="store_true", help="Use white corner mask (print style) instead of black.")
    parser.add_argument("--boxing", action="store_true", help="Draw cell outlines (Processing 'b' toggle).")
    parser.add_argument("--video", default=None, help="Stream growth animation directly to MP4 via ffmpeg.")
    parser.add_argument("--fps", type=int, default=30, help="Video frame rate (default: 30).")
    parser.add_argument("--frame-step", type=int, default=2, help="Growth steps per video frame (default: 2, matching Processing).")
    parser.add_argument("--frames-dir", default=None, help="Optional directory to dump PNG frame sequence.")
    parser.add_argument("--debug", action="store_true", help="Print growth/purge diagnostics (very verbose).")
    parser.add_argument("--batch", type=int, default=1, help="Generate N random artworks unattended.")
    parser.add_argument("--jobs", type=int, default=1, help="Parallel worker processes for --batch (0 = all CPUs, default: 1). One image is always computed by one process.")
    args = parser.parse_args(argv)
    global DEBUG
    DEBUG = args.debug

    jobs = (os.cpu_count() or 1) if args.jobs == 0 else max(1, args.jobs)
    if args.frames_dir and args.batch > 1:
        parser.error("--frames-dir can only be used with --batch 1")

    tasks = []
    for i in range(args.batch):
        seed = args.seed if (args.seed > 0 and args.batch == 1) else (1 + secrets.randbelow(2_147_483_646))
        out_png = Path(args.output) if (args.output and args.batch == 1) else Path(f"canvas{seed}.png")
        out_svg: Path | None = None
        if args.svg is not None:
            out_svg = out_png.with_suffix(".svg") if args.svg == "__AUTO__" else Path(args.svg)
        video_path = Path(args.video) if (args.video and args.batch == 1) else (Path(f"canvas{seed}.mp4") if args.video else None)
        frames_dir = Path(args.frames_dir) if args.frames_dir else None
        kwargs = dict(
            seed=seed,
            steps=args.steps,
            size=args.size,
            out_png=out_png,
            out_svg=out_svg,
            printing=args.print_look,
            boxing=args.boxing,
            video_path=video_path,
            fps=args.fps,
            frame_step=args.frame_step,
            frames_dir=frames_dir,
        )
        tasks.append((i, kwargs))

    def report(i: int, kw: dict, count: int) -> None:
        print(
            f"[{i + 1}/{args.batch}] seed={kw['seed']} cells={count} -> {kw['out_png']}"
            + (f" (+ {kw['out_svg']})" if kw["out_svg"] else "")
            + (f" (+ {kw['video_path']})" if kw["video_path"] else ""),
            flush=True,
        )

    if jobs == 1 or len(tasks) == 1:
        for i, kw in tasks:
            report(i, kw, generate_one(**kw))
    else:
        with ProcessPoolExecutor(max_workers=min(jobs, len(tasks)), initializer=_init_worker, initargs=(args.debug,)) as pool:
            futures = {pool.submit(generate_one, **kw): (i, kw) for i, kw in tasks}
            for fut in as_completed(futures):
                i, kw = futures[fut]
                report(i, kw, fut.result())

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
