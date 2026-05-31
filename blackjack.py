import pygame
import os
import sys
import random
import math
import json
from typing import Tuple

def resource_path(relative_path):
    try:
        base_path = sys._MEIPASS
    except AttributeError:
        base_path = os.path.abspath(".")
    return os.path.join(base_path, relative_path)

settings_path = resource_path("settings.json")

def load_settings():
    default = {"animations_enabled": True, "starting_chips": 500}
    if not os.path.exists(settings_path):
        return default
    try:
        with open(settings_path, "r") as f:
            data = json.load(f)
            if "starting_chips" not in data:
                data["starting_chips"] = 500
            return data
    except Exception:
        return default

# Globals for settings will be defined after load
settings = load_settings()
animations_enabled = settings.get("animations_enabled", True)
starting_chips = settings.get("starting_chips", 500)

def save_settings():
    try:
        with open(settings_path, "w") as f:
            json.dump({"animations_enabled": animations_enabled, "starting_chips": starting_chips}, f)
    except Exception:
        pass

pygame.init()

WIDTH, HEIGHT = 1000, 600
SCREEN = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption("Blackjack")
CLOCK = pygame.time.Clock()
FPS = 60

# safe audio init (some systems fail)
try:
    pygame.mixer.init()
    try:
        pygame.mixer.music.load(resource_path("casino-164235.mp3"))
        pygame.mixer.music.set_volume(0.4)
        pygame.mixer.music.play(-1)
    except Exception:
        pass
except Exception:
    pass

music_enabled = True
music_volume = 0.4
slider_open = False
slider_dragging = False

WHITE = (255, 255, 255)
GREEN = (0, 128, 0)
BLACK = (0, 0, 0)
GREY = (200, 200, 200)
YELLOW = (255, 208, 64)
DARK_PANEL = (30, 20, 18)
GOLD = (176, 134, 48)
SOFT_GOLD = (220, 190, 100)

CARD_WIDTH, CARD_HEIGHT = 100, 150
CARD_SPACING = 40

player_chips = starting_chips
ai_chips = starting_chips

# Betting system setup
player_bet = 50
ai_bet = 0
MIN_BET, MAX_BET, BET_STEP = 50, 500, 50
base_bet = 25  # still used for results display if needed

def ease_in_out(t):
    return 0.5 - 0.5 * math.cos(math.pi * t)

def ease_out_quad(t):
    return 1 - (1 - t) * (1 - t)

def lerp(a, b, t):
    return a + (b - a) * t

def cubic_bezier(p0, p1, p2, p3, t):
    u = 1 - t
    x = u*u*u * p0[0] + 3*u*u*t * p1[0] + 3*u*t*t * p2[0] + t*t*t * p3[0]
    y = u*u*u * p0[1] + 3*u*u*t * p1[1] + 3*u*t*t * p2[1] + t*t*t * p3[1]
    return x, y

def vignette_surface(w, h):
    surf = pygame.Surface((w, h), pygame.SRCALPHA)
    cx, cy = w / 2, h / 2
    max_r = math.hypot(cx, cy)
    for y in range(h):
        dy = y - cy
        for x in range(w):
            d = math.hypot(x - cx, dy) / max_r
            a = int(160 * max(0, min(1, d**1.5)))
            surf.set_at((x, y), (0, 0, 0, a))
    return surf

TABLE_VIGNETTE = vignette_surface(WIDTH, HEIGHT)

def draw_table(show_chips=True):
    SCREEN.fill(GREEN)
    SCREEN.blit(TABLE_VIGNETTE, (0, 0))

    if show_chips:
        box_x = 30
        box_y = HEIGHT - 180
        box_w = 260
        box_h = 90

        chip_box = pygame.Surface((box_w, box_h), pygame.SRCALPHA)
        pygame.draw.rect(chip_box, (0, 0, 0, 160), (0, 0, box_w, box_h), border_radius=14)
        SCREEN.blit(chip_box, (box_x, box_y))

        pygame.draw.rect(SCREEN, SOFT_GOLD, (box_x, box_y, box_w, box_h), 2, border_radius=14)

        draw_text(f"Player Chips: {player_chips}", 26, WHITE, box_x + 12, box_y + 15)
        draw_text(f"AI Chips: {ai_chips}", 26, WHITE, box_x + 12, box_y + 45)

FONT_CACHE = {}
def get_font(size):
    if size not in FONT_CACHE:
        FONT_CACHE[size] = pygame.font.SysFont("segoe ui emoji", size)
    return FONT_CACHE[size]

def draw_text(text, size, color, x, y):
    font = get_font(size)
    render = font.render(text, True, color)
    SCREEN.blit(render, (x, y))

def draw_ai_thinking(ai_x, ai_y, tick_ms):
    dots = int((tick_ms / 200) % 4)
    msg = "AI is thinking" + "." * dots
    draw_text(msg, 28, WHITE, ai_x, ai_y)

def draw_soft_shadow(x, y, w, h, blur=10, alpha=90):
    rx = int(w * 0.5)
    ry = int(h * 0.18)
    sh = pygame.Surface((rx*2 + blur*2, ry*2 + blur*2), pygame.SRCALPHA)
    center = (rx + blur, ry + blur)
    for i in range(blur, -1, -1):
        a = int(alpha * (i / max(1, blur))**2)
        pygame.draw.ellipse(sh, (0, 0, 0, a), (center[0]-rx-i, center[1]-ry-i, (rx+i)*2, (ry+i)*2))
    SCREEN.blit(sh, (x - center[0] + w/2, y - center[1] + h*0.92))

def draw_button(text, x, y, w, h, color=GREY, radius=8, text_color=BLACK):
    rect = pygame.Rect(x, y, w, h)
    pygame.draw.rect(SCREEN, color, rect, border_radius=radius)
    pygame.draw.rect(SCREEN, GOLD, rect, 2, border_radius=radius)

    font = pygame.font.SysFont("segoe ui emoji", 25)
    txt_surf = font.render(text, True, text_color)
    txt_rect = txt_surf.get_rect(center=(x + w/2, y + h/2))
    SCREEN.blit(txt_surf, txt_rect)
    return rect

def draw_music_controls(style="casino"):
    global slider_open
    btn_w = 56
    btn_h = 40
    margin = 18
    btn_x = WIDTH - btn_w - margin
    btn_y = margin

    label = "⏸️" if music_enabled else "▶️"

    panel_w = 260 if slider_open else 112
    panel_h = btn_h + margin//2
    panel_x = btn_x - (panel_w - btn_w)
    panel_y = btn_y - margin//4
    panel_rect = pygame.Rect(panel_x, panel_y, panel_w, panel_h)
    panel_s = pygame.Surface((panel_w, panel_h), pygame.SRCALPHA)
    panel_s.fill((*DARK_PANEL, 220))
    SCREEN.blit(panel_s, (panel_x, panel_y))
    pygame.draw.rect(SCREEN, GOLD, panel_rect, 2, border_radius=0)

    mute_button = draw_button(label, btn_x - 5, btn_y, btn_w, btn_h, DARK_PANEL, radius=8, text_color=SOFT_GOLD)
    slider_button = draw_button("🔉", btn_x - 50, btn_y, 40, btn_h, DARK_PANEL, radius=8, text_color=SOFT_GOLD)

    if slider_open:
        slider_box = pygame.Rect(btn_x - 200, btn_y, 145, btn_h)
        s = pygame.Surface((slider_box.width, slider_box.height), pygame.SRCALPHA)
        s.fill((50, 40, 36, 230))
        SCREEN.blit(s, (slider_box.x, slider_box.y))
        pygame.draw.rect(SCREEN, GOLD, slider_box, 2, border_radius=8)

        fill_w = int(slider_box.width * music_volume)
        if fill_w > 0:
            filled = pygame.Rect(slider_box.x+4, slider_box.y+4, max(0, fill_w-8), slider_box.height-8)
            pygame.draw.rect(SCREEN, YELLOW, filled, border_radius=6)

        handle_x = slider_box.x + int(music_volume * (slider_box.width))
        handle_y = slider_box.y + slider_box.height // 2
        glow = pygame.Surface((32, 32), pygame.SRCALPHA)
        pygame.draw.circle(glow, (255, 230, 150, 80), (16, 16), 14)
        SCREEN.blit(glow, (handle_x - 16, handle_y - 16))
        pygame.draw.circle(SCREEN, SOFT_GOLD, (handle_x, handle_y), 8)
        pygame.draw.circle(SCREEN, GOLD, (handle_x, handle_y), 9, 2)

        handle_rect = pygame.Rect(handle_x - 10, handle_y - 10, 20, 20)
        return mute_button, slider_button, slider_box, handle_rect

    return mute_button, slider_button, None, None

def update_music_volume(val):
    global music_volume
    music_volume = max(0.0, min(1.0, val))
    try:
        if music_enabled:
            pygame.mixer.music.set_volume(music_volume)
        else:
            pygame.mixer.music.set_volume(0)
    except Exception:
        pass

def load_cards():
    cards = {}
    suit_folders = ["Suit Cards with Numbering", "Kings, Queens, Jacks, Aces"]
    for folder in suit_folders:
        folder_path = resource_path(folder)
        if not os.path.isdir(folder_path):
            continue
        for file in os.listdir(folder_path):
            if file.lower().endswith(".png"):
                card_name = file[:-4].strip()
                try:
                    img = pygame.image.load(os.path.join(folder_path, file)).convert_alpha()
                    cards[card_name] = pygame.transform.scale(img, (CARD_WIDTH, CARD_HEIGHT))
                except Exception:
                    pass
    try:
        card_back = pygame.image.load(resource_path("Card Back.png")).convert_alpha()
        card_back = pygame.transform.scale(card_back, (CARD_WIDTH, CARD_HEIGHT))
    except Exception:
        card_back = pygame.Surface((CARD_WIDTH, CARD_HEIGHT))
        card_back.fill((50, 50, 200))
    return cards, card_back

CARD_IMAGES, CARD_BACK = load_cards()

# Reverted parsing/value logic as requested: original behavior
def parse_card(card_name):
    name = card_name.strip()
    lower = name.lower()
    before = lower.split("(")[0].strip()
    inside = ""
    if "(" in lower and ")" in lower:
        inside = lower.split("(", 1)[1].split(")", 1)[0].strip()
    faces = {"jack", "queen", "king", "ace"}
    if before in faces:
        return before, inside
    if inside.isdigit():
        return int(inside), before
    return None, ""

def card_value(card_name):
    rank, _ = parse_card(card_name)
    if rank in {"jack", "queen", "king"}:
        return 10
    if rank == "ace":
        return 11
    if isinstance(rank, int):
        return rank
    return 0

class Hand:
    def __init__(self, x, y, name):
        self.cards = []
        self.x = x
        self.y = y
        self.name = name
        self.text_height = 30

    def add_card(self, card_name):
        self.cards.append(card_name)

    def get_value(self):
        value = sum(card_value(c) for c in self.cards)
        aces = sum(1 for c in self.cards if parse_card(c)[0] == "ace")
        while value > 21 and aces:
            value -= 10
            aces -= 1
        return value

    def draw(self, reveal_all=False, skip_indices=None):
        skip = set(skip_indices or [])
        show_value = (reveal_all or self.name != "Dealer")
        value_text = f": {self.get_value()}" if show_value else ""
        draw_text(f"{self.name}{value_text}", 30, WHITE, self.x, self.y)
        hand_y = self.y + self.text_height + 5
        for i, card in enumerate(self.cards):
            if i in skip:
                continue
            pos = (self.x + i * CARD_SPACING, hand_y)
            if self.name == "Dealer" and i == 1 and not reveal_all:
                SCREEN.blit(CARD_BACK, pos)
            else:
                img = CARD_IMAGES.get(card)
                if img:
                    SCREEN.blit(img, pos)
                else:
                    ph = pygame.Surface((CARD_WIDTH, CARD_HEIGHT))
                    ph.fill((240, 240, 240))
                    pygame.draw.rect(ph, (0,0,0), ph.get_rect(), 2)
                    SCREEN.blit(ph, pos)

class DeckVisual:
    def __init__(self, x, y, card_list):
        self.cards = card_list.copy()
        self.x = x
        self.y = y
        self.max_show = 12
        self.angles = []
        self.offsets = []
        self.generate_deck_offsets()

    def generate_deck_offsets(self):
        rng = random.Random(42)
        n = self.max_show
        self.angles = [rng.uniform(-8, 8) for _ in range(n)]
        self.offsets = [i * rng.uniform(0.8, 1.5) for i in range(n)]

    def draw_deck(self):
        shown = min(self.max_show, len(self.cards))
        for i in range(shown):
            offset = self.offsets[i]
            angle = self.angles[i]
            scale_factor = 1 - (shown - i - 1) * 0.02
            img = pygame.transform.smoothscale(CARD_BACK, (int(CARD_WIDTH*scale_factor), int(CARD_HEIGHT*scale_factor)))
            img = pygame.transform.rotate(img, angle)
            draw_soft_shadow(self.x + offset, self.y + offset, CARD_WIDTH*scale_factor, CARD_HEIGHT*scale_factor, blur=12, alpha=70)
            SCREEN.blit(img, (self.x + offset, self.y + offset))

def draw_dim_background(alpha):
    overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
    overlay.fill((0, 0, 0, alpha))
    SCREEN.blit(overlay, (0, 0))

def draw_halo(cx, cy, radius, max_alpha=140):
    r = int(radius)
    halo = pygame.Surface((r*2, r*2), pygame.SRCALPHA)
    for rr in range(r, 0, -4):
        a = int(max_alpha * (rr/r)**2)
        pygame.draw.circle(halo, (255,255,255,a//8), (r,r), rr)
    SCREEN.blit(halo, (cx-r, cy-r))

def shine_sweep(rect, t):
    prev_clip = SCREEN.get_clip()
    SCREEN.set_clip(rect)
    stripe_w = int(rect.width * 0.22)
    x = rect.left + int((rect.width + stripe_w) * t) - stripe_w
    stripe = pygame.Surface((stripe_w, rect.height), pygame.SRCALPHA)
    for yy in range(rect.height):
        falloff = 1 - abs((yy+0.5)-rect.height/2)/(rect.height/2)
        a = int(100 * max(0, falloff)**1.2)
        pygame.draw.line(stripe, (255,255,255,a), (0,yy), (stripe_w,yy))
    SCREEN.blit(stripe, (x, rect.top))
    SCREEN.set_clip(prev_clip)

def flip_card_animation(hand, index, back_img, front_img):
    if not animations_enabled:
        return
    hand_y = hand.y + hand.text_height + 5
    x = hand.x + index * CARD_SPACING
    steps = 20
    for step in range(steps + 1):
        t = step / steps
        tt = ease_in_out(t)
        current_img = back_img if t < 0.5 else front_img
        width_factor = 1.0 - 2.0 * abs(tt - 0.5)
        cur_w = max(2, int(CARD_WIDTH * width_factor))
        persp_h = int(CARD_HEIGHT * (0.94 + 0.06 * math.sin(tt * math.pi)))
        tilt = math.sin(tt * math.pi) * 3.5
        draw_table()
        deck_vis.draw_deck()
        draw_all_hands(dealer_revealed, skip_map={hand: {index}})
        draw_soft_shadow(x, hand_y, CARD_WIDTH, CARD_HEIGHT)
        temp_img = pygame.transform.smoothscale(current_img, (cur_w, persp_h))
        temp_img = pygame.transform.rotate(temp_img, tilt)
        y_offset = -6 * math.sin(tt * math.pi)
        SCREEN.blit(temp_img, (x + (CARD_WIDTH - cur_w) / 2, hand_y + (CARD_HEIGHT - persp_h) / 2 + y_offset))
        pygame.display.update()
        CLOCK.tick(FPS)

def reveal_hidden_card_animation(hand, index, back_img, front_img):
    global dealer_revealed
    if not animations_enabled:
        dealer_revealed = True
        return
    hand_y = hand.y + hand.text_height + 5
    x = hand.x + index * CARD_SPACING
    cx = x + CARD_WIDTH // 2
    cy = hand_y + CARD_HEIGHT // 2
    pre_focus_frames = 32
    flip_frames = 40
    halo_radius = 160
    max_halo_alpha = 220
    max_dim_alpha = 120
    for frame in range(pre_focus_frames):
        t = frame / pre_focus_frames
        dim_alpha = int(max_dim_alpha * ease_out_quad(t))
        halo_alpha = int(max_halo_alpha * ease_out_quad(t))
        draw_table()
        deck_vis.draw_deck()
        draw_all_hands(False, skip_map={hand: {index}})
        draw_dim_background(dim_alpha)
        draw_halo(cx, cy, halo_radius, max_alpha=halo_alpha)
        draw_soft_shadow(x, hand_y, CARD_WIDTH, CARD_HEIGHT)
        SCREEN.blit(back_img, (x, hand_y))
        pygame.display.update()
        CLOCK.tick(FPS)
    for frame in range(flip_frames + 1):
        t = frame / flip_frames
        if t < 0.5:
            width_factor = 1.0 - 2.0 * t
            current_img = back_img
        else:
            width_factor = 2.0 * (t - 0.5)
            current_img = front_img
        width_factor = max(0.05, width_factor)
        height_factor = 1.0 - 0.05 * math.sin(t * math.pi)
        cur_w = int(CARD_WIDTH * width_factor)
        cur_h = int(CARD_HEIGHT * height_factor)
        x_pos = x + (CARD_WIDTH - cur_w) / 2
        y_pos = hand_y + (CARD_HEIGHT - cur_h) / 2
        draw_table()
        deck_vis.draw_deck()
        draw_all_hands(False, skip_map={hand: {index}})
        draw_dim_background(max_dim_alpha)
        draw_halo(cx, cy, halo_radius, max_alpha=max_halo_alpha)
        draw_soft_shadow(x_pos, y_pos, CARD_WIDTH, CARD_HEIGHT)
        temp_img = pygame.transform.smoothscale(current_img, (cur_w, cur_h))
        SCREEN.blit(temp_img, (x_pos, y_pos))
        pygame.display.update()
        CLOCK.tick(FPS)
    dealer_revealed = True

def ensure_deck_has(n=1):
    global deck, deck_vis
    if len(deck) < n:
        deck_list = list(CARD_IMAGES.keys())
        random.shuffle(deck_list)
        deck = deck_list
        deck_vis = DeckVisual(WIDTH - 150, HEIGHT//2 - 75, deck_list.copy())

def get_next_card():
    ensure_deck_has(1)
    if not deck:
        return None
    card = deck.pop()
    if getattr(deck_vis, "cards", None):
        try:
            deck_vis.cards.pop()
        except Exception:
            pass
    return card

def animate_card_draw(hand, card_name, hidden=False, show_face_immediately=False):
    if card_name is None:
        return
    if not animations_enabled:
        hand.add_card(card_name)
        return
    start = (deck_vis.x, deck_vis.y)
    end = (hand.x + len(hand.cards) * CARD_SPACING, hand.y + hand.text_height + 5)
    mid_dx = random.uniform(-60, 60)
    control1 = (lerp(start[0], end[0], 0.25) + mid_dx, lerp(start[1], end[1], 0.2) - 80)
    control2 = (lerp(start[0], end[0], 0.65) - mid_dx * 0.5, lerp(start[1], end[1], 0.7) - 40)

    if show_face_immediately and not hidden:
        micro_frames = 18
        for i in range(micro_frames + 1):
            t = i / max(1, micro_frames)
            tt = ease_in_out(t)
            width_factor = 1.0 - 0.8 * abs(0.5 - tt) * 2.0
            cur_w = max(2, int(CARD_WIDTH * width_factor))
            height_persp = int(CARD_HEIGHT * (0.96 + 0.06 * math.sin(tt * math.pi)))
            tilt = 6.0 * math.sin(tt * math.pi)
            current = CARD_BACK if t < 0.5 else CARD_IMAGES.get(card_name, None)
            if current is None:
                current = pygame.Surface((CARD_WIDTH, CARD_HEIGHT))
                current.fill((240,240,240))
            temp = pygame.transform.smoothscale(current, (cur_w, height_persp))
            temp = pygame.transform.rotate(temp, tilt)
            draw_table()
            deck_vis.draw_deck()
            draw_all_hands(dealer_revealed)
            draw_soft_shadow(start[0], start[1], CARD_WIDTH, CARD_HEIGHT)
            SCREEN.blit(temp, (start[0] + (CARD_WIDTH - cur_w) / 2, start[1] + (CARD_HEIGHT - height_persp) / 2))
            pygame.display.update()
            CLOCK.tick(FPS)
        moving_img = CARD_IMAGES.get(card_name)
        if moving_img is None:
            moving_img = pygame.Surface((CARD_WIDTH, CARD_HEIGHT))
            moving_img.fill((240,240,240))
    else:
        moving_img = CARD_BACK if not show_face_immediately else CARD_IMAGES.get(card_name, pygame.Surface((CARD_WIDTH, CARD_HEIGHT)))

    steps = 24
    prev_pos = None
    spin_a = random.uniform(-8, -3)
    spin_b = random.uniform(3, 8)
    spin_dir = 1 if random.random() < 0.5 else -1
    for step in range(1, steps + 1):
        t = step / steps
        tt = ease_in_out(t)
        cur_x, cur_y = cubic_bezier(start, control1, control2, end, tt)
        spin = lerp(spin_a, spin_b, tt) * spin_dir
        scale = 0.98 + 0.04 * tt
        cur_w = int(CARD_WIDTH * scale)
        cur_h = int(CARD_HEIGHT * scale)
        temp_img = pygame.transform.smoothscale(moving_img, (cur_w, cur_h))
        temp_img = pygame.transform.rotate(temp_img, spin)
        draw_table()
        deck_vis.draw_deck()
        draw_all_hands(dealer_revealed)
        draw_soft_shadow(cur_x, cur_y, CARD_WIDTH, CARD_HEIGHT)
        if prev_pos is not None:
            blur_passes = 3
            for i in range(1, blur_passes + 1):
                bt = i / blur_passes
                bx = lerp(prev_pos[0], cur_x, bt)
                by = lerp(prev_pos[1], cur_y, bt)
                b_img = pygame.transform.smoothscale(moving_img, (cur_w, cur_h))
                b_img.set_alpha(int(80 * (1 - bt)))
                SCREEN.blit(b_img, (bx + (CARD_WIDTH - cur_w) / 2, by + (CARD_HEIGHT - cur_h) / 2))
        SCREEN.blit(temp_img, (cur_x + (CARD_WIDTH - cur_w) / 2, cur_y + (CARD_HEIGHT - cur_h) / 2))
        pygame.display.update()
        CLOCK.tick(FPS)
        prev_pos = (cur_x, cur_y)

    land_frames = 10
    for i in range(land_frames):
        k = i / max(1, (land_frames - 1))
        bounce = math.sin(k * math.pi) * 3
        squish = 1.0 - 0.06 * math.sin(k * math.pi)
        cur_w = int(CARD_WIDTH * 1.0)
        cur_h = int(CARD_HEIGHT * squish)
        draw_table()
        deck_vis.draw_deck()
        draw_all_hands(dealer_revealed, skip_map={hand: {len(hand.cards)}})
        draw_soft_shadow(end[0], end[1] + bounce, CARD_WIDTH, CARD_HEIGHT)
        temp_img = pygame.transform.smoothscale(moving_img, (cur_w, cur_h))
        SCREEN.blit(temp_img, (end[0], end[1] + (CARD_HEIGHT - cur_h) / 2 - bounce))
        pygame.display.update()
        CLOCK.tick(FPS)

    if hidden:
        hand.add_card(card_name)
        return
    if show_face_immediately:
        hand.add_card(card_name)
        return
    front = CARD_IMAGES.get(card_name)
    if front is None:
        front = pygame.Surface((CARD_WIDTH, CARD_HEIGHT))
        front.fill((240,240,240))
    flip_card_animation(hand, len(hand.cards), CARD_BACK, front)
    hand.add_card(card_name)

def reveal_dealer_card():
    if len(dealer_hand.cards) > 1:
        hidden_card = dealer_hand.cards[1]
        front_img = CARD_IMAGES.get(hidden_card)
        if front_img is None:
            front_img = pygame.Surface((CARD_WIDTH, CARD_HEIGHT))
            front_img.fill((240,240,240))
        reveal_hidden_card_animation(dealer_hand, 1, CARD_BACK, front_img)

def outcome_vs_dealer(player_total, dealer_total):
    if player_total > 21:
        return "loses", f"busts with {player_total}"
    if dealer_total > 21:
        return "wins", "dealer busts"
    if player_total > dealer_total:
        return "wins", f"{player_total} beats {dealer_total}"
    if player_total < dealer_total:
        return "loses", f"{player_total} loses to {dealer_total}"
    return "pushes", f"both have {player_total}"

def show_blackjack_notice(who):
    notice_time = 75   # approx 1.2 seconds
    for _ in range(notice_time):
        draw_table()
        deck_vis.draw_deck()
        draw_all_hands(True)
        draw_text(f"{who} has BLACKJACK!", 50, YELLOW, WIDTH//2 - 230, HEIGHT//2 - 20)
        pygame.display.update()
        CLOCK.tick(FPS)

def apply_bets():
    global player_chips, ai_chips

    px = player_hand.get_value()
    ax = ai_hand.get_value()
    dx = dealer_hand.get_value()

    p_nat = (px == 21 and len(player_hand.cards) == 2)
    a_nat = (ax == 21 and len(ai_hand.cards) == 2)
    d_nat = (dx == 21 and len(dealer_hand.cards) == 2)

    def settle(total, natural, bet):
        # bet has already been subtracted at betting time
        if bet <= 0:
            return 0
        if natural and not d_nat:
            # blackjack pays 3:2 -> player receives original bet + 1.5*bet = 2.5*bet
            return int(round(bet * 2.5))
        if natural and d_nat:
            # both natural -> push -> return original bet
            return bet
        if total > 21:
            return 0
        if dx > 21:
            return bet * 2
        if total > dx:
            return bet * 2
        if total < dx:
            return 0
        # push -> return original bet
        return bet

    player_chips += settle(px, p_nat, player_bet)
    ai_chips += settle(ax, a_nat, ai_bet)

def get_round_headline():
    px = player_hand.get_value()
    ax = ai_hand.get_value()
    dx = dealer_hand.get_value()
    pres, preason = outcome_vs_dealer(px, dx)
    ares, areason = outcome_vs_dealer(ax, dx)

    if pres == "wins" and ares == "wins":
        return "Both Player and AI win", pres, preason, ares, areason, dx
    if pres == "wins" and ares != "wins":
        return "Player wins", pres, preason, ares, areason, dx
    if ares == "wins" and pres != "wins":
        return "AI wins", pres, preason, ares, areason, dx
    if pres == "pushes" and ares == "pushes":
        return "Both push", pres, preason, ares, areason, dx
    if pres == "pushes" and ares != "wins":
        return "Player pushes", pres, preason, ares, areason, dx
    if ares == "pushes" and pres != "wins":
        return "AI pushes", pres, preason, ares, areason, dx
    return "Dealer wins", pres, preason, ares, areason, dx

def dealer_turn():
    reveal_dealer_card()
    if animations_enabled:
        for _ in range(int(0.45 * FPS)):
            draw_table()
            deck_vis.draw_deck()
            draw_all_hands(dealer_revealed)
            pygame.display.update()
            CLOCK.tick(FPS)

    while True:
        value = dealer_hand.get_value()

        raw_total = sum(card_value(c) for c in dealer_hand.cards)
        aces = sum(1 for c in dealer_hand.cards if parse_card(c)[0] == "ace")
        soft = False

        while raw_total > 21 and aces:
            raw_total -= 10
            aces -= 1
        if raw_total == value and any(parse_card(c)[0] == "ace" for c in dealer_hand.cards) and value <= 21:
            soft = True

        if value > 17:
            break
        if value == 17 and soft:
            break

        next_card = get_next_card()
        if next_card is None:
            break
        animate_card_draw(dealer_hand, next_card, hidden=False, show_face_immediately=True)

def ai_think_overlay(seconds):
    frames = int(seconds * FPS)
    for _ in range(frames):
        draw_table()
        deck_vis.draw_deck()
        draw_all_hands(dealer_revealed)
        draw_text("AI is thinking...", 28, WHITE, 50, 250)
        pygame.display.update()
        CLOCK.tick(FPS)

def ai_turn():
    def ai_should_hit(total, dealer_up):
        if dealer_up > 10:
            dealer_up = 10

        aces = sum(1 for c in ai_hand.cards if parse_card(c)[0] == "ace")
        soft = False
        temp_total = sum(card_value(c) for c in ai_hand.cards)
        while temp_total > 21 and aces:
            temp_total -= 10
            aces -= 1
        if temp_total != total:
            if any(parse_card(c)[0] == "ace" for c in ai_hand.cards):
                if sum(card_value(c) for c in ai_hand.cards) <= 21:
                    soft = True

        if not soft:
            if total <= 11:
                return True
            if total == 12:
                return dealer_up in (2, 3, 7, 8, 9, 10, 11)
            if 13 <= total <= 16:
                return dealer_up >= 7
            return False

        if soft:
            if total <= 17:
                return True
            if total == 18:
                return dealer_up in (9, 10, 11)
            return False

        return False

    if animations_enabled:
        ai_think_overlay(random.uniform(0.5, 1.2))

    dealer_up_card = dealer_hand.cards[0] if dealer_hand.cards else None
    dealer_up_val = card_value(dealer_up_card) if dealer_up_card else 10

    while True:
        total = ai_hand.get_value()
        if ai_should_hit(total, dealer_up_val):
            next_card = get_next_card()
            if next_card is None:
                break
            animate_card_draw(ai_hand, next_card, hidden=False, show_face_immediately=True)
            if ai_hand.get_value() > 21:
                break
            if animations_enabled:
                ai_think_overlay(random.uniform(0.4, 0.9))
        else:
            break

def draw_results_overlay(alpha):
    title, pres, preason, ares, areason, dx = get_round_headline()
    overlay = pygame.Surface((WIDTH, HEIGHT)).convert()
    overlay.fill((0, 0, 0))
    overlay.set_alpha(alpha)
    SCREEN.blit(overlay, (0, 0))

    square_size = 420
    cx = WIDTH // 2
    cy = HEIGHT // 2
    left = cx - square_size // 2
    top = cy - square_size // 2
    rect = pygame.Rect(left, top, square_size, square_size)

    pygame.draw.rect(SCREEN, (120, 100, 30), rect, 8)

    t = (pygame.time.get_ticks() % 2000) / 2000.0
    shine_sweep(rect, t)

    draw_text("Round Results", 42, YELLOW, left + 55, top + 30)
    draw_text(f"Dealer: {dx}", 28, WHITE, left + 40, top + 100)
    draw_text(f"Player {pres} ({preason})", 28, WHITE, left + 40, top + 150)
    draw_text(f"AI {ares} ({areason})", 28, WHITE, left + 40, top + 200)
    draw_text(title, 32, YELLOW, left + 40, top + 250)

    restart_rect = draw_button("RESTART", left + 55, top + 320, 140, 50, YELLOW, radius=10)
    menu_rect = draw_button("MENU", left + 225, top + 320, 140, 50, DARK_PANEL, radius=10, text_color=SOFT_GOLD)

    draw_text(f"Player Chips: {player_chips}", 26, WHITE, 42, HEIGHT - 165)
    draw_text(f"AI Chips: {ai_chips}", 26, WHITE, 42, HEIGHT - 135)

    return restart_rect, menu_rect

def fade_to_black():
    steps = 25
    for i in range(steps + 1):
        alpha = int(255 * (i / steps))
        overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, alpha))
        SCREEN.blit(overlay, (0, 0))
        pygame.display.update()
        CLOCK.tick(FPS)

def fade_from_black():
    steps = 25
    for i in range(steps + 1):
        alpha = int(255 * (1 - i / steps))
        draw_table()
        overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, alpha))
        SCREEN.blit(overlay, (0, 0))
        pygame.display.update()
        CLOCK.tick(FPS)

def draw_animated_main_menu(button_positions, mouse_pos, t_title_shimmer):
    draw_table(show_chips=False)
    title_font = pygame.font.SysFont("arial", 72, True)
    title_text = "BLACKJACK"
    shimmer_alpha = int(180 + 75 * math.sin(t_title_shimmer * 2 * math.pi))
    title_surf = title_font.render(title_text, True, (255, 255, 0))
    shimmer_surf = title_font.render(title_text, True, (255, 255, 255))
    SCREEN.blit(title_surf, (WIDTH//2 - title_surf.get_width()//2 + 4, 80 + 4))
    shimmer_surf.set_alpha(shimmer_alpha)
    SCREEN.blit(shimmer_surf, (WIDTH//2 - shimmer_surf.get_width()//2, 80))

    mute_btn, slider_btn, slider_box, slider_handle = draw_music_controls()

    button_width, button_height = 250, 60
    rects = []
    for (x, y, text) in button_positions:
        hover = (x <= mouse_pos[0] <= x + button_width and y <= mouse_pos[1] <= y + button_height)
        w, h = (int(button_width * 1.05), int(button_height * 1.05)) if hover else (button_width, button_height)
        color = YELLOW if hover else DARK_PANEL
        text_color = BLACK if hover else SOFT_GOLD
        rect = draw_button(text, x - (w - button_width)//2, y - (h - button_height)//2, w, h, color, radius=12, text_color=text_color)
        rects.append(rect)
    return rects, (mute_btn, slider_btn, slider_box, slider_handle)

def main_menu_animated():
    global slider_open, slider_dragging, music_enabled, player_chips, ai_chips
    menu_options = ["START GAME", "OPTIONS", "QUIT"]
    button_w, button_h = 250, 60
    spacing = 20
    start_y = 250
    button_positions = [(-button_w, start_y + i*(button_h+spacing), menu_options[i]) for i in range(len(menu_options))]
    targets = [(WIDTH//2 - button_w//2, start_y + i*(button_h+spacing), menu_options[i]) for i in range(len(menu_options))]
    t_title_shimmer = 0
    speed = 0.1

    slider_open = False
    slider_dragging = False

    while True:
        mouse_pos = pygame.mouse.get_pos()
        for i in range(len(button_positions)):
            x, y, text = button_positions[i]
            tx, ty, _ = targets[i]
            button_positions[i] = (lerp(x, tx, speed), lerp(y, ty, speed), text)

        rects, music_controls = draw_animated_main_menu(button_positions, mouse_pos, t_title_shimmer)
        mute_btn, slider_btn, slider_box, slider_handle = music_controls
        t_title_shimmer += 0.02

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit()
                sys.exit()

            elif event.type == pygame.MOUSEBUTTONDOWN:
                if mute_btn and mute_btn.collidepoint(event.pos):
                    music_enabled = not music_enabled
                    try:
                        pygame.mixer.music.set_volume(music_volume if music_enabled else 0)
                    except Exception:
                        pass

                if slider_btn and slider_btn.collidepoint(event.pos):
                    slider_open = not slider_open
                    slider_dragging = False

                if slider_box and slider_box.collidepoint(event.pos):
                    rel_x = event.pos[0] - slider_box.x
                    update_music_volume(rel_x / slider_box.width)
                    slider_dragging = True

                if slider_handle and slider_handle.collidepoint(event.pos):
                    slider_dragging = True

                for i, r in enumerate(rects):
                    if r.collidepoint(event.pos):
                        choice = menu_options[i]
                        if choice == "START GAME":
                            player_chips = starting_chips
                            ai_chips = starting_chips
                            return "start"
                        if choice == "OPTIONS":
                            options_menu()
                        if choice == "QUIT":
                            pygame.quit()
                            sys.exit()

            elif event.type == pygame.MOUSEBUTTONUP:
                slider_dragging = False

            elif event.type == pygame.MOUSEMOTION:
                if slider_dragging and slider_box:
                    rel_x = event.pos[0] - slider_box.x
                    update_music_volume(rel_x / slider_box.width)

        if slider_dragging and slider_box:
            mx = pygame.mouse.get_pos()[0]
            rel_x = mx - slider_box.x
            update_music_volume(rel_x / slider_box.width)

        pygame.display.update()
        CLOCK.tick(FPS)

def options_menu():
    global animations_enabled, starting_chips
    running = True
    button_w, button_h = 250, 60
    x = WIDTH//2 - button_w//2
    y1 = 260
    y2 = 340
    y3 = 420

    chip_options = [100, 250, 500, 750, 1000]
    chip_index = chip_options.index(starting_chips) if starting_chips in chip_options else 2

    while running:
        draw_table(show_chips=False)
        draw_text("OPTIONS", 60, YELLOW, WIDTH//2 - 130, 120)

        state = "ON" if animations_enabled else "OFF"
        anim_button = draw_button(f"Animations: {state}", x, y1, button_w, button_h, DARK_PANEL, radius=10, text_color=SOFT_GOLD)

        chip_button = draw_button(f"Starting Chips: {starting_chips}", x, y2, button_w, button_h, DARK_PANEL, radius=10, text_color=SOFT_GOLD)

        back_button = draw_button("Back", x, y3, button_w, button_h, YELLOW, radius=10, text_color=BLACK)

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit()
                sys.exit()
            if event.type == pygame.MOUSEBUTTONDOWN:
                if anim_button.collidepoint(event.pos):
                    animations_enabled = not animations_enabled
                    save_settings()

                if chip_button.collidepoint(event.pos):
                    chip_index = (chip_index + 1) % len(chip_options)
                    starting_chips = chip_options[chip_index]
                    save_settings()

                if back_button.collidepoint(event.pos):
                    running = False

        pygame.display.update()
        CLOCK.tick(FPS)

def draw_all_hands(reveal_dealer=False, skip_map=None):
    skip_map = skip_map or {}
    dealer_hand.draw(reveal_all=reveal_dealer, skip_indices=skip_map.get(dealer_hand, set()))
    ai_hand.draw(skip_indices=skip_map.get(ai_hand, set()))
    player_hand.draw(skip_indices=skip_map.get(player_hand, set()))

def check_natural_blackjack():
    global game_state, dealer_revealed, ai_done, dealer_done, player_turn

    p = player_hand.get_value()
    a = ai_hand.get_value()
    d = dealer_hand.get_value()

    p_nat = (p == 21 and len(player_hand.cards) == 2)
    a_nat = (a == 21 and len(ai_hand.cards) == 2)
    d_nat = (d == 21 and len(dealer_hand.cards) == 2)

    if p_nat or a_nat or d_nat:
        dealer_revealed = True
        ai_done = True
        dealer_done = True

        player_turn = False

        reveal_dealer_card()

        if p_nat and not d_nat:
            show_blackjack_notice("Player")
        if a_nat and not d_nat:
            show_blackjack_notice("AI")
        if d_nat:
            show_blackjack_notice("Dealer")

        apply_bets()
        game_state = "RESULTS"

def betting_phase():
    global player_bet, ai_bet, game_state, player_chips, ai_chips
    ai_decision_time = random.uniform(1.0, 2.0)
    ai_thinking = True
    ai_timer = 0
    ai_message = "AI is thinking"

    # New: allow typing arbitrary bet and sit-out option
    input_active = False
    typed = ""  # user typed string for bet amount
    sit_out = False

    betting_done = False
    while not betting_done:
        SCREEN.fill(GREEN)

        panel_w, panel_h = 480, 300
        panel_x, panel_y = WIDTH//2 - panel_w//2, HEIGHT//2 - panel_h//2
        panel = pygame.Surface((panel_w, panel_h), pygame.SRCALPHA)
        pygame.draw.rect(panel, (0, 0, 0, 160), (0, 0, panel_w, panel_h), border_radius=20)
        pygame.draw.rect(panel, SOFT_GOLD, (0, 0, panel_w, panel_h), 2, border_radius=20)
        SCREEN.blit(panel, (panel_x, panel_y))

        draw_text("Betting Phase", 42, YELLOW, WIDTH//2 - 130, panel_y + 25)
        draw_text(f"Player Chips: {player_chips}", 26, WHITE, 60, HEIGHT - 160)
        draw_text(f"AI Chips: {ai_chips}", 26, WHITE, 60, HEIGHT - 130)

        # Player bet controls
        draw_text(f"Your Bet:", 32, WHITE, WIDTH//2 - 65, panel_y + 100)

        # Centered bet number: use font directly to get width
        font = get_font(36)
        display_bet = typed if typed != "" else str(player_bet)
        if sit_out:
            display_bet = "SIT OUT"
        bet_surf = font.render(display_bet, True, YELLOW)
        bet_rect = bet_surf.get_rect(center=(WIDTH//2, panel_y + 140 + 12))
        SCREEN.blit(bet_surf, bet_rect)

        # buttons
        minus_btn = draw_button("–", WIDTH//2 - 120, panel_y + 130, 60, 60, DARK_PANEL, text_color=SOFT_GOLD)
        plus_btn = draw_button("+", WIDTH//2 + 60, panel_y + 130, 60, 60, DARK_PANEL, text_color=SOFT_GOLD)
        done_btn = draw_button("Confirm Bet", WIDTH//2 - 100, panel_y + 220, 200, 55, YELLOW, radius=12)
        sitout_btn = draw_button("Sit Out", WIDTH//2 - 240, panel_y + 130, 120, 60, DARK_PANEL if not sit_out else YELLOW, text_color=SOFT_GOLD if not sit_out else BLACK)
        type_btn = draw_button("Type Amount", WIDTH//2 + 140, panel_y + 130, 120, 60, DARK_PANEL if not input_active else YELLOW, text_color=SOFT_GOLD if not input_active else BLACK)

        # AI status indicator
        if ai_thinking:
            draw_ai_thinking(60, 60, pygame.time.get_ticks())
        else:
            draw_text(ai_message, 30, WHITE, 60, 60)

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit()
                sys.exit()

            elif event.type == pygame.MOUSEBUTTONDOWN:
                mx, my = event.pos
                if minus_btn.collidepoint(event.pos) and not input_active:
                    sit_out = False
                    # decrement but cap to player's chips minimum
                    player_bet = max(MIN_BET, player_bet - BET_STEP)
                    if player_bet > player_chips:
                        player_bet = player_chips
                elif plus_btn.collidepoint(event.pos) and not input_active:
                    sit_out = False
                    player_bet = min(MAX_BET, player_bet + BET_STEP)
                    if player_bet > player_chips:
                        player_bet = player_chips
                elif sitout_btn.collidepoint(event.pos):
                    # toggle sit out
                    sit_out = not sit_out
                    if sit_out:
                        typed = ""
                    # when sitting out, player_bet will be treated as 0 at confirm
                elif type_btn.collidepoint(event.pos):
                    input_active = not input_active
                    if input_active:
                        typed = ""  # start fresh
                        sit_out = False
                elif done_btn.collidepoint(event.pos) and not ai_thinking:
                    # Determine final player_bet (respect sit_out and caps)
                    if sit_out:
                        final_player_bet = 0
                    else:
                        if typed != "":
                            try:
                                final_player_bet = int(typed)
                            except Exception:
                                final_player_bet = player_bet
                        else:
                            final_player_bet = player_bet
                        # cap to player's chips and to MAX_BET
                        final_player_bet = max(0, min(final_player_bet, player_chips))
                        if final_player_bet > 0:
                            final_player_bet = max(MIN_BET, final_player_bet) if player_chips >= MIN_BET else final_player_bet
                            final_player_bet = min(MAX_BET, final_player_bet)
                    # AI bet already decided later; subtract only player's bet now
                    player_bet = final_player_bet
                    if player_bet > 0:
                        player_chips -= player_bet
                    betting_done = True

                # clicking bet number also toggles typing
                elif bet_rect.collidepoint(event.pos):
                    input_active = True
                    typed = ""
                    sit_out = False

            elif event.type == pygame.KEYDOWN and input_active:
                if event.key == pygame.K_RETURN or event.key == pygame.K_KP_ENTER:
                    # finish typing
                    input_active = False
                elif event.key == pygame.K_BACKSPACE:
                    typed = typed[:-1]
                else:
                    # accept digits only
                    if event.unicode.isdigit():
                        typed += event.unicode
                        # quick clamp to reasonable maximum length
                        if len(typed) > 7:
                            typed = typed[:7]

        # AI logic
        if ai_thinking:
            ai_timer += CLOCK.get_time() / 1000
            if ai_timer >= ai_decision_time:
                ai_thinking = False
                if ai_chips > 0:
                    proposed = min(MAX_BET, max(MIN_BET, int(ai_chips * random.uniform(0.1, 0.3))))
                    ai_bet = min(proposed, ai_chips)
                    ai_message = f"AI bets {ai_bet} chips"
                else:
                    ai_bet = 0
                    ai_message = "AI skips this round"

        # If AI has made decision and betting_done soon, subtract ai_bet now (if not already subtracted)
        # We subtract ai_bet at confirmation of betting (after player confirms). To keep behavior consistent with previous logic,
        # when betting_done==True (after confirm) we will subtract ai_bet here if not already subtracted by earlier action.
        pygame.display.update()
        CLOCK.tick(FPS)

    # After exiting loop, ensure AI bet is clamped to its chips and subtract it
    ai_bet = max(0, min(ai_bet, ai_chips))
    if ai_bet > 0:
        ai_chips -= ai_bet

    game_state = "PLAYING"

def restart_game_fresh():
    global deck, deck_vis, player_turn, ai_done, dealer_done, dealer_revealed, game_state
    deck_list = list(CARD_IMAGES.keys())
    random.shuffle(deck_list)
    deck = deck_list
    deck_vis = DeckVisual(WIDTH - 150, HEIGHT//2 - 75, deck_list.copy())

    player_hand.cards = []
    ai_hand.cards = []
    dealer_hand.cards = []

    player_turn = True
    ai_done = False
    dealer_done = False
    dealer_revealed = False

    game_state = "BETTING"

player_hand = Hand(WIDTH//2 - CARD_WIDTH//2, HEIGHT - CARD_HEIGHT - 100, "Player")
ai_hand = Hand(50, 50, "AI")
dealer_hand = Hand(WIDTH//2 - CARD_WIDTH//2, 50, "Dealer")

deck_list = list(CARD_IMAGES.keys())
random.shuffle(deck_list)
deck = deck_list
deck_vis = DeckVisual(WIDTH - 150, HEIGHT//2 - 75, deck_list.copy())

dealer_revealed = False
player_turn = True
ai_done = False
dealer_done = False
game_state = "PLAYING"
results_alpha = 0

if main_menu_animated() == "start":
    game_state = "BETTING"

def deal_new_round():
    global player_turn, ai_done, dealer_done, dealer_revealed
    player_turn = True
    ai_done = False
    dealer_done = False
    dealer_revealed = False

    first = get_next_card()
    second = get_next_card()
    third = get_next_card()
    fourth = get_next_card()
    fifth = get_next_card()
    sixth = get_next_card()

    animate_card_draw(player_hand, first, hidden=False, show_face_immediately=True)
    animate_card_draw(ai_hand, second, hidden=False, show_face_immediately=True)
    animate_card_draw(dealer_hand, third, hidden=False, show_face_immediately=True)
    animate_card_draw(player_hand, fourth, hidden=False, show_face_immediately=True)
    animate_card_draw(ai_hand, fifth, hidden=False, show_face_immediately=True)
    animate_card_draw(dealer_hand, sixth, hidden=True)

    check_natural_blackjack()

running = True
while running:
    draw_table(show_chips=(game_state not in {"MENU", "BETTING"}))

    if game_state == "BETTING":
        betting_phase()
        deal_new_round()
        game_state = "PLAYING"
        continue

    deck_vis.draw_deck()
    draw_all_hands(dealer_revealed)

    mute_btn, slider_btn, slider_box, slider_handle = draw_music_controls()

    menu_button = None
    hit_button = None
    stand_button = None
    restart_rect = None
    menu_rect = None

    if game_state == "PLAYING":
        menu_button = draw_button("MENU", 20, HEIGHT - 80, 120, 50, DARK_PANEL, radius=10, text_color=SOFT_GOLD)
        hit_button = draw_button("HIT", WIDTH - 220, HEIGHT - 80, 100, 50, YELLOW, radius=10, text_color=BLACK)
        stand_button = draw_button("STAND", WIDTH - 110, HEIGHT - 80, 100, 50, YELLOW, radius=10, text_color=BLACK)

    if game_state == "RESULTS":
        results_alpha = min(results_alpha + 6, 200)
        rr, mr = draw_results_overlay(results_alpha)

    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            running = False

        elif event.type == pygame.MOUSEBUTTONDOWN:
            if mute_btn and mute_btn.collidepoint(event.pos):
                music_enabled = not music_enabled
                try:
                    pygame.mixer.music.set_volume(music_volume if music_enabled else 0)
                except Exception:
                    pass

            if slider_btn and slider_btn.collidepoint(event.pos):
                slider_open = not slider_open
                slider_dragging = False

            if slider_box and slider_box.collidepoint(event.pos):
                rel_x = event.pos[0] - slider_box.x
                update_music_volume(rel_x / slider_box.width)
                slider_dragging = True

            if slider_handle and slider_handle.collidepoint(event.pos):
                slider_dragging = True

            if game_state == "PLAYING":
                if menu_button and menu_button.collidepoint(event.pos):
                    fade_to_black()
                    if main_menu_animated() == "start":
                        restart_game_fresh()
                    fade_from_black()

                if player_turn and hit_button and hit_button.collidepoint(event.pos):
                    next_card = get_next_card()
                    if next_card is not None:
                        animate_card_draw(player_hand, next_card, hidden=False, show_face_immediately=True)
                    if player_hand.get_value() > 21:
                        player_turn = False

                if player_turn and stand_button and stand_button.collidepoint(event.pos):
                    player_turn = False

            if game_state == "RESULTS":
                if rr and rr.collidepoint(event.pos):
                    restart_game_fresh()
                    results_alpha = 0
                    continue

                if mr and mr.collidepoint(event.pos):
                    fade_to_black()
                    if main_menu_animated() == "start":
                        restart_game_fresh()
                    fade_from_black()

        elif event.type == pygame.MOUSEBUTTONUP:
            slider_dragging = False

        elif event.type == pygame.MOUSEMOTION:
            if slider_dragging and slider_box:
                rel_x = event.pos[0] - slider_box.x
                update_music_volume(rel_x / slider_box.width)

    if game_state == "PLAYING":
        if not player_turn and not ai_done:
            ai_turn()
            ai_done = True

        if not player_turn and ai_done and not dealer_done:
            dealer_turn()
            dealer_done = True
            apply_bets()
            game_state = "RESULTS"
            results_alpha = 0

    pygame.display.update()
    CLOCK.tick(FPS)

pygame.quit()
