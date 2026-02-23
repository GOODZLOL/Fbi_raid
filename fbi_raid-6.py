"""
╔═══════════════════════════════════════════════════════════════════╗
║  FBI RAID  —  HOUSE CLEARANCE                                     ║
║  For educational / training-simulation purposes only.             ║
╚═══════════════════════════════════════════════════════════════════╝
  KEYBOARD : WASD/Arrows=move  SPACE=shoot  G=grenade  R=reload
  MOBILE   : On-screen D-pad + SHOOT + GREN buttons

  ① Walk up to the front door → press ENTER/tap to breach
  ② Retreating outside while armed extremists remain = MISSION FAILED
  ③ Enemies patrol in squads — whole group alerts when one sees you
  ④ Enemies die in 2 shots.  You die in 3 shots.
  ⑤ Shoot freely while moving — no speed penalty
"""

import pygame, math, random, sys

# ═══════════════════════════════════════════════════════════════════
# CONSTANTS
# ═══════════════════════════════════════════════════════════════════
TITLE  = "FBI RAID"
FPS    = 60
GAME_W = 520
GAME_H = 860

# Palette
BLACK      = (0,   0,   0  )
WALL_COL   = (55,  45,  35 )
WALL_LIT   = (80,  65,  50 )
WALL_DARK  = (30,  22,  14 )
FLOOR_A    = (30,  25,  20 )
FLOOR_B    = (38,  32,  26 )
OUTSIDE_A  = (20,  35,  15 )
OUTSIDE_B  = (28,  44,  20 )
DOOR_COL   = (90,  60,  30 )
WOOD       = (100, 70,  40 )
WHITE      = (255, 255, 255)
GREY       = (130, 130, 130)
DARK_GREY  = (60,  60,  60 )
RED        = (220, 30,  30 )
DARK_RED   = (120, 0,   0  )
BLOOD      = (160, 0,   20 )
BLOOD_DARK = (80,  0,   10 )
BLOOD_POOL = (100, 0,   15 )
ORANGE     = (255, 140, 0  )
YELLOW     = (255, 220, 0  )
GREEN      = (60,  200, 80 )
DARK_GREEN = (20,  100, 40 )
CYAN       = (0,   220, 240)
FBI_BLUE   = (20,  60,  160)
FBI_GOLD   = (200, 170, 60 )
SKIN       = (210, 170, 120)
MUZZLE_COL = (255, 255, 160)
SMOKE_COL  = (80,  70,  60 )
GREN_COL   = (60,  80,  40 )
PLASTER    = (200, 190, 175)

# Tile types
T_WALL    = 1
T_FLOOR   = 0
T_OUTSIDE = 2
T_STAIR   = 3   # staircase transition zone

# Player  — ④ die in 3 shots
P_SPEED     = 3.8
P_HP        = 3
P_RADIUS    = 13
SHOOT_CD    = 18     # ⑤ no movement restriction
RELOAD_TIME = 80
MAG_SIZE    = 12
GRENADE_CD  = 180
GREN_FUSE   = 90
BLAST_R     = 110
GREN_DMG    = 5

# Enemy   — ④ die in 2 shots
E_RADIUS    = 13
E_HP        = 2
E_SHOOT_CD  = 65
E_BULLET_V  = 7
E_AGGRO_R   = 300
E_MELEE_R   = 26

# Bullet
B_SPEED  = 13
B_RADIUS = 4

# Level  — small terraced house, not a mansion
CELL     = 52
ROOM_MIN = 3
ROOM_MAX = 5

# Door interaction
DOOR_DIST = 55   # pixels to breach

# Backup
BACKUP_TIME = 120   # seconds before backup available
BACKUP_COL  = (80, 160, 220)


# ═══════════════════════════════════════════════════════════════════
# UTILS
# ═══════════════════════════════════════════════════════════════════
def norm(dx, dy):
    d = math.hypot(dx, dy)
    return (dx/d, dy/d) if d else (0.0, 0.0)

def clamp(v, lo, hi):
    return max(lo, min(hi, v))

def lerp_col(a, b, t):
    t = clamp(t, 0, 1)
    return tuple(int(a[i] + (b[i]-a[i])*t) for i in range(3))

def pdist(ax, ay, bx, by):
    return math.hypot(ax-bx, ay-by)


# ═══════════════════════════════════════════════════════════════════
# FLOOR MAP  — single floor (used for both ground & upstairs)
# ═══════════════════════════════════════════════════════════════════
class FloorMap:
    """One floor of the house.  floor_num=1 has exterior+door, floor_num=2 has no exterior."""
    def __init__(self, grid_w=10, grid_h=11, seed=None, floor_num=1):
        if seed is not None:
            random.seed(seed)
        self.gw, self.gh = grid_w, grid_h
        self.floor_num = floor_num
        self.EXTERIOR_ROWS = 3 if floor_num == 1 else 0
        self.tiles = [[T_WALL]*grid_w for _ in range(grid_h)]
        self.rooms = []
        self.door_px = self.door_py = 0
        self.stair_px = self.stair_py = 0
        self._ps_gx = self._ps_gy = 0
        self._gen()

    def _set(self, gx, gy, t):
        if 0 <= gx < self.gw and 0 <= gy < self.gh:
            self.tiles[gy][gx] = t

    def _carve(self, tx, ty, w, h):
        for gy in range(ty, ty+h):
            for gx in range(tx, tx+w):
                self._set(gx, gy, T_FLOOR)

    def _corridor(self, r1, r2):
        x1,y1 = r1; x2,y2 = r2
        for gx in range(min(x1,x2), max(x1,x2)+1):
            for ddy in range(-1, 2):
                self._set(gx, clamp(y1+ddy,0,self.gh-1), T_FLOOR)
        for gy in range(min(y1,y2), max(y1,y2)+1):
            for ddx in range(-1, 2):
                self._set(clamp(x2+ddx,0,self.gw-1), gy, T_FLOOR)

    def _gen(self):
        ih = self.gh - self.EXTERIOR_ROWS
        # Exterior strip (floor 1 only)
        if self.floor_num == 1:
            for gy in range(ih, self.gh):
                for gx in range(self.gw):
                    self.tiles[gy][gx] = T_OUTSIDE

        # BSP rooms — 3 rooms per floor keeps it tight
        target_rooms = 3
        att = 0
        while len(self.rooms) < target_rooms and att < 400:
            att += 1
            rw = random.randint(ROOM_MIN, ROOM_MAX)
            rh = random.randint(ROOM_MIN, ROOM_MAX)
            tx = random.randint(1, self.gw-rw-1)
            ty = random.randint(1, max(1, ih-rh-1))
            cx2, cy2 = tx+rw//2, ty+rh//2
            if any(abs(cx2-r[0]) < rw+1 and abs(cy2-r[1]) < rh+1 for r in self.rooms):
                continue
            self._carve(tx, ty, rw, rh)
            if self.rooms:
                self._corridor(self.rooms[-1], (cx2, cy2))
            self.rooms.append((cx2, cy2))

        # Entry corridor + door (floor 1 only)
        if self.floor_num == 1:
            fx, fy = self.rooms[0]
            bdy = ih - 1
            for gy in range(fy, bdy+1):
                for ddx in range(-1, 2):
                    self._set(fx+ddx, gy, T_FLOOR)
            self.door_px = fx*CELL + CELL//2
            self.door_py = bdy*CELL + CELL
            self._ps_gx = fx
            self._ps_gy = ih + 1

        # Stairs — always in the last room, carved as T_STAIR tile
        sr = self.rooms[-1]
        self.stair_gx = sr[0]; self.stair_gy = sr[1]
        self.stair_px = sr[0]*CELL + CELL//2
        self.stair_py = sr[1]*CELL + CELL//2
        self._set(sr[0], sr[1], T_STAIR)

    def walkable(self, gx, gy):
        if gx < 0 or gy < 0 or gx >= self.gw or gy >= self.gh:
            return False
        return self.tiles[gy][gx] != T_WALL

    def tile_px(self, px, py):
        gx = int(px // CELL); gy = int(py // CELL)
        if 0 <= gx < self.gw and 0 <= gy < self.gh:
            return self.tiles[gy][gx]
        return T_WALL

    def px_walkable(self, px, py, r=P_RADIUS):
        for ocx, ocy in [(-r,-r),(r,-r),(-r,r),(r,r)]:
            gx = int((px+ocx)//CELL); gy = int((py+ocy)//CELL)
            if not self.walkable(gx, gy):
                return False
        return True

    def player_start(self):
        if self.floor_num == 1:
            return (self._ps_gx*CELL + CELL//2, self._ps_gy*CELL + CELL//2)
        # Floor 2: spawn AT the stair tile so player lands right on the stairs landing
        return (self.stair_px, self.stair_py)

    def enemy_spawns(self, level_num, skip_first_room=True):
        """Max 2-3 enemies per floor, grouped per room.
        Always skips the stair room (rooms[-1]) so enemies aren't on the landing."""
        spawns = []
        gid = 0
        MAX_E = 2 + min(1, level_num // 3)
        start = 1 if skip_first_room else 0
        # Exclude the last room — that's always where stairs are
        safe_rooms = self.rooms[start:-1] if len(self.rooms) > start+1 else self.rooms[start:]
        for cx2, cy2 in safe_rooms:
            if len(spawns) >= MAX_E: break
            gid += 1
            remaining = MAX_E - len(spawns)
            n = random.randint(1, min(2, remaining))
            for _ in range(n):
                ox = random.randint(-CELL//3, CELL//3)
                oy = random.randint(-CELL//3, CELL//3)
                spawns.append((cx2*CELL+CELL//2+ox, cy2*CELL+CELL//2+oy, gid))
        return spawns

    def pw(self): return self.gw * CELL
    def ph(self): return self.gh * CELL

    def draw(self, surf, cam_x, cam_y, is_upstairs=False):
        """is_upstairs: tint floor slightly differently so player knows they're up top."""
        for gy in range(self.gh):
            for gx in range(self.gw):
                rx = gx*CELL - int(cam_x); ry = gy*CELL - int(cam_y)
                if rx > GAME_W+CELL or ry > GAME_H+CELL or rx < -CELL or ry < -CELL:
                    continue
                t = self.tiles[gy][gx]
                rect = pygame.Rect(rx, ry, CELL, CELL)
                if t == T_WALL:
                    pygame.draw.rect(surf, WALL_COL, rect)
                    pygame.draw.line(surf, WALL_LIT,  (rx,ry),      (rx+CELL,ry),      2)
                    pygame.draw.line(surf, WALL_LIT,  (rx,ry),      (rx,ry+CELL),      2)
                    pygame.draw.line(surf, WALL_DARK, (rx+CELL,ry), (rx+CELL,ry+CELL), 1)
                    pygame.draw.line(surf, WALL_DARK, (rx,ry+CELL), (rx+CELL,ry+CELL), 1)
                elif t == T_OUTSIDE:
                    col = OUTSIDE_A if (gx+gy)%2==0 else OUTSIDE_B
                    pygame.draw.rect(surf, col, rect)
                    pygame.draw.rect(surf, (16,28,10), rect, 1)
                elif t == T_STAIR:
                    # Stair tile — warm wood tone
                    pygame.draw.rect(surf, (48,36,24), rect)
                    pygame.draw.rect(surf, (20,16,14), rect, 1)
                    # Draw stair steps
                    sw2, sh2 = 30, 7
                    sc = (85, 65, 45); se = (120, 95, 65)
                    for i in range(4):
                        srx = rx + CELL//2 - sw2//2 + i*2
                        sry = ry + 4 + i*sh2
                        pygame.draw.rect(surf, sc, (srx, sry, sw2-i*4, sh2-1), border_radius=1)
                        pygame.draw.line(surf, se, (srx, sry), (srx+sw2-i*4, sry), 2)
                    fl2 = pygame.font.SysFont("monospace", 8)
                    lbl = "▲ UP" if self.floor_num == 1 else "▼ DOWN"
                    tl2 = fl2.render(lbl, True, (180,150,100))
                    surf.blit(tl2, tl2.get_rect(center=(rx+CELL//2, ry+CELL-10)))
                else:
                    # Upstairs floor is slightly warmer/darker
                    if is_upstairs:
                        col = (35,28,22) if (gx+gy)%2==0 else (44,35,28)
                    else:
                        col = FLOOR_B if (gx+gy)%2==0 else FLOOR_A
                    pygame.draw.rect(surf, col, rect)
                    pygame.draw.rect(surf, (20,16,14), rect, 1)

        # Front door (floor 1 only)
        if self.floor_num == 1:
            ddx = self.door_px - int(cam_x)
            ddy = self.door_py - int(cam_y) - CELL//2
            pygame.draw.rect(surf, DOOR_COL, (ddx-14, ddy-18, 28, 36), border_radius=3)
            pygame.draw.rect(surf, WOOD,     (ddx-14, ddy-18, 28, 36), 3, border_radius=3)
            pygame.draw.circle(surf, FBI_GOLD, (ddx+8, ddy), 4)


# ═══════════════════════════════════════════════════════════════════
# LEVEL MAP  — thin wrapper that holds floor1 + floor2
# ═══════════════════════════════════════════════════════════════════
class LevelMap:
    def __init__(self, seed=None):
        s = seed if seed is not None else random.randint(0, 999999)
        self.floor1 = FloorMap(seed=s,        floor_num=1)
        self.floor2 = FloorMap(seed=s+999999, floor_num=2)
        # Convenience proxies so existing Game code still works
        self._active = self.floor1

    # Proxy all FloorMap methods to whichever floor is active
    def set_floor(self, n):
        self._active = self.floor1 if n == 1 else self.floor2

    def walkable(self, gx, gy):       return self._active.walkable(gx, gy)
    def tile_px(self, px, py):        return self._active.tile_px(px, py)
    def px_walkable(self, px, py, r=P_RADIUS): return self._active.px_walkable(px, py, r)
    def pw(self):                     return self._active.pw()
    def ph(self):                     return self._active.ph()

    @property
    def door_px(self): return self.floor1.door_px
    @property
    def door_py(self): return self.floor1.door_py
    @property
    def stair_px(self): return self._active.stair_px
    @property
    def stair_py(self): return self._active.stair_py

    def player_start(self):           return self._active.player_start()
    def enemy_spawns(self, lvl_num):  return self._active.enemy_spawns(lvl_num)

    def draw(self, surf, cx, cy):
        is_up = (self._active is self.floor2)
        self._active.draw(surf, cx, cy, is_upstairs=is_up)
        # Floor indicator banner
        if is_up:
            f = pygame.font.SysFont("monospace", 13, bold=True)
            t = f.render("▲ 2ND FLOOR", True, (180,150,100))
            surf.blit(t, (GAME_W - t.get_width() - 8, 62))


# ═══════════════════════════════════════════════════════════════════
# BLOOD DECALS
# ═══════════════════════════════════════════════════════════════════
class Decals:
    def __init__(self): self.d = []

    def splat(self, wx, wy, intensity=1.0):
        for _ in range(random.randint(6,14)):
            a  = random.uniform(0, math.pi*2)
            r2 = random.uniform(0, 40*intensity)
            rad= random.randint(4, int(14*intensity))
            self.d.append((wx+math.cos(a)*r2, wy+math.sin(a)*r2, rad))

    def draw(self, surf, cx, cy):
        for (wx,wy,r) in self.d:
            sx=int(wx-cx); sy=int(wy-cy)
            if -60<sx<GAME_W+60 and -60<sy<GAME_H+60:
                pygame.draw.circle(surf, lerp_col(BLOOD_DARK,BLOOD_POOL,0.3), (sx,sy), r)


# ═══════════════════════════════════════════════════════════════════
# PARTICLES
# ═══════════════════════════════════════════════════════════════════
class P:
    __slots__=("x","y","vx","vy","life","ml","col","r","grav")
    def __init__(self,x,y,vx,vy,life,col,r,grav=0.10):
        self.x=float(x);self.y=float(y);self.vx=vx;self.vy=vy
        self.life=self.ml=life;self.col=col;self.r=r;self.grav=grav
    def update(self):
        self.x+=self.vx;self.y+=self.vy;self.vy+=self.grav;self.vx*=0.93;self.life-=1
    def draw(self,surf,cx,cy):
        sx=int(self.x-cx);sy=int(self.y-cy)
        if self.life>0 and -12<sx<GAME_W+12 and -12<sy<GAME_H+12:
            pygame.draw.circle(surf,lerp_col(BLACK,self.col,self.life/self.ml),(sx,sy),max(1,self.r))

def _mkburst(wx,wy,cols,n,sl,sh,ll,lh,rl,rh,grav=0.12):
    out=[]
    for _ in range(n):
        a=random.uniform(0,math.pi*2);s=random.uniform(sl,sh)
        out.append(P(wx,wy,math.cos(a)*s,math.sin(a)*s,random.randint(ll,lh),random.choice(cols),random.randint(rl,rh),grav))
    return out

def blood_burst(wx,wy,n=18): return _mkburst(wx,wy,[BLOOD,DARK_RED,(200,20,20),(80,0,0)],n,1,5,20,55,2,5)
def gore(wx,wy,n=12): return _mkburst(wx,wy,[(160,60,60),(120,40,40),(180,80,50)],n,2,7,30,70,3,7)
def smoke(wx,wy,n=8):
    out=[]
    for _ in range(n):
        a=random.uniform(0,math.pi*2);s=random.uniform(0.5,2.5)
        out.append(P(wx,wy,math.cos(a)*s,math.sin(a)*s-1,random.randint(25,50),random.choice([SMOKE_COL,(90,80,70)]),random.randint(4,9),-0.02))
    return out
def sparks(wx,wy,n=12): return _mkburst(wx,wy,[YELLOW,ORANGE,WHITE],n,3,9,10,25,1,3,0.2)
def debris(wx,wy,n=14): return _mkburst(wx,wy,[WALL_COL,WALL_LIT,PLASTER,DARK_GREY],n,2,9,20,60,2,6,0.18)


# ═══════════════════════════════════════════════════════════════════
# BULLET
# ═══════════════════════════════════════════════════════════════════
class Bullet:
    def __init__(self,wx,wy,vx,vy,friendly=True):
        self.x=float(wx);self.y=float(wy);self.vx=vx;self.vy=vy
        self.friendly=friendly;self.alive=True;self.trail=[]
    def update(self,lvl):
        self.trail.append((self.x,self.y))
        if len(self.trail)>5:self.trail.pop(0)
        self.x+=self.vx;self.y+=self.vy
        if not lvl.walkable(int(self.x//CELL),int(self.y//CELL)):self.alive=False
    def draw(self,surf,cx,cy):
        for i,(tx,ty) in enumerate(self.trail):
            a=(i+1)/len(self.trail)
            col=lerp_col(BLACK,YELLOW if self.friendly else ORANGE,a*0.5)
            pygame.draw.circle(surf,col,(int(tx-cx),int(ty-cy)),max(1,B_RADIUS-2))
        sx,sy=int(self.x-cx),int(self.y-cy)
        pygame.draw.circle(surf,YELLOW if self.friendly else RED,(sx,sy),B_RADIUS)
        pygame.draw.circle(surf,WHITE,(sx,sy),max(1,B_RADIUS-2))


# ═══════════════════════════════════════════════════════════════════
# GRENADE
# ═══════════════════════════════════════════════════════════════════
class Grenade:
    def __init__(self,wx,wy,vx,vy):
        self.x=float(wx);self.y=float(wy);self.vx=vx;self.vy=vy
        self.fuse=GREN_FUSE;self.alive=True;self.exploded=False
    def update(self,lvl):
        self.x+=self.vx;self.y+=self.vy;self.vx*=0.90;self.vy*=0.90
        if not lvl.walkable(int(self.x//CELL),int(self.y//CELL)):self.vx*=-0.6;self.vy*=-0.6
        self.fuse-=1
        if self.fuse<=0:self.alive=False;self.exploded=True
    def draw(self,surf,cx,cy,frame):
        sx,sy=int(self.x-cx),int(self.y-cy)
        blink=(self.fuse<30)and(frame//4)%2==0
        pygame.draw.circle(surf,RED if blink else GREN_COL,(sx,sy),7)
        pygame.draw.circle(surf,WOOD,(sx,sy),7,2)
        pygame.draw.circle(surf,YELLOW,(sx,sy),3)


# ═══════════════════════════════════════════════════════════════════
# ENEMY  ③ squad-aware  ④ 2-shot kill
# ═══════════════════════════════════════════════════════════════════
ETYPES=[
    {"name":"Thug",    "speed":1.45,"color":(120,80,60), "score":100},
    {"name":"Guard",   "speed":1.10,"color":(60,60,80),  "score":200},
    {"name":"Shooter", "speed":1.90,"color":(100,50,50), "score":150},
    {"name":"Brute",   "speed":0.85,"color":(80,50,30),  "score":300},
]

class Enemy:
    def __init__(self,wx,wy,lvl_num,group_id):
        t=random.choice(ETYPES)
        self.x=float(wx);self.y=float(wy)
        self.hp=E_HP;self.max_hp=E_HP          # ④ always 2
        self.speed=t["speed"]*(1+lvl_num*0.05)
        self.stimer=random.randint(0,E_SHOOT_CD)
        self.color=t["color"];self.score=t["score"]
        self.radius=E_RADIUS;self.alive=True
        self.angle=0.0;self.state="patrol"
        self.gid=group_id                       # ③ squad id
        self.pat=(wx+random.randint(-60,60), wy+random.randint(-60,60))
        self.alert_t=0;self.inv=0

    def wake(self):
        """Alert entire squad via group id — called by Game."""
        self.state="chase";self.alert_t=220

    def update(self,px,py,lvl,out_bullets,alerted_gids):
        if not self.alive:return
        if self.inv>0:self.inv-=1
        d=pdist(self.x,self.y,px,py)
        self.angle=math.atan2(py-self.y,px-self.x)
        if d<E_AGGRO_R:
            self.state="chase";self.alert_t=220
            alerted_gids.add(self.gid)   # ③ flag group
        elif self.alert_t>0:
            self.alert_t-=1
            if self.alert_t==0:self.state="patrol"
        if self.state=="chase":
            if d>E_MELEE_R+30:
                nx,ny=norm(px-self.x,py-self.y)
                tx=self.x+nx*self.speed;ty=self.y+ny*self.speed
                if lvl.px_walkable(tx,self.y,E_RADIUS):self.x=tx
                if lvl.px_walkable(self.x,ty,E_RADIUS):self.y=ty
            self.stimer-=1
            if self.stimer<=0 and d<E_AGGRO_R:
                self.stimer=E_SHOOT_CD+random.randint(-10,10)
                a=self.angle+random.uniform(-0.20,0.20)
                bx=self.x+math.cos(a)*(E_RADIUS+B_RADIUS+2)
                by=self.y+math.sin(a)*(E_RADIUS+B_RADIUS+2)
                out_bullets.append(Bullet(bx,by,math.cos(a)*E_BULLET_V,math.sin(a)*E_BULLET_V,False))
        else:
            tx,ty=self.pat
            if pdist(self.x,self.y,tx,ty)<10:
                self.pat=(self.x+random.randint(-80,80),self.y+random.randint(-80,80))
            else:
                nx,ny=norm(tx-self.x,ty-self.y)
                tx2=self.x+nx*self.speed*0.4;ty2=self.y+ny*self.speed*0.4
                if lvl.px_walkable(tx2,self.y,E_RADIUS):self.x=tx2
                if lvl.px_walkable(self.x,ty2,E_RADIUS):self.y=ty2

    def hit(self):
        if self.inv>0:return False
        self.hp-=1;self.inv=5;self.state="chase";self.alert_t=220
        if self.hp<=0:self.alive=False;return True
        return False

    def draw(self,surf,cx,cy,frame):
        sx,sy=int(self.x-cx),int(self.y-cy)
        if not(-40<sx<GAME_W+40 and -40<sy<GAME_H+40):return
        pygame.draw.circle(surf,self.color,(sx,sy),E_RADIUS)
        hx=sx+int(math.cos(self.angle)*7);hy=sy+int(math.sin(self.angle)*7)
        pygame.draw.circle(surf,SKIN,(hx,hy),8)
        ex=hx+int(math.cos(self.angle)*4);ey=hy+int(math.sin(self.angle)*4)
        pygame.draw.circle(surf,RED,(ex,ey),2)
        gx2=sx+int(math.cos(self.angle)*18);gy2=sy+int(math.sin(self.angle)*18)
        pygame.draw.line(surf,DARK_GREY,(sx,sy),(gx2,gy2),5)
        pygame.draw.circle(surf,(40,40,40),(gx2,gy2),3)
        if self.state=="chase":
            bc=RED if(frame//8)%2==0 else ORANGE
            pygame.draw.circle(surf,bc,(sx,sy-E_RADIUS-10),5)
        bw=28;bx2=sx-bw//2;by2=sy-E_RADIUS-18
        pygame.draw.rect(surf,DARK_RED,(bx2,by2,bw,4))
        pygame.draw.rect(surf,RED,(bx2,by2,int(bw*self.hp/self.max_hp),4))


# ═══════════════════════════════════════════════════════════════════
# PLAYER  ④ 3-shot kill  ⑤ shoot while moving
# ═══════════════════════════════════════════════════════════════════
class Player:
    def __init__(self,wx,wy):
        self.x=float(wx);self.y=float(wy)
        self.hp=P_HP;self.max_hp=P_HP
        self.angle=0.0;self.alive=True
        self.scd=0;self.gcd=0;self.inv=0
        self.ammo=MAG_SIZE;self.reload=0
        self.score=0;self.kills=0

    def move(self,dx,dy,lvl):
        if dx or dy:
            nx,ny=norm(dx,dy)
            tx=self.x+nx*P_SPEED;ty=self.y+ny*P_SPEED
            if lvl.px_walkable(tx,self.y,P_RADIUS):self.x=tx
            if lvl.px_walkable(self.x,ty,P_RADIUS):self.y=ty
            self.angle=math.atan2(ny,nx)

    def aim(self,enemies):
        best=None;bd=float("inf")
        for e in enemies:
            if not e.alive:continue
            d=pdist(self.x,self.y,e.x,e.y)
            if d<bd:bd=d;best=e
        if best:self.angle=math.atan2(best.y-self.y,best.x-self.x)
        return best

    def try_shoot(self,enemies):
        # ⑤ no movement lock
        if self.scd>0 or self.reload>0:return None
        if self.ammo<=0:self.reload=RELOAD_TIME;return None
        self.scd=SHOOT_CD;self.ammo-=1
        self.aim(enemies)
        a=self.angle+random.uniform(-0.04,0.04)
        bx=self.x+math.cos(a)*(P_RADIUS+B_RADIUS+2)
        by=self.y+math.sin(a)*(P_RADIUS+B_RADIUS+2)
        return Bullet(bx,by,math.cos(a)*B_SPEED,math.sin(a)*B_SPEED,True)

    def try_gren(self,enemies):
        if self.gcd>0:return None
        self.gcd=GRENADE_CD;self.aim(enemies)
        vx=math.cos(self.angle)*5.0;vy=math.sin(self.angle)*5.0
        return Grenade(self.x,self.y,vx,vy)

    def damage(self):
        if self.inv>0:return
        self.hp-=1;self.inv=50
        if self.hp<=0:self.alive=False

    def update(self):
        if self.scd>0:self.scd-=1
        if self.gcd>0:self.gcd-=1
        if self.inv>0:self.inv-=1
        if self.reload>0:
            self.reload-=1
            if self.reload==0:self.ammo=MAG_SIZE

    def draw(self,surf,cx,cy,frame):
        sx,sy=int(self.x-cx),int(self.y-cy)
        if self.inv>0 and(frame//4)%2==0:return
        pygame.draw.circle(surf,FBI_BLUE,(sx,sy),P_RADIUS)
        pygame.draw.line(surf,FBI_GOLD,(sx-6,sy-8),(sx+6,sy-8),2)
        pygame.draw.line(surf,FBI_GOLD,(sx-8,sy-4),(sx+8,sy-4),2)
        hx=sx+int(math.cos(self.angle)*8);hy=sy+int(math.sin(self.angle)*8)
        pygame.draw.circle(surf,SKIN,(hx,hy),8)
        pygame.draw.circle(surf,(30,30,50),(hx,hy),8,3)
        f=pygame.font.SysFont("monospace",6,bold=True)
        t=f.render("FBI",True,FBI_GOLD);surf.blit(t,t.get_rect(center=(sx,sy+2)))
        gx2=sx+int(math.cos(self.angle)*18);gy2=sy+int(math.sin(self.angle)*18)
        pygame.draw.line(surf,DARK_GREY,(sx,sy),(gx2,gy2),5)
        pygame.draw.circle(surf,(50,50,50),(gx2,gy2),3)
        if self.scd>SHOOT_CD-4:
            pygame.draw.circle(surf,MUZZLE_COL,(gx2,gy2),7)
            pygame.draw.circle(surf,YELLOW,(gx2,gy2),4)



# ═══════════════════════════════════════════════════════════════════
# BACKUP AGENT  — AI friendly called after 2 mins on a level
# ═══════════════════════════════════════════════════════════════════
class BackupAgent:
    def __init__(self, wx, wy):
        self.x=float(wx); self.y=float(wy)
        self.hp=3; self.max_hp=3
        self.angle=0.0; self.alive=True
        self.scd=0; self.inv=0; self.radius=P_RADIUS

    def update(self, enemies, lvl, bullets_out):
        if not self.alive: return
        if self.scd>0: self.scd-=1
        if self.inv>0:  self.inv-=1
        live=[e for e in enemies if e.alive]
        if not live: return
        tgt=min(live,key=lambda e:pdist(self.x,self.y,e.x,e.y))
        self.angle=math.atan2(tgt.y-self.y,tgt.x-self.x)
        d=pdist(self.x,self.y,tgt.x,tgt.y)
        if d>90:
            nx,ny=norm(tgt.x-self.x,tgt.y-self.y)
            tx=self.x+nx*P_SPEED*0.85; ty=self.y+ny*P_SPEED*0.85
            if lvl.px_walkable(tx,self.y,self.radius): self.x=tx
            if lvl.px_walkable(self.x,ty,self.radius): self.y=ty
        if self.scd==0 and d<E_AGGRO_R:
            self.scd=SHOOT_CD+6
            a=self.angle+random.uniform(-0.06,0.06)
            bx=self.x+math.cos(a)*(self.radius+B_RADIUS+2)
            by=self.y+math.sin(a)*(self.radius+B_RADIUS+2)
            bullets_out.append(Bullet(bx,by,math.cos(a)*B_SPEED,math.sin(a)*B_SPEED,True))

    def take_damage(self):
        if self.inv>0: return
        self.hp-=1; self.inv=40
        if self.hp<=0: self.alive=False

    def draw(self,surf,cx,cy,frame):
        sx,sy=int(self.x-cx),int(self.y-cy)
        if self.inv>0 and(frame//4)%2==0: return
        pygame.draw.circle(surf,BACKUP_COL,(sx,sy),P_RADIUS)
        pygame.draw.line(surf,FBI_GOLD,(sx-6,sy-8),(sx+6,sy-8),2)
        pygame.draw.line(surf,FBI_GOLD,(sx-8,sy-4),(sx+8,sy-4),2)
        hx=sx+int(math.cos(self.angle)*8);hy=sy+int(math.sin(self.angle)*8)
        pygame.draw.circle(surf,SKIN,(hx,hy),8)
        pygame.draw.circle(surf,(20,40,70),(hx,hy),8,3)
        f=pygame.font.SysFont("monospace",6,bold=True)
        t=f.render("BKP",True,FBI_GOLD);surf.blit(t,t.get_rect(center=(sx,sy+2)))
        gx2=sx+int(math.cos(self.angle)*18);gy2=sy+int(math.sin(self.angle)*18)
        pygame.draw.line(surf,DARK_GREY,(sx,sy),(gx2,gy2),5)
        if self.scd>SHOOT_CD-4:
            pygame.draw.circle(surf,MUZZLE_COL,(gx2,gy2),7)
            pygame.draw.circle(surf,YELLOW,(gx2,gy2),4)
        for i in range(self.max_hp):
            c=CYAN if i<self.hp else DARK_GREY
            pygame.draw.circle(surf,c,(sx-8+i*8,sy-P_RADIUS-8),4)


# ═══════════════════════════════════════════════════════════════════
# CONTROLS
# ═══════════════════════════════════════════════════════════════════
BTN_SZ=62;GAP=6

class Controls:
    def __init__(self,sw,sh):
        self.sw=sw;self.sh=sh
        step=BTN_SZ+GAP;pt=sh-18-BTN_SZ*2-GAP
        c0=18;c1=18+step;c2=18+step*2;r0=pt;r1=pt+step
        self.btns={"W":pygame.Rect(c1,r0,BTN_SZ,BTN_SZ),
                   "A":pygame.Rect(c0,r1,BTN_SZ,BTN_SZ),
                   "S":pygame.Rect(c1,r1,BTN_SZ,BTN_SZ),
                   "D":pygame.Rect(c2,r1,BTN_SZ,BTN_SZ)}
        shx=sw-18-int(BTN_SZ*1.5);shy=sh-18-int(BTN_SZ*1.5)-BTN_SZ-GAP*2
        grx=sw-18-int(BTN_SZ*1.2);gry=sh-18-int(BTN_SZ*0.9)
        self.bs=pygame.Rect(shx,shy,int(BTN_SZ*1.5),int(BTN_SZ*1.5))
        self.bg=pygame.Rect(grx,gry,int(BTN_SZ*1.2),int(BTN_SZ*0.9))
        self.pressed={k:False for k in("W","A","S","D","SHOOT","GREN")}

    def handle(self,ev):
        if ev.type in(pygame.FINGERDOWN,pygame.FINGERUP,pygame.FINGERMOTION,
                      pygame.MOUSEBUTTONDOWN,pygame.MOUSEBUTTONUP):
            dn=ev.type in(pygame.FINGERDOWN,pygame.FINGERMOTION,pygame.MOUSEBUTTONDOWN)
            if ev.type in(pygame.FINGERDOWN,pygame.FINGERUP,pygame.FINGERMOTION):
                tx=int(ev.x*self.sw);ty=int(ev.y*self.sh)
            else:
                tx,ty=ev.pos
            if not dn:
                self.pressed={k:False for k in self.pressed};return
            for k,r in list(self.btns.items())+[("SHOOT",self.bs),("GREN",self.bg)]:
                if r.collidepoint(tx,ty):self.pressed[k]=True

    def draw(self,surf):
        lm={"W":"▲","A":"◄","S":"▼","D":"►"}
        f=pygame.font.SysFont("monospace",20,bold=True)
        for k,r in self.btns.items():
            bg=(60,80,60)if self.pressed[k]else(30,40,30)
            pygame.draw.rect(surf,bg,r,border_radius=8)
            pygame.draw.rect(surf,DARK_GREEN,r,2,border_radius=8)
            t=f.render(lm[k],True,WHITE);surf.blit(t,t.get_rect(center=r.center))
        c=(200,40,40)if self.pressed["SHOOT"]else(120,0,0)
        pygame.draw.ellipse(surf,c,self.bs);pygame.draw.ellipse(surf,RED,self.bs,2)
        f2=pygame.font.SysFont("monospace",15,bold=True)
        t=f2.render("SHOOT",True,WHITE);surf.blit(t,t.get_rect(center=self.bs.center))
        cg=(180,140,20)if self.pressed["GREN"]else(80,60,10)
        pygame.draw.ellipse(surf,cg,self.bg);pygame.draw.ellipse(surf,YELLOW,self.bg,2)
        tg=f2.render("GREN",True,WHITE);surf.blit(tg,tg.get_rect(center=self.bg.center))

    def move(self):
        dx=dy=0
        if self.pressed["A"]:dx-=1
        if self.pressed["D"]:dx+=1
        if self.pressed["W"]:dy-=1
        if self.pressed["S"]:dy+=1
        return dx,dy


# ═══════════════════════════════════════════════════════════════════
# HUD
# ═══════════════════════════════════════════════════════════════════
def draw_hud(surf,player,lvl_num,n_live,fsm,fmd,inside,elapsed_secs,backup_ready,backup_used):
    pygame.draw.rect(surf,BLACK,(0,0,GAME_W,58))
    pygame.draw.line(surf,(60,40,20),(0,58),(GAME_W,58),1)
    surf.blit(fmd.render(f"SCORE {player.score:06d}",True,FBI_GOLD),(8,6))
    lt=fsm.render(f"LEVEL {lvl_num}",True,CYAN);surf.blit(lt,lt.get_rect(centerx=GAME_W//2,y=6))
    hc=RED if n_live>0 else GREEN
    et=fsm.render(f"EXTREMISTS:{n_live}",True,hc);surf.blit(et,(GAME_W-et.get_width()-8,6))
    if not inside:
        hint=fsm.render("WALK TO DOOR → ENTER/TAP TO BREACH",True,YELLOW)
        surf.blit(hint,hint.get_rect(centerx=GAME_W//2,y=36))
    else:
        ax=GAME_W//2-60
        if player.reload:
            pr=1-player.reload/RELOAD_TIME
            pygame.draw.rect(surf,DARK_GREY,(ax,34,120,8),border_radius=4)
            pygame.draw.rect(surf,ORANGE,(ax,34,int(120*pr),8),border_radius=4)
            rt=fsm.render("RELOADING",True,ORANGE);surf.blit(rt,rt.get_rect(centerx=GAME_W//2,y=34))
        else:
            for i in range(MAG_SIZE):
                col=YELLOW if i<player.ammo else DARK_GREY
                pygame.draw.rect(surf,col,(ax+i*9,34,7,10),border_radius=2)
        hx=GAME_W-10
        for i in range(player.max_hp):
            hx-=22;col=RED if i<player.hp else DARK_RED
            pygame.draw.circle(surf,col,(hx+5,46),5)
            pygame.draw.circle(surf,col,(hx+13,46),5)
            pygame.draw.polygon(surf,col,[(hx,48),(hx+9,58),(hx+18,48)])
        gf=1-(player.gcd/GRENADE_CD)if player.gcd>0 else 1.0
        gc=GREN_COL if gf>=1 else DARK_GREY
        pygame.draw.circle(surf,gc,(16,44),10)
        if gf<1:pygame.draw.arc(surf,YELLOW,(6,34,20,20),0,gf*math.pi*2,3)
        tg=fsm.render("G",True,WHITE if gf>=1 else GREY);surf.blit(tg,tg.get_rect(center=(16,44)))

    # Timer (shown once inside)
    if inside:
        mins=elapsed_secs//60; secs=elapsed_secs%60
        tcol=RED if backup_ready and not backup_used else WHITE
        tt=fsm.render(f"{mins:01d}:{secs:02d}",True,tcol)
        surf.blit(tt,tt.get_rect(center=(GAME_W//2,47)))

        # Backup available flash
        if backup_ready and not backup_used:
            if (pygame.time.get_ticks()//400)%2==0:
                bt=fmd.render("[ B ] CALL BACKUP",True,BACKUP_COL)
                surf.blit(bt,bt.get_rect(center=(GAME_W//2,GAME_H-70)))


# ═══════════════════════════════════════════════════════════════════
# SCREENS
# ═══════════════════════════════════════════════════════════════════
def draw_title(surf,fb,fm,fs,frame):
    surf.fill((8,6,5))
    for y in range(0,GAME_H,3):pygame.draw.line(surf,BLACK,(0,y),(GAME_W,y))
    t=frame*0.06
    for side,r,g,b in[(0,200,20,20),(1,20,20,200)]:
        a=int(abs(math.sin(t+(0 if side==0 else math.pi)))*110)
        ls=pygame.Surface((GAME_W//2,120),pygame.SRCALPHA);ls.fill((r,g,b,a))
        surf.blit(ls,(side*(GAME_W//2),0))
    t1=fb.render("FBI",True,FBI_GOLD);t2=fb.render("RAID",True,WHITE)
    tot=t1.get_width()+12+t2.get_width();sx=(GAME_W-tot)//2
    surf.blit(t1,(sx,130));surf.blit(t2,(sx+t1.get_width()+12,130))
    sub=fm.render("HOUSE CLEARANCE",True,RED);surf.blit(sub,sub.get_rect(center=(GAME_W//2,220)))
    warn=fs.render("⚠  EDUCATIONAL / TRAINING SIM  ⚠",True,ORANGE);surf.blit(warn,warn.get_rect(center=(GAME_W//2,262)))
    lines=["WALK TO THE DOOR → ENTER/TAP TO BREACH",
           "RETREATING OUTSIDE WITH ARMED EXTREMISTS = FAIL",
           "ENEMIES PATROL IN SQUADS — ONE SPOTS YOU, ALL CHASE",
           "ENEMIES: 2 SHOTS TO KILL  |  YOU: 3 SHOTS TO DIE",
           "SHOOT FREELY WHILE MOVING","","WASD=MOVE  SPACE=SHOOT  G=GREN  R=RELOAD"]
    for i,l in enumerate(lines):
        col=WHITE if not l else(CYAN if i<5 else GREY)
        t=fs.render(l,True,col);surf.blit(t,t.get_rect(center=(GAME_W//2,316+i*30)))
    if(frame//20)%2==0:
        bt=fm.render("PRESS ENTER / TAP",True,YELLOW);surf.blit(bt,bt.get_rect(center=(GAME_W//2,568)))
    pygame.draw.rect(surf,FBI_GOLD,(4,4,GAME_W-8,GAME_H-8),2)

def draw_gameover(surf,reason,player,lvl,fb,fm,fs,frame):
    ov=pygame.Surface((GAME_W,GAME_H),pygame.SRCALPHA);ov.fill((0,0,0,200));surf.blit(ov,(0,0))
    t=fb.render("MISSION FAILED",True,RED);surf.blit(t,t.get_rect(center=(GAME_W//2,150)))
    sub=fs.render(reason,True,ORANGE);surf.blit(sub,sub.get_rect(center=(GAME_W//2,218)))
    for i,l in enumerate([f"SCORE : {player.score:06d}",f"KILLS : {player.kills}",f"LEVEL : {lvl}"]):
        lt=fm.render(l,True,WHITE);surf.blit(lt,lt.get_rect(center=(GAME_W//2,288+i*48)))
    if(frame//20)%2==0:
        rt=fm.render("PRESS ENTER / TAP",True,YELLOW);surf.blit(rt,rt.get_rect(center=(GAME_W//2,468)))

def draw_clear(surf,lvl,fb,fm,frame):
    ov=pygame.Surface((GAME_W,GAME_H),pygame.SRCALPHA);ov.fill((0,0,0,160));surf.blit(ov,(0,0))
    t=fb.render("LEVEL CLEAR",True,GREEN);surf.blit(t,t.get_rect(center=(GAME_W//2,240)))
    sub=fm.render(f"ADVANCING TO LEVEL {lvl+1}",True,CYAN);surf.blit(sub,sub.get_rect(center=(GAME_W//2,310)))
    if(frame//15)%2==0:
        nt=fm.render("PRESS ENTER / TAP",True,YELLOW);surf.blit(nt,nt.get_rect(center=(GAME_W//2,388)))


# ═══════════════════════════════════════════════════════════════════
# SCORE FLOAT
# ═══════════════════════════════════════════════════════════════════
class SF:
    def __init__(self,wx,wy,txt):self.wx=float(wx);self.wy=float(wy);self.txt=txt;self.life=55
    def update(self):self.wy-=0.7;self.life-=1
    def draw(self,surf,cx,cy,f):
        t=f.render(self.txt,True,YELLOW);t.set_alpha(int(255*self.life/55))
        surf.blit(t,(int(self.wx-cx),int(self.wy-cy)))


# ═══════════════════════════════════════════════════════════════════
# CAMERA
# ═══════════════════════════════════════════════════════════════════
class Camera:
    def __init__(self,mpw,mph):self.x=self.y=0.0;self.mpw=mpw;self.mph=mph
    def follow(self,px,py):
        tx=clamp(px-GAME_W//2,0,max(0,self.mpw-GAME_W))
        ty=clamp(py-GAME_H//2,0,max(0,self.mph-GAME_H))
        self.x+=(tx-self.x)*0.12;self.y+=(ty-self.y)*0.12


# ═══════════════════════════════════════════════════════════════════
# GAME
# ═══════════════════════════════════════════════════════════════════
class Game:
    S_TITLE="T";S_APPROACH="A";S_PLAYING="P";S_CLEAR="C";S_OVER="O"

    def __init__(self,screen,surf,scale,ox,oy):
        self.screen=screen;self.surf=surf;self.scale=scale;self.ox=ox;self.oy=oy
        self.clock=pygame.time.Clock();self.state=self.S_TITLE;self.frame=0
        self.fb=pygame.font.SysFont("monospace",52,bold=True)
        self.fm=pygame.font.SysFont("monospace",28,bold=True)
        self.fs=pygame.font.SysFont("monospace",17)
        self.fxs=pygame.font.SysFont("monospace",14,bold=True)
        self.ctrl=Controls(GAME_W,GAME_H)
        self.lvl_num=1;self.player=None
        self._init(1)

    def _init(self,n):
        self.lvl=LevelMap(seed=random.randint(0,999999))
        self._floor=1
        self.lvl.set_floor(1)
        self.cam=Camera(self.lvl.pw(),self.lvl.ph())
        self.decals_f1=Decals(); self.decals_f2=Decals()
        sx,sy=self.lvl.floor1.player_start()
        if self.player is None:
            self.player=Player(sx,sy)
        else:
            self.player.x=float(sx);self.player.y=float(sy)
            self.player.ammo=MAG_SIZE;self.player.reload=0;self.player.inv=0
        spawns_f1=self.lvl.floor1.enemy_spawns(n,skip_first_room=True)
        spawns_f2=self.lvl.floor2.enemy_spawns(n,skip_first_room=False)
        self.enemies_f1=[Enemy(wx,wy,n,gid) for wx,wy,gid in spawns_f1]
        self.enemies_f2=[Enemy(wx,wy,n,gid+10) for wx,wy,gid in spawns_f2]
        self.bullets=[];self.grenades=[];self.parts=[];self.sfs=[]
        self._stair_cd=0
        self.lvl_num=n;self._inside=False;self._near=False;self._reason=""
        # Timer + backup
        self._level_start_time=None
        self._elapsed_secs=0
        self._backup_ready=False
        self._backup_used=False
        self._backup_agents=[]

    def _tr(self,sx,sy):
        return int((sx-self.ox)/self.scale),int((sy-self.oy)/self.scale)

    @property
    def enemies(self):
        return self.enemies_f1 if self._floor==1 else self.enemies_f2

    @property
    def decals(self):
        return self.decals_f1 if self._floor==1 else self.decals_f2

    def handle(self):
        for ev in pygame.event.get():
            if ev.type==pygame.QUIT:pygame.quit();sys.exit()
            sc=ev
            if ev.type in(pygame.MOUSEBUTTONDOWN,pygame.MOUSEBUTTONUP,pygame.MOUSEMOTION):
                gx,gy=self._tr(*ev.pos)
                sc=pygame.event.Event(ev.type,{**ev.__dict__,"pos":(gx,gy)})
            elif ev.type in(pygame.FINGERDOWN,pygame.FINGERUP,pygame.FINGERMOTION):
                sw,sh=self.screen.get_size()
                gx,gy=self._tr(ev.x*sw,ev.y*sh)
                sc=pygame.event.Event(ev.type,{**ev.__dict__,"x":gx/GAME_W,"y":gy/GAME_H})
            self.ctrl.handle(sc)

            if ev.type==pygame.KEYDOWN:
                if self.state==self.S_TITLE and ev.key in(pygame.K_RETURN,pygame.K_SPACE):
                    self._start()
                elif self.state==self.S_OVER and ev.key==pygame.K_RETURN:
                    self.player=None;self._init(1);self.state=self.S_APPROACH
                elif self.state==self.S_CLEAR and ev.key==pygame.K_RETURN:
                    self._init(self.lvl_num+1);self.state=self.S_APPROACH
                elif self.state==self.S_APPROACH:
                    if ev.key==pygame.K_RETURN and self._near:
                        self._inside=True;self.state=self.S_PLAYING
                        self._level_start_time=pygame.time.get_ticks()
                    elif ev.key==pygame.K_SPACE:
                        b=self.player.try_shoot(self.enemies)
                        if b:self.bullets.append(b)
                elif self.state==self.S_PLAYING:
                    if ev.key==pygame.K_SPACE:
                        b=self.player.try_shoot(self.enemies)
                        if b:self.bullets.append(b)
                    elif ev.key==pygame.K_g:
                        g=self.player.try_gren(self.enemies)
                        if g:self.grenades.append(g)
                    elif ev.key==pygame.K_r:
                        if self.player.ammo<MAG_SIZE and not self.player.reload:
                            self.player.reload=RELOAD_TIME
                    elif ev.key==pygame.K_b:
                        self._call_backup()

            if ev.type in(pygame.FINGERDOWN,pygame.MOUSEBUTTONDOWN):
                if self.state==self.S_TITLE:self._start()
                elif self.state==self.S_OVER:self.player=None;self._init(1);self.state=self.S_APPROACH
                elif self.state==self.S_CLEAR:self._init(self.lvl_num+1);self.state=self.S_APPROACH
                elif self.state==self.S_APPROACH and self._near:
                    self._inside=True;self.state=self.S_PLAYING
                    self._level_start_time=pygame.time.get_ticks()
                elif self.state==self.S_PLAYING:
                    # Check mobile backup button tap
                    if self._backup_ready and not self._backup_used:
                        if ev.type==pygame.MOUSEBUTTONDOWN:
                            tx2,ty2=self._tr(*ev.pos)
                        else:
                            sw2,sh2=self.screen.get_size()
                            tx2,ty2=self._tr(ev.x*sw2,ev.y*sh2)
                        bb=pygame.Rect(GAME_W//2-55,GAME_H-130,110,38)
                        if bb.collidepoint(tx2,ty2):
                            self._call_backup()

    def _call_backup(self):
        if self._backup_ready and not self._backup_used:
            self._backup_used=True
            # Spawn backup agent near player but slightly offset
            bx=self.player.x+random.randint(-40,40)
            by=self.player.y+random.randint(-40,40)
            self._backup_agents.append(BackupAgent(bx,by))

    def _start(self):
        self.player=None;self._init(1);self.state=self.S_APPROACH

    def update(self):
        self.frame+=1
        if self.state not in(self.S_APPROACH,self.S_PLAYING):return
        p=self.player
        keys=pygame.key.get_pressed()
        kdx=(keys[pygame.K_d]or keys[pygame.K_RIGHT])-(keys[pygame.K_a]or keys[pygame.K_LEFT])
        kdy=(keys[pygame.K_s]or keys[pygame.K_DOWN]) -(keys[pygame.K_w]or keys[pygame.K_UP])
        tdx,tdy=self.ctrl.move()
        p.move(kdx+tdx,kdy+tdy,self.lvl);p.update()
        # ⑤ touch shoot — always allowed while moving
        if self.ctrl.pressed["SHOOT"] and self.state==self.S_PLAYING:
            b=p.try_shoot(self.enemies)
            if b:self.bullets.append(b)
        if self.ctrl.pressed["GREN"] and self.state==self.S_PLAYING:
            g=p.try_gren(self.enemies)
            if g:self.grenades.append(g)
        self.cam.follow(p.x,p.y)

        if self.state==self.S_APPROACH:
            self._near=pdist(p.x,p.y,self.lvl.door_px,self.lvl.door_py)<DOOR_DIST
            return

        # ② retreat check (only on floor 1)
        if self._floor==1 and self.lvl.tile_px(p.x,p.y)==T_OUTSIDE and self._inside:
            all_alive = any(e.alive for e in self.enemies_f1) or any(e.alive for e in self.enemies_f2)
            if all_alive:
                self._reason="AGENT RETREATED — ARMED EXTREMISTS STILL INSIDE"
                self.state=self.S_OVER;return

        # Stair transition
        if self._stair_cd>0: self._stair_cd-=1
        if self._stair_cd==0 and self.lvl.tile_px(p.x,p.y)==T_STAIR:
            self._stair_cd=60   # 1 second cooldown before can use again
            if self._floor==1:
                # Go upstairs
                self._floor=2
                self.lvl.set_floor(2)
                self.cam=Camera(self.lvl.pw(),self.lvl.ph())
                p.x=float(self.lvl.floor2.stair_px)
                p.y=float(self.lvl.floor2.stair_py)
                self.bullets=[]; self.grenades=[]
                self.sfs.append(SF(p.x,p.y-30,"▲ 2ND FLOOR"))
                # ② 2-second shoot delay — enemies haven't seen you yet
                for e in self.enemies_f2:
                    e.stimer = 120   # 2 seconds at 60fps
                    e.alert_t = 0
                    e.state = "patrol"
            else:
                # Go downstairs
                self._floor=1
                self.lvl.set_floor(1)
                self.cam=Camera(self.lvl.pw(),self.lvl.ph())
                p.x=float(self.lvl.floor1.stair_px)
                p.y=float(self.lvl.floor1.stair_py)
                self.bullets=[]; self.grenades=[]
                self.sfs.append(SF(p.x,p.y-30,"▼ 1ST FLOOR"))

        # Timer — track seconds spent inside
        if self._level_start_time is not None:
            self._elapsed_secs=(pygame.time.get_ticks()-self._level_start_time)//1000
            if self._elapsed_secs>=BACKUP_TIME:
                self._backup_ready=True

        # ③ squad alert
        alerted=set();nb=[]
        for e in self.enemies:e.update(p.x,p.y,self.lvl,nb,alerted)
        for e in self.enemies:
            if e.alive and e.gid in alerted and e.state!="chase":e.wake()
        # Backup agents AI
        for ba in self._backup_agents:
            ba.update(self.enemies,self.lvl,nb)
        self.bullets+=nb

        # Melee
        for e in self.enemies:
            if e.alive and pdist(p.x,p.y,e.x,e.y)<P_RADIUS+e.radius and e.state=="chase":
                p.damage();self.parts+=blood_burst(p.x,p.y,8)

        # Bullet collisions
        for b in self.bullets:
            b.update(self.lvl)
            if not b.alive:continue
            if b.friendly:
                for e in self.enemies:
                    if not e.alive:continue
                    if pdist(b.x,b.y,e.x,e.y)<B_RADIUS+e.radius:
                        b.alive=False;killed=e.hit()
                        self.parts+=blood_burst(e.x,e.y,14);self.decals.splat(e.x,e.y,0.7)
                        if killed:
                            self.parts+=gore(e.x,e.y,14)+smoke(e.x,e.y,5)
                            self.decals.splat(e.x,e.y,1.5)
                            p.score+=e.score*self.lvl_num;p.kills+=1
                            self.sfs.append(SF(e.x,e.y,f"+{e.score*self.lvl_num}"))
                        break
            else:
                if pdist(b.x,b.y,p.x,p.y)<B_RADIUS+P_RADIUS:
                    b.alive=False;p.damage()
                    self.parts+=blood_burst(p.x,p.y,14);self.decals.splat(p.x,p.y,0.6)
                # Enemy bullets also hit backup agents
                for ba in self._backup_agents:
                    if ba.alive and pdist(b.x,b.y,ba.x,ba.y)<B_RADIUS+ba.radius:
                        b.alive=False;ba.take_damage()
                        self.parts+=blood_burst(ba.x,ba.y,8)
                        break
        self.bullets=[b for b in self.bullets if b.alive]

        # Grenades
        for g in self.grenades:
            g.update(self.lvl)
            if g.exploded:
                self.parts+=sparks(g.x,g.y,20)+smoke(g.x,g.y,18)+debris(g.x,g.y,16)
                self.decals.splat(g.x,g.y,2.0)
                self.cam.x+=random.uniform(-8,8);self.cam.y+=random.uniform(-8,8)
                for e in self.enemies:
                    if not e.alive:continue
                    d=pdist(g.x,g.y,e.x,e.y)
                    if d<BLAST_R:
                        dmg=max(1,int(GREN_DMG*(1-d/BLAST_R)))
                        e.hp-=dmg
                        if e.hp<=0:
                            e.alive=False;self.parts+=gore(e.x,e.y,18);self.decals.splat(e.x,e.y,1.5)
                            p.score+=e.score*self.lvl_num;p.kills+=1
                            self.sfs.append(SF(e.x,e.y,f"BOOM +{e.score*self.lvl_num}"))
                        else:self.parts+=blood_burst(e.x,e.y,8)
                if pdist(g.x,g.y,p.x,p.y)<BLAST_R*0.6:p.damage();self.parts+=blood_burst(p.x,p.y,8)
        self.grenades=[g for g in self.grenades if g.alive and not g.exploded]

        for pt in self.parts:pt.update()
        self.parts=[pt for pt in self.parts if pt.life>0]
        for sf in self.sfs:sf.update()
        self.sfs=[sf for sf in self.sfs if sf.life>0]

        if not any(e.alive for e in self.enemies_f1) and not any(e.alive for e in self.enemies_f2):
            self.state=self.S_CLEAR
        if not p.alive:self._reason="AGENT DOWN";self.state=self.S_OVER

    def draw(self):
        surf=self.surf
        if self.state==self.S_TITLE:
            draw_title(surf,self.fb,self.fm,self.fs,self.frame)
        else:
            cx,cy=self.cam.x,self.cam.y
            self.lvl.draw(surf,cx,cy)
            self.decals.draw(surf,cx,cy)
            for pt in self.parts:pt.draw(surf,cx,cy)
            for g in self.grenades:g.draw(surf,cx,cy,self.frame)
            for b in self.bullets:b.draw(surf,cx,cy)
            for e in self.enemies:e.draw(surf,cx,cy,self.frame)
            for ba in self._backup_agents:ba.draw(surf,cx,cy,self.frame)
            live=[e for e in self.enemies if e.alive]
            live_total=len([e for e in self.enemies_f1 if e.alive])+len([e for e in self.enemies_f2 if e.alive])
            if live and self.state==self.S_PLAYING:
                tgt=min(live,key=lambda e:pdist(e.x,e.y,self.player.x,self.player.y))
                sx2,sy2=int(tgt.x-cx),int(tgt.y-cy)
                rr=tgt.radius+10+int(math.sin(self.frame*0.2)*3);bl=9
                for dx2,dy2 in[(-1,-1),(1,-1),(-1,1),(1,1)]:
                    ox2,oy2=sx2+dx2*rr,sy2+dy2*rr
                    pygame.draw.line(surf,RED,(ox2,oy2),(ox2+dx2*bl,oy2),2)
                    pygame.draw.line(surf,RED,(ox2,oy2),(ox2,oy2+dy2*bl),2)
            self.player.draw(surf,cx,cy,self.frame)
            for sf in self.sfs:sf.draw(surf,cx,cy,self.fxs)
            # Grenade preview
            keys=pygame.key.get_pressed()
            if keys[pygame.K_g] and self.player.gcd==0:
                ax=int(self.player.x+math.cos(self.player.angle)*120-cx)
                ay=int(self.player.y+math.sin(self.player.angle)*120-cy)
                pygame.draw.circle(surf,(255,200,50),(ax,ay),BLAST_R,1)
            # ① Door breach prompt
            if self.state==self.S_APPROACH and self._near and(self.frame//18)%2==0:
                bt=self.fm.render("[ ENTER ] BREACH",True,YELLOW)
                surf.blit(bt,bt.get_rect(center=(GAME_W//2,GAME_H//2+60)))
            # ② Retreat warning
            if self.state==self.S_PLAYING and self._inside:
                if self.lvl.tile_px(self.player.x,self.player.y)==T_OUTSIDE:
                    wt=self.fm.render("⚠ RETREAT = FAIL!",True,RED)
                    surf.blit(wt,wt.get_rect(center=(GAME_W//2,GAME_H//2-70)))
            # Mobile BACKUP button (shown when ready)
            if self.state==self.S_PLAYING and self._backup_ready and not self._backup_used:
                bb=pygame.Rect(GAME_W//2-55,GAME_H-130,110,38)
                if (pygame.time.get_ticks()//400)%2==0:
                    pygame.draw.rect(surf,BACKUP_COL,bb,border_radius=8)
                    pygame.draw.rect(surf,CYAN,bb,2,border_radius=8)
                    tb=self.fs.render("[ B ] BACKUP",True,WHITE)
                    surf.blit(tb,tb.get_rect(center=bb.center))
            # Floor indicator (inside)
            if self._inside:
                fi=self.fs.render(f"{'▲ 2F' if self._floor==2 else '1F'} — STAIRS {'▲' if self._floor==1 else '▼'}",True,(160,130,90))
                surf.blit(fi,(8,62))
            draw_hud(surf,self.player,self.lvl_num,live_total,self.fs,self.fm,self._inside,
                     self._elapsed_secs,self._backup_ready,self._backup_used)
            self.ctrl.draw(surf)
            if self.state==self.S_OVER:
                draw_gameover(surf,self._reason,self.player,self.lvl_num,self.fb,self.fm,self.fs,self.frame)
            elif self.state==self.S_CLEAR:
                draw_clear(surf,self.lvl_num,self.fb,self.fm,self.frame)

        scaled=pygame.transform.scale(surf,(int(GAME_W*self.scale),int(GAME_H*self.scale)))
        self.screen.fill(BLACK);self.screen.blit(scaled,(self.ox,self.oy))
        pygame.display.flip()

    def run(self):
        while True:
            self.handle();self.update();self.draw();self.clock.tick(FPS)


# ═══════════════════════════════════════════════════════════════════
# ENTRY
# ═══════════════════════════════════════════════════════════════════
def main():
    pygame.init()
    info=pygame.display.Info()
    sw=max(info.current_w if info.current_w>0 else GAME_W,GAME_W)
    sh=max(info.current_h if info.current_h>0 else GAME_H,GAME_H)
    try:screen=pygame.display.set_mode((sw,sh),pygame.FULLSCREEN)
    except:screen=pygame.display.set_mode((sw,sh))
    pygame.display.set_caption(TITLE)
    scale=min(sw/GAME_W,sh/GAME_H)
    sW,sH=int(GAME_W*scale),int(GAME_H*scale)
    ox,oy=(sw-sW)//2,(sh-sH)//2
    surf=pygame.Surface((GAME_W,GAME_H))
    Game(screen,surf,scale,ox,oy).run()

if __name__=="__main__":
    main()
