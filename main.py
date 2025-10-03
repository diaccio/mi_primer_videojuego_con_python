import pygame
import pygame
import random
import sys
import math

# ============================================================
# CONFIGURACIÓN
# ============================================================
ANCHO, ALTO = 1000, 600
FPS = 60

WORLD_WIDTH = 4800
SEG_W = 220                 # ancho de cada segmento de suelo
MIN_SUELO_Y = 420
MAX_SUELO_Y = 520

COLOR_FONDO = (18, 20, 28)
COLOR_CIELO_1 = (22, 24, 34)
COLOR_CIELO_2 = (26, 28, 40)
COLOR_SUELO = (70, 74, 88)
COLOR_SUELO_BORDE = (120, 124, 140)
COLOR_SEGURO = (70, 180, 100)
COLOR_SEGURO_BORDE = (190, 230, 200)
COLOR_JUGADOR = (220, 210, 90)
COLOR_JUGADOR_BORDE = (255, 255, 240)
COLOR_ENEMIGO = (210, 80, 90)
COLOR_ENEMIGO_BORDE = (255, 160, 170)
COLOR_VIENTO = (120, 200, 255, 70)  # alpha
COLOR_CAJA = (240, 200, 70)
COLOR_HUD = (230, 230, 230)
COLOR_PANEL = (36, 38, 50)
COLOR_PANEL_BORDE = (170, 170, 180)

# Físicas del dirigible
GRAVEDAD = 600.0          # px/s^2
LIFT_POWER = 900.0        # aceleración hacia arriba al sostener ESPACIO
GAS_CONSUMO = 22.0        # gas por segundo al usar sustentación
VENTEO_POWER = 500.0      # aceleración hacia abajo con CTRL
EMPuje_LATERAL = 420.0    # aceleración lateral
VEL_X_MAX = 260.0
VEL_Y_MAX = 360.0
DRAG_AIRE = 0.9           # amortiguación

# Vientos
CANT_VIENTOS = 18
VIENTO_SPEED_MIN, VIENTO_SPEED_MAX = 60, 120      # más lento que el jugador
VIENTO_FORCE_MIN, VIENTO_FORCE_MAX = 180, 300     # fuerza al empujar

# Cajas de recursos (chatarra)
CANT_CAJAS = 26

# Enemigos suelo
ENEMY_SPEED_MIN, ENEMY_SPEED_MAX = 80, 140
ENEMY_SIZE = (44, 18)

# Zonas seguras
SAFE_EACH_N = 4           # promedio: una zona segura cada N segmentos
COSTO_BALIZA = 3          # chatarra necesaria para crear nueva zona segura

pygame.init()
pantalla = pygame.display.set_mode((ANCHO, ALTO))
pygame.display.set_caption("Dirigible: Supervivencia & Plataformas (rectángulos)")
reloj = pygame.time.Clock()
fuente = pygame.font.SysFont("consolas", 22, bold=True)
fuente_titulo = pygame.font.SysFont("consolas", 40, bold=True)

# ============================================================
# UTILIDADES
# ============================================================
def texto(s, f, color):
    return f.render(s, True, color)

def clamp(v, a, b):
    return max(a, min(b, v))

# ============================================================
# MUNDO PROCEDURAL
# ============================================================
class Segmento:
    def __init__(self, x, y, w, h, seguro=False):
        self.rect = pygame.Rect(x, y, w, h)
        self.seguro = seguro

class Enemigo:
    def __init__(self, x, y_top, w, h, x_min, x_max, speed):
        self.rect = pygame.Rect(x, y_top - h, w, h)
        self.x_min = x_min
        self.x_max = x_max
        self.speed = speed
        self.dir = 1

    def update(self, dt):
        self.rect.x += int(self.dir * self.speed * dt)
        if self.rect.right > self.x_max:
            self.rect.right = self.x_max
            self.dir *= -1
        elif self.rect.left < self.x_min:
            self.rect.left = self.x_min
            self.dir *= -1

class Viento:
    def __init__(self, x, y, w, h, dirx, speed, force):
        self.rect = pygame.Rect(x, y, w, h)
        self.dirx = dirx  # -1 izquierda, 1 derecha
        self.speed = speed
        self.force = force

    def update(self, dt):
        self.rect.x += int(self.dirx * self.speed * dt)
        if self.rect.left < 0 or self.rect.right > WORLD_WIDTH:
            self.dirx *= -1
            self.rect.clamp_ip(pygame.Rect(0, 0, WORLD_WIDTH, ALTO - 80))

class Caja:
    def __init__(self, x, y, size=20):
        self.rect = pygame.Rect(x, y, size, size)

# Listas del mundo
segmentos = []
enemigos = []
vientos = []
cajas = []

def generar_mundo():
    global segmentos, enemigos, vientos, cajas
    random.seed()  # semilla aleatoria

    segmentos = []
    enemigos = []
    vientos = []
    cajas = []

    # --- Suelo por segmentos (random walk suave) ---
    y = random.randint(MIN_SUELO_Y, MAX_SUELO_Y)
    segs = WORLD_WIDTH // SEG_W
    for i in range(segs):
        # variación suave
        delta = random.randint(-30, 30)
        y = clamp(y + delta, MIN_SUELO_Y, MAX_SUELO_Y)

        x = i * SEG_W
        h = ALTO - y
        seguro = (i == 0) or (random.random() < 1.0 / SAFE_EACH_N)
        seg = Segmento(x, y, SEG_W, h, seguro)
        segmentos.append(seg)

    # --- Enemigos suelo (solo en segmentos NO seguros) ---
    for seg in segmentos:
        if not seg.seguro and seg.rect.height > 0:
            # uno o ninguno por segmento
            if random.random() < 0.75:
                x_min = seg.rect.x + 10
                x_max = seg.rect.right - 10
                w, h = ENEMY_SIZE
                x = random.randint(x_min, max(x_min, x_max - w))
                speed = random.randint(ENEMY_SPEED_MIN, ENEMY_SPEED_MAX)
                enemigos.append(Enemigo(x, seg.rect.y, w, h, x_min, x_max - w, speed))

    # --- Vientos (rectángulos en el aire) ---
    for _ in range(CANT_VIENTOS):
        w = random.randint(160, 260)
        h = random.randint(70, 110)
        # Altura máxima del viento depende del suelo local: elegimos x y luego y
        x = random.randint(0, WORLD_WIDTH - w)
        # encontrar suelo local
        suelo_y = suelo_y_en_x(x + w // 2)
        y_max = max(80, suelo_y - 220)
        y = random.randint(60, y_max)
        dirx = random.choice([-1, 1])
        speed = random.randint(VIENTO_SPEED_MIN, VIENTO_SPEED_MAX)
        force = random.randint(VIENTO_FORCE_MIN, VIENTO_FORCE_MAX)
        vientos.append(Viento(x, y, w, h, dirx, speed, force))

    # --- Cajas de chatarra (recursos) ---
    for _ in range(CANT_CAJAS):
        w = 22
        x = random.randint(0, WORLD_WIDTH - w)
        suelo_local = suelo_y_en_x(x)
        y = random.randint(120, max(130, suelo_local - 160))
        cajas.append(Caja(x, y, 18))

def suelo_y_en_x(wx):
    """Devuelve la Y superior del suelo bajo la coordenada mundial wx."""
    idx = int(clamp(wx, 0, WORLD_WIDTH - 1)) // SEG_W
    idx = min(idx, len(segmentos) - 1)
    return segmentos[idx].rect.y

def segmento_en_x(wx):
    idx = int(clamp(wx, 0, WORLD_WIDTH - 1)) // SEG_W
    idx = min(idx, len(segmentos) - 1)
    return segmentos[idx]

# ============================================================
# JUGADOR (DIRIGIBLE)
# ============================================================
class Jugador:
    def __init__(self):
        self.rect = pygame.Rect(80, MIN_SUELO_Y - 160, 60, 28)
        self.vx = 0.0
        self.vy = 0.0
        self.hp = 100
        self.gas = 100.0
        self.scrap = 0
        self.vivo = True
        self.aterrizado = False
        self.seg_aterrizado = None
        self.tiempo = 0.0  # tiempo de supervivencia

    def update(self, dt, keys):
        if not self.vivo:
            return

        self.tiempo += dt

        # Si está en tierra segura y con menú abierto, la física se pausa.
        if self.aterrizado:
            return

        # Entrada
        ax = 0.0
        ay = GRAVEDAD

        if keys[pygame.K_a] or keys[pygame.K_LEFT]:
            ax -= EMPuje_LATERAL
        if keys[pygame.K_d] or keys[pygame.K_RIGHT]:
            ax += EMPuje_LATERAL

        # Sustentación tipo dirigible
        if (keys[pygame.K_SPACE] or keys[pygame.K_w] or keys[pygame.K_UP]) and self.gas > 0:
            ay -= LIFT_POWER
            self.gas = max(0.0, self.gas - GAS_CONSUMO * dt)

        # Ventear (descenso rápido)
        if keys[pygame.K_LCTRL] or keys[pygame.K_RCTRL]:
            ay += VENTEO_POWER

        # Aplicar vientos (si colisiona con alguno)
        for v in vientos:
            if self.rect.colliderect(v.rect):
                ax += v.dirx * v.force

        # Integración
        self.vx += ax * dt
        self.vy += ay * dt

        # Drag suave
        self.vx *= DRAG_AIRE
        self.vy *= DRAG_AIRE

        # Limitar velocidades
        self.vx = clamp(self.vx, -VEL_X_MAX, VEL_X_MAX)
        self.vy = clamp(self.vy, -VEL_Y_MAX, VEL_Y_MAX)

        # Movimiento
        self.rect.x += int(self.vx * dt)
        self.rect.y += int(self.vy * dt)

        # Limites del mundo
        if self.rect.left < 0:
            self.rect.left = 0
            self.vx = 0
        if self.rect.right > WORLD_WIDTH:
            self.rect.right = WORLD_WIDTH
            self.vx = 0
        if self.rect.top < 0:
            self.rect.top = 0
            self.vy = 0

        # Colisión con suelo (aterrizaje)
        seg = segmento_en_x(self.rect.centerx)
        suelo_y = seg.rect.y
        if self.rect.bottom >= suelo_y:
            # Permitir "posarse" si viene descendiendo
            if self.vy >= -60:
                self.rect.bottom = suelo_y
                self.vx = 0
                self.vy = 0
                # si el segmento no es seguro, daño por estar cerca de enemigos
                if not seg.seguro:
                    self.hp -= 25 * dt  # daño por aterrizar en zona no segura
                # No se marca automáticamente aterrizado. Se aterriza con tecla E.
            else:
                # golpazo
                self.rect.bottom = suelo_y
                self.vx *= 0.4
                self.vy = 0
                self.hp -= 10  # daño por impacto

        # Daño por enemigos del suelo si vuelas demasiado bajo sobre zona NO segura
        if not seg.seguro:
            altura_suelo = self.rect.bottom - suelo_y
            if 0 <= altura_suelo <= 32:
                # "hostigamiento" de enemigos
                self.hp -= 12 * dt

        # Daño por colisión con enemigos patrullando
        for e in enemigos:
            if self.rect.colliderect(e.rect):
                self.hp -= 40 * dt

        # Recoger cajas
        for c in cajas[:]:
            if self.rect.colliderect(c.rect):
                self.scrap += 1
                cajas.remove(c)

        if self.hp <= 0:
            self.hp = 0
            self.vivo = False

    def intentar_aterrizar(self):
        """Aterrizar si está tocando suelo; abrir menú si es seguro o construir baliza."""
        seg = segmento_en_x(self.rect.centerx)
        if self.rect.bottom == seg.rect.y:  # está apoyado
            self.aterrizado = True
            self.seg_aterrizado = seg

    def despegar(self):
        self.aterrizado = False
        self.seg_aterrizado = None
        # impulso suave inicial
        self.vy = -60

    def reparar(self):
        if self.seg_aterrizado and self.seg_aterrizado.seguro:
            self.hp = min(100, self.hp + 40)

    def repostar(self):
        if self.seg_aterrizado and self.seg_aterrizado.seguro:
            self.gas = min(100.0, self.gas + 45.0)

    def construir_baliza(self):
        seg = self.seg_aterrizado
        if seg and (self.scrap >= COSTO_BALIZA) and (not seg.seguro):
            seg.seguro = True
            self.scrap -= COSTO_BALIZA

# ============================================================
# ESTADOS
# ============================================================
MENU = "menu"
JUEGO = "juego"
GAME_OVER = "game_over"

estado = MENU
jugador = None
cam_x = 0

def reiniciar_partida():
    global jugador, cam_x
    generar_mundo()
    jugador = Jugador()
    # asegurar inicio en zona segura
    primer_seg = segmentos[0]
    jugador.rect.midbottom = (primer_seg.rect.x + 80, primer_seg.rect.y)
    cam_x = 0

# ============================================================
# RENDER
# ============================================================
def dibujar_fondo():
    # bandas del cielo con rectángulos
    pygame.draw.rect(pantalla, COLOR_CIELO_2, (0, 0, ANCHO, ALTO))
    pygame.draw.rect(pantalla, COLOR_CIELO_1, (0, 0, ANCHO, int(ALTO * 0.55)))

def mundo_a_pantalla(rx, ry):
    return rx - cam_x, ry

def dibujar_mundo():
    # Vientos (rectángulos translúcidos)
    overlay = pygame.Surface((ANCHO, ALTO), pygame.SRCALPHA)
    for v in vientos:
        x, y = mundo_a_pantalla(v.rect.x, v.rect.y)
        r = pygame.Rect(x, y, v.rect.w, v.rect.h)
        pygame.draw.rect(overlay, COLOR_VIENTO, r, border_radius=8)
    pantalla.blit(overlay, (0, 0))

    # Suelo + Zonas seguras
    for seg in segmentos:
        x, y = mundo_a_pantalla(seg.rect.x, seg.rect.y)
        r = pygame.Rect(x, y, seg.rect.w, seg.rect.h)
        color = COLOR_SEGURO if seg.seguro else COLOR_SUELO
        pygame.draw.rect(pantalla, color, r)
        pygame.draw.rect(pantalla, COLOR_SEGURO_BORDE if seg.seguro else COLOR_SUELO_BORDE, r, 1)
        # pad superior visible (línea gruesa rectangular)
        pad = pygame.Rect(r.x, r.y - 4, r.w, 4)
        pygame.draw.rect(pantalla, color, pad)

    # Enemigos suelo
    for e in enemigos:
        x, y = mundo_a_pantalla(e.rect.x, e.rect.y)
        rr = pygame.Rect(x, y, e.rect.w, e.rect.h)
        pygame.draw.rect(pantalla, COLOR_ENEMIGO, rr, border_radius=3)
        pygame.draw.rect(pantalla, COLOR_ENEMIGO_BORDE, rr, 1, border_radius=3)

    # Cajas de chatarra
    for c in cajas:
        x, y = mundo_a_pantalla(c.rect.x, c.rect.y)
        rr = pygame.Rect(x, y, c.rect.w, c.rect.h)
        pygame.draw.rect(pantalla, COLOR_CAJA, rr)

    # Jugador (dirigible rectangular con borde)
    x, y = mundo_a_pantalla(jugador.rect.x, jugador.rect.y)
    rr = pygame.Rect(x, y, jugador.rect.w, jugador.rect.h)
    # sombra simple (rectángulo)
    sombra = rr.copy()
    sombra.y += 4
    pygame.draw.rect(pantalla, (0, 0, 0, 40), sombra)
    pygame.draw.rect(pantalla, COLOR_JUGADOR, rr, border_radius=7)
    pygame.draw.rect(pantalla, COLOR_JUGADOR_BORDE, rr, 2, border_radius=7)

def dibujar_hud():
    barra = pygame.Rect(0, 0, ANCHO, 44)
    pygame.draw.rect(pantalla, COLOR_PANEL, barra)
    pygame.draw.rect(pantalla, COLOR_PANEL_BORDE, barra, 1)

    # barras rectangulares
    # HP
    hp_pct = jugador.hp / 100.0
    gas_pct = jugador.gas / 100.0
    w_bar = 220
    hp_rect_bg = pygame.Rect(14, 10, w_bar, 10)
    hp_rect_fg = pygame.Rect(14, 10, int(w_bar * hp_pct), 10)
    gas_rect_bg = pygame.Rect(14, 24, w_bar, 10)
    gas_rect_fg = pygame.Rect(14, 24, int(w_bar * gas_pct), 10)
    pygame.draw.rect(pantalla, (80, 40, 40), hp_rect_bg)
    pygame.draw.rect(pantalla, (200, 60, 60), hp_rect_fg)
    pygame.draw.rect(pantalla, (40, 60, 80), gas_rect_bg)
    pygame.draw.rect(pantalla, (80, 160, 220), gas_rect_fg)
    pantalla.blit(texto("HP", fuente, COLOR_HUD), (240, 6))
    pantalla.blit(texto("Gas", fuente, COLOR_HUD), (240, 20))

    # Scrap y Tiempo y Distancia
    dist = int(jugador.rect.centerx / 10)
    pantalla.blit(texto(f"Scrap: {jugador.scrap}", fuente, COLOR_HUD), (320, 6))
    pantalla.blit(texto(f"Dist: {dist}m", fuente, COLOR_HUD), (320, 24))
    pantalla.blit(texto(f"Tiempo: {int(jugador.tiempo)}s", fuente, COLOR_HUD), (450, 6))

    # Instrucciones cortas
    pantalla.blit(texto("ESPACIO: Sustentación  |  A/D: Lateral  |  E: Aterrizar", fuente, (200, 200, 210)), (620, 12))

def dibujar_menu():
    pantalla.fill(COLOR_FONDO)
    marco = pygame.Rect(80, 80, ANCHO - 160, ALTO - 160)
    pygame.draw.rect(pantalla, COLOR_PANEL, marco, border_radius=12)
    pygame.draw.rect(pantalla, COLOR_PANEL_BORDE, marco, 2, border_radius=12)

    t1 = texto("DIRIGIBLE: SUPERVIVENCIA / PLATAFORMAS", fuente_titulo, (240, 240, 240))
    pantalla.blit(t1, t1.get_rect(center=(ANCHO // 2, 150)))
    t2 = texto("Solo rectángulos • Mapa procedural • Áreas seguras • Vientos enemigos", fuente, (210, 210, 220))
    pantalla.blit(t2, t2.get_rect(center=(ANCHO // 2, 200)))

    boton = pygame.Rect(0, 0, 300, 70)
    boton.center = (ANCHO // 2, ALTO // 2)
    mouse = pygame.mouse.get_pos()
    hovering = boton.collidepoint(mouse)
    pygame.draw.rect(pantalla, (80, 120, 240) if hovering else (70, 100, 210), boton, border_radius=10)
    pygame.draw.rect(pantalla, (255, 255, 255), boton, 2, border_radius=10)
    pantalla.blit(texto("JUGAR  (ENTER)", fuente, (255, 255, 255)), texto("JUGAR  (ENTER)", fuente, (255, 255, 255)).get_rect(center=boton.center))

    instru = [
        "Objetivo: avanza, sobrevive a los vientos y crea nuevas áreas seguras.",
        "Aterriza SOLO en pads verdes para reparar y repostar.",
        "Construye una baliza (3 scrap) para convertir un segmento en área segura.",
        "Controles: A/D o Flechas, ESPACIO, CTRL, E, 1-4 en menú de aterrizaje, ESC.",
    ]
    y = ALTO - 140
    for s in instru:
        r = texto(s, fuente, (210, 210, 220))
        pantalla.blit(r, (100, y))
        y += 24

    return boton, hovering

def dibujar_overlay_aterrizaje():
    # capa oscura
    ov = pygame.Surface((ANCHO, ALTO), pygame.SRCALPHA)
    ov.fill((0, 0, 0, 140))
    pantalla.blit(ov, (0, 0))

    caja = pygame.Rect(0, 0, 560, 260)
    caja.center = (ANCHO // 2, ALTO // 2)
    pygame.draw.rect(pantalla, COLOR_PANEL, caja, border_radius=12)
    pygame.draw.rect(pantalla, COLOR_PANEL_BORDE, caja, 2, border_radius=12)

    seg = jugador.seg_aterrizado
    titulo = "ÁREA SEGURA" if (seg and seg.seguro) else "ATERRIZADO (NO SEGURO)"
    pantalla.blit(texto(titulo, fuente_titulo, (240, 240, 240)), texto(titulo, fuente_titulo, (240, 240, 240)).get_rect(center=(caja.centerx, caja.top + 40)))

    # Opciones
    ops = []
    if seg and seg.seguro:
        ops.append(("1 - Reparar (+40 HP)", lambda: jugador.reparar()))
        ops.append(("2 - Repostar (+45 Gas)", lambda: jugador.repostar()))
        ops.append((f"3 - Construir baliza aquí ({COSTO_BALIZA} scrap)", lambda: jugador.construir_baliza()))
    else:
        ops.append((f"3 - Construir baliza (convierte este segmento en seguro) [{COSTO_BALIZA} scrap]", lambda: jugador.construir_baliza()))
    ops.append(("4 - Despegar", lambda: jugador.despegar()))

    y = caja.top + 100
    x = caja.left + 30
    for txt, _ in ops:
        panel = pygame.Rect(x - 10, y - 4, caja.w - 60, 30)
        pygame.draw.rect(pantalla, (44, 46, 58), panel, border_radius=8)
        pygame.draw.rect(pantalla, COLOR_PANEL_BORDE, panel, 1, border_radius=8)
        pantalla.blit(texto(txt, fuente, (230, 230, 240)), (x, y))
        y += 46

    # Recursos
    inf = f"HP: {int(jugador.hp)}   Gas: {int(jugador.gas)}   Scrap: {jugador.scrap}"
    pantalla.blit(texto(inf, fuente, (210, 210, 220)), (caja.left + 30, caja.bottom - 44))

def dibujar_game_over():
    ov = pygame.Surface((ANCHO, ALTO), pygame.SRCALPHA)
    ov.fill((0, 0, 0, 170))
    pantalla.blit(ov, (0, 0))

    caja = pygame.Rect(0, 0, 520, 240)
    caja.center = (ANCHO // 2, ALTO // 2)
    pygame.draw.rect(pantalla, COLOR_PANEL, caja, border_radius=14)
    pygame.draw.rect(pantalla, COLOR_PANEL_BORDE, caja, 2, border_radius=14)

    t = texto("GAME OVER", fuente_titulo, (255, 240, 240))
    pantalla.blit(t, t.get_rect(center=(caja.centerx, caja.top + 60)))
    dist = int(jugador.rect.centerx / 10)
    stats = texto(f"Tiempo: {int(jugador.tiempo)}s   Distancia: {dist}m   Scrap: {jugador.scrap}", fuente, (230, 230, 240))
    pantalla.blit(stats, stats.get_rect(center=(caja.centerx, caja.top + 110)))
    pantalla.blit(texto("Pulsa R para reiniciar  |  ESC para menú", fuente, (220, 220, 230)),
                  texto("Pulsa R para reiniciar  |  ESC para menú", fuente, (220, 220, 230)).get_rect(center=(caja.centerx, caja.bottom - 50)))

# ============================================================
# BUCLE PRINCIPAL
# ============================================================
reiniciar_partida()

while True:
    dt = reloj.tick(FPS) / 1000.0

    # Eventos
    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            pygame.quit()
            sys.exit()

        if estado == MENU:
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_RETURN:
                    reiniciar_partida()
                    estado = JUEGO
                elif event.key == pygame.K_ESCAPE:
                    pygame.quit(); sys.exit()
            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                boton, hovering = dibujar_menu()
                if hovering:
                    reiniciar_partida()
                    estado = JUEGO

        elif estado == JUEGO:
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    estado = MENU
                if jugador.vivo and event.key == pygame.K_e:
                    # alternar aterrizaje/despegue
                    if not jugador.aterrizado:
                        jugador.intentar_aterrizar()
                    else:
                        jugador.despegar()
                if not jugador.vivo:
                    if event.key == pygame.K_r:
                        reiniciar_partida()

            # Acciones de menú de aterrizaje
            if jugador.aterrizado:
                if event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_1:
                        jugador.reparar()
                    elif event.key == pygame.K_2:
                        jugador.repostar()
                    elif event.key == pygame.K_3:
                        jugador.construir_baliza()
                    elif event.key == pygame.K_4:
                        jugador.despegar()

    # LÓGICA
    if estado == MENU:
        dibujar_menu()
        pygame.display.flip()
        continue

    if estado == JUEGO:
        keys = pygame.key.get_pressed()

        # Actualizar entidades del mundo (si el jugador está vivo)
        if jugador.vivo:
            jugador.update(dt, keys)
            for e in enemigos:
                e.update(dt)
            for v in vientos:
                v.update(dt)

        # Cámara
        cam_x = clamp(jugador.rect.centerx - ANCHO // 2, 0, WORLD_WIDTH - ANCHO)

        # RENDER
        dibujar_fondo()
        dibujar_mundo()
        dibujar_hud()

        # Overlays
        if jugador.aterrizado:
            dibujar_overlay_aterrizaje()

        if not jugador.vivo:
            dibujar_game_over()

        pygame.display.flip()