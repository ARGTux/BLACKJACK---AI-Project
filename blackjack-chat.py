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
    default = {
        "animations_enabled": True,
        "starting_chips": 500,
        "music_enabled": True,
        "music_volume": 0.4
    }
    if not os.path.exists(settings_path):
        return default
    try:
        with open(settings_path, "r") as f:
            data = json.load(f)
            # ensure all keys exist
            for k, v in default.items():
                if k not in data:
                    data[k] = v
            return data
    except:
        return default

def save_settings():
    with open(settings_path, "w") as f:
        json.dump({
            "animations_enabled": animations_enabled,
            "starting_chips": starting_chips,
            "music_enabled": music_enabled,
            "music_volume": music_volume
        }, f)

settings = load_settings()
animations_enabled = settings.get("animations_enabled", True)
starting_chips = settings.get("starting_chips", 500)
music_enabled = settings.get("music_enabled", True)
music_volume = settings.get("music_volume", 0.4)

try:
    pygame.mixer.music.set_volume(music_volume if music_enabled else 0)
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

music_enabled = settings.get("music_enabled", True)
music_volume = settings.get("music_volume", 0.4)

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
BROWN = (110, 80, 30)

CARD_WIDTH, CARD_HEIGHT = 100, 150
CARD_SPACING = 40

player_chips = starting_chips
ai_chips = starting_chips

# Betting system setup
player_bet = 50
ai_bet = 0
MIN_BET = 10  # minimum bet is 10 chips
BET_STEP = 10
base_bet = 25
player_sits_out = False
ai_sits_out = False
MAX_BET = 500  # upper limit for AI and player

# flags to ensure bets are settled exactly once per round
bets_settled = False
results_texts = None  # will hold (pres, preason, ares, areason)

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

        # Create a rounded rectangle surface with transparency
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

def draw_text(text, size, color, x, y, center=False):
    font = get_font(size)
    render = font.render(text, True, color)
    rect = render.get_rect()
    if center:
        rect.center = (x, y)
    else:
        rect.topleft = (x, y)
    SCREEN.blit(render, rect)

def draw_ai_thinking(ai_x, ai_y, frame):
    dots = int((frame / 20) % 4)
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
    # rounded rectangle with subtle border to fit casino style
    rect = pygame.Rect(x, y, w, h)
    rect = pygame.Rect(x, y, w, h)
    pygame.draw.rect(SCREEN, color, rect, border_radius=radius)
    pygame.draw.rect(SCREEN, GOLD, rect, 2, border_radius=radius)

    font = pygame.font.SysFont("segoe ui emoji", 25)
    txt_surf = font.render(text, True, text_color)
    txt_rect = txt_surf.get_rect(center=(x + w/2, y + h/2))
    SCREEN.blit(txt_surf, txt_rect)
    return rect

def draw_music_controls(style="casino"):
    """
    Returns: (mute_button_rect, slider_button_rect, slider_box_rect_or_None, handle_rect_or_None)
    Styling chosen to fit casino look.
    """
    global slider_open
    btn_w = 56
    btn_h = 40
    margin = 18
    btn_x = WIDTH - btn_w - margin
    btn_y = margin

    # Mute/pause icon label
    label = "⏸️" if music_enabled else "▶️"
    
    # Panel width depends on slider visibility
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
        # slider background
        s = pygame.Surface((slider_box.width, slider_box.height), pygame.SRCALPHA)
        s.fill((50, 40, 36, 230))
        SCREEN.blit(s, (slider_box.x, slider_box.y))
        pygame.draw.rect(SCREEN, GOLD, slider_box, 2, border_radius=8)

        # filled volume level
        fill_w = int(slider_box.width * music_volume)
        if fill_w > 0:
            filled = pygame.Rect(slider_box.x+4, slider_box.y+4, max(0, fill_w-8), slider_box.height-8)
            pygame.draw.rect(SCREEN, YELLOW, filled, border_radius=6)

        # handle
        handle_x = slider_box.x + int(music_volume * (slider_box.width))
        handle_y = slider_box.y + slider_box.height // 2
        # glow circle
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
    save_settings()

    try:
        pygame.mixer.music.set_volume(music_volume)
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
                img = pygame.image.load(os.path.join(folder_path, file)).convert_alpha()
                cards[card_name] = pygame.transform.scale(img, (CARD_WIDTH, CARD_HEIGHT))
    try:
        card_back = pygame.image.load(resource_path("Card Back.png")).convert_alpha()
        card_back = pygame.transform.scale(card_back, (CARD_WIDTH, CARD_HEIGHT))
    except Exception:
        card_back = pygame.Surface((CARD_WIDTH, CARD_HEIGHT))
        card_back.fill((50, 50, 200))
    return cards, card_back

CARD_IMAGES, CARD_BACK = load_cards()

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

    def has_blackjack(self):
        return len(self.cards) == 2 and self.get_value() == 21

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
                    ph.fill((255,255,255))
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

def reshuffle_deck(num_decks=6):
    global deck, deck_vis
    deck = []

    # Numbered cards: Suit (Value)
    suits = ["Spade", "Heart", "Diamond", "Club"]
    for _ in range(num_decks):
        for suit in suits:
            for val in range(2, 11):
                deck.append(f"{suit} ({val})")

        # Face cards: Name (1..4)
        faces = ["Ace", "Jack", "Queen", "King"]
        for face in faces:
            for variant in range(1, 5):
                deck.append(f"{face} ({variant})")

    random.shuffle(deck)
    deck_vis = DeckVisual(WIDTH - 160, HEIGHT // 2 - 80, deck.copy())

def get_next_card():
    if len(deck) < 15:  # reshuffle threshold
        reshuffle_deck()
    card = deck.pop()
    if deck_vis.cards:
        deck_vis.cards.pop()
    return card

def animate_card_draw(hand, card_name, hidden=False, show_face_immediately=False):
    if card_name is None:
        return
    if not animations_enabled:
        hand.add_card(card_name)
        return
    start = (deck_vis.x, deck_vis.y)
    # PATCHED: stable target index
    target_index = len(hand.cards)
    end = (hand.x + target_index * CARD_SPACING, hand.y + hand.text_height + 5)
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
            current = CARD_BACK if t < 0.5 else CARD_IMAGES[card_name]
            temp = pygame.transform.smoothscale(current, (cur_w, height_persp))
            temp = pygame.transform.rotate(temp, tilt)
            draw_table()
            deck_vis.draw_deck()
            draw_all_hands(dealer_revealed)
            draw_soft_shadow(start[0], start[1], CARD_WIDTH, CARD_HEIGHT)
            SCREEN.blit(temp, (start[0] + (CARD_WIDTH - cur_w) / 2, start[1] + (CARD_HEIGHT - height_persp) / 2))
            pygame.display.update()
            CLOCK.tick(FPS)
        moving_img = CARD_IMAGES[card_name]
    else:
        moving_img = CARD_BACK if not show_face_immediately else CARD_IMAGES[card_name]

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
        k = i / (land_frames - 1)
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
    flip_card_animation(hand, len(hand.cards), CARD_BACK, CARD_IMAGES[card_name])
    hand.add_card(card_name)

def reveal_dealer_card():
    if len(dealer_hand.cards) > 1:
        hidden_card = dealer_hand.cards[1]
        reveal_hidden_card_animation(dealer_hand, 1, CARD_BACK, CARD_IMAGES[hidden_card])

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
    notice_time = 120  # about 2 seconds
    for _ in range(notice_time):
        draw_table()
        deck_vis.draw_deck()
        draw_all_hands(True)
        draw_text(f"{who} has BLACKJACK!", 50, YELLOW, WIDTH//2 - 230, HEIGHT//2 - 20)
        pygame.display.update()
        CLOCK.tick(FPS)

def apply_bets():
    """
    Settles bets and returns (pres, preason, ares, areason).
    This function is idempotent-protected using the global bets_settled/results_texts variables.
    """
    global player_chips, ai_chips, player_sits_out, ai_sits_out, player_bet, ai_bet
    global bets_settled, results_texts

    if bets_settled and results_texts is not None:
        return results_texts

    px = player_hand.get_value()
    ax = ai_hand.get_value()
    dx = dealer_hand.get_value()

    # settle returns amount to add back to the player's chip stack
    def settle(total, bet, sits_out, has_blackjack):
        if sits_out or bet <= 0:
            return 0
        # Player busts
        if total > 21:
            return 0
        # Dealer busts
        if dx > 21:
            return bet * 2
        # Natural blackjack payout (3:2)
        if has_blackjack and not dealer_hand.has_blackjack():
            return int(bet * 2.5)
        # Push when both have blackjack
        if has_blackjack and dealer_hand.has_blackjack():
            return bet
        # Regular comparisons
        if total > dx:
            return bet * 2
        if total == dx:
            return bet
        return 0

    player_win = settle(px, player_bet, player_sits_out, player_hand.has_blackjack())
    ai_win = settle(ax, ai_bet, ai_sits_out, ai_hand.has_blackjack())

    # Add settled results back to stacks (bets were deducted earlier when confirmed)
    player_chips = max(0, player_chips + player_win)
    ai_chips = max(0, ai_chips + ai_win)

    # Determine human-readable results
    def reason_and_verb(hand, win_amount, bet_amount, sits_out, has_blackjack):
        if sits_out or bet_amount <= 0:
            return "sat out", "sat out this round"

        hand_value = hand.get_value()
        dealer_value = dealer_hand.get_value()

        if hand_value > 21:
            return "loses", f"busts with {hand_value}"
        if has_blackjack and not dealer_hand.has_blackjack():
            return "wins", "blackjack pays 3:2"
        if has_blackjack and dealer_hand.has_blackjack():
            return "pushes", "both have blackjack"

        if win_amount == 0:
            if dealer_value > 21:
                return "wins", "dealer busts"
            elif hand_value < dealer_value <= 21:
                return "loses", f"{hand_value} loses to {dealer_value}"
            else:
                return "loses", "lost"
        if win_amount == bet_amount:
            return "pushes", f"tied dealer with {hand_value}"
        if win_amount == int(bet_amount * 2.5):
            return "wins", "blackjack pays 3:2"
        if win_amount == bet_amount * 2:
            return "wins", f"{hand_value} beats {dealer_value}"
        return "pushes", "result"

    pres, preason = reason_and_verb(player_hand, player_win, player_bet, player_sits_out, player_hand.has_blackjack())
    ares, areason = reason_and_verb(ai_hand, ai_win, ai_bet, ai_sits_out, ai_hand.has_blackjack())

    results_texts = (pres, preason, ares, areason)
    bets_settled = True
    return results_texts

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

        # Detect soft totals
        # PATCHED soft-hand detection
        total = dealer_hand.get_value()
        raw = sum(card_value(c) for c in dealer_hand.cards)
        ace_count = sum(1 for c in dealer_hand.cards if parse_card(c)[0] == "ace")

        soft = False
        if ace_count > 0:
            # raw uses Ace=11, total uses Ace=1 if necessary.
            # If total + 10 == raw ⇒ an Ace is being counted as 11 ⇒ soft
            if total + 10 == raw:
                soft = True

        # Dealer hits on soft 17
        if value > 17 or (value == 17 and not soft):
            break

        animate_card_draw(dealer_hand, get_next_card(), hidden=False, show_face_immediately=True)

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

    dealer_up_card = dealer_hand.cards[0]
    dealer_up_val = card_value(dealer_up_card)

    while True:
        total = ai_hand.get_value()
        if ai_should_hit(total, dealer_up_val):
            animate_card_draw(ai_hand, get_next_card(), hidden=False, show_face_immediately=True)
            if ai_hand.get_value() > 21:
                break
            if animations_enabled:
                ai_think_overlay(random.uniform(0.4, 0.9))
        else:
            break

def draw_results_overlay(pres, preason, ares, areason):
    duration = 60
    start_y = HEIGHT
    end_y = HEIGHT // 2 - 220
    restart_rect = None
    menu_rect = None

    for frame in range(duration + 1):
        t = frame / duration
        eased = ease_out_quad(t)
        current_y = lerp(start_y, end_y, eased)
        alpha = int(255 * eased)

        draw_table(show_chips=True)
        deck_vis.draw_deck()
        draw_all_hands(dealer_revealed)

        dim = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        dim.fill((0, 0, 0, int(180 * eased)))
        SCREEN.blit(dim, (0, 0))

        w, h = 640, 440
        x = WIDTH // 2 - w // 2
        y = current_y

        panel = pygame.Surface((w, h), pygame.SRCALPHA)
        border_radius = 20

        # 1. Base fill using a single rounded rect (no leak)
        base_color = (18, 50, 26, 245)
        pygame.draw.rect(panel, base_color, (0, 0, w, h), border_radius=border_radius)

        # 2. Apply gentle inner gradient overlay that respects the mask
        grad = pygame.Surface((w, h), pygame.SRCALPHA)
        for yy in range(h):
            fade = int(40 * (yy / h))  # subtle vertical darkening
            pygame.draw.rect(grad, (0, 0, 0, fade), (0, yy, w, 1))
        panel.blit(grad, (0, 0))

        # 3. Gold border
        pygame.draw.rect(panel, SOFT_GOLD, (1, 1, w - 2, h - 2), 3, border_radius=border_radius)

        SCREEN.blit(panel, (x, y))

        title = get_font(50).render("Round Results", True, YELLOW)
        SCREEN.blit(title, title.get_rect(center=(x + w // 2, y + 55)))
        pygame.draw.line(SCREEN, (255, 255, 255, 40), (x + 28, y + 95), (x + w - 28, y + 95), 1)

        cmap = {"wins": (100, 220, 140), "loses": (230, 90, 90), "pushes": (240, 190, 60), "sat out": (180, 180, 180)}
        left = x + 55
        top = y + 130
        gap = 48

        dealer_val = dealer_hand.get_value()
        dealer_surf = get_font(28).render(f"Dealer total: {dealer_val}", True, (230,230,230))
        SCREEN.blit(dealer_surf, (left, top))

        player_val = player_hand.get_value()
        ai_val = ai_hand.get_value()
        player_color = cmap.get(pres, WHITE)
        ai_color = cmap.get(ares, WHITE)

        # Show hand values instead of repeating outcomes
        player_text = f"Player: {player_val}" if pres != "sat out" else "Player sat out"
        ai_text = f"AI: {ai_val}" if ares != "sat out" else "AI sat out"

        SCREEN.blit(get_font(26).render(player_text, True, player_color), (left, top + gap))
        SCREEN.blit(get_font(26).render(ai_text, True, ai_color), (left, top + gap * 2))

        bx = x + w - 140
        def badge(label, color, bx, by):
            w2, h2 = 110, 36
            rect = pygame.Rect(bx, by, w2, h2)
            pygame.draw.rect(SCREEN, color, rect, border_radius=10)
            pygame.draw.rect(SCREEN, (0,0,0), rect, 2, border_radius=10)
            txt = get_font(22).render(label, True, (10,10,10))
            SCREEN.blit(txt, txt.get_rect(center=rect.center))
        badge("DEALER", (147, 225, 247), bx, top - 4)
        # Player badge
        # PATCHED: bust detection first
        if "bust" in preason.lower():
            player_label = "BUSTS"
        elif pres == "pushes":
            player_label = "PUSH"
        else:
            player_label = pres.upper()

        ai_label = "PUSH" if ares == "pushes" else (
            "BUSTS" if "busts" in areason.lower() else ares.upper()
        )

        badge(player_label, player_color, bx, top + gap - 4)
        badge(ai_label, ai_color, bx, top + gap * 2 - 4)

        card_w, card_h = w - 60, 96
        card_x, card_y = x + 30, y + h - card_h - 80
        card_surf = pygame.Surface((card_w, card_h), pygame.SRCALPHA)
        for yy in range(card_h):
            t2 = yy / max(1, card_h - 1)
            r = int(40 * (1 - t2) + 24 * t2)
            g = int(30 * (1 - t2) + 20 * t2)
            b = int(20 * (1 - t2) + 10 * t2)
            card_surf.fill((r, g, b, 220), rect=pygame.Rect(0, yy, card_w, 1))
        pygame.draw.rect(card_surf, (255,255,255,22), (0,0,card_w,card_h), 1)
        SCREEN.blit(card_surf, (card_x, card_y))

        SCREEN.blit(get_font(20).render("Player chips", True, SOFT_GOLD), (card_x + 50, card_y + 14))
        SCREEN.blit(get_font(34).render(f"{player_chips}", True, WHITE), (card_x + 50, card_y + 36))
        SCREEN.blit(get_font(20).render("AI chips", True, SOFT_GOLD), (card_x + card_w - 140, card_y + 14))
        SCREEN.blit(get_font(34).render(f"{ai_chips}", True, WHITE), (card_x + card_w - 140, card_y + 36))

        if pres == "wins" and ares == "wins":
            summary = "Both beat the dealer"
        elif pres == "wins":
            summary = "Player wins"
        elif ares == "wins":
            summary = "AI wins"
        elif pres == "pushes" and ares == "pushes":
            summary = "Both tie"
        elif pres == "pushes" or ares == "pushes":
            summary = "Push"
        else:
            summary = "Dealer wins"

        summ_surf = get_font(30).render(summary, True, SOFT_GOLD)
        SCREEN.blit(summ_surf, summ_surf.get_rect(center=(x + w // 2, card_y - 30)))

        btn_y = card_y + card_h + 20
        restart_rect = draw_button("RESTART", x + 70, btn_y, 160, 50, YELLOW, radius=10, text_color=BROWN)
        menu_rect = draw_button("MENU", x + w - 230, btn_y, 160, 50, DARK_PANEL, radius=10, text_color=SOFT_GOLD)

        pygame.display.update()
        CLOCK.tick(FPS)

    return restart_rect, menu_rect

def draw_results_overlay_static(pres, preason, ares, areason):
    w, h = 640, 440
    x, y = WIDTH // 2 - w // 2, HEIGHT // 2 - h // 2
    pad = 28

    # PATCHED: fully redraw background
    draw_table(show_chips=True)
    deck_vis.draw_deck()
    draw_all_hands(dealer_revealed)

    # dim overlay
    dim = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
    dim.fill((0, 0, 0, 140))
    SCREEN.blit(dim, (0, 0))

    panel = pygame.Surface((w, h), pygame.SRCALPHA)
    border_radius = 20

    # 1. Base fill using a single rounded rect (no leak)
    base_color = (18, 50, 26, 245)
    pygame.draw.rect(panel, base_color, (0, 0, w, h), border_radius=border_radius)

    # 2. Apply gentle inner gradient overlay that respects the mask
    grad = pygame.Surface((w, h), pygame.SRCALPHA)
    for yy in range(h):
        fade = int(40 * (yy / h))  # subtle vertical darkening
        pygame.draw.rect(grad, (0, 0, 0, fade), (0, yy, w, 1))
    panel.blit(grad, (0, 0))

    # 3. Gold border
    pygame.draw.rect(panel, SOFT_GOLD, (1, 1, w - 2, h - 2), 3, border_radius=border_radius)

    SCREEN.blit(panel, (x, y))

    title = get_font(50).render("Round Results", True, YELLOW)
    SCREEN.blit(title, title.get_rect(center=(x + w // 2, y + 55)))
    pygame.draw.line(SCREEN, (255, 255, 255, 40), (x + pad, y + 95), (x + w - pad, y + 95), 1)

    cmap = {"wins": (100, 220, 140), "loses": (230, 90, 90), "pushes": (240, 190, 60), "sat out": (180, 180, 180)}
    left = x + 55
    top = y + 130
    gap = 48

    dealer_val = dealer_hand.get_value()
    dealer_surf = get_font(28).render(f"Dealer total: {dealer_val}", True, (230,230,230))
    SCREEN.blit(dealer_surf, (left, top))

    player_val = player_hand.get_value()
    ai_val = ai_hand.get_value()
    player_color = cmap.get(pres, WHITE)
    ai_color = cmap.get(ares, WHITE)

    player_text = f"Player: {player_val}" if pres != "sat out" else "Player sat out"
    ai_text = f"AI: {ai_val}" if ares != "sat out" else "AI sat out"

    SCREEN.blit(get_font(26).render(player_text, True, player_color), (left, top + gap))
    SCREEN.blit(get_font(26).render(ai_text, True, ai_color), (left, top + gap * 2))

    bx = x + w - 140
    def badge(label, color, bx, by):
        w2, h2 = 110, 36
        rect = pygame.Rect(bx, by, w2, h2)
        pygame.draw.rect(SCREEN, color, rect, border_radius=10)
        pygame.draw.rect(SCREEN, (0,0,0), rect, 2, border_radius=10)
        txt = get_font(22).render(label, True, (10,10,10))
        SCREEN.blit(txt, txt.get_rect(center=rect.center))
    badge("DEALER", (147, 225, 247), bx, top - 4)
    # Player badge
    # PATCHED: bust detection first
    if "bust" in preason.lower():
        player_label = "BUSTS"
    elif pres == "pushes":
        player_label = "PUSH"
    else:
        player_label = pres.upper()

    ai_label = "PUSH" if ares == "pushes" else (
        "BUSTS" if "busts" in areason.lower() else ares.upper()
    )

    badge(player_label, player_color, bx, top + gap - 4)
    badge(ai_label, ai_color, bx, top + gap * 2 - 4)

    card_w, card_h = w - 60, 96
    card_x, card_y = x + 30, y + h - card_h - 80
    card_surf = pygame.Surface((card_w, card_h), pygame.SRCALPHA)
    border_radius_card = 0
    for yy in range(card_h):
        t2 = yy / max(1, card_h - 1)
        r = int(40 * (1 - t2) + 24 * t2)
        g = int(30 * (1 - t2) + 20 * t2)
        b = int(20 * (1 - t2) + 10 * t2)
        pygame.draw.rect(card_surf, (r, g, b, 230), (0, yy, card_w, 1), border_radius=border_radius_card)
    pygame.draw.rect(card_surf, (255,255,255,30), (1, 1, card_w - 2, card_h - 2), 1, border_radius=border_radius_card)
    SCREEN.blit(card_surf, (card_x, card_y))

    SCREEN.blit(get_font(20).render("Player chips", True, SOFT_GOLD), (card_x + 50, card_y + 14))
    SCREEN.blit(get_font(34).render(f"{player_chips}", True, WHITE), (card_x + 50, card_y + 36))
    SCREEN.blit(get_font(20).render("AI chips", True, SOFT_GOLD), (card_x + card_w - 140, card_y + 14))
    SCREEN.blit(get_font(34).render(f"{ai_chips}", True, WHITE), (card_x + card_w - 140, card_y + 36))

    if pres == "wins" and ares == "wins":
        summary = "Both beat the dealer"
    elif pres == "wins":
        summary = "Player wins"
    elif ares == "wins":
        summary = "AI wins"
    elif pres == "pushes" and ares == "pushes":
        summary = "Both tie"
    elif pres == "pushes" or ares == "pushes":
        summary = "Push"
    else:
        summary = "Dealer wins"

    summ_surf = get_font(30).render(summary, True, SOFT_GOLD)
    SCREEN.blit(summ_surf, summ_surf.get_rect(center=(x + w // 2, card_y - 30)))

    btn_y = card_y + card_h + 20
    restart_rect = draw_button("RESTART", x + 70, btn_y, 160, 50, YELLOW, radius=10, text_color=BROWN)
    menu_rect = draw_button("MENU", x + w - 230, btn_y, 160, 50, DARK_PANEL, radius=10, text_color=SOFT_GOLD)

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

    # draw music controls on main menu as well
    mute_btn, slider_btn, slider_box, slider_handle = draw_music_controls()

    button_width, button_height = 250, 60
    rects = []
    for (x, y, text) in button_positions:
        hover = (x <= mouse_pos[0] <= x + button_width and y <= mouse_pos[1] <= y + button_height)
        w, h = (int(button_width * 1.05), int(button_height * 1.05)) if hover else (button_width, button_height)
        color = YELLOW if hover else GREY
        color = YELLOW if hover else DARK_PANEL
        text_color = BLACK if hover else SOFT_GOLD
        rect = draw_button(text, x - (w - button_width)//2, y - (h - button_height)//2, w, h, color, radius=12, text_color=text_color)
        rects.append(rect)
    return rects, (mute_btn, slider_btn, slider_box, slider_handle)

def main_menu_animated():
    menu_options = ["START GAME", "OPTIONS", "QUIT"]
    button_w, button_h = 250, 60
    spacing = 20
    start_y = 250
    button_positions = [(-button_w, start_y + i*(button_h+spacing), menu_options[i]) for i in range(len(menu_options))]
    targets = [(WIDTH//2 - button_w//2, start_y + i*(button_h+spacing), menu_options[i]) for i in range(len(menu_options))]
    t_title_shimmer = 0
    speed = 0.1

    global slider_open, slider_dragging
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
                # music controls in main menu
                if mute_btn and mute_btn.collidepoint(event.pos):
                    global music_enabled
                    music_enabled = not music_enabled
                    if music_enabled:
                        try:
                            pygame.mixer.music.set_volume(music_volume)
                        except Exception:
                            pass
                    else:
                        try:
                            pygame.mixer.music.set_volume(0)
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
                            global player_chips, ai_chips, bets_settled, results_texts
                            player_chips = starting_chips
                            ai_chips = starting_chips
                            bets_settled = False
                            results_texts = None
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
            # keep handle following mouse outside of event for smoothness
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

def betting_phase():
    global player_bet, ai_bet, game_state, player_chips, ai_chips
    global player_sits_out, ai_sits_out

    player_bet = max(MIN_BET, min(player_bet, player_chips)) if player_chips > 0 else 0
    ai_bet = 0
    player_sits_out = False
    ai_sits_out = False

    ai_decision_time = random.uniform(1.0, 2.0)
    ai_timer = 0.0
    ai_thinking = True
    ai_message = "AI is thinking"

    betting_done = False

    target_bet = player_bet
    display_bet = float(player_bet)
    pulse_t = 0.0

    while not betting_done:
        SCREEN.fill(GREEN)
        SCREEN.blit(TABLE_VIGNETTE, (0, 0))

        panel_w, panel_h = 520, 340
        panel_x = WIDTH // 2 - panel_w // 2
        panel_y = HEIGHT // 2 - panel_h // 2 - 15

        glass = pygame.Surface((panel_w, panel_h), pygame.SRCALPHA)
        for y in range(panel_h):
            g = int(70 + 60 * (y / panel_h))
            pygame.draw.line(glass, (0, g, 0, 240), (0, y), (panel_w, y))
        pygame.draw.rect(glass, (255, 220, 100, 40), (0, 0, panel_w, panel_h))
        pygame.draw.rect(glass, SOFT_GOLD, (0, 0, panel_w, panel_h), 2, border_radius=14)
        SCREEN.blit(glass, (panel_x, panel_y))

        draw_text("Betting Phase", 54, YELLOW, WIDTH // 2 - 165, panel_y + 30)
        draw_text("Your Bet", 30, WHITE, WIDTH // 2 - 60, panel_y + 100)

        # Animate bet change smoothly
        if abs(display_bet - target_bet) < 1:
            display_bet = target_bet
        else:
            display_bet += (target_bet - display_bet) * 0.2

        if player_sits_out:
            # Clean and balanced "SIT OUT" badge
            label = "SIT OUT"
            badge_w, badge_h = 140, 50
            badge_x = WIDTH // 2 - badge_w // 2
            badge_y = panel_y + 135
            badge_rect = pygame.Rect(badge_x, badge_y, badge_w, badge_h)

            # Draw background
            pygame.draw.rect(SCREEN, (55, 40, 25), badge_rect, border_radius=10)
            pygame.draw.rect(SCREEN, SOFT_GOLD, badge_rect, 2, border_radius=10)

            # Gentle inner shadow and glow
            shadow = pygame.Surface((badge_w, badge_h), pygame.SRCALPHA)
            pygame.draw.rect(shadow, (255, 220, 80, 30), shadow.get_rect(), border_radius=10)
            SCREEN.blit(shadow, (badge_x, badge_y))

            # Text styling
            txt = get_font(30).render(label, True, (255, 210, 80))
            txt_rect = txt.get_rect(center=badge_rect.center)
            SCREEN.blit(txt, txt_rect)

        else:
            bet_str = str(int(display_bet))
            bet_col = (255, 230, 90)
            bet_surf = get_font(48).render(bet_str, True, bet_col)
            SCREEN.blit(bet_surf, bet_surf.get_rect(center=(WIDTH // 2, panel_y + 165)))

        hover = pygame.mouse.get_pos()

        def animated_button(label, cx, cy, w=80, h=60, active=False):
            rect = pygame.Rect(cx - w // 2, cy - h // 2, w, h)
            inside = rect.collidepoint(hover)
            t = pygame.time.get_ticks() / 300.0
            pulse = (math.sin(t) * 0.5 + 0.5) * 0.15
            scale = 1.05 if inside else 1.0
            color = YELLOW if active else DARK_PANEL
            if inside:
                color = tuple(min(255, int(c + 50 * pulse)) for c in color)
            rect_scaled = pygame.Rect(rect.centerx - w * scale / 2, rect.centery - h * scale / 2, w * scale, h * scale)
            pygame.draw.rect(SCREEN, color, rect_scaled, border_radius=10)
            pygame.draw.rect(SCREEN, SOFT_GOLD, rect_scaled, 2, border_radius=10)
            txt = get_font(26).render(label, True, BLACK if active else SOFT_GOLD)
            SCREEN.blit(txt, txt.get_rect(center=rect_scaled.center))
            return rect_scaled

        minus_btn = animated_button("–", WIDTH // 2 - 120, panel_y + 160)
        plus_btn = animated_button("+", WIDTH // 2 + 120, panel_y + 160)
        sitout_btn = animated_button("Sit Out", WIDTH // 2, panel_y + 245, 180, 55, player_sits_out)

        # Confirm button glow
        pulse_t += 0.06
        glow = 30 + 25 * abs(math.sin(pulse_t))
        confirm_rect = pygame.Rect(WIDTH // 2 - 110, panel_y + 295, 220, 55)
        g_col = min(255, 210 + int(glow))
        pygame.draw.rect(SCREEN, (255, g_col, 80), confirm_rect, border_radius=10)
        pygame.draw.rect(SCREEN, (255, 240, 170), confirm_rect, 2, border_radius=10)
        txt = get_font(28).render("Confirm Bet", True, BLACK)
        SCREEN.blit(txt, txt.get_rect(center=confirm_rect.center))

        # Animated AI thinking message (no dots after decision)
        if ai_thinking:
            dots = int((pygame.time.get_ticks() / 400) % 4)
            msg = ai_message + "." * dots
        else:
            msg = ai_message
        draw_text(msg, 30, WHITE, 60, 60)

        # Chip box
        chip_box = pygame.Surface((270, 80), pygame.SRCALPHA)
        pygame.draw.rect(chip_box, (0, 0, 0, 170), (0, 0, 270, 80), border_radius=10)
        pygame.draw.rect(chip_box, SOFT_GOLD, (0, 0, 270, 80), 2, border_radius=10)
        SCREEN.blit(chip_box, (40, HEIGHT - 125))
        draw_text(f"Player Chips: {player_chips}", 25, WHITE, 52, HEIGHT - 110)
        draw_text(f"AI Chips: {ai_chips}", 25, WHITE, 52, HEIGHT - 82)

        # === Events ===
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit()
                sys.exit()

            elif event.type == pygame.MOUSEBUTTONDOWN:
                if minus_btn.collidepoint(event.pos):
                    player_sits_out = False
                    if player_chips > 0:
                        target_bet = max(MIN_BET, player_bet - BET_STEP)
                        player_bet = target_bet
                        player_bet = min(player_bet, player_chips, MAX_BET)
                elif plus_btn.collidepoint(event.pos):
                    player_sits_out = False
                    if player_chips > 0:
                        target_bet = min(player_chips, player_bet + BET_STEP, MAX_BET)
                        player_bet = target_bet
                        player_bet = max(player_bet, MIN_BET)
                elif sitout_btn.collidepoint(event.pos):
                    player_sits_out = not player_sits_out
                    if player_sits_out:
                        target_bet = 0
                    else:
                        target_bet = max(MIN_BET, min(player_bet or MIN_BET, player_chips, MAX_BET))
                    player_bet = target_bet
                elif confirm_rect.collidepoint(event.pos) and not ai_thinking:
                    if player_sits_out or player_chips <= 0:
                        player_bet = 0
                    else:
                        player_bet = int(max(MIN_BET, min(player_bet, player_chips, MAX_BET)))
                        player_chips = max(0, player_chips - player_bet)
                    betting_done = True

        # AI decision logic
        if ai_thinking:
            ai_timer += CLOCK.get_time() / 1000.0
            if ai_timer >= ai_decision_time:
                ai_thinking = False
                if ai_chips <= 0:
                    ai_bet = 0
                    ai_message = "AI skips this round"
                    ai_sits_out = True
                elif random.random() < 0.15:
                    ai_bet = 0
                    ai_message = "AI decides to sit out this round"
                    ai_sits_out = True
                else:
                    raw = int(ai_chips * random.uniform(0.1, 0.3))
                    ai_bet = max(MIN_BET, raw)
                    ai_bet = min(ai_bet, ai_chips, MAX_BET)
                    if ai_chips < MIN_BET:
                        ai_bet = ai_chips
                    if ai_bet <= 0:
                        ai_bet = 0
                        ai_sits_out = True
                        ai_message = "AI skips this round"
                    else:
                        ai_message = f"AI bets {ai_bet} chips"
                        ai_sits_out = False

        pygame.display.update()
        CLOCK.tick(FPS)

    if ai_bet > 0:
        ai_bet = int(max(0, min(ai_bet, ai_chips)))
        ai_chips = max(0, ai_chips - ai_bet)

    game_state = "PLAYING"

def restart_game_fresh():
    global player_sits_out, ai_sits_out
    global bets_settled, results_texts
    global ai_bet, player_bet
    global results_animation_done

    player_sits_out = False
    ai_sits_out = False
    ai_bet = 0
    player_bet = MIN_BET

    bets_settled = False
    results_texts = None
    results_animation_done = False

    global deck, deck_vis, player_turn, ai_done, dealer_done, dealer_revealed, game_state
    reshuffle_deck()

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

# PATCHED: real blackjack deck from the beginning
reshuffle_deck()

dealer_revealed = False
ai_done = False
dealer_done = False
game_state = "PLAYING"
results_alpha = 0
results_animation_done = False
results_overlay_rects = (None, None)

if main_menu_animated() == "start":
    game_state = "BETTING"

def deal_new_round():
    global player_turn, ai_done, dealer_done, dealer_revealed
    player_turn = True
    ai_done = False
    dealer_done = False
    dealer_revealed = False

    # Clear hands before dealing
    player_hand.cards.clear()
    ai_hand.cards.clear()
    dealer_hand.cards.clear()

    # Player cards (if active)
    if not player_sits_out:
        animate_card_draw(player_hand, get_next_card(), hidden=False, show_face_immediately=True)
        animate_card_draw(player_hand, get_next_card(), hidden=False, show_face_immediately=True)
    else:
        player_turn = False

    # AI cards (if active)
    if not ai_sits_out:
        animate_card_draw(ai_hand, get_next_card(), hidden=False, show_face_immediately=True)
        animate_card_draw(ai_hand, get_next_card(), hidden=False, show_face_immediately=True)
    else:
        ai_done = True

    # Dealer cards
    animate_card_draw(dealer_hand, get_next_card(), hidden=False, show_face_immediately=True)
    animate_card_draw(dealer_hand, get_next_card(), hidden=True)

    # If naturals occur, settle bets once and store results
    check_natural_blackjack()

def draw_all_hands(reveal_dealer=False, skip_map=None):
    skip_map = skip_map or {}
    dealer_hand.draw(reveal_all=reveal_dealer, skip_indices=skip_map.get(dealer_hand, set()))
    ai_hand.draw(skip_indices=skip_map.get(ai_hand, set()))
    player_hand.draw(skip_indices=skip_map.get(player_hand, set()))

def check_natural_blackjack():
    # PATCHED: ensure animations reset every time naturals end a round
    global results_animation_done
    results_animation_done = False

    global game_state, dealer_revealed, ai_done, dealer_done, player_turn, bets_settled, results_texts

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

        # settle bets exactly once and store results
        if not bets_settled:
            results_texts = apply_bets()
            bets_settled = True

        bets_settled = True
        game_state = "RESULTS"

running = True
while running:
    draw_table(show_chips=(game_state not in {"MENU", "BETTING"}))

    # Handle betting phase before playing
    if game_state == "BETTING":
        betting_phase()
        if player_sits_out:
            # Player sits out, only AI plays this round
            deal_new_round()
            player_turn = False
        else:
            deal_new_round()
        if game_state != "RESULTS":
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
        if not bets_settled or results_texts is None:
            results_texts = apply_bets()
            bets_settled = True

        pres, preason, ares, areason = results_texts

        if not results_animation_done:
            # Run animation once
            results_overlay_rects = draw_results_overlay(pres, preason, ares, areason)
            results_animation_done = True
        else:
            # Draw static overlay afterwards
            results_overlay_rects = draw_results_overlay_static(pres, preason, ares, areason)

        rr, mr = results_overlay_rects

    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            running = False

        elif event.type == pygame.MOUSEBUTTONDOWN:
            # music toggle
            if mute_btn and mute_btn.collidepoint(event.pos):
                music_enabled = not music_enabled
                if music_enabled:
                    try:
                        pygame.mixer.music.set_volume(music_volume)
                    except Exception:
                        pass
                else:
                    try:
                        pygame.mixer.music.set_volume(0)
                    except Exception:
                        pass

            # open/close slider
            if slider_btn and slider_btn.collidepoint(event.pos):
                slider_open = not slider_open
                slider_dragging = False

            # click slider bar or handle
            if slider_box and slider_box.collidepoint(event.pos):
                rel_x = event.pos[0] - slider_box.x
                update_music_volume(rel_x / slider_box.width)
                slider_dragging = True

            if slider_handle and slider_handle.collidepoint(event.pos):
                slider_dragging = True

            # game UI
            if game_state == "PLAYING":
                if menu_button and menu_button.collidepoint(event.pos):
                    fade_to_black()
                    if main_menu_animated() == "start":
                        restart_game_fresh()
                    fade_from_black()

                if player_turn and hit_button and hit_button.collidepoint(event.pos):
                    animate_card_draw(player_hand, get_next_card(), hidden=False, show_face_immediately=True)
                    if player_hand.get_value() > 21:
                        player_turn = False

                if player_turn and stand_button and stand_button.collidepoint(event.pos):
                    player_turn = False

            if game_state == "RESULTS":
                if rr and rr.collidepoint(event.pos):
                    # RESTART button
                    restart_game_fresh()
                    results_alpha = 0
                    # After restart, go to betting
                    results_animation_done = False
                    game_state = "BETTING"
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
            # settle bets exactly once and store results
            results_texts = apply_bets()
            bets_settled = True
            game_state = "RESULTS"
            results_alpha = 0

    pygame.display.update()
    CLOCK.tick(FPS)

pygame.quit()
