import pygame
import sys
import os
import random
import math

# ─────────────────────────────────────────────
# INIT
# ─────────────────────────────────────────────
pygame.init()
pygame.mixer.init()

SCREEN_W, SCREEN_H = 1100, 550
screen = pygame.display.set_mode((SCREEN_W, SCREEN_H))
pygame.display.set_caption("Endless Runner")
clock = pygame.time.Clock()
FPS = 60

# ─────────────────────────────────────────────
# COLOURS
# ─────────────────────────────────────────────
SKY_TOP    = (100, 160, 230)
SKY_BOT    = (170, 210, 255)
WHITE      = (255, 255, 255)
BLACK      = (0,   0,   0)
RED        = (200,  40,  40)
YELLOW     = (255, 220,  50)
GREEN      = ( 50, 180,  80)
DARKGREY   = ( 60,  60,  60)
GOLD       = (255, 190,  30)

# ─────────────────────────────────────────────
# ASSET LOADING HELPER
# ─────────────────────────────────────────────
ASSET_DIR = os.path.dirname(os.path.abspath(__file__))

def load(filename, w=None, h=None, colorkey=None):
    path = os.path.join(ASSET_DIR, filename)
    img  = pygame.image.load(path).convert_alpha()
    # Strip the pure-black background that the source images use
    # by treating (0,0,0) as transparent where alpha is already 0
    # (convert_alpha handles real alpha; black BG images need colorkey)
    if colorkey == "black":
        img.set_colorkey((0, 0, 0), pygame.RLEACCEL)
    if w and h:
        img = pygame.transform.smoothscale(img, (w, h))
    elif w:
        ratio = img.get_height() / img.get_width()
        img = pygame.transform.smoothscale(img, (w, int(w * ratio)))
    elif h:
        ratio = img.get_width() / img.get_height()
        img = pygame.transform.smoothscale(img, (int(h * ratio), h))
    return img

# ─────────────────────────────────────────────
# LOAD ASSETS  (all have black backgrounds → colorkey)
# ─────────────────────────────────────────────
CK = "black"

img_player    = load("PC.png",          h=110, colorkey=CK)
img_cart      = load("Cart.png",        w=220, colorkey=CK)
img_crowd     = load("Crowd.png",       h=110, colorkey=CK)
img_skateboard= load("Skateboard.png",  h=60,  colorkey=CK)
img_coffee    = load("Coffee.png",      h=55,  colorkey=CK)
img_rocky     = load("Rocky.png",       h=150, colorkey=CK)   # the big bird mascot
img_teacher   = load("Teacher.png",     h=140, colorkey=CK)   # cloud fisherman
img_path_tile = load("PathTexture.jpg")

# PathBlock is a small grey block – use it as a decoration / fallback
img_path_block= load("PathBlock.png",   h=20,  colorkey=CK)

# ─────────────────────────────────────────────
# GROUND
# ─────────────────────────────────────────────
GROUND_Y    = SCREEN_H - 120          # top of ground strip
GROUND_H    = SCREEN_H - GROUND_Y
# The PC image has transparent padding at the bottom; push the foot line
# down so the visible feet sit flush on the ground surface.
FOOT_ADJUST = 45                      # tweak this if still floating
PLAYER_FOOT = GROUND_Y + FOOT_ADJUST  # where the player's feet touch

# Tile the path texture
path_tiles_x  = math.ceil(SCREEN_W / img_path_tile.get_width()) + 2
path_tile_w   = img_path_tile.get_width()
path_tile_h   = img_path_tile.get_height()

# Scale path tile to fit ground strip height
# Crop ONLY the top pavement part
path_tile_surf = img_path_tile.subsurface((0, 0, img_path_tile.get_width(), 40))

# ─────────────────────────────────────────────
# FONT
# ─────────────────────────────────────────────
try:
    font_big  = pygame.font.SysFont("couriernew", 52, bold=True)
    font_med  = pygame.font.SysFont("couriernew", 28, bold=True)
    font_sm   = pygame.font.SysFont("couriernew", 20)
except:
    font_big  = pygame.font.Font(None, 60)
    font_med  = pygame.font.Font(None, 34)
    font_sm   = pygame.font.Font(None, 24)

# ─────────────────────────────────────────────
# CONSTANTS
# ─────────────────────────────────────────────
BASE_SPEED        = 5.0
GRAVITY           = 0.7
JUMP_VEL          = -18
CART_ROOF_OFFSET  = 10   # pixels above cart top that are "safe" landing zone

SKATEBOARD_SPEED_BONUS = 35
SKATEBOARD_DURATION    = 20   # seconds
COFFEE_SPEED_BONUS     = 50
COFFEE_DURATION        = 10   # seconds

ROCKY_DURATION    = 10   # seconds Rocky slides on screen
ROCKY_INVINCIBLE  = True  # while Rocky is on screen, one hit is forgiven

TEACHER_INTERVAL_MIN = 12   # seconds between teacher passes
TEACHER_INTERVAL_MAX = 22

# ─────────────────────────────────────────────
# HELPER: draw gradient sky
# ─────────────────────────────────────────────
def draw_sky():
    for y in range(GROUND_Y):
        t   = y / GROUND_Y
        r   = int(SKY_TOP[0] + (SKY_BOT[0]-SKY_TOP[0])*t)
        g   = int(SKY_TOP[1] + (SKY_BOT[1]-SKY_TOP[1])*t)
        b   = int(SKY_TOP[2] + (SKY_BOT[2]-SKY_TOP[2])*t)
        pygame.draw.line(screen, (r, g, b), (0, y), (SCREEN_W, y))

# ─────────────────────────────────────────────
# PLAYER
# ─────────────────────────────────────────────
class Player:
    W = img_player.get_width()
    H = img_player.get_height()

    def __init__(self):
        self.x     = 160
        self.y     = float(PLAYER_FOOT - self.H)
        self.vy    = 0.0
        self.on_ground      = True
        self.on_cart_roof   = False
        self.dead           = False

        # power-ups
        self.skate_timer  = 0.0
        self.coffee_timer = 0.0
        self.speed_bonus  = 0.0

        # Rocky shield
        self.rocky_timer    = 0.0
        self.rocky_active   = False
        self.rocky_x = self.x - img_rocky.get_width() - 100   # off-screen right initially
        self.rocky_going_right = False

        self.inv_flash = 0  # brief invincibility after hit (not used for Rocky)
        self.start_timer = 0.0
        self.rocky_spawned = False

    @property
    def rect(self):
        return pygame.Rect(int(self.x), int(self.y), self.W - 20, self.H - 10)

    def update(self, dt, game_speed):
        self.start_timer += dt

        if self.start_timer >= 10 and not self.rocky_spawned:
            self.activate_rocky()
            self.rocky_spawned = True
            self.rocky_timer = 3

        # Power-up timers
        if self.skate_timer > 0:
            self.skate_timer -= dt
            if self.skate_timer <= 0:
                self.skate_timer = 0
        if self.coffee_timer > 0:
            self.coffee_timer -= dt
            if self.coffee_timer <= 0:
                self.coffee_timer = 0

        # Speed bonus
        bonus = 0
        if self.skate_timer > 0:
            bonus = SKATEBOARD_SPEED_BONUS
        if self.coffee_timer > 0:
            bonus = max(bonus, COFFEE_SPEED_BONUS)
        self.speed_bonus = bonus

        # Rocky
        if self.rocky_active:
            self.rocky_timer -= dt
            target_x = self.x - img_rocky.get_width() + 30  # just behind player
            if not self.rocky_going_right:
                # Phase 1: slide in from off-screen right toward position behind player
                self.rocky_x -= 9 * dt * 60
                if self.rocky_x <= target_x:
                    self.rocky_x = target_x
                    self.rocky_going_right = True   # now "arrived" — reuse flag for exit phase
            else:
                # Phase 2: stay roughly behind player while timer counts down
                # drift smoothly to stay just behind
                self.rocky_x += (target_x - self.rocky_x) * 0.1
            if self.rocky_timer <= 0:
                # Phase 3: exit to the right
                self.rocky_x += 12 * dt * 60
                if self.rocky_x > SCREEN_W + 50:
                    self.rocky_active = False
                    self.rocky_x = SCREEN_W + 200

        # Gravity
        if not self.on_ground and not self.on_cart_roof:
            self.vy += GRAVITY
        self.y += self.vy

        # Flash timer
        if self.inv_flash > 0:
            self.inv_flash -= dt

    def jump(self):
        if self.on_ground or self.on_cart_roof:
            self.vy = JUMP_VEL
            self.on_ground    = False
            self.on_cart_roof = False

    def land_on_ground(self):
        self.y  = float(PLAYER_FOOT - self.H)
        self.vy = 0
        self.on_ground    = True
        self.on_cart_roof = False

    def land_on_cart(self, cart_top):
        self.y  = float(cart_top - self.H + CART_ROOF_OFFSET)
        self.vy = 0
        self.on_ground    = False
        self.on_cart_roof = True

    def activate_rocky(self):
        self.rocky_active = True
        self.rocky_timer = ROCKY_DURATION

        # spawn directly behind player
        self.rocky_x = self.x - img_rocky.get_width() - 60

        self.rocky_going_right = False

    def draw(self, surf):
        # Rocky behind player
        if self.rocky_active:
            rx = int(self.rocky_x)
            ry = int(PLAYER_FOOT - img_rocky.get_height())
            surf.blit(img_rocky, (rx, ry))

        # Flash player if briefly invincible
        if self.inv_flash > 0 and int(self.inv_flash * 10) % 2 == 0:
            return
        surf.blit(img_player, (int(self.x), int(self.y)))

        # Active power-up aura
        if self.coffee_timer > 0:
            s = pygame.Surface((self.W, self.H), pygame.SRCALPHA)
            pygame.draw.ellipse(s, (255,200,50,60), (0, 0, self.W, self.H))
            surf.blit(s, (int(self.x), int(self.y)))
        elif self.skate_timer > 0:
            s = pygame.Surface((self.W, self.H), pygame.SRCALPHA)
            pygame.draw.ellipse(s, (50,200,255,60), (0, 0, self.W, self.H))
            surf.blit(s, (int(self.x), int(self.y)))

# ─────────────────────────────────────────────
# OBSTACLES & POWER-UPS
# ─────────────────────────────────────────────
class Crowd:
    def __init__(self, x):
        self.x  = float(x)
        self.img = img_crowd
        self.w  = self.img.get_width()
        self.h  = self.img.get_height()

    @property
    def rect(self):
        return pygame.Rect(
            int(self.x) + 40,  # move right
            PLAYER_FOOT - self.h + 50,  # move down
            self.w - 80,  # narrower
            self.h - 70  # shorter
        )

    def update(self, dt, speed):
        self.x -= speed * dt * 60

    def draw(self, surf):
        surf.blit(self.img, (int(self.x), GROUND_Y - self.h + 10))

    def off_screen(self):
        return self.x + self.w < -10


class GolfCart:
    ROOF_SAFETY_PX = 18   # how many px from top of image is the roof surface

    def __init__(self, x, has_skateboard=False):
        self.x   = float(x)
        self.img = img_cart
        self.w   = self.img.get_width()
        self.h   = self.img.get_height()
        self.has_skateboard = has_skateboard

        # Compute where the "roof" sits in screen-space
        self.roof_y = PLAYER_FOOT - self.h + self.ROOF_SAFETY_PX

    @property
    def body_rect(self):
        # Collision for the sides/front (lower 70% of cart)
        top_frac  = int(self.h * 0.35)
        return pygame.Rect(int(self.x) + 5,
                           PLAYER_FOOT - self.h + top_frac,
                           self.w - 10, self.h - top_frac)

    @property
    def roof_rect(self):
        # Safe landing zone on top
        return pygame.Rect(int(self.x) + 15, self.roof_y - 5,
                           self.w - 30, 20)

    def update(self, dt, speed):
        self.x -= speed * dt * 60
        self.roof_y = PLAYER_FOOT - self.h + self.ROOF_SAFETY_PX

    def draw(self, surf):
        surf.blit(self.img, (int(self.x), PLAYER_FOOT - self.h))
        if self.has_skateboard:
            sb_x = int(self.x) + self.w // 2 - img_skateboard.get_width() // 2
            sb_y = self.roof_y - img_skateboard.get_height() + 10
            surf.blit(img_skateboard, (sb_x, sb_y))

    def off_screen(self):
        return self.x + self.w < -10


class Skateboard:
    """A pickup version that floats on the cart roof, already handled by GolfCart.
       This class is used if a standalone skate pickup is needed."""
    pass


class CoffeePickup:
    """Dangling from the teacher's fishing rod; managed by TeacherEvent."""
    pass


class TeacherEvent:
    """The cloud fisherman who floats by in the sky."""

    def __init__(self):
        self.reset()

    def reset(self):
        self.x         = float(SCREEN_W + 50)
        self.active    = False
        self.timer     = 0.0
        self.next_time = random.uniform(TEACHER_INTERVAL_MIN, TEACHER_INTERVAL_MAX)
        # Coffee dangles from the hook
        self.hook_y    = 0.0
        self.coffee_taken = False
        self.coffee_rect  = pygame.Rect(0, 0, 0, 0)

    def try_spawn(self, dt):
        self.timer += dt
        if not self.active and self.timer >= self.next_time:
            self.active       = True
            self.x            = float(SCREEN_W + 50)
            self.coffee_taken = False

    def update(self, dt, speed):
        if not self.active:
            return
        self.x -= (speed * 0.6 + 2) * dt * 60

        # Hook swings
        self.hook_y = GROUND_Y - 80 + math.sin(pygame.time.get_ticks() / 400) * 30

        # Coffee rect
        if not self.coffee_taken:
            cx = int(self.x) + img_teacher.get_width() // 2 - img_coffee.get_width() // 2
            cy = int(self.hook_y)
            self.coffee_rect = pygame.Rect(cx, cy,
                                           img_coffee.get_width(),
                                           img_coffee.get_height())

        if self.x + img_teacher.get_width() < -20:
            self.active    = False
            self.timer     = 0
            self.next_time = random.uniform(TEACHER_INTERVAL_MIN, TEACHER_INTERVAL_MAX)

    def draw(self, surf):
        if not self.active:
            return
        ty = GROUND_Y - img_teacher.get_height() - 40
        surf.blit(img_teacher, (int(self.x), ty))

        if not self.coffee_taken:
            surf.blit(img_coffee, self.coffee_rect.topleft)


# ─────────────────────────────────────────────
# SCROLLING GROUND
# ─────────────────────────────────────────────
class Ground:
    def __init__(self):
        self.offset = 0.0

    def update(self, dt, speed):
        self.offset = (self.offset + speed * dt * 60) % path_tile_w

    def draw(self, surf):
        # fill ground (removes black area completely)
        pygame.draw.rect(
            surf,
            (130, 130, 130),
            (0, GROUND_Y, SCREEN_W, SCREEN_H - GROUND_Y)
        )

        # top edge line (makes it look like pavement)
        pygame.draw.line(
            surf,
            (190, 190, 190),
            (0, GROUND_Y),
            (SCREEN_W, GROUND_Y),
            4
        )


# ─────────────────────────────────────────────
# HUD
# ─────────────────────────────────────────────
def draw_hud(surf, score, speed, player):
    # Score
    txt = font_med.render(f"SCORE  {int(score):06d}", True, WHITE)
    surf.blit(txt, (20, 14))

    # Speed
    txt2 = font_sm.render(f"Speed ×{speed:.1f}", True, (220, 240, 255))
    surf.blit(txt2, (20, 50))

    # Power-up bars
    bar_x = SCREEN_W - 240
    if player.skate_timer > 0:
        draw_bar(surf, bar_x, 14, player.skate_timer, SKATEBOARD_DURATION,
                 (50, 200, 255), "SKATE")
    if player.coffee_timer > 0:
        draw_bar(surf, bar_x, 44, player.coffee_timer, COFFEE_DURATION,
                 YELLOW, "COFFEE")

    # Rocky indicator
    if player.rocky_active and player.rocky_timer > 0:
        colour = RED if player.rocky_timer < 5 else GOLD
        rt = font_med.render(f"⚠ ROCKY DANGER  {player.rocky_timer:.1f}s", True, colour)
        surf.blit(rt, (SCREEN_W//2 - rt.get_width()//2, 14))

def draw_bar(surf, x, y, val, maxval, colour, label):
    pygame.draw.rect(surf, DARKGREY, (x, y, 200, 18), border_radius=4)
    w = int(200 * min(val/maxval, 1.0))
    pygame.draw.rect(surf, colour, (x, y, w, 18), border_radius=4)
    lbl = font_sm.render(label, True, BLACK)
    surf.blit(lbl, (x + 4, y + 1))


# ─────────────────────────────────────────────
# SCREENS
# ─────────────────────────────────────────────
def draw_start_screen():
    draw_sky()
    t1 = font_big.render("ENDLESS RUNNER", True, WHITE)
    t2 = font_med.render("SPACE / UP  →  Jump", True, (220,240,255))
    t3 = font_med.render("Press  SPACE  to Start", True, YELLOW)
    t4 = font_sm.render("Avoid the crowd & golf cart body  |  Land on cart ROOF for skate boost", True, WHITE)
    t5 = font_sm.render("Grab COFFEE from the cloud fisherman  |  Survive Rocky's visit!", True, WHITE)
    screen.blit(t1, (SCREEN_W//2 - t1.get_width()//2, 140))
    screen.blit(t2, (SCREEN_W//2 - t2.get_width()//2, 230))
    screen.blit(t4, (SCREEN_W//2 - t4.get_width()//2, 290))
    screen.blit(t5, (SCREEN_W//2 - t5.get_width()//2, 320))
    screen.blit(t3, (SCREEN_W//2 - t3.get_width()//2, 390))


def draw_game_over(score):
    overlay = pygame.Surface((SCREEN_W, SCREEN_H), pygame.SRCALPHA)
    overlay.fill((0, 0, 0, 160))
    screen.blit(overlay, (0, 0))
    t1 = font_big.render("GAME OVER", True, RED)
    t2 = font_med.render(f"Score:  {int(score):06d}", True, WHITE)
    t3 = font_med.render("Press  R  to Restart  or  Q  to Quit", True, YELLOW)
    screen.blit(t1, (SCREEN_W//2 - t1.get_width()//2, 180))
    screen.blit(t2, (SCREEN_W//2 - t2.get_width()//2, 270))
    screen.blit(t3, (SCREEN_W//2 - t3.get_width()//2, 340))


# ─────────────────────────────────────────────
# MAIN GAME LOOP
# ─────────────────────────────────────────────
def run_game():
    player    = Player()
    ground    = Ground()
    teacher   = TeacherEvent()
    obstacles = []
    score     = 0.0
    game_speed = BASE_SPEED
    dead       = False
    spawn_timer = 0.0

    # Spawn rhythm:  0=crowd, 1=cart(no skate), 2=cart(skate)
    def spawn_obstacle():
        kind = random.choices([0, 1, 2], weights=[3, 2, 1])[0]
        x    = float(SCREEN_W + 50)
        if kind == 0:
            obstacles.append(Crowd(x))
        else:
            has_skate = (kind == 2) and (player.skate_timer <= 0)
            obstacles.append(GolfCart(x, has_skateboard=has_skate))

    def next_spawn():
        return random.uniform(1.8, 3.5)

    spawn_next = next_spawn()

    # ── inner loop ──────────────────────────
    running = True
    while running:
        dt = clock.tick(FPS) / 1000.0
        dt = min(dt, 0.05)   # clamp for safety

        # ── events ────────────────────────────
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit(); sys.exit()
            if event.type == pygame.KEYDOWN:
                if dead:
                    if event.key == pygame.K_r:
                        return True   # restart
                    if event.key == pygame.K_q:
                        return False  # quit
                else:
                    if event.key in (pygame.K_SPACE, pygame.K_UP, pygame.K_w):
                        player.jump()

        if dead:
            draw_sky()
            ground.draw(screen)
            for obs in obstacles:
                obs.draw(screen)
            teacher.draw(screen)
            player.draw(screen)
            draw_game_over(score)
            pygame.display.flip()
            continue

        # ── update speed ──────────────────────
        effective_speed = game_speed + player.speed_bonus
        game_speed = BASE_SPEED + score / 4000.0   # gradually faster
        game_speed = min(game_speed, 14.0)

        # ── spawn ─────────────────────────────
        spawn_timer += dt
        if spawn_timer >= spawn_next:
            spawn_obstacle()
            spawn_timer = 0
            spawn_next  = next_spawn()

        # ── update ground & teacher ───────────
        ground.update(dt, effective_speed)
        teacher.try_spawn(dt)
        teacher.update(dt, effective_speed)

        # ── update player ─────────────────────
        player.update(dt, effective_speed)

        # ── update obstacles & collision ───────
        player.on_ground    = False
        player.on_cart_roof = False

        for obs in obstacles[:]:
            obs.update(dt, effective_speed)
            if obs.off_screen():
                obstacles.remove(obs)
                continue

            if isinstance(obs, GolfCart):
                # Landing on roof?
                p_rect = player.rect
                roof   = obs.roof_rect
                body   = obs.body_rect

                # Check if falling onto roof
                if (player.vy >= 0 and
                        p_rect.right > roof.left + 15 and
                        p_rect.left  < roof.right - 15 and
                        abs((p_rect.bottom) - roof.top) < 20):
                    player.land_on_cart(PLAYER_FOOT - obs.h + obs.ROOF_SAFETY_PX)
                    # Grab skateboard if available
                    if obs.has_skateboard:
                        obs.has_skateboard = False
                        player.skate_timer = SKATEBOARD_DURATION
                elif player.on_cart_roof:
                    # Stay on roof while it's under them
                    pr = player.rect
                    if pr.right > roof.left and pr.left < roof.right:
                        player.land_on_cart(PLAYER_FOOT - obs.h + obs.ROOF_SAFETY_PX)
                elif p_rect.colliderect(body):
                    # Hit by cart body
                    if player.rocky_active and player.rocky_timer > 0:
                        dead = True   # second hit during Rocky window = game over
                    elif not player.rocky_active:
                        player.activate_rocky()   # first hit → Rocky slides in


            elif isinstance(obs, Crowd):
                p = player.rect
                c = obs.rect
                if p.colliderect(c):
                    if player.vy >= 0 and p.bottom <= c.top + 20:
                        pass
                    else:
                        if player.rocky_active and player.rocky_timer > 0:
                            dead = True
                        elif not player.rocky_active:
                            player.activate_rocky()

        # Ground landing
        if player.y + player.H >= PLAYER_FOOT:
            if not player.on_cart_roof:
                player.land_on_ground()

        # Enforce cart-roof persistence for player standing on cart
        if player.on_cart_roof:
            # Make sure they don't fall through
            for obs in obstacles:
                if isinstance(obs, GolfCart):
                    if (player.rect.right > obs.roof_rect.left + 10 and
                            player.rect.left < obs.roof_rect.right - 10):
                        player.land_on_cart(PLAYER_FOOT - obs.h + obs.ROOF_SAFETY_PX)
                        break
            else:
                # No cart under them anymore
                player.on_cart_roof = False

        # ── teacher coffee collision ───────────
        if teacher.active and not teacher.coffee_taken:
            if player.rect.colliderect(teacher.coffee_rect):
                teacher.coffee_taken = True
                player.coffee_timer  = COFFEE_DURATION

        # ── score ─────────────────────────────
        score += effective_speed * dt * 60 * 0.1

        # ── draw ──────────────────────────────
        draw_sky()
        ground.draw(screen)

        for obs in obstacles:
            obs.draw(screen)

        teacher.draw(screen)
        player.draw(screen)
        draw_hud(screen, score, effective_speed, player)

        pygame.display.flip()

    return False


# ─────────────────────────────────────────────
# ENTRY POINT
# ─────────────────────────────────────────────
def main():
    while True:
        # Start screen
        waiting = True
        while waiting:
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    pygame.quit(); sys.exit()
                if event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_SPACE:
                        waiting = False
                    if event.key == pygame.K_q:
                        pygame.quit(); sys.exit()
            draw_start_screen()
            pygame.display.flip()
            clock.tick(FPS)

        again = run_game()
        if not again:
            break

    pygame.quit()
    sys.exit()


if __name__ == "__main__":
    main()
