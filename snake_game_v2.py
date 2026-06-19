import pygame
import random
import sys
import math

# ─────────────────────────────────────────────────────────────────────────────
#  SNAKE.EXE  ·  NEON ARCADE EDITION
#  Features: animated menu, 3 food types, particle FX, combo system,
#            5 speed levels, pause, high score, glowing visuals, sidebar HUD
# ─────────────────────────────────────────────────────────────────────────────

pygame.init()
pygame.mixer.init(frequency=22050, size=-16, channels=1, buffer=512)

# ── Window & grid ─────────────────────────────────────────────────────────────
SIDEBAR        = 190
GAME_W         = 700
WINDOW_WIDTH   = GAME_W + SIDEBAR
WINDOW_HEIGHT  = 640
GRID_SIZE      = 22
GRID_W         = GAME_W  // GRID_SIZE
GRID_H         = WINDOW_HEIGHT // GRID_SIZE

# ── Neon colour palette ────────────────────────────────────────────────────────
C = {
    "bg":          (6,   8,   20),
    "panel":       (12,  16,  38),
    "grid":        (18,  24,  55),
    "cyan":        (0,   230, 255),
    "green":       (50,  255, 80),
    "pink":        (255, 30,  140),
    "yellow":      (255, 220, 0),
    "orange":      (255, 130, 0),
    "white":       (230, 240, 255),
    "gray":        (90,  105, 145),
    "dark":        (22,  28,  58),
    "purple":      (170, 0,   255),
}

SPEED_FPS = {1: 7, 2: 11, 3: 16, 4: 22, 5: 30}
SPEED_NAME = {1: "SLOW", 2: "NORMAL", 3: "FAST", 4: "TURBO", 5: "INSANE"}

UP    = (0, -1);  DOWN  = (0, 1)
LEFT  = (-1, 0);  RIGHT = (1, 0)

# ─────────────────────────────────────────────────────────────────────────────
#  BEEPER  – tiny procedural sound effects (no audio files needed)
# ─────────────────────────────────────────────────────────────────────────────
def _make_beep(freq=440, duration=0.06, volume=0.25, wave="square"):
    rate = 22050
    n    = int(rate * duration)
    buf  = bytearray(n)
    for i in range(n):
        t   = i / rate
        raw = math.sin(2 * math.pi * freq * t)
        if wave == "square":
            raw = 1.0 if raw >= 0 else -1.0
        fade = max(0.0, 1 - i / n)
        buf[i] = int(128 + 127 * raw * volume * fade)
    sound = pygame.mixer.Sound(buffer=bytes(buf))
    return sound

try:
    SFX_EAT   = _make_beep(660,  0.07, 0.3, "square")
    SFX_BONUS = _make_beep(880,  0.10, 0.3, "square")
    SFX_SUPER = _make_beep(1100, 0.13, 0.3, "square")
    SFX_DIE   = _make_beep(200,  0.25, 0.4, "square")
except Exception:
    class _Dummy:
        def play(self): pass
    SFX_EAT = SFX_BONUS = SFX_SUPER = SFX_DIE = _Dummy()

# ─────────────────────────────────────────────────────────────────────────────
#  PARTICLE
# ─────────────────────────────────────────────────────────────────────────────
class Particle:
    def __init__(self, x, y, color):
        self.x, self.y = x, y
        self.color     = color
        angle  = random.uniform(0, math.tau)
        speed  = random.uniform(1.5, 6)
        self.vx = math.cos(angle) * speed
        self.vy = math.sin(angle) * speed
        self.life     = random.randint(22, 50)
        self.max_life = self.life
        self.r        = random.randint(2, 5)

    def update(self):
        self.x  += self.vx
        self.y  += self.vy
        self.vy += 0.18
        self.life -= 1

    def draw(self, surf):
        if self.life <= 0:
            return
        a   = int(255 * self.life / self.max_life)
        tmp = pygame.Surface((self.r*2, self.r*2), pygame.SRCALPHA)
        pygame.draw.circle(tmp, (*self.color, a), (self.r, self.r), self.r)
        surf.blit(tmp, (int(self.x)-self.r, int(self.y)-self.r))

# ─────────────────────────────────────────────────────────────────────────────
#  SNAKE
# ─────────────────────────────────────────────────────────────────────────────
class Snake:
    def __init__(self):
        cx, cy = GRID_W//2, GRID_H//2
        self.body      = [(cx, cy), (cx-1, cy), (cx-2, cy)]
        self.direction = RIGHT
        self.queued    = RIGHT
        self.grow_q    = 0

    def move(self):
        self.direction = self.queued
        hx, hy = self.body[0]
        dx, dy = self.direction
        new_h  = ((hx+dx) % GRID_W, (hy+dy) % GRID_H)
        if new_h in self.body[1:]:
            return False
        self.body.insert(0, new_h)
        if self.grow_q > 0:
            self.grow_q -= 1
        else:
            self.body.pop()
        return True

    def steer(self, d):
        if (d[0]*-1, d[1]*-1) != self.direction:
            self.queued = d

    def eat(self, amount=1):
        self.grow_q += amount

    @property
    def head(self):
        return self.body[0]

# ─────────────────────────────────────────────────────────────────────────────
#  FOOD
# ─────────────────────────────────────────────────────────────────────────────
FOOD_TYPES = [
    {"name": "APPLE",    "color": C["pink"],   "pts": 5,  "grow": 1, "sfx": "eat"},
    {"name": "STAR",     "color": C["yellow"], "pts": 15, "grow": 2, "sfx": "bonus"},
    {"name": "CRYSTAL",  "color": C["cyan"],   "pts": 30, "grow": 3, "sfx": "super"},
]
FOOD_WEIGHTS = [0.68, 0.22, 0.10]

class Food:
    def __init__(self):
        self.pos   = (0, 0)
        self.kind  = 0
        self.pulse = 0.0
        self.spawn([])

    def spawn(self, occupied):
        self.kind  = random.choices(range(3), weights=FOOD_WEIGHTS)[0]
        self.pulse = 0.0
        while True:
            p = (random.randint(0, GRID_W-1), random.randint(0, GRID_H-1))
            if p not in occupied:
                self.pos = p
                return

    @property
    def data(self): return FOOD_TYPES[self.kind]

# ─────────────────────────────────────────────────────────────────────────────
#  HELPERS
# ─────────────────────────────────────────────────────────────────────────────
def glow_rect(surf, x, y, w, h, color, radius=5, border=6):
    """Draw a glowing filled rounded rectangle."""
    for r in range(border, 0, -2):
        a   = int(55 * (1 - r/border))
        tmp = pygame.Surface((w+r*2, h+r*2), pygame.SRCALPHA)
        pygame.draw.rect(tmp, (*color, a), tmp.get_rect(), border_radius=r+4)
        surf.blit(tmp, (x-r, y-r))
    pygame.draw.rect(surf, color, pygame.Rect(x, y, w, h), border_radius=radius)

def text_center(surf, font, txt, color, cx, cy):
    s = font.render(txt, True, color)
    surf.blit(s, s.get_rect(center=(cx, cy)))

def lerp_color(a, b, t):
    return tuple(int(a[i]+(b[i]-a[i])*t) for i in range(3))

# ─────────────────────────────────────────────────────────────────────────────
#  GAME
# ─────────────────────────────────────────────────────────────────────────────
class Game:
    def __init__(self):
        self.screen = pygame.display.set_mode((WINDOW_WIDTH, WINDOW_HEIGHT))
        pygame.display.set_caption("SNAKE.EXE  ·  NEON ARCADE EDITION")

        self.clock  = pygame.time.Clock()
        self.tick   = 0
        self.state  = "menu"   # menu | play | pause | dead
        self.speed  = 2
        self.hi     = 0

        # Fonts (system fallback chain)
        def F(size, bold=False):
            for name in ("Consolas", "Courier New", "monospace"):
                try:
                    return pygame.font.SysFont(name, size, bold=bold)
                except Exception:
                    pass
            return pygame.font.Font(None, size)

        self.fB  = F(46, True)   # big
        self.fM  = F(28, True)   # medium
        self.fS  = F(20)          # small
        self.fXS = F(15)          # tiny

        # Pre-bake grid surface
        self.grid_surf = pygame.Surface((GAME_W, WINDOW_HEIGHT), pygame.SRCALPHA)
        gc = (*C["grid"], 70)
        for gx in range(0, GAME_W, GRID_SIZE):
            pygame.draw.line(self.grid_surf, gc, (gx, 0), (gx, WINDOW_HEIGHT))
        for gy in range(0, WINDOW_HEIGHT, GRID_SIZE):
            pygame.draw.line(self.grid_surf, gc, (0, gy), (GAME_W, gy))

        self.particles = []
        self._new_game()

    # ── new game state ────────────────────────────────────────────────────
    def _new_game(self):
        self.snake      = Snake()
        self.food       = Food()
        self.food.spawn(self.snake.body)
        self.score      = 0
        self.combo      = 0
        self.flash_t    = 0
        self.flash_col  = C["green"]
        self.particles  = []

    # ── main loop ─────────────────────────────────────────────────────────
    def run(self):
        while True:
            if not self._events():
                break
            self._update()
            self._draw()
            fps = SPEED_FPS[self.speed] if self.state == "play" else 30
            self.clock.tick(fps)
        pygame.quit()
        sys.exit()

    # ── events ────────────────────────────────────────────────────────────
    def _events(self):
        for ev in pygame.event.get():
            if ev.type == pygame.QUIT:
                return False
            if ev.type != pygame.KEYDOWN:
                continue
            k = ev.key

            if self.state == "menu":
                if k == pygame.K_RETURN: self.state = "play"
                elif k in (pygame.K_1,pygame.K_2,pygame.K_3,
                           pygame.K_4,pygame.K_5):
                    self.speed = int(ev.unicode)

            elif self.state == "play":
                dirs = {pygame.K_UP:UP, pygame.K_w:UP,
                        pygame.K_DOWN:DOWN, pygame.K_s:DOWN,
                        pygame.K_LEFT:LEFT, pygame.K_a:LEFT,
                        pygame.K_RIGHT:RIGHT, pygame.K_d:RIGHT}
                if k in dirs:
                    self.snake.steer(dirs[k])
                elif k in (pygame.K_p, pygame.K_ESCAPE):
                    self.state = "pause"

            elif self.state == "pause":
                if k in (pygame.K_p, pygame.K_ESCAPE, pygame.K_RETURN):
                    self.state = "play"

            elif self.state == "dead":
                if k in (pygame.K_RETURN, pygame.K_SPACE):
                    self._new_game(); self.state = "play"
                elif k == pygame.K_m:
                    self._new_game(); self.state = "menu"

        return True

    # ── update ────────────────────────────────────────────────────────────
    def _update(self):
        self.tick += 1
        self.food.pulse = (self.food.pulse + 0.10) % math.tau

        # particles always advance
        self.particles = [p for p in self.particles if p.life > 0]
        for p in self.particles:
            p.update()
        if self.flash_t > 0:
            self.flash_t -= 1

        if self.state != "play":
            return

        if not self.snake.move():
            SFX_DIE.play()
            hx, hy = self.snake.head
            for _ in range(70):
                self.particles.append(Particle(
                    hx*GRID_SIZE+GRID_SIZE//2,
                    hy*GRID_SIZE+GRID_SIZE//2, C["pink"]))
            if self.score > self.hi:
                self.hi = self.score
            self.state = "dead"
            return

        # food collision
        if self.snake.head == self.food.pos:
            fd     = self.food.data
            self.combo += 1
            bonus  = (self.combo // 3) * 5
            pts    = fd["pts"] + bonus
            self.score += pts
            if self.score > self.hi:
                self.hi = self.score
            self.snake.eat(fd["grow"])
            self.flash_t   = 9
            self.flash_col = fd["color"]
            # particles
            px = self.snake.head[0]*GRID_SIZE + GRID_SIZE//2
            py = self.snake.head[1]*GRID_SIZE + GRID_SIZE//2
            for _ in range(32):
                self.particles.append(Particle(px, py, fd["color"]))
            # sfx
            {"eat": SFX_EAT, "bonus": SFX_BONUS, "super": SFX_SUPER}[fd["sfx"]].play()
            self.food.spawn(self.snake.body)

    # ── draw ──────────────────────────────────────────────────────────────
    def _draw(self):
        self.screen.fill(C["bg"])
        self.screen.blit(self.grid_surf, (0, 0))

        if self.state == "menu":
            self._draw_menu()
        else:
            self._draw_arena()
            self._draw_sidebar()
            if self.state == "pause":
                self._draw_modal("PAUSED", "PRESS P / ESC TO RESUME", C["cyan"])
            elif self.state == "dead":
                self._draw_modal("GAME OVER",
                                 "ENTER: RESTART  ·  M: MENU", C["pink"])

        for p in self.particles:
            p.draw(self.screen)

        pygame.display.flip()

    # ── arena ─────────────────────────────────────────────────────────────
    def _draw_arena(self):
        # eat flash
        if self.flash_t > 0:
            a  = int(70 * self.flash_t / 9)
            fs = pygame.Surface((GAME_W, WINDOW_HEIGHT), pygame.SRCALPHA)
            fs.fill((*self.flash_col, a))
            self.screen.blit(fs, (0, 0))

        body = self.snake.body
        n    = len(body)
        for i, (gx, gy) in enumerate(body):
            x = gx*GRID_SIZE; y = gy*GRID_SIZE
            t = i / max(n-1, 1)

            if i == 0:   # HEAD
                glow_rect(self.screen, x, y, GRID_SIZE-2, GRID_SIZE-2,
                          C["cyan"], radius=5, border=10)
                # eyes
                d  = self.snake.direction
                ex1 = x + GRID_SIZE//2 + d[1]*4 + d[0]*6
                ey1 = y + GRID_SIZE//2 - d[0]*4 + d[1]*6
                ex2 = x + GRID_SIZE//2 - d[1]*4 + d[0]*6
                ey2 = y + GRID_SIZE//2 + d[0]*4 + d[1]*6
                pygame.draw.circle(self.screen, C["bg"], (ex1, ey1), 3)
                pygame.draw.circle(self.screen, C["bg"], (ex2, ey2), 3)
            else:         # BODY
                seg_col = lerp_color(C["cyan"], C["green"], min(t*1.5, 1))
                dim     = max(0.30, 1 - t*0.65)
                col     = tuple(int(c*dim) for c in seg_col)
                r       = pygame.Rect(x+1, y+1, GRID_SIZE-3, GRID_SIZE-3)
                pygame.draw.rect(self.screen, col, r, border_radius=4)
                border  = tuple(int(c*0.5) for c in col)
                pygame.draw.rect(self.screen, border, r, 1, border_radius=4)

        # food
        self._draw_food()

        # border
        pygame.draw.rect(self.screen, C["cyan"],
                         pygame.Rect(0, 0, GAME_W, WINDOW_HEIGHT), 2)

    def _draw_food(self):
        gx, gy  = self.food.pos
        fd      = self.food.data
        ps      = math.sin(self.food.pulse)
        size    = GRID_SIZE - 2 + int(ps * 3)
        x       = gx*GRID_SIZE + (GRID_SIZE - size)//2
        y       = gy*GRID_SIZE + (GRID_SIZE - size)//2
        col     = fd["color"]
        # glow rings
        for r in range(12, 0, -3):
            a  = int(35 * (1 - r/12))
            gs = pygame.Surface((size+r*2, size+r*2), pygame.SRCALPHA)
            pygame.draw.ellipse(gs, (*col, a), gs.get_rect())
            self.screen.blit(gs, (x-r, y-r))
        pygame.draw.ellipse(self.screen, col, pygame.Rect(x, y, size, size))
        # specular
        hl = size//3
        pygame.draw.ellipse(self.screen, C["white"],
                            pygame.Rect(x+3, y+2, hl, max(hl//2, 2)))

    # ── sidebar ───────────────────────────────────────────────────────────
    def _draw_sidebar(self):
        sx = GAME_W
        pygame.draw.rect(self.screen, C["panel"],
                         pygame.Rect(sx, 0, SIDEBAR, WINDOW_HEIGHT))
        pygame.draw.line(self.screen, C["cyan"], (sx, 0), (sx, WINDOW_HEIGHT), 2)

        y = 18
        def lbl(t, col=None): return self._sb_text(t, col or C["gray"], self.fXS, sx, y)
        def val(t, col=None): return self._sb_text(t, col or C["white"], self.fM, sx, y)

        def row_label(t, col=C["cyan"]):
            nonlocal y
            surf = self.fXS.render(t, True, col)
            self.screen.blit(surf, (sx+10, y)); y += surf.get_height()+3

        def row_val(t, col=C["white"], big=False):
            nonlocal y
            f    = self.fB if big else self.fM
            surf = f.render(t, True, col)
            self.screen.blit(surf, (sx+10, y)); y += surf.get_height()+10

        def div():
            nonlocal y
            pygame.draw.line(self.screen, C["dark"],
                             (sx+8, y), (sx+SIDEBAR-8, y)); y += 10

        row_label("▸ SCORE")
        row_val(str(self.score), C["green"], big=True)
        row_label("▸ BEST")
        row_val(str(self.hi), C["yellow"])
        div()
        row_label("▸ LENGTH")
        row_val(str(len(self.snake.body)))
        row_label("▸ COMBO")
        ccol = C["orange"] if self.combo >= 3 else C["white"]
        row_val(f"×{self.combo}", ccol)
        div()
        row_label("▸ SPEED")
        row_val(SPEED_NAME[self.speed], C["pink"])
        div()

        # food legend
        row_label("▸ FOOD TYPES")
        y += 2
        for ft in FOOD_TYPES:
            pygame.draw.circle(self.screen, ft["color"], (sx+16, y+8), 6)
            lsf = self.fXS.render(f"{ft['name']}  +{ft['pts']}pt", True, C["gray"])
            self.screen.blit(lsf, (sx+28, y)); y += 20
        div()

        # controls
        for key, act in [("WASD/ARROWS", "MOVE"), ("P / ESC", "PAUSE")]:
            ks = self.fXS.render(key, True, C["cyan"])
            as_ = self.fXS.render(act, True, C["gray"])
            self.screen.blit(ks,  (sx+10, y)); y += ks.get_height()+1
            self.screen.blit(as_, (sx+14, y)); y += as_.get_height()+8

    def _sb_text(self, t, col, font, sx, y):
        s = font.render(t, True, col)
        self.screen.blit(s, (sx+10, y))

    # ── modal overlay ──────────────────────────────────────────────────────
    def _draw_modal(self, title, sub, col):
        ov = pygame.Surface((GAME_W, WINDOW_HEIGHT), pygame.SRCALPHA)
        ov.fill((0, 0, 0, 165))
        self.screen.blit(ov, (0, 0))

        pulse = abs(math.sin(self.tick * 0.05))
        bw    = int(2 + pulse*3)
        box   = pygame.Rect(30, WINDOW_HEIGHT//2-100, GAME_W-60, 200)
        pygame.draw.rect(self.screen, col, box, bw, border_radius=14)

        cx = GAME_W//2
        text_center(self.screen, self.fB, title, col, cx, WINDOW_HEIGHT//2-50)
        text_center(self.screen, self.fS, sub,   C["white"], cx, WINDOW_HEIGHT//2+10)
        text_center(self.screen, self.fM, f"SCORE: {self.score}",
                    C["yellow"], cx, WINDOW_HEIGHT//2+55)

    # ── menu ──────────────────────────────────────────────────────────────
    def _draw_menu(self):
        cx = WINDOW_WIDTH//2
        t  = self.tick

        # animated scanlines
        for gy in range(0, WINDOW_HEIGHT, 6):
            a  = int(12 * abs(math.sin(gy*0.05 + t*0.03)))
            sl = pygame.Surface((WINDOW_WIDTH, 1), pygame.SRCALPHA)
            sl.fill((0, 200, 255, a))
            self.screen.blit(sl, (0, gy))

        # title bounce
        yo = int(math.sin(t*0.05) * 9)
        ts = self.fB.render("S N A K E . E X E", True, C["cyan"])
        self.screen.blit(ts, ts.get_rect(center=(cx, 130+yo)))
        ss = self.fS.render("— N E O N   A R C A D E   E D I T I O N —", True, C["pink"])
        self.screen.blit(ss, ss.get_rect(center=(cx, 185+yo)))

        # speed panel
        bx, by, bw, bh = cx-230, 228, 460, 195
        pygame.draw.rect(self.screen, C["panel"], pygame.Rect(bx, by, bw, bh), border_radius=12)
        pygame.draw.rect(self.screen, C["cyan"],  pygame.Rect(bx, by, bw, bh), 2, border_radius=12)
        sp_lbl = self.fS.render("SELECT SPEED  [1–5]", True, C["gray"])
        self.screen.blit(sp_lbl, sp_lbl.get_rect(center=(cx, by+24)))

        for i in range(1, 6):
            chosen = i == self.speed
            bx2 = bx + 14 + (i-1)*88
            by2 = by + 50
            bg  = C["cyan"] if chosen else C["dark"]
            pygame.draw.rect(self.screen, bg, pygame.Rect(bx2, by2, 80, 52), border_radius=8)
            if not chosen:
                pygame.draw.rect(self.screen, C["gray"], pygame.Rect(bx2, by2, 80, 52), 1, border_radius=8)
            nc  = C["bg"]   if chosen else C["gray"]
            n1  = self.fXS.render(f"[{i}]", True, nc)
            n2  = self.fXS.render(SPEED_NAME[i], True, nc)
            self.screen.blit(n1, n1.get_rect(center=(bx2+40, by2+16)))
            self.screen.blit(n2, n2.get_rect(center=(bx2+40, by2+36)))

        blink = C["yellow"] if (t//18)%2==0 else C["orange"]
        bs = self.fM.render("►  PRESS  ENTER  TO  START  ◄", True, blink)
        self.screen.blit(bs, bs.get_rect(center=(cx, by+150)))

        # food legend row
        fy = 460
        for idx, ft in enumerate(FOOD_TYPES):
            fx = cx - 180 + idx*180
            pygame.draw.circle(self.screen, ft["color"], (fx, fy), 10)
            lsf = self.fXS.render(ft["name"], True, ft["color"])
            self.screen.blit(lsf, lsf.get_rect(center=(fx, fy+20)))
            psf = self.fXS.render(f"+{ft['pts']} pts  grow ×{ft['grow']}", True, C["gray"])
            self.screen.blit(psf, psf.get_rect(center=(fx, fy+35)))

        # hi score
        hs = self.fS.render(f"HIGH SCORE: {self.hi}", True, C["yellow"])
        self.screen.blit(hs, hs.get_rect(center=(cx, 520)))

        tip = self.fXS.render(
            "WASD / ARROW KEYS  ·  P to pause  ·  Walls wrap around", True, C["gray"])
        self.screen.blit(tip, tip.get_rect(center=(cx, 560)))

        # tiny credit
        cr = self.fXS.render("NEON ARCADE EDITION  v2.0", True, C["dark"])
        self.screen.blit(cr, cr.get_rect(center=(cx, 610)))


# ─────────────────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    Game().run()
