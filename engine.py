import pygame
import sys
import os
import json
import math
import random
import time
import array
import shutil


os.chdir(os.path.dirname(os.path.abspath(__file__)))

PLAY_ONLY = "--play" in sys.argv

pygame.mixer.pre_init(22050, -16, 1, 512)
pygame.init()
pygame.key.set_repeat(280, 22)

BASE_WIDTH, BASE_HEIGHT = 1280, 720
WIDTH, HEIGHT = BASE_WIDTH, BASE_HEIGHT
NAV_WIDTH = 150
PANEL_WIDTH = 426
UI_WIDTH = 0 if PLAY_ONLY else PANEL_WIDTH
WORLD_WIDTH = 10000
WORLD_HEIGHT = 10000
TILE_SIZE = 40
MIN_TILE = 10
MAX_TILE = 200
SPRITE_SIZE = 16
ANIMATION_FRAMES = 4
ANIMATION_SPEED = 0.12
PROJECT_FILE = "project.json"
AUTOSAVE_FILE = "autosave.json"
STATE_FILE = "state.json"
SPRITE_FILE = "player_spritesheet.png"
SOUND_DIR = "sounds"
SLOT_FILES = ["project_slot1.json", "project_slot2.json", "project_slot3.json"]
DEFAULT_BG = (26, 26, 36)

SLIDER_START_X = UI_WIDTH + 40
SLIDER_GAP = 250
SLIDER_WIDTH = 210

fps_options = [0, 30, 60, 144, 180, 240, 360]
fps_index = 3
target_fps = fps_options[fps_index]
show_fps = False
show_debug = False
show_help = False
vsync_enabled = True
is_fullscreen = False
menu_state = "main"

project_name = "MY GAME"
game_view = "top"

screen = pygame.display.set_mode((WIDTH, HEIGHT), pygame.RESIZABLE, vsync=1)
try:
    pygame.display.set_icon(pygame.image.load("logo.png"))
except (pygame.error, FileNotFoundError):
    pass
pygame.display.set_caption("LSD ENGINE")
clock = pygame.time.Clock()

font = pygame.font.Font(None, 24)
small_font = pygame.font.Font(None, 19)
tiny_font = pygame.font.Font(None, 16)
title_font = pygame.font.Font(None, 56)

font_cache = {}

def get_font(size):
    if size not in font_cache:
        font_cache[size] = pygame.font.Font(None, size)
    return font_cache[size]

player_pos = pygame.Vector2(WORLD_WIDTH // 2, WORLD_HEIGHT // 2)
player_speed = 220
camera = pygame.Vector2()
zoom = 1.0

scenes = {}
current_scene = 1
variables = {}
floors = {}
objects = {}
triggers = {}
ui_elements = {}
next_id = 1

editor_mode = True
editor_tab = "world"
paused = False
running = True
show_grid = True
snap = True
rect_mode = False
brush_size = 1
rect_anchor = None
selection = None
field_edit = None
clipboard = []
undo_stack = []
redo_stack = []
autosave_timer = 0.0
inspector_scroll = 0
script_scroll = 0
pick_mode = None
slider_dragging = None
script_target = "main"
data_page = "vars"

ui_selected = None
ui_drag = None
ui_resize = False
ui_tool = "select"

selected_type = "floor"

color_r = 200
color_g = 50
color_b = 50
recent_colors = []

palette = [
    (255, 255, 255), (0, 0, 0), (255, 0, 0), (255, 128, 0),
    (255, 255, 0), (0, 255, 0), (0, 255, 255), (0, 128, 255),
    (0, 0, 255), (128, 0, 255), (255, 0, 255), (255, 128, 128),
    (128, 64, 0), (128, 128, 128), (200, 200, 200), (40, 40, 60)
]
palette_index = 2

animation_directions = ["down", "left", "right", "up"]
animation_rows = {"down": 0, "left": 1, "right": 2, "up": 3}

sprite_frames = [
    [pygame.Surface((SPRITE_SIZE, SPRITE_SIZE), pygame.SRCALPHA) for _ in range(ANIMATION_FRAMES)]
    for _ in range(4)
]

for _d in range(4):
    for _f in range(ANIMATION_FRAMES):
        _s = sprite_frames[_d][_f]
        pygame.draw.rect(_s, (235, 235, 245, 255), (4, 2, 8, 8))
        pygame.draw.rect(_s, (90, 140, 220, 255), (3, 10, 10, 5))
        pygame.draw.rect(_s, (20, 20, 30, 255), (6, 5, 1, 2))
        pygame.draw.rect(_s, (20, 20, 30, 255), (9, 5, 1, 2))
        if _f % 2:
            pygame.draw.rect(_s, (60, 60, 90, 255), (3 if _f == 1 else 10, 14, 3, 2))

sprite_direction = "down"
animation_frame = 0
animation_timer = 0
moving = False

sprite_editor_direction = 0
sprite_editor_frame = 0
sprite_editor_zoom = 24
sprite_onion = True
sprite_clipboard = None

cutscene = None
dialogue_text = ""
dialogue_speaker = ""
dialogue_active = False
dialogue_timer = 0.0
dialogue_shown = 0.0
dialogue_choices = []
dialogue_glitch = 0.0
pending_goto = 0
pending_script = []

active_scripts = []
script_clipboard = []
particles = []
day_time = 0.0
ambient = 25
ambient_base = 115
day_locked = True
ambient_override = 25
ambient_backup = 25

banner_text = ""
banner_timer = 0.0
chaser_cd = 0.0

fx_state = {"wobble": 0.0, "shake": 0.0, "chroma": 0.0, "tunnel": 0.0, "mirror": 0.0, "hue": 0.0, "glitch": 0.0}
fx_timers = {key: 0.0 for key in fx_state}

sounds = {}
sound_cache = {}
sound_name_buf = ""

fps_value = 0.0
status_message = ""
status_timer = 0.0

LIGHT_GRAD = None

BLOCK_SPECS = {
    "say": [("a", "SPEAKER", 84), ("b", "TEXT", 176)],
    "rsay": [("a", "SPEAKER", 84), ("b", "TEXTS A|B|C", 176)],
    "choice": [("a", "OPTION", 84), ("b", "RESPONSE", 84), ("c", "GOTO", 44)],
    "set": [("a", "VAR", 90), ("b", "VALUE", 90)],
    "add": [("a", "VAR", 90), ("b", "AMOUNT", 90)],
    "if": [("a", "VAR", 84), ("b", "OP", 44), ("c", "VALUE", 84)],
    "fx": [("a", "FX", 84), ("b", "POWER", 48), ("c", "SECS", 48)],
    "sound": [("a", "NAME", 120)],
    "warp": [("a", "SCENE ID", 80)],
    "rwarp": [("a", "SCENES 2,3,4", 140)],
    "teleport": [("a", "X", 80), ("b", "Y", 80)],
    "wait": [("a", "SECONDS", 80)],
    "shake": [("a", "POWER", 60), ("b", "SECS", 60)],
    "ambient": [("a", "VALUE", 80)],
    "log": [("a", "TEXT", 150)],
    "end": []
}

BLOCK_ORDER = ["say", "rsay", "choice", "if", "set", "add", "fx", "sound", "warp", "rwarp", "teleport", "wait", "shake", "ambient", "log", "end"]
OPS = ["==", "!=", ">", "<", ">=", "<="]
OBJECT_TYPES = ["wall", "teleport", "light", "emitter", "decoration", "chaser"]
PLACEABLE = ("wall", "teleport", "light", "emitter", "decoration", "chaser")

def clamp(value, low, high):
    return max(low, min(high, value))

def current_color():
    return (int(clamp(color_r, 0, 255)), int(clamp(color_g, 0, 255)), int(clamp(color_b, 0, 255)))

def push_recent(rgb):
    if rgb in recent_colors:
        recent_colors.remove(rgb)
    recent_colors.insert(0, rgb)
    while len(recent_colors) > 12:
        recent_colors.pop()

def set_color(rgb, remember=True):
    global color_r, color_g, color_b, palette_index
    rgb = tuple(int(clamp(c, 0, 255)) for c in rgb)
    if remember and (color_r, color_g, color_b) != rgb:
        push_recent((color_r, color_g, color_b))
    color_r, color_g, color_b = rgb
    palette_index = -1

def build_light_gradient():
    global LIGHT_GRAD
    size = 256
    surf = pygame.Surface((size, size), pygame.SRCALPHA)
    surf.fill((0, 0, 0, 0))
    half = size // 2
    for r in range(half, 0, -1):
        a = int(255 * (1.0 - r / half) ** 1.5)
        pygame.draw.circle(surf, (0, 0, 0, a), (half, half), r)
    LIGHT_GRAD = surf

build_light_gradient()

def set_status(text):
    global status_message, status_timer
    status_message = text
    status_timer = 2.5

def show_val(value):
    try:
        number = float(value)
        if number == int(number):
            return str(int(number))
        return f"{number:.2f}"
    except (TypeError, ValueError, OverflowError):
        return str(value)

def fmt(text):
    out = str(text)
    for name, value in variables.items():
        key = "{" + name + "}"
        if key in out:
            out = out.replace(key, show_val(value))
    return out

def make_tone(freq=440, ms=140, vol=0.3):
    rate = 22050
    count = int(rate * ms / 1000)
    buf = array.array("h")
    for i in range(max(1, count)):
        env = 1.0 - (i / max(1, count))
        buf.append(int(32767 * vol * env * math.sin(math.tau * freq * i / rate)))
    return pygame.mixer.Sound(buffer=buf.tobytes())

IMAGE_DIR = "images"
IMAGE_TYPES = (".png", ".jpg", ".jpeg", ".bmp", ".gif")
SOUND_TYPES = (".wav", ".ogg", ".mp3")
SOUND_SLOTS = [("step", "Footsteps"), ("talk", "Someone talks"), ("choose", "Picking an answer"),
               ("room", "Entering a room"), ("monster", "Monster catches you"), ("click", "Editor buttons"),
               ("music", "Background music")]
BUILTIN_SOUNDS = ("builtin:soft step", "builtin:grass", "builtin:wood", "builtin:stone", "builtin:water",
                  "builtin:blip", "builtin:ding", "builtin:whoosh", "builtin:growl")

def default_audio():
    chosen = {"step": ("builtin:soft step", 0.4), "talk": ("builtin:blip", 0.4), "choose": ("builtin:ding", 0.4),
              "room": ("builtin:whoosh", 0.3), "monster": ("builtin:growl", 0.6), "click": ("", 0.3), "music": ("", 0.5)}
    data = {k: {"name": n, "volume": v} for k, (n, v) in chosen.items()}
    data["step_gap"] = 0.32
    return data

audio = default_audio()
images = {}
image_cache = {}
step_timer = 0.0
music_now = None

def make_builtin(name):
    rate = 22050
    kind = name.split(":", 1)[1]
    
    ms, f0, f1, noise, smooth = {"soft step": (70, 110, 70, 0.7, 0.85), "grass": (110, 0, 0, 1.0, 0.45),
        "wood": (80, 220, 140, 0.35, 0.7), "stone": (55, 500, 300, 0.6, 0.2), "water": (160, 300, 700, 0.6, 0.8),
        "blip": (60, 620, 620, 0.0, 0.0), "ding": (240, 880, 880, 0.0, 0.0), "whoosh": (320, 150, 600, 0.5, 0.9),
        "growl": (500, 90, 55, 0.5, 0.8)}.get(kind, (100, 440, 440, 0.0, 0.0))
    rng = random.Random(kind)
    count = int(rate * ms / 1000)
    buf = array.array("h")
    phase = low = 0.0
    for i in range(count):
        t = i / count
        phase += math.tau * (f0 + (f1 - f0) * t) / rate
        low = low * smooth + rng.uniform(-1, 1) * (1 - smooth)
        value = math.sin(phase) * (1 - noise) + clamp(low * 2.5, -1, 1) * noise
        env = min(1.0, i / 60) * (1 - t) ** 1.6
        buf.append(int(15000 * value * env))
    return pygame.mixer.Sound(buffer=buf.tobytes())

def scan_sounds():
    sounds.clear()
    os.makedirs(SOUND_DIR, exist_ok=True)
    for name in os.listdir(SOUND_DIR):
        if name.lower().endswith(SOUND_TYPES):
            try:
                sounds[os.path.splitext(name)[0]] = pygame.mixer.Sound(os.path.join(SOUND_DIR, name))
            except pygame.error:
                pass

def play_sound(name, volume=0.6):
    if not name:
        return
    sound = sounds.get(name)
    if sound is None:
        sound = sound_cache.get(name)
    try:
        if sound is None:
            if name.startswith("builtin:"):
                sound = make_builtin(name)
            else:
                rng = random.Random(name)
                sound = make_tone(rng.randint(160, 900), rng.randint(90, 260), 0.18)
            sound_cache[name] = sound
        sound.set_volume(clamp(volume, 0.0, 1.0))
        sound.play()
    except pygame.error:
        pass

def play_slot(slot, override=""):
    play_sound(override or audio[slot]["name"], audio[slot]["volume"])

def start_music(name, force=False):
    global music_now
    if name == music_now and not force:
        return
    music_now = name
    try:
        pygame.mixer.music.stop()
        for ext in SOUND_TYPES:
            for file in (os.listdir(SOUND_DIR) if name else []):
                if file.lower() == (name + ext).lower():
                    pygame.mixer.music.load(os.path.join(SOUND_DIR, file))
                    pygame.mixer.music.set_volume(audio["music"]["volume"])
                    pygame.mixer.music.play(-1)
                    return
    except (pygame.error, OSError) as error:
        print(error)

def room_music():
    start_music(scenes[current_scene].get("music") or audio["music"]["name"])

def copy_into(path, folder, kinds):
    base, ext = os.path.splitext(os.path.basename(path))
    if ext.lower() not in kinds:
        set_status("That kind of file will not work here.")
        return ""
    os.makedirs(folder, exist_ok=True)
    name = base + ext.lower()
    number = 2
    while os.path.exists(os.path.join(folder, name)):
        name = f"{base}_{number}{ext.lower()}"
        number += 1
    try:
        shutil.copyfile(path, os.path.join(folder, name))
    except OSError as error:
        print(error)
        set_status("Could not copy that file.")
        return ""
    return name

def scan_images():
    images.clear()
    image_cache.clear()
    os.makedirs(IMAGE_DIR, exist_ok=True)
    for name in os.listdir(IMAGE_DIR):
        if name.lower().endswith(IMAGE_TYPES):
            try:
                images[name] = pygame.image.load(os.path.join(IMAGE_DIR, name)).convert_alpha()
            except pygame.error as error:
                print(error)

def scaled_image(name, w, h):
    key = (name, w, h)
    if key not in image_cache:
        if len(image_cache) > 500:
            image_cache.clear()
        source = images.get(name)
        if source is None:
            surface = pygame.Surface((w, h), pygame.SRCALPHA)
            surface.fill((255, 0, 255, 255))
        else:
            surface = pygame.transform.scale(source, (w, h))
        image_cache[key] = surface
    return image_cache[key]

def fit_surface(surface, size):
    w, h = surface.get_size()
    scale = size / max(1, max(w, h))
    return pygame.transform.scale(surface, (max(1, int(w * scale)), max(1, int(h * scale))))

def apply_settings():
    global screen, WIDTH, HEIGHT
    if is_fullscreen:
        info = pygame.display.Info()
        WIDTH, HEIGHT = info.current_w, info.current_h
        screen = pygame.display.set_mode((WIDTH, HEIGHT), pygame.FULLSCREEN, vsync=1 if vsync_enabled else 0)
    else:
        screen = pygame.display.set_mode((WIDTH, HEIGHT), pygame.RESIZABLE, vsync=1 if vsync_enabled else 0)
    update_camera()

def world_to_screen(pos):
    return (int((pos[0] - camera.x) * zoom) + UI_WIDTH, int((pos[1] - camera.y) * zoom))

def screen_to_world(pos):
    return ((pos[0] - UI_WIDTH) / zoom + camera.x, pos[1] / zoom + camera.y)

def rect_to_screen(rect):
    return pygame.Rect(int((rect.x - camera.x) * zoom) + UI_WIDTH, int((rect.y - camera.y) * zoom),
                       max(1, int(rect.width * zoom)), max(1, int(rect.height * zoom)))

def get_camera_view():
    vw = max(1, screen.get_width() - UI_WIDTH)
    vh = max(1, screen.get_height())
    return pygame.Rect(int(camera.x), int(camera.y), int(vw / zoom) + 2, int(vh / zoom) + 2)

def update_camera():
    vw = max(1, screen.get_width() - UI_WIDTH)
    vh = max(1, screen.get_height())
    ww = vw / zoom
    wh = vh / zoom
    camera.x = clamp(player_pos.x - ww / 2, 0, max(0, WORLD_WIDTH - ww))
    camera.y = clamp(player_pos.y - wh / 2, 0, max(0, WORLD_HEIGHT - wh))

def ui_rect(element):
    return element["rect"].move(UI_WIDTH, 0)

def ui_local(pos):
    return (pos[0] - UI_WIDTH, pos[1])

def scene_light():
    value = scenes[current_scene].get("ambient") if current_scene in scenes else None
    return ambient_override if value is None else int(value)

def apply_scene_ambient():
    global ambient_override
    value = scenes[current_scene].get("ambient")
    ambient_override = ambient_backup if value is None else int(value)

def new_scene(name=None):
    global next_id
    scene_id = next_id
    next_id += 1
    scenes[scene_id] = {"name": name or f"SCENE {scene_id}", "floors": {}, "objects": {},
                        "triggers": {}, "ui": {}, "spawn": (WORLD_WIDTH // 2, WORLD_HEIGHT // 2),
                        "ambient": None, "bg": DEFAULT_BG}
    return scene_id

def switch_scene(scene_id, use_spawn=True):
    global current_scene, floors, objects, triggers, ui_elements, selection, ui_selected, script_target
    global inspector_scroll, script_scroll, banner_text, banner_timer
    if scene_id not in scenes:
        return
    current_scene = scene_id
    scene = scenes[scene_id]
    floors = scene["floors"]
    objects = scene["objects"]
    triggers = scene["triggers"]
    ui_elements = scene["ui"]
    selection = None
    ui_selected = None
    script_target = "main"
    inspector_scroll = 0
    script_scroll = 0
    if use_spawn:
        player_pos.update(scene["spawn"])
    if not editor_mode:
        banner_text = scene["name"]
        banner_timer = 3.0
        apply_scene_ambient()
        particles.clear()
        play_slot("room")
        room_music()
    update_camera()

def snapshot():
    return {
        "scene": current_scene,
        "floors": {i: (r[0].copy(), r[1]) for i, r in floors.items()},
        "objects": {i: dict(o, rect=o["rect"].copy()) for i, o in objects.items()},
        "triggers": {i: dict(t, rect=t["rect"].copy(), script=[dict(b) for b in t["script"]],
                             choices=[dict(c, script=[dict(b) for b in c["script"]]) for c in t["choices"]])
                     for i, t in triggers.items()},
        "ui": {i: dict(u, rect=u["rect"].copy()) for i, u in ui_elements.items()},
        "next_id": next_id
    }

def restore(state):
    global next_id, selection, ui_selected
    floors.clear()
    objects.clear()
    triggers.clear()
    ui_elements.clear()
    floors.update(state["floors"])
    objects.update(state["objects"])
    triggers.update(state["triggers"])
    ui_elements.update(state.get("ui", {}))
    next_id = max(next_id, state["next_id"])
    if selection and not entity_exists(selection):
        selection = None
    if ui_selected not in ui_elements:
        ui_selected = None

def push_undo():
    undo_stack.append(snapshot())
    if len(undo_stack) > 60:
        undo_stack.pop(0)
    redo_stack.clear()

def undo():
    if not undo_stack:
        return
    state = undo_stack.pop()
    switch_scene(state["scene"], use_spawn=False)
    redo_stack.append(snapshot())
    restore(state)
    set_status("Undone.")

def redo():
    if not redo_stack:
        return
    state = redo_stack.pop()
    switch_scene(state["scene"], use_spawn=False)
    undo_stack.append(snapshot())
    restore(state)
    set_status("Redone.")

def entity_exists(sel):
    kind, eid = sel
    return (kind == "floor" and eid in floors) or (kind == "object" and eid in objects) or (kind == "trigger" and eid in triggers)

def get_entity(sel):
    if not sel:
        return None
    kind, eid = sel
    if kind == "floor":
        return floors.get(eid)
    if kind == "object":
        return objects.get(eid)
    if kind == "trigger":
        return triggers.get(eid)
    return None

def default_hero():
    return {"file": "", "cols": 4, "rows": 4, "dirs": {"down": 0, "left": 1, "right": 2, "up": 3},
            "size": 32, "flip_left": False}

hero = default_hero()
drawn_frames = sprite_frames
hero_frames = drawn_frames

def guess_grid(w, h):
    if w == h:
        return 4, 4
    if w % h == 0:
        return w // h, 1
    for cols, rows in ((3, 4), (4, 4), (6, 4), (8, 4)):
        if w * rows == h * cols:
            return cols, rows
    return 4, 4

def build_hero():
    global hero_frames
    sheet = images.get(hero["file"]) if hero["file"] else None
    if sheet is None:
        hero_frames = drawn_frames
        return
    cols = int(clamp(hero["cols"], 1, sheet.get_width()))
    rows = int(clamp(hero["rows"], 1, sheet.get_height()))
    fw, fh = sheet.get_width() // cols, sheet.get_height() // rows
    result = []
    for direction in animation_directions:
        source = "right" if direction == "left" and hero["flip_left"] else direction
        row = int(clamp(hero["dirs"].get(source, 0), 0, rows - 1))
        frames = [sheet.subsurface((c * fw, row * fh, fw, fh)).copy() for c in range(cols)]
        if direction == "left" and hero["flip_left"]:
            frames = [pygame.transform.flip(f, True, False) for f in frames]
        result.append(frames)
    hero_frames = result

def save_sprite_sheet():
    sheet = pygame.Surface((SPRITE_SIZE * ANIMATION_FRAMES, SPRITE_SIZE * 4), pygame.SRCALPHA)
    for direction in range(4):
        for frame in range(ANIMATION_FRAMES):
            sheet.blit(drawn_frames[direction][frame], (frame * SPRITE_SIZE, direction * SPRITE_SIZE))
    pygame.image.save(sheet, SPRITE_FILE)

def load_sprite_sheet():
    if os.path.exists(SPRITE_FILE):
        try:
            sheet = pygame.image.load(SPRITE_FILE).convert_alpha()
            if sheet.get_width() >= SPRITE_SIZE * ANIMATION_FRAMES and sheet.get_height() >= SPRITE_SIZE * 4:
                for d in range(4):
                    for f in range(ANIMATION_FRAMES):
                        drawn_frames[d][f] = sheet.subsurface((f * SPRITE_SIZE, d * SPRITE_SIZE, SPRITE_SIZE, SPRITE_SIZE)).copy()
        except pygame.error:
            pass
    build_hero()

def block_dict(source):
    return {"type": source.get("type", "say"), "a": source.get("a", ""), "b": source.get("b", ""), "c": source.get("c", "")}

def serialize():
    scene_data = []
    for scene_id, scene in scenes.items():
        scene_data.append({
            "id": scene_id, "name": scene["name"],
            "spawn": [scene["spawn"][0], scene["spawn"][1]],
            "ambient": scene.get("ambient"),
            "bg": list(scene.get("bg", DEFAULT_BG)),
            "music": scene.get("music", ""), "step_sound": scene.get("step_sound", ""),
            "floors": [{"x": r[0].x, "y": r[0].y, "w": r[0].width, "h": r[0].height,
                        "color": r[1] if isinstance(r[1], str) else list(r[1])}
                       for r in scene["floors"].values()],
            "objects": [{"x": o["rect"].x, "y": o["rect"].y, "w": o["rect"].width, "h": o["rect"].height,
                         "color": list(o["color"]), "type": o["type"], "solid": o["solid"],
                         "light_radius": o["light_radius"], "link": o.get("link", 0), "image": o.get("image", ""),
                         "front": o.get("front", False), "speed": o.get("speed", 85)} for o in scene["objects"].values()],
            "triggers": [{"id": tid, "x": t["rect"].x, "y": t["rect"].y, "w": t["rect"].width, "h": t["rect"].height,
                          "action": t["action"], "target_x": t["target_x"], "target_y": t["target_y"],
                          "text": t["text"], "speaker": t["speaker"], "duration": t["duration"],
                          "once": t["once"], "cooldown": t["cooldown"], "target_scene": t["target_scene"],
                          "script": [dict(b) for b in t["script"]],
                          "choices": [dict(c, script=[dict(b) for b in c["script"]]) for c in t["choices"]]}
                         for tid, t in scene["triggers"].items()],
            "ui": [{"x": u["rect"].x, "y": u["rect"].y, "w": u["rect"].width, "h": u["rect"].height,
                    "type": u["type"], "color": list(u["color"]), "text": u["text"],
                    "text_color": list(u["text_color"]), "font_size": u["font_size"], "action": u["action"]}
                   for u in scene["ui"].values()]
        })
    saved_ambient = ambient_override if editor_mode else ambient_backup
    return {
        "version": 9, "view": game_view, "hero": hero, "audio": audio, "name": project_name, "current_scene": current_scene, "next_id": next_id,
        "player": {"x": player_pos.x, "y": player_pos.y, "speed": player_speed},
        "variables": dict(variables), "scenes": scene_data,
        "settings": {
            "tile_size": TILE_SIZE, "animation_speed": ANIMATION_SPEED, "player_speed": player_speed,
            "zoom": zoom, "brush_size": brush_size, "target_fps": target_fps, "vsync": vsync_enabled,
            "show_fps": show_fps, "color": [color_r, color_g, color_b],
            "recent": [list(c) for c in recent_colors],
            "day_locked": day_locked, "ambient": saved_ambient
        }
    }

def save_project(path=PROJECT_FILE):
    try:
        with open(path, "w") as f:
            json.dump(serialize(), f, indent=1)
        save_sprite_sheet()
        set_status("Saved.")
    except OSError as error:
        set_status("Sorry, saving did not work.")
        print(error)

def make_trigger(item):
    return {
        "rect": pygame.Rect(item["x"], item["y"], item["w"], item["h"]),
        "action": item.get("action", "script"), "target_x": item.get("target_x", player_pos.x),
        "target_y": item.get("target_y", player_pos.y), "text": item.get("text", ""),
        "speaker": item.get("speaker", ""), "duration": item.get("duration", 2.0),
        "once": item.get("once", False), "cooldown": item.get("cooldown", 1.0),
        "target_scene": item.get("target_scene", 0), "armed": True, "cooldown_timer": 0.0,
        "script": [block_dict(b) for b in item.get("script", [])],
        "choices": [{"text": c.get("text", "Option"), "response": c.get("response", ""),
                     "goto": c.get("goto", 0), "script": [block_dict(b) for b in c.get("script", [])]}
                    for c in item.get("choices", [])]
    }

def alloc_id():
    global next_id
    value = next_id
    next_id += 1
    return value

def load_project(path=PROJECT_FILE):
    global player_speed, TILE_SIZE, ANIMATION_SPEED, next_id, zoom, brush_size, selection
    global target_fps, vsync_enabled, show_fps, color_r, color_g, color_b, ui_selected
    global day_locked, ambient_override, ambient, recent_colors, project_name, ambient_backup

    if not os.path.exists(path):
        scan_images()
        load_sprite_sheet()
        if not scenes:
            switch_scene(new_scene("MAIN"))
        return

    try:
        with open(path, "r") as f:
            data = json.load(f)
    except (OSError, ValueError) as error:
        print("Could not load project:", error)
        return

    global game_view
    game_view = data.get("view", "top")
    project_name = data.get("name", project_name)
    player = data.get("player", {})
    player_pos.update(player.get("x", WORLD_WIDTH // 2), player.get("y", WORLD_HEIGHT // 2))
    player_speed = player.get("speed", 220)

    settings = data.get("settings", {})
    TILE_SIZE = settings.get("tile_size", 40)
    ANIMATION_SPEED = settings.get("animation_speed", 0.12)
    zoom = clamp(settings.get("zoom", 1.0), 0.25, 3.0)
    brush_size = clamp(settings.get("brush_size", 1), 1, 10)
    target_fps = settings.get("target_fps", target_fps)
    vsync_enabled = settings.get("vsync", vsync_enabled)
    show_fps = settings.get("show_fps", show_fps)
    day_locked = settings.get("day_locked", True)
    ambient_override = settings.get("ambient", 25)
    ambient_backup = ambient_override
    ambient = ambient_override
    saved_color = settings.get("color")
    if saved_color:
        color_r, color_g, color_b = saved_color
    recent_colors = [tuple(c) for c in settings.get("recent", [])][:12]

    hero.clear()
    hero.update(default_hero())
    hero.update(data.get("hero", {}))
    audio.clear()
    audio.update(default_audio())
    audio.update(data.get("audio", {}))

    variables.clear()
    variables.update(data.get("variables", {}))
    scenes.clear()
    saved_ids = [t.get("id", 0) for sc in data.get("scenes", []) for t in sc.get("triggers", [])]
    next_id = max([data.get("next_id", 1)] + [i + 1 for i in saved_ids])
    selection = None
    ui_selected = None

    for scene in data.get("scenes", []):
        scene_id = scene["id"]
        entry = {"name": scene.get("name", f"SCENE {scene_id}"), "floors": {}, "objects": {},
                 "triggers": {}, "ui": {}, "spawn": tuple(scene.get("spawn", (WORLD_WIDTH // 2, WORLD_HEIGHT // 2))),
                 "ambient": scene.get("ambient"), "bg": tuple(scene.get("bg", DEFAULT_BG)),
                 "music": scene.get("music", ""), "step_sound": scene.get("step_sound", "")}
        for item in scene.get("floors", []):
            entry["floors"][alloc_id()] = (pygame.Rect(item["x"], item["y"], item["w"], item["h"]),
                                           item["color"] if isinstance(item["color"], str) else tuple(item["color"]))
        for item in scene.get("objects", []):
            entry["objects"][alloc_id()] = {
                "rect": pygame.Rect(item["x"], item["y"], item["w"], item["h"]),
                "color": tuple(item["color"]), "type": item.get("type", "wall"),
                "solid": item.get("solid", item.get("type", "wall") == "wall"),
                "light_radius": item.get("light_radius", 180), "link": item.get("link", 0),
                "image": item.get("image", ""), "front": item.get("front", False), "speed": item.get("speed", 85)}
        for item in scene.get("triggers", []):
            entry["triggers"][item.get("id") or alloc_id()] = make_trigger(item)
        for item in scene.get("ui", []):
            entry["ui"][alloc_id()] = {
                "rect": pygame.Rect(item["x"], item["y"], item["w"], item["h"]),
                "type": item.get("type", "text"), "color": tuple(item.get("color", [40, 40, 60])),
                "text": item.get("text", "TEXT"), "text_color": tuple(item.get("text_color", [255, 255, 255])),
                "font_size": item.get("font_size", 24), "action": item.get("action", 0)}
        scenes[scene_id] = entry

    if not scenes:
        new_scene("MAIN")
    target = data.get("current_scene", 1)
    if target not in scenes:
        target = min(scenes.keys())
    switch_scene(target, use_spawn=False)
    load_sprite_sheet()
    undo_stack.clear()
    redo_stack.clear()
    set_status("Your game is loaded.")

def save_state():
    try:
        with open(STATE_FILE, "w") as f:
            json.dump({"vars": variables, "scene": current_scene, "x": player_pos.x, "y": player_pos.y}, f, indent=1)
        set_status("STATE SAVED")
    except OSError:
        pass

def load_state():
    if not os.path.exists(STATE_FILE):
        set_status("NO STATE FILE")
        return
    try:
        with open(STATE_FILE, "r") as f:
            data = json.load(f)
    except (OSError, ValueError):
        return
    variables.clear()
    variables.update(data.get("vars", {}))
    scene_id = data.get("scene", current_scene)
    if scene_id in scenes:
        switch_scene(scene_id, use_spawn=False)
    player_pos.update(data.get("x", player_pos.x), data.get("y", player_pos.y))
    update_camera()
    set_status("STATE LOADED")

def safe_folder_name():
    cleaned = "".join(c for c in project_name if c.isalnum() or c in " _-").strip()
    return cleaned.replace(" ", "_") or "GAME"

def export_game():
    folder = os.path.join("export", safe_folder_name())
    try:
        os.makedirs(folder, exist_ok=True)
        save_project(os.path.join(folder, PROJECT_FILE))
        shutil.copyfile(os.path.abspath(__file__), os.path.join(folder, "game.py"))
        for sub in (IMAGE_DIR,):
            if os.path.isdir(sub):
                shutil.copytree(sub, os.path.join(folder, sub), dirs_exist_ok=True)
        for extra in ("logo.png", SPRITE_FILE):
            if os.path.exists(extra):
                shutil.copyfile(extra, os.path.join(folder, extra))
        if os.path.isdir(SOUND_DIR):
            dest = os.path.join(folder, SOUND_DIR)
            os.makedirs(dest, exist_ok=True)
            for name in os.listdir(SOUND_DIR):
                try:
                    shutil.copyfile(os.path.join(SOUND_DIR, name), os.path.join(dest, name))
                except OSError:
                    pass
        with open(os.path.join(folder, "README.txt"), "w", encoding="utf-8") as f:
            f.write(f"{project_name}\n\nInstall once: pip install pygame\nRun: python game.py --play\n\n")
            f.write("Arrows or WASD move, SPACE continue, 1-9 choose, ESC pause, F11 fullscreen.\n")
        with open(os.path.join(folder, "run.bat"), "w", encoding="utf-8") as f:
            f.write("@echo off\npython game.py --play\npause\n")
        with open(os.path.join(folder, "run.sh"), "w", encoding="utf-8") as f:
            f.write("#!/bin/sh\npython3 game.py --play\n")
        set_status("Copy made in the folder export/" + safe_folder_name())
    except OSError as error:
        set_status("EXPORT FAILED")
        print(error)

def paint_value(value):
    return value if isinstance(value, str) else tuple(value)

def create_floor(x, y, tile, tile_color):
    global next_id
    rect = pygame.Rect(int(x), int(y), tile, tile)
    for item_id, (old_rect, old_color) in list(floors.items()):
        if old_rect.colliderect(rect):
            if old_rect == rect and old_color == paint_value(tile_color):
                return
            del floors[item_id]
    floors[next_id] = (rect, paint_value(tile_color))
    next_id += 1

def create_object(x, y, tile, obj_type, obj_color, light_radius=180):
    global next_id
    rect = pygame.Rect(int(x), int(y), tile, tile)
    for item_id, item in list(objects.items()):
        if item["rect"].colliderect(rect):
            if item["rect"] == rect and item["type"] == obj_type and item["color"] == tuple(obj_color):
                return
            del objects[item_id]
    objects[next_id] = {"rect": rect, "type": obj_type, "color": tuple(obj_color),
                        "solid": obj_type in ("wall", "emitter"), "light_radius": light_radius, "link": 0}
    next_id += 1

def create_trigger(x, y, tile, action="script"):
    global next_id, selection, inspector_scroll, script_target, script_scroll
    rect = pygame.Rect(int(x), int(y), tile, tile)
    triggers[next_id] = {"rect": rect, "action": action, "target_x": player_pos.x + 200,
                         "target_y": player_pos.y, "text": "", "speaker": "NARRATOR",
                         "duration": 2.0, "once": True, "cooldown": 1.0, "target_scene": 0,
                         "armed": True, "cooldown_timer": 0.0, "script": [], "choices": []}
    selection = ("trigger", next_id)
    inspector_scroll = 0
    script_scroll = 0
    script_target = "main"
    next_id += 1

def create_ui_element(x, y, element_type):
    global next_id, ui_selected
    if element_type == "text":
        rect = pygame.Rect(int(x), int(y), 200, 36)
        element = {"rect": rect, "type": "text", "color": (20, 20, 30), "text": "TEXT",
                   "text_color": current_color(), "font_size": 24, "action": 0}
    elif element_type == "button":
        rect = pygame.Rect(int(x), int(y), 180, 44)
        element = {"rect": rect, "type": "button", "color": (50, 60, 90), "text": "BUTTON",
                   "text_color": (255, 255, 255), "font_size": 22, "action": 0}
    else:
        rect = pygame.Rect(int(x), int(y), 240, 160)
        element = {"rect": rect, "type": "panel", "color": (16, 16, 26), "text": "",
                   "text_color": (255, 255, 255), "font_size": 20, "action": 0}
    ui_elements[next_id] = element
    ui_selected = next_id
    next_id += 1

def erase_world(rect):
    global selection
    for item_id in list(floors.keys()):
        if floors[item_id][0].colliderect(rect):
            del floors[item_id]
    for item_id in list(objects.keys()):
        if objects[item_id]["rect"].colliderect(rect):
            del objects[item_id]
    for item_id in list(triggers.keys()):
        if triggers[item_id]["rect"].colliderect(rect):
            del triggers[item_id]
    if selection and not entity_exists(selection):
        selection = None

def floor_color_at(cell_x, cell_y):
    for rect, tile_color in floors.values():
        if rect.x == cell_x and rect.y == cell_y:
            return tile_color
    return None

def flood_fill(cell_x, cell_y, tile, tile_color):
    target = floor_color_at(cell_x, cell_y)
    if target == tuple(tile_color):
        return
    seen = set()
    queue = [(cell_x, cell_y)]
    while queue and len(seen) < 4000:
        cx, cy = queue.pop()
        if (cx, cy) in seen or cx < 0 or cy < 0 or cx >= WORLD_WIDTH or cy >= WORLD_HEIGHT:
            continue
        seen.add((cx, cy))
        if floor_color_at(cx, cy) != target:
            continue
        create_floor(cx, cy, tile, tile_color)
        queue.append((cx + tile, cy))
        queue.append((cx - tile, cy))
        queue.append((cx, cy + tile))
        queue.append((cx, cy - tile))

def pick_color_at(mouse_pos):
    wx, wy = screen_to_world(mouse_pos)
    for item in reversed(list(objects.values())):
        if item["rect"].collidepoint((wx, wy)):
            set_color(item["color"])
            return
    for rect, tile_color in reversed(list(floors.values())):
        if rect.collidepoint((wx, wy)):
            set_color(tile_color)
            return

def generate_world():
    global next_id, selection
    push_undo()
    floors.clear()
    objects.clear()
    triggers.clear()
    selection = None
    for _ in range(60):
        w = random.randint(3, 10) * TILE_SIZE
        h = random.randint(3, 10) * TILE_SIZE
        x = random.randint(2, 120) * TILE_SIZE
        y = random.randint(2, 120) * TILE_SIZE
        for gx in range(x, x + w, TILE_SIZE):
            for gy in range(y, y + h, TILE_SIZE):
                create_floor(gx, gy, TILE_SIZE, random.choice(palette[1:6] + palette[13:15]))
    for _ in range(36):
        w = random.randint(2, 6) * TILE_SIZE
        h = random.randint(2, 6) * TILE_SIZE
        x = random.randint(2, 120) * TILE_SIZE
        y = random.randint(2, 120) * TILE_SIZE
        for gx in range(x, x + w, TILE_SIZE):
            for gy in range(y, y + h, TILE_SIZE):
                create_object(gx, gy, TILE_SIZE, "wall", random.choice(palette[1:6]))
    for _ in range(14):
        create_object(random.randint(3, 120) * TILE_SIZE, random.randint(3, 120) * TILE_SIZE,
                      TILE_SIZE, "light", palette[4], random.randint(120, 340))
    for _ in range(8):
        create_trigger(random.randint(3, 120) * TILE_SIZE, random.randint(3, 120) * TILE_SIZE, TILE_SIZE)
        triggers[max(triggers.keys())]["script"] = [
            {"type": "fx", "a": random.choice(["wobble", "chroma", "hue", "glitch"]), "b": "0.7", "c": "2"},
            {"type": "say", "a": "NARRATOR", "b": random.choice(
                ["You feel watched.", "The walls breathe.", "Static fills your ears.", "Everything shifts."])}]
    selection = None
    scenes[current_scene]["spawn"] = (50 * TILE_SIZE, 50 * TILE_SIZE)
    player_pos.update(50 * TILE_SIZE, 50 * TILE_SIZE)
    update_camera()
    set_status("WORLD GENERATED")

def build_template():
    global selection, script_target, ui_selected
    push_undo()
    floors.clear()
    objects.clear()
    triggers.clear()
    ui_elements.clear()
    selection = None
    ui_selected = None
    script_target = "main"

    ox, oy = 40 * TILE_SIZE, 40 * TILE_SIZE
    for gx in range(ox, ox + 12 * TILE_SIZE, TILE_SIZE):
        for gy in range(oy, oy + 9 * TILE_SIZE, TILE_SIZE):
            create_floor(gx, gy, TILE_SIZE, (52, 46, 62))
    for gx in range(ox - TILE_SIZE, ox + 13 * TILE_SIZE, TILE_SIZE):
        create_object(gx, oy - TILE_SIZE, TILE_SIZE, "wall", (24, 22, 30))
        create_object(gx, oy + 9 * TILE_SIZE, TILE_SIZE, "wall", (24, 22, 30))
    for gy in range(oy, oy + 9 * TILE_SIZE, TILE_SIZE):
        create_object(ox - TILE_SIZE, gy, TILE_SIZE, "wall", (24, 22, 30))
        create_object(ox + 12 * TILE_SIZE, gy, TILE_SIZE, "wall", (24, 22, 30))

    create_object(ox + 5 * TILE_SIZE, oy + 3 * TILE_SIZE, TILE_SIZE, "light", (255, 230, 120), 300)
    create_object(ox + 3 * TILE_SIZE, oy + 2 * TILE_SIZE, TILE_SIZE, "decoration", (255, 200, 80))
    create_object(ox + 8 * TILE_SIZE, oy + 6 * TILE_SIZE, TILE_SIZE, "decoration", (120, 200, 255))

    create_trigger(ox + 3 * TILE_SIZE, oy + 2 * TILE_SIZE, TILE_SIZE)
    shop = triggers[max(triggers.keys())]
    shop["once"] = False
    shop["cooldown"] = 2.0
    shop["script"] = [{"type": "say", "a": "SHOPKEEPER", "b": "Welcome. You have {coins} coins."}]
    shop["choices"] = [
        {"text": "Buy a key (5)", "response": "Deal.", "goto": 0, "script": [
            {"type": "if", "a": "coins", "b": "<", "c": "5"},
            {"type": "say", "a": "SHOPKEEPER", "b": "Not enough coins."},
            {"type": "end"},
            {"type": "add", "a": "coins", "b": "-5"},
            {"type": "set", "a": "has_key", "b": "1"},
            {"type": "sound", "a": "buy"},
            {"type": "say", "a": "SHOPKEEPER", "b": "There you go."}]},
        {"text": "Leave", "response": "Maybe later.", "goto": 0, "script": []}]

    create_trigger(ox + 8 * TILE_SIZE, oy + 6 * TILE_SIZE, TILE_SIZE)
    door = triggers[max(triggers.keys())]
    door["once"] = False
    door["cooldown"] = 2.0
    door["script"] = [
        {"type": "if", "a": "has_key", "b": "==", "c": "0"},
        {"type": "say", "a": "SIGN", "b": "The door is locked. Find a key."},
        {"type": "end"},
        {"type": "say", "a": "SIGN", "b": "The key fits. The door opens."},
        {"type": "fx", "a": "tunnel", "b": "0.9", "c": "1.5"},
        {"type": "wait", "a": "1"},
        {"type": "teleport", "a": str(ox + 6 * TILE_SIZE), "b": str(oy + 4 * TILE_SIZE)}]

    variables["coins"] = "10"
    variables["has_key"] = "0"

    create_ui_element(24, 24, "panel")
    ui_elements[max(ui_elements.keys())]["rect"] = pygame.Rect(24, 24, 220, 64)
    ui_elements[max(ui_elements.keys())]["color"] = (14, 14, 22)
    create_ui_element(36, 40, "text")
    last = ui_elements[max(ui_elements.keys())]
    last["text"] = "COINS {coins}"
    last["font_size"] = 28
    last["text_color"] = (255, 220, 120)
    last["rect"] = pygame.Rect(36, 40, 190, 30)
    ui_selected = None

    scenes[current_scene]["spawn"] = (ox + TILE_SIZE, oy + TILE_SIZE)
    player_pos.update(scenes[current_scene]["spawn"])
    update_camera()
    set_status("Example ready. Press the green PLAY button.")

def raw_floor(store, x, y, tile_color):
    store[alloc_id()] = (pygame.Rect(x, y, TILE_SIZE, TILE_SIZE), tuple(tile_color))

def raw_object(store, x, y, kind, obj_color, radius=180, link=0):
    store[alloc_id()] = {"rect": pygame.Rect(x, y, TILE_SIZE, TILE_SIZE), "type": kind, "color": tuple(obj_color),
                         "solid": kind in ("wall", "emitter"), "light_radius": radius, "link": link}

def raw_trigger(store, x, y, script, once=False, cooldown=5.0, speaker="DREAM"):
    store[alloc_id()] = {"rect": pygame.Rect(x, y, TILE_SIZE, TILE_SIZE), "action": "script", "target_x": x,
                         "target_y": y, "text": "", "speaker": speaker, "duration": 2.0, "once": once,
                         "cooldown": cooldown, "target_scene": 0, "armed": True, "cooldown_timer": 0.0,
                         "script": script, "choices": []}

def raw_ui(store, rect, kind, text="", color=(16, 16, 26), text_color=(255, 255, 255), size=24):
    store[alloc_id()] = {"rect": pygame.Rect(rect), "type": kind, "color": color, "text": text,
                         "text_color": text_color, "font_size": size, "action": 0}

def dream_hud(scene):
    raw_ui(scene["ui"], (14, 14, 150, 40), "panel", color=(10, 10, 18))
    raw_ui(scene["ui"], (26, 22, 130, 26), "text", "DAY {day}", text_color=(255, 255, 255), size=28)

DREAM_LINES = ("THE AIR TASTES LIKE COLOR.|SOMETHING IS BEHIND YOU.|THE FLOOR REMEMBERS YOUR NAME.|"
               "YOU HAVE BEEN HERE BEFORE.|A WARM HUM FILLS YOUR HEAD.|EVERYTHING IS SLIGHTLY TOO CLOSE.|"
               "YOU FORGOT WHAT YOU CAME FOR.")

def build_room(sid):
    scene = scenes[sid]
    T = TILE_SIZE
    cols, rows = 14, 10
    x0 = (WORLD_WIDTH // 2 // T - cols // 2) * T
    y0 = (WORLD_HEIGHT // 2 // T - rows // 2) * T
    for gx in range(cols):
        for gy in range(rows):
            shade = 8 if (gx + gy) % 2 else 0
            raw_floor(scene["floors"], x0 + gx * T, y0 + gy * T, (86 + shade, 62 + shade, 48 + shade))
    for gx in range(-1, cols + 1):
        raw_object(scene["objects"], x0 + gx * T, y0 - T, "wall", (30, 22, 26))
        raw_object(scene["objects"], x0 + gx * T, y0 + rows * T, "wall", (30, 22, 26))
    for gy in range(rows):
        raw_object(scene["objects"], x0 - T, y0 + gy * T, "wall", (30, 22, 26))
        raw_object(scene["objects"], x0 + cols * T, y0 + gy * T, "wall", (30, 22, 26))
    raw_object(scene["objects"], x0 + 6 * T, y0 + 4 * T, "light", (255, 200, 120), 280)
    bed = (x0 + (cols - 3) * T, y0 + 2 * T)
    raw_object(scene["objects"], bed[0], bed[1], "decoration", (200, 90, 90))
    raw_trigger(scene["triggers"], bed[0], bed[1], [
        {"type": "say", "a": "NARRATOR", "b": "YOU CLOSE YOUR EYES. DAY {day}.", "c": ""},
        {"type": "fx", "a": "tunnel", "b": "1", "c": "2.2"},
        {"type": "sound", "a": "sleep", "b": "", "c": ""},
        {"type": "wait", "a": "2", "b": "", "c": ""},
        {"type": "rwarp", "a": "2,3,4,5,6,7", "b": "", "c": ""}], cooldown=3.0, speaker="NARRATOR")
    window = (x0 + 3 * T, y0 + T)
    raw_object(scene["objects"], window[0], window[1], "decoration", (120, 160, 255))
    raw_trigger(scene["triggers"], window[0], window[1], [
        {"type": "rsay", "a": "NARRATOR", "b": "THE WINDOW SHOWS NOTHING.|THE NIGHT IS LISTENING.|YOU SHOULD SLEEP.", "c": ""}])
    scene["spawn"] = (x0 + 6 * T + T // 2, y0 + 5 * T)
    scene["ambient"] = 110
    scene["bg"] = (8, 6, 12)
    dream_hud(scene)

def build_zone(sid, cfg, portal_ids):
    scene = scenes[sid]
    T = TILE_SIZE
    n = cfg.get("size", 40)
    x0 = (WORLD_WIDTH // 2 // T - n // 2) * T
    y0 = (WORLD_HEIGHT // 2 // T - n // 2) * T
    rng = random.Random(cfg["seed"])
    chunk = {}
    for gx in range(n):
        for gy in range(n):
            key = (gx // 3, gy // 3)
            if key not in chunk:
                chunk[key] = rng.choice(cfg["floors"])
            jitter = rng.randint(-10, 10)
            raw_floor(scene["floors"], x0 + gx * T, y0 + gy * T, tuple(int(clamp(v + jitter, 0, 255)) for v in chunk[key]))
    taken = set()
    mid = n // 2
    for g in range(n):
        for cell in ((g, 0), (g, n - 1), (0, g), (n - 1, g)):
            if cell not in taken:
                taken.add(cell)
                raw_object(scene["objects"], x0 + cell[0] * T, y0 + cell[1] * T, "wall", cfg["walls"][0])
    for _ in range(cfg["clusters"]):
        w = rng.randint(1, cfg.get("maxw", 4))
        h = rng.randint(1, cfg.get("maxw", 4))
        gx = rng.randint(2, n - 3 - w)
        gy = rng.randint(2, n - 3 - h)
        if abs(gx - mid) < 5 and abs(gy - mid) < 5:
            continue
        for cx in range(gx, gx + w):
            for cy in range(gy, gy + h):
                if (cx, cy) not in taken:
                    taken.add((cx, cy))
                    raw_object(scene["objects"], x0 + cx * T, y0 + cy * T, "wall", rng.choice(cfg["walls"]))

    def free_cell():
        for _ in range(300):
            gx = rng.randint(2, n - 3)
            gy = rng.randint(2, n - 3)
            if (gx, gy) not in taken and abs(gx - mid) + abs(gy - mid) > 6:
                taken.add((gx, gy))
                return x0 + gx * T, y0 + gy * T
        return x0 + (mid + 7) * T, y0 + mid * T

    for _ in range(cfg["lights"]):
        x, y = free_cell()
        raw_object(scene["objects"], x, y, "light", rng.choice(cfg["lightcols"]), rng.randint(140, 320))
    for _ in range(cfg["emitters"]):
        x, y = free_cell()
        raw_object(scene["objects"], x, y, "emitter", rng.choice(cfg["lightcols"]))
    for _ in range(cfg["chasers"]):
        x, y = free_cell()
        raw_object(scene["objects"], x, y, "chaser", (150, 150, 158), link=1)

    targets = ",".join(str(i) for i in portal_ids if i != sid)
    for _ in range(5):
        x, y = free_cell()
        raw_object(scene["objects"], x, y, "decoration", cfg["accent"])
        raw_trigger(scene["triggers"], x, y, [
            {"type": "fx", "a": rng.choice(["tunnel", "wobble", "chroma", "hue"]), "b": "0.8", "c": "1.6"},
            {"type": "sound", "a": "warp", "b": "", "c": ""},
            {"type": "wait", "a": "1.3", "b": "", "c": ""},
            {"type": "rwarp", "a": targets, "b": "", "c": ""},
            {"type": "rsay", "a": "DREAM", "b": DREAM_LINES, "c": ""}], cooldown=8.0)
    for _ in range(7):
        x, y = free_cell()
        raw_object(scene["objects"], x, y, "decoration", tuple(int(v * 0.6) for v in cfg["accent"]))
        raw_trigger(scene["triggers"], x, y, [
            {"type": "rsay", "a": "DREAM", "b": cfg["lines"], "c": ""}], cooldown=6.0)
    for _ in range(4):
        x, y = free_cell()
        raw_object(scene["objects"], x, y, "decoration", (255, 255, 120))
        raw_trigger(scene["triggers"], x, y, [
            {"type": "fx", "a": rng.choice(cfg["fx"]), "b": str(round(rng.uniform(0.5, 1.0), 1)), "c": "5"},
            {"type": "sound", "a": "wow", "b": "", "c": ""}], cooldown=6.0)
    x, y = free_cell()
    raw_object(scene["objects"], x, y, "decoration", (255, 255, 255))
    raw_trigger(scene["triggers"], x, y, [
        {"type": "say", "a": "NARRATOR", "b": "A STRANGE PRESSURE BUILDS BEHIND YOUR EYES.", "c": ""},
        {"type": "fx", "a": "glitch", "b": "1", "c": "1.5"},
        {"type": "wait", "a": "1.5", "b": "", "c": ""},
        {"type": "add", "a": "day", "b": "1", "c": ""},
        {"type": "say", "a": "NARRATOR", "b": "YOU WAKE UP. DAY {day}.", "c": ""},
        {"type": "warp", "a": "1", "b": "", "c": ""}], cooldown=10.0, speaker="NARRATOR")
    scene["spawn"] = (x0 + mid * T + T // 2, y0 + mid * T + T // 2)
    scene["ambient"] = cfg["ambient"]
    scene["bg"] = cfg["bg"]
    dream_hud(scene)

def build_dream_sample():
    global selection, ui_selected, script_target, project_name, day_locked, next_id
    undo_stack.clear()
    redo_stack.clear()
    scenes.clear()
    variables.clear()
    next_id = 1
    selection = None
    ui_selected = None
    script_target = "main"

    names = ["THE ROOM", "NATURAL ZONE", "CONCRETE BLOCKS", "NEON DISTRICT", "RED TEMPLE", "MIRROR LAKE", "PINK VOID"]
    ids = [new_scene(name) for name in names]

    configs = {
        ids[1]: {"seed": 11, "floors": [(34, 120, 60), (60, 150, 50), (100, 80, 40)], "walls": [(20, 90, 40), (10, 60, 30), (70, 50, 20)],
                 "lightcols": [(200, 255, 120), (255, 255, 160)], "accent": (140, 255, 140), "ambient": 70, "bg": (4, 20, 8),
                 "clusters": 46, "maxw": 3, "lights": 8, "emitters": 7, "chasers": 0, "fx": ["wobble", "hue", "chroma"],
                 "lines": "THE TREES ARE BREATHING.|MOSS CRAWLS UP YOUR SHADOW.|A BIRD SAYS YOUR NAME.|THE GRASS IS WARM LIKE SKIN."},
        ids[2]: {"seed": 22, "floors": [(110, 110, 110), (150, 150, 150), (80, 80, 86)], "walls": [(60, 60, 66), (30, 30, 34), (90, 90, 96)],
                 "lightcols": [(230, 230, 240), (180, 200, 255)], "accent": (220, 220, 235), "ambient": 95, "bg": (10, 10, 12),
                 "clusters": 36, "maxw": 6, "lights": 6, "emitters": 2, "chasers": 2, "fx": ["glitch", "shake", "chroma"],
                 "lines": "THE CONCRETE HUMS.|NOBODY LIVES HERE.|A GREY SHAPE WATCHES.|THE WALLS ARE ONE STEP CLOSER."},
        ids[3]: {"seed": 33, "floors": [(20, 20, 50), (45, 20, 70), (10, 45, 70)], "walls": [(255, 0, 200), (0, 230, 255), (120, 0, 255)],
                 "lightcols": [(255, 0, 200), (0, 255, 255), (255, 255, 0)], "accent": (0, 255, 255), "ambient": 150, "bg": (4, 2, 12),
                 "clusters": 30, "maxw": 5, "lights": 14, "emitters": 6, "chasers": 0, "fx": ["chroma", "glitch", "hue"],
                 "lines": "THE SIGNS SPEAK BACKWARDS.|YOUR REFLECTION BLINKS LATE.|SOMEONE IS SELLING YOUR FACE.|THE RAIN IS MADE OF LIGHT."},
        ids[4]: {"seed": 44, "floors": [(220, 170, 80), (200, 140, 60), (240, 200, 120)], "walls": [(150, 50, 30), (110, 30, 20), (180, 70, 40)],
                 "lightcols": [(255, 90, 40), (255, 180, 60)], "accent": (255, 120, 60), "ambient": 55, "bg": (30, 8, 4),
                 "clusters": 40, "maxw": 4, "lights": 9, "emitters": 9, "chasers": 1, "fx": ["wobble", "shake", "tunnel"],
                 "lines": "THE SAND WHISPERS PRAYERS.|A DOOR OPENS IN THE SKY.|THE TEMPLE REMEMBERS FIRE.|YOU ARE A VERY OLD CHILD."},
        ids[5]: {"seed": 55, "floors": [(30, 80, 160), (50, 110, 200), (20, 50, 120)], "walls": [(200, 220, 255), (150, 180, 255)],
                 "lightcols": [(200, 230, 255), (255, 255, 255)], "accent": (180, 220, 255), "ambient": 60, "bg": (2, 8, 24),
                 "clusters": 18, "maxw": 3, "lights": 8, "emitters": 8, "chasers": 0, "fx": ["mirror", "wobble", "tunnel"],
                 "lines": "THE WATER IS A CEILING.|YOU WALK ON THE SKY.|EVERYTHING IS FACING THE WRONG WAY.|THE LAKE KNOWS YOUR DREAMS."},
        ids[6]: {"seed": 66, "floors": [(255, 128, 200), (180, 100, 255), (255, 200, 230)], "walls": [(255, 255, 255), (255, 230, 250)],
                 "lightcols": [(255, 255, 255), (255, 120, 220)], "accent": (255, 255, 255), "ambient": 20, "bg": (40, 10, 40),
                 "clusters": 22, "maxw": 3, "lights": 10, "emitters": 10, "chasers": 0, "fx": ["hue", "wobble", "glitch", "chroma"],
                 "lines": "THERE IS NO UP HERE.|YOUR NAME IS A COLOR.|SOMETHING SWEET IS HAPPENING.|YOU ARE ALMOST AWAKE."}
    }

    build_room(ids[0])
    portal_ids = ids[1:]
    for sid in portal_ids:
        build_zone(sid, configs[sid], portal_ids)

    variables["day"] = "1"
    project_name = "LSD DREAM"
    day_locked = True
    switch_scene(ids[0])
    set_status("Dream world ready. Press the green PLAY button.")

def copy_selection():
    global clipboard
    if not selection or not entity_exists(selection):
        return
    kind, eid = selection
    if kind == "floor":
        rect, tile_color = floors[eid]
        clipboard = [("floor", rect.x, rect.y, {"color": tile_color})]
    elif kind == "object":
        item = objects[eid]
        clipboard = [("object", item["rect"].x, item["rect"].y, dict(item, rect=None))]
    elif kind == "trigger":
        item = triggers[eid]
        clipboard = [("trigger", item["rect"].x, item["rect"].y, dict(item, rect=None,
                    script=[dict(b) for b in item["script"]],
                    choices=[dict(c, script=[dict(b) for b in c["script"]]) for c in item["choices"]]))]
    set_status("COPIED")

def paste_clipboard(cell_x, cell_y):
    global selection
    if not clipboard:
        return
    push_undo()
    kind, base_x, base_y, data = clipboard[0]
    dx = cell_x - base_x
    dy = cell_y - base_y
    if kind == "floor":
        create_floor(cell_x, cell_y, TILE_SIZE, data["color"])
        selection = ("floor", max(floors.keys()))
    elif kind == "object":
        create_object(cell_x, cell_y, TILE_SIZE, data["type"], data["color"], data.get("light_radius", 180))
        newest = max(objects.keys())
        for key in ("link", "image", "front", "speed", "solid"):
            if key in data:
                objects[newest][key] = data[key]
        selection = ("object", newest)
    elif kind == "trigger":
        create_trigger(cell_x, cell_y, TILE_SIZE)
        item = triggers[max(triggers.keys())]
        for key in ("action", "text", "speaker", "duration", "once", "cooldown", "target_scene"):
            item[key] = data.get(key, item[key])
        item["script"] = [dict(b) for b in data.get("script", [])]
        item["choices"] = [dict(c, script=[dict(b) for b in c["script"]]) for c in data.get("choices", [])]
        item["target_x"] = data.get("target_x", cell_x) + dx
        item["target_y"] = data.get("target_y", cell_y) + dy
    set_status("PASTED")

def get_sprite():
    frames = hero_frames[animation_rows[sprite_direction]]
    return frames[animation_frame % len(frames)]

def update_animation(dt):
    global animation_timer, animation_frame, step_timer
    if not moving:
        animation_frame = 0
        animation_timer = 0
        step_timer = 0.0
        return
    if not editor_mode:
        step_timer -= dt
        if step_timer <= 0:
            step_timer = audio["step_gap"]
            play_slot("step", scenes[current_scene].get("step_sound", ""))
    animation_timer += dt
    if animation_timer >= ANIMATION_SPEED:
        animation_timer = 0
        animation_frame = (animation_frame + 1) % len(hero_frames[animation_rows[sprite_direction]])

def get_nearby_objects(rect):
    return [o for o in objects.values() if o["solid"] and o["rect"].colliderect(rect)]

def spawn_particles(pos, count, part_color):
    for _ in range(count):
        angle = random.uniform(0, math.tau)
        speed = random.uniform(30, 140)
        particles.append({"pos": pygame.Vector2(pos),
                          "vel": pygame.Vector2(math.cos(angle) * speed, math.sin(angle) * speed),
                          "life": random.uniform(0.3, 0.8), "max": 0.8,
                          "color": part_color, "size": random.randint(2, 5)})

def update_particles(dt):
    for p in particles[:]:
        p["life"] -= dt
        p["pos"] += p["vel"] * dt
        p["vel"] *= 0.94
        if p["life"] <= 0:
            particles.remove(p)
    while len(particles) > 600:
        particles.pop(0)

def var_get(name, default=0):
    return variables.get(name, default)

def apply_fx(name, intensity, duration):
    if name not in fx_state:
        return
    fx_state[name] = clamp(max(fx_state[name], intensity), 0.0, 1.0)
    fx_timers[name] = max(fx_timers[name], duration)

def update_fx(dt):
    for name in list(fx_state.keys()):
        if fx_timers[name] > 0:
            fx_timers[name] -= dt
            if fx_timers[name] <= 0:
                fx_timers[name] = 0.0
                fx_state[name] = 0.0

def compare(actual, op, expected):
    try:
        a = float(actual)
        b = float(expected)
    except (TypeError, ValueError):
        a = str(actual)
        b = str(expected)
    if op == "==":
        return a == b
    if op == "!=":
        return a != b
    if op == ">":
        return a > b
    if op == "<":
        return a < b
    if op == ">=":
        return a >= b
    if op == "<=":
        return a <= b
    return True

def set_dialogue(speaker, text):
    global dialogue_active, dialogue_text, dialogue_speaker, dialogue_shown, dialogue_timer, dialogue_glitch
    text = fmt(text)
    play_slot("talk")
    dialogue_active = True
    dialogue_text = text
    dialogue_speaker = speaker
    dialogue_shown = 0.0
    dialogue_glitch = 0.0
    dialogue_timer = 0.0

def make_choice(a, b, c):
    try:
        goto = int(c or 0)
    except ValueError:
        goto = 0
    return {"text": fmt(a or "Option"), "response": b, "goto": goto, "script": []}

def run_script(blocks):
    if not blocks:
        return
    runner = {"blocks": [dict(b) for b in blocks], "index": 0, "delay": 0.0, "wait": False}
    active_scripts.append(runner)
    pump_runner(runner)

def pump_runner(runner):
    global ambient_base
    while runner["delay"] <= 0 and runner["index"] < len(runner["blocks"]):
        block = runner["blocks"][runner["index"]]
        runner["index"] += 1
        kind = block["type"]
        a, b, c = block.get("a", ""), block.get("b", ""), block.get("c", "")
        if kind == "say":
            set_dialogue(a or "NARRATOR", b)
            had_choice = False
            while runner["index"] < len(runner["blocks"]) and runner["blocks"][runner["index"]]["type"] == "choice":
                nxt = runner["blocks"][runner["index"]]
                runner["index"] += 1
                dialogue_choices.append(make_choice(nxt.get("a", ""), nxt.get("b", ""), nxt.get("c", "")))
                had_choice = True
            if had_choice:
                runner["index"] = len(runner["blocks"])
            else:
                runner["wait"] = True
            return
        elif kind == "rsay":
            options = [t for t in b.split("|") if t.strip()]
            if options:
                set_dialogue(a or "NARRATOR", random.choice(options))
                runner["wait"] = True
                return
        elif kind == "choice":
            dialogue_choices.append(make_choice(a, b, c))
        elif kind == "if":
            if not compare(var_get(a, 0), b or "==", c):
                jump = len(runner["blocks"])
                for scan in range(runner["index"], len(runner["blocks"])):
                    if runner["blocks"][scan]["type"] == "end":
                        jump = scan + 1
                        break
                runner["index"] = jump
        elif kind == "set":
            variables[a] = c if c else b
        elif kind == "add":
            try:
                total = float(var_get(a, 0)) + float(b or 0)
                variables[a] = int(total) if total == int(total) else total
            except (TypeError, ValueError, OverflowError):
                pass
        elif kind == "fx":
            try:
                apply_fx(a, float(b or 0.5), float(c or 1.0))
            except ValueError:
                pass
        elif kind == "sound":
            play_sound(a)
        elif kind == "warp":
            try:
                switch_scene(int(a))
            except ValueError:
                pass
        elif kind == "rwarp":
            ids = []
            for part in a.replace(" ", "").split(","):
                if part.isdigit() and int(part) in scenes:
                    ids.append(int(part))
            if ids:
                switch_scene(random.choice(ids))
        elif kind == "teleport":
            try:
                player_pos.update(float(a), float(b))
                update_camera()
            except ValueError:
                pass
        elif kind == "wait":
            try:
                runner["delay"] = max(0.01, float(a or 0.5))
            except ValueError:
                runner["delay"] = 0.5
        elif kind == "shake":
            try:
                apply_fx("shake", float(a or 0.5), float(b or 0.5))
            except ValueError:
                pass
        elif kind == "ambient":
            global ambient_override
            try:
                ambient_base = int(float(a))
                ambient_override = ambient_base
            except ValueError:
                pass
        elif kind == "log":
            print("LOG:", fmt(a))
        elif kind == "end":
            runner["index"] = len(runner["blocks"])
            return

def update_scripts(dt):
    for runner in active_scripts[:]:
        if runner.get("wait"):
            if dialogue_active:
                continue
            runner["wait"] = False
        if runner["delay"] > 0:
            runner["delay"] -= dt
        pump_runner(runner)
        if runner["index"] >= len(runner["blocks"]) and runner["delay"] <= 0 and not runner.get("wait"):
            active_scripts.remove(runner)

def fire_trigger(item):
    global dialogue_choices, pending_goto, pending_script
    blocks = []
    if item["text"].strip():
        blocks.append({"type": "say", "a": item["speaker"] or "NARRATOR", "b": item["text"], "c": ""})
    blocks.extend(item["script"])
    if item["choices"] and not blocks:
        blocks.append({"type": "say", "a": item["speaker"] or "NARRATOR", "b": "...", "c": ""})
    if not blocks:
        return
    dialogue_choices = [{"text": fmt(c["text"]), "response": c.get("response", ""), "goto": c.get("goto", 0),
                         "script": [dict(b) for b in c["script"]]} for c in item["choices"]]
    pending_goto = 0
    pending_script = []
    run_script(blocks)

def jump_to_trigger(trigger_id):
    target = triggers.get(trigger_id)
    if target:
        target["armed"] = True
        target["cooldown_timer"] = 0.0
        fire_trigger(target)

def close_dialogue():
    global dialogue_active, dialogue_choices, dialogue_timer, pending_goto, pending_script
    dialogue_active = False
    dialogue_choices = []
    dialogue_timer = 0.0
    script = pending_script
    goto = pending_goto
    pending_script = []
    pending_goto = 0
    if script:
        run_script(script)
    if goto:
        jump_to_trigger(goto)

def select_choice(index):
    global dialogue_active, dialogue_choices, dialogue_timer, pending_goto, pending_script
    if not (0 <= index < len(dialogue_choices)):
        return
    play_slot("choose")
    choice = dialogue_choices[index]
    goto = choice.get("goto", 0)
    response = choice.get("response", "").strip()
    script = choice.get("script", [])
    dialogue_choices = []
    if response:
        set_dialogue("YOU", response)
        dialogue_timer = 0.0
        pending_goto = goto
        pending_script = [dict(b) for b in script]
    else:
        dialogue_active = False
        dialogue_timer = 0.0
        pending_goto = 0
        pending_script = []
        if script:
            run_script(script)
        if goto:
            jump_to_trigger(goto)

def update_cutscene(dt):
    global cutscene
    if cutscene is None:
        return
    cutscene["elapsed"] += dt
    progress = min(1.0, cutscene["elapsed"] / cutscene["duration"])
    smooth = progress * progress * (3 - 2 * progress)
    player_pos.update(cutscene["start"].lerp(cutscene["target"], smooth))
    if progress >= 1:
        cutscene = None

def update_chasers(dt):
    global chaser_cd
    chaser_cd = max(0.0, chaser_cd - dt)
    if dialogue_active or cutscene is not None:
        return
    player_rect = pygame.Rect(0, 0, 20, 20)
    player_rect.center = (round(player_pos.x), round(player_pos.y))
    for item in objects.values():
        if item["type"] != "chaser":
            continue
        if "pos" not in item:
            item["pos"] = pygame.Vector2(item["rect"].center)
        direction = player_pos - item["pos"]
        distance = direction.length()
        if 1 < distance < 900:
            item["pos"] += direction / distance * min(distance, item.get("speed", 85) * dt)
            item["rect"].center = (round(item["pos"].x), round(item["pos"].y))
        if chaser_cd <= 0 and player_rect.colliderect(item["rect"]):
            chaser_cd = 6.0
            play_slot("monster")
            run_script([
                {"type": "fx", "a": "glitch", "b": "1", "c": "1.6"},
                {"type": "shake", "a": "0.9", "b": "1.4", "c": ""},
                {"type": "say", "a": "GREY MAN", "b": "...", "c": ""},
                {"type": "add", "a": "day", "b": "1", "c": ""},
                {"type": "say", "a": "NARRATOR", "b": "YOU WAKE UP. DAY {day}.", "c": ""},
                {"type": "warp", "a": str(item.get("link") or current_scene), "b": "", "c": ""}])
            item["pos"] += pygame.Vector2(random.choice([-700, 700]), random.choice([-700, 700]))
            item["pos"].x = clamp(item["pos"].x, 0, WORLD_WIDTH)
            item["pos"].y = clamp(item["pos"].y, 0, WORLD_HEIGHT)
            item["rect"].center = (round(item["pos"].x), round(item["pos"].y))
            break

def update_player(dt, play=True):
    global moving, sprite_direction
    if play:
        if cutscene is not None:
            update_cutscene(dt)
            update_camera()
            return
        if dialogue_active:
            moving = False
            update_animation(dt)
            update_camera()
            return

    keys = pygame.key.get_pressed()
    movement = pygame.Vector2()
    if keys[pygame.K_w] or keys[pygame.K_UP]:
        movement.y -= 1
    if keys[pygame.K_s] or keys[pygame.K_DOWN]:
        movement.y += 1
    if keys[pygame.K_a] or keys[pygame.K_LEFT]:
        movement.x -= 1
    if keys[pygame.K_d] or keys[pygame.K_RIGHT]:
        movement.x += 1

    moving = movement.length_squared() > 0
    if moving:
        movement = movement.normalize()
        if abs(movement.x) > abs(movement.y):
            sprite_direction = "right" if movement.x > 0 else "left"
        else:
            sprite_direction = "down" if movement.y > 0 else "up"
        if play and random.random() < 0.25:
            spawn_particles(player_pos + pygame.Vector2(0, 14), 1, (90, 90, 110))

    movement *= player_speed * dt
    body = int(clamp(hero["size"] // 2, 12, TILE_SIZE - 4))
    player_rect = pygame.Rect(0, 0, body, body)
    player_rect.center = (round(player_pos.x), round(player_pos.y))

    player_pos.x += movement.x
    player_rect.centerx = round(player_pos.x)
    for wall in get_nearby_objects(player_rect):
        if player_rect.colliderect(wall["rect"]):
            if movement.x > 0:
                player_rect.right = wall["rect"].left
            elif movement.x < 0:
                player_rect.left = wall["rect"].right
            player_pos.x = player_rect.centerx

    player_pos.y += movement.y
    player_rect.centery = round(player_pos.y)
    for wall in get_nearby_objects(player_rect):
        if player_rect.colliderect(wall["rect"]):
            if movement.y > 0:
                player_rect.bottom = wall["rect"].top
            elif movement.y < 0:
                player_rect.top = wall["rect"].bottom
            player_pos.y = player_rect.centery

    player_pos.x = clamp(player_pos.x, 0, WORLD_WIDTH)
    player_pos.y = clamp(player_pos.y, 0, WORLD_HEIGHT)

    if play:
        for item in list(triggers.values()):
            item["cooldown_timer"] = max(0.0, item["cooldown_timer"] - dt)
        for item in list(triggers.values()):
            if item["armed"] and item["cooldown_timer"] <= 0 and player_rect.colliderect(item["rect"]):
                fire_trigger(item)
                if item["once"]:
                    item["armed"] = False
                else:
                    item["cooldown_timer"] = max(0.2, item["cooldown"])
                break

    update_animation(dt)
    update_camera()

def update_dialogue(dt):
    global dialogue_timer, dialogue_shown, dialogue_glitch
    if not dialogue_active:
        return
    dialogue_shown = min(len(dialogue_text), dialogue_shown + dt * 45)
    dialogue_glitch = max(0.0, dialogue_glitch - dt)
    if dialogue_choices:
        return
    if dialogue_timer > 0:
        dialogue_timer -= dt
        if dialogue_timer <= 0 and dialogue_shown >= len(dialogue_text):
            close_dialogue()

def update_day(dt):
    global day_time, ambient
    if day_locked:
        ambient = ambient_override
        return
    day_time = (day_time + dt * 0.06) % 1.0
    ambient = int(clamp(ambient_base + 90 * math.sin(day_time * math.tau), 0, 235))

def update_emitters(dt):
    view = get_camera_view().inflate(400, 400)
    for item in objects.values():
        if item["type"] == "emitter" and view.colliderect(item["rect"]) and random.random() < dt * 14:
            spawn_particles(pygame.Vector2(item["rect"].center), 1, item["color"])

play_backup = None

def start_play():
    global editor_mode, paused, dialogue_active, cutscene, day_time, pick_mode, pending_goto, pending_script
    global ambient_backup, banner_text, banner_timer, chaser_cd
    global play_backup
    play_backup = {"vars": dict(variables), "scene": current_scene, "pos": (player_pos.x, player_pos.y),
                   "chasers": [(o, o["rect"].copy()) for s in scenes.values() for o in s["objects"].values() if o["type"] == "chaser"]}
    editor_mode = False
    paused = False
    dialogue_active = False
    dialogue_choices.clear()
    active_scripts.clear()
    pending_goto = 0
    pending_script = []
    cutscene = None
    pick_mode = None
    day_time = 0.2
    chaser_cd = 2.0
    for name in fx_state:
        fx_state[name] = 0.0
        fx_timers[name] = 0.0
    for scene in scenes.values():
        for item in scene["triggers"].values():
            item["armed"] = True
            item["cooldown_timer"] = 0.0
    if not PLAY_ONLY:
        save_project()
    ambient_backup = ambient_override
    apply_scene_ambient()
    banner_text = scenes[current_scene]["name"]
    banner_timer = 3.0
    room_music()

def start_edit():
    global editor_mode, paused, dialogue_active, cutscene, pick_mode, pending_goto, pending_script, ambient_override
    editor_mode = True
    paused = False
    dialogue_active = False
    dialogue_choices.clear()
    active_scripts.clear()
    pending_goto = 0
    pending_script = []
    cutscene = None
    pick_mode = None
    ambient_override = ambient_backup
    particles.clear()
    for name in fx_state:
        fx_state[name] = 0.0
        fx_timers[name] = 0.0
    start_music("")
    if play_backup:
        variables.clear()
        variables.update(play_backup["vars"])
        for item, rect in play_backup["chasers"]:
            item["rect"] = rect
            item.pop("pos", None)
            item.pop("dead", None)
        switch_scene(play_backup["scene"], use_spawn=False)
        player_pos.update(play_backup["pos"])
        update_camera()

def draw_world():
    view = get_camera_view()
    for rect, tile_color in floors.values():
        if view.colliderect(rect):
            if isinstance(tile_color, str):
                s = rect_to_screen(rect)
                screen.blit(scaled_image(tile_color, s.width + 1, s.height + 1), s)
            else:
                pygame.draw.rect(screen, tile_color, rect_to_screen(rect))

    for item in objects.values():
        rect = item["rect"]
        if item.get("dead") or not view.colliderect(rect):
            continue
        srect = rect_to_screen(rect)
        kind = item["type"]
        if item.get("image"):
            if not item.get("front"):
                screen.blit(scaled_image(item["image"], srect.width, srect.height), srect)
        elif kind == "wall":
            pygame.draw.rect(screen, item["color"], srect)
            pygame.draw.rect(screen, (0, 0, 0), srect, 1)
        elif kind == "light":
            if editor_mode:
                pygame.draw.rect(screen, item["color"], srect, 2)
                pygame.draw.circle(screen, item["color"], srect.center, max(2, int(4 * zoom)))
        elif kind == "emitter":
            pygame.draw.rect(screen, item["color"], srect, 2)
            if editor_mode:
                pygame.draw.line(screen, item["color"], srect.topleft, srect.bottomright, 1)
                pygame.draw.line(screen, item["color"], srect.topright, srect.bottomleft, 1)
        elif kind == "decoration":
            pulse = 0.85 + 0.15 * math.sin(pygame.time.get_ticks() * 0.004 + rect.x * 0.01)
            inner = srect.inflate(-int(srect.width * (1 - pulse * 0.7)), -int(srect.height * (1 - pulse * 0.7)))
            pygame.draw.ellipse(screen, item["color"], inner)
            pygame.draw.ellipse(screen, (0, 0, 0), inner, 1)
        elif kind == "chaser":
            radius = max(4, srect.width // 2)
            pygame.draw.circle(screen, item["color"], srect.center, radius)
            pygame.draw.circle(screen, (10, 10, 10), (srect.centerx - radius // 3, srect.centery - radius // 4), max(1, radius // 5))
            pygame.draw.circle(screen, (10, 10, 10), (srect.centerx + radius // 3, srect.centery - radius // 4), max(1, radius // 5))
        else:
            pygame.draw.rect(screen, item["color"], srect, 2)

    if editor_mode:
        for item_id, item in triggers.items():
            rect = item["rect"]
            if not view.colliderect(rect):
                continue
            srect = rect_to_screen(rect)
            trigger_color = (255, 255, 0) if selection == ("trigger", item_id) else (255, 180, 0)
            pygame.draw.rect(screen, trigger_color, srect, 2)
            screen.blit(tiny_font.render(f"Story #{item_id}", True, trigger_color), (srect.x, srect.y - 14))
            if item["choices"]:
                screen.blit(tiny_font.render("answers", True, (140, 220, 255)), (srect.x, srect.bottom + 2))

        if selection and entity_exists(selection):
            kind, eid = selection
            ent = get_entity(selection)
            if kind == "floor":
                pygame.draw.rect(screen, (255, 255, 255), rect_to_screen(ent[0]), 2)
            else:
                pygame.draw.rect(screen, (0, 255, 255), rect_to_screen(ent["rect"]), 2)

        sx, sy = world_to_screen(scenes[current_scene]["spawn"])
        pygame.draw.circle(screen, (120, 255, 160), (sx, sy), 8, 2)

    for p in particles:
        px, py = world_to_screen(p["pos"])
        alpha = clamp(int(255 * (p["life"] / p["max"])), 0, 255)
        surf = pygame.Surface((p["size"] * 2, p["size"] * 2), pygame.SRCALPHA)
        pygame.draw.circle(surf, (*p["color"], alpha), (p["size"], p["size"]), p["size"])
        screen.blit(surf, (px - p["size"], py - p["size"]))

    scaled = fit_surface(get_sprite(), max(1, int(hero["size"] * zoom)))
    spot = scaled.get_rect(center=world_to_screen(player_pos))
    if game_view == "side" and not editor_mode:
        spot.bottom = world_to_screen((player_pos.x, body_rect().bottom))[1]
    screen.blit(scaled, spot)
    for item in objects.values():
        if item.get("image") and item.get("front") and view.colliderect(item["rect"]):
            srect = rect_to_screen(item["rect"])
            screen.blit(scaled_image(item["image"], srect.width, srect.height), srect)

def draw_grid():
    view = get_camera_view()
    start_x = max(0, int(view.left // TILE_SIZE) * TILE_SIZE)
    end_x = min(WORLD_WIDTH, int(view.right // TILE_SIZE + 1) * TILE_SIZE)
    start_y = max(0, int(view.top // TILE_SIZE) * TILE_SIZE)
    end_y = min(WORLD_HEIGHT, int(view.bottom // TILE_SIZE + 1) * TILE_SIZE)
    for x in range(start_x, end_x + 1, TILE_SIZE):
        sx = int((x - camera.x) * zoom) + UI_WIDTH
        pygame.draw.line(screen, (42, 42, 56), (sx, 0), (sx, screen.get_height()))
    for y in range(start_y, end_y + 1, TILE_SIZE):
        sy = int((y - camera.y) * zoom)
        pygame.draw.line(screen, (42, 42, 56), (UI_WIDTH, sy), (screen.get_width(), sy))
    pygame.draw.line(screen, (90, 90, 120), (UI_WIDTH, 0), (UI_WIDTH, screen.get_height()), 2)

def draw_lighting():
    if ambient <= 4 or editor_mode:
        return
    vw = screen.get_width() - UI_WIDTH
    vh = screen.get_height()
    if vw <= 0 or vh <= 0:
        return
    surf = pygame.Surface((vw, vh), pygame.SRCALPHA)
    surf.fill((0, 0, 0, ambient))
    lights = [(player_pos, 220)]
    for item in objects.values():
        if item["type"] == "light":
            lights.append((pygame.Vector2(item["rect"].center), item["light_radius"]))
    for pos, radius in lights:
        sx, sy = world_to_screen(pos)
        d = max(8, int(radius * 2 * zoom))
        if sx + d // 2 < UI_WIDTH or sx - d // 2 > screen.get_width() or sy + d // 2 < 0 or sy - d // 2 > vh:
            continue
        grad = pygame.transform.smoothscale(LIGHT_GRAD, (d, d))
        surf.blit(grad, (sx - UI_WIDTH - d // 2, sy - d // 2), special_flags=pygame.BLEND_RGBA_SUB)
    screen.blit(surf, (UI_WIDTH, 0))

def apply_screen_fx():
    if not any(value > 0.01 for value in fx_state.values()):
        return
    vw = max(1, screen.get_width() - UI_WIDTH)
    vh = max(1, screen.get_height())
    region = pygame.Rect(UI_WIDTH, 0, vw, vh)
    snap_surface = screen.subsurface(region).copy()
    ticks = pygame.time.get_ticks()
    out = snap_surface
    if fx_state["mirror"] > 0.5:
        out = pygame.transform.flip(out, True, False)
    if fx_state["tunnel"] > 0.01:
        scale = 1.0 + math.sin(ticks * 0.004) * 0.3 * fx_state["tunnel"]
        out = pygame.transform.smoothscale(out, (max(1, int(vw * scale)), max(1, int(vh * scale))))
    if fx_state["wobble"] > 0.01 or fx_state["glitch"] > 0.01:
        temp = pygame.Surface((out.get_width(), out.get_height()))
        temp.fill((0, 0, 0))
        for y in range(0, out.get_height(), 8):
            if fx_state["glitch"] > 0.01 and random.random() < 0.3 * fx_state["glitch"]:
                offset = random.randint(-40, 40)
            else:
                offset = int(math.sin(y * 0.05 + ticks * 0.006) * 30 * fx_state["wobble"])
            temp.blit(out, (offset, y), (0, y, out.get_width(), min(8, out.get_height() - y)))
        out = temp
    screen.fill((0, 0, 0), region)
    rect = out.get_rect(center=(region.centerx + int(math.sin(ticks * 0.05) * 12 * fx_state["shake"]),
                                region.centery + int(math.cos(ticks * 0.043) * 12 * fx_state["shake"])))
    screen.set_clip(region)
    screen.blit(out, rect)
    if fx_state["chroma"] > 0.01:
        screen.blit(out, (rect.x - int(5 * fx_state["chroma"]), rect.y), special_flags=pygame.BLEND_ADD)
    if fx_state["hue"] > 0.01:
        overlay = pygame.Surface((vw, vh), pygame.SRCALPHA)
        hue_color = pygame.Color(0)
        hue_color.hsva = ((ticks * 0.15) % 360, 100, 100, 100)
        overlay.fill((hue_color.r, hue_color.g, hue_color.b, int(50 * fx_state["hue"])))
        screen.blit(overlay, (UI_WIDTH, 0))
    screen.set_clip(None)

def draw_text(text, x, y, text_color=(255, 255, 255), size=24):
    screen.blit(get_font(size).render(str(text), True, text_color), (x, y))

def dialogue_box_rect():
    width = min(760, screen.get_width() - UI_WIDTH - 60)
    return pygame.Rect(UI_WIDTH + (screen.get_width() - UI_WIDTH - width) // 2, screen.get_height() - 290, width, 130)

def choice_rects():
    rect = dialogue_box_rect()
    return [pygame.Rect(rect.x + 20, rect.bottom + 10 + i * 34, rect.width - 40, 30) for i in range(min(6, len(dialogue_choices)))]

def glitch_text(text, amount):
    if amount <= 0:
        return text
    out = []
    for char in text:
        if char != " " and random.random() < amount * 0.08:
            out.append(random.choice("#@%&$*!?/\\|"))
        else:
            out.append(char)
    return "".join(out)

def draw_dialogue():
    if not dialogue_active:
        return
    rect = dialogue_box_rect()
    pygame.draw.rect(screen, (10, 10, 18), rect, border_radius=8)
    pygame.draw.rect(screen, (255, 255, 255), rect, 2, border_radius=8)
    if dialogue_speaker:
        name_rect = pygame.Rect(rect.x + 16, rect.y - 26, max(120, len(dialogue_speaker) * 12 + 20), 30)
        pygame.draw.rect(screen, (255, 180, 0), name_rect, border_radius=5)
        draw_text(dialogue_speaker, name_rect.x + 10, name_rect.y + 6, (20, 20, 20), 20)
    shown = glitch_text(dialogue_text[:int(dialogue_shown)], dialogue_glitch)
    y = rect.y + 26
    line = ""
    for word in shown.split(" "):
        test = (line + " " + word).strip()
        if get_font(26).size(test)[0] > rect.width - 40:
            draw_text(line, rect.x + 20, y, size=26)
            y += 32
            line = word
        else:
            line = test
    draw_text(line, rect.x + 20, y, size=26)
    if dialogue_choices:
        mouse = pygame.mouse.get_pos()
        rects = choice_rects()
        for index, choice in enumerate(dialogue_choices[:6]):
            cr = rects[index]
            hovered = cr.collidepoint(mouse)
            pygame.draw.rect(screen, (40, 60, 90) if hovered else (24, 30, 44), cr, border_radius=5)
            pygame.draw.rect(screen, (150, 200, 255) if hovered else (80, 100, 130), cr, 1, border_radius=5)
            draw_text(f"{index + 1}. {choice['text']}", cr.x + 12, cr.y + 6, (255, 255, 255), 20)
        draw_text("Click an answer below", rect.x + 20, rect.bottom - 30, (140, 220, 255), 18)
    else:
        draw_text("Press SPACE or click to continue", rect.x + 20, rect.bottom - 30, (255, 220, 100), 18)

def draw_ui_elements(editing=False):
    for element_id, element in ui_elements.items():
        rect = ui_rect(element)
        if element["type"] == "panel":
            pygame.draw.rect(screen, element["color"], rect, border_radius=8)
            pygame.draw.rect(screen, (90, 90, 130), rect, 2, border_radius=8)
        elif element["type"] == "button":
            pygame.draw.rect(screen, element["color"], rect, border_radius=6)
            pygame.draw.rect(screen, (200, 200, 220), rect, 2, border_radius=6)
            label = get_font(element["font_size"]).render(element["text"] if editing else fmt(element["text"]), True, element["text_color"])
            screen.blit(label, label.get_rect(center=rect.center))
        else:
            if editing:
                pygame.draw.rect(screen, element["color"], rect)
            label = get_font(element["font_size"]).render(element["text"] if editing else fmt(element["text"]), True, element["text_color"])
            screen.blit(label, (rect.x + 4, rect.y + 4))
        if editing:
            pygame.draw.rect(screen, (120, 200, 255), rect, 1)
            pygame.draw.rect(screen, (120, 200, 255), (rect.right - 12, rect.bottom - 12, 12, 12))
            if element_id == ui_selected:
                pygame.draw.rect(screen, (255, 255, 0), rect, 2)

def draw_banner():
    if banner_timer <= 0 or editor_mode:
        return
    alpha = int(clamp(banner_timer / 3.0 * 2.0, 0, 1) * 255)
    image = get_font(58).render(banner_text, True, (255, 255, 255))
    shadow = get_font(58).render(banner_text, True, (0, 0, 0))
    image.set_alpha(alpha)
    shadow.set_alpha(alpha)
    center = (UI_WIDTH + (screen.get_width() - UI_WIDTH) // 2, 100)
    screen.blit(shadow, shadow.get_rect(center=(center[0] + 3, center[1] + 3)))
    screen.blit(image, image.get_rect(center=center))

def get_mouse_tile(mouse_pos):
    wx, wy = screen_to_world(mouse_pos)
    if snap:
        return int(wx // TILE_SIZE) * TILE_SIZE, int(wy // TILE_SIZE) * TILE_SIZE
    return int(wx), int(wy)

def select_at(mouse_pos):
    global selection, inspector_scroll, script_target, script_scroll
    wx, wy = screen_to_world(mouse_pos)
    previous = selection
    for item_id in reversed(list(triggers.keys())):
        if triggers[item_id]["rect"].collidepoint((wx, wy)):
            selection = ("trigger", item_id)
            if previous != selection:
                inspector_scroll = 0
                script_scroll = 0
                script_target = "main"
            return
    for item_id in reversed(list(objects.keys())):
        if objects[item_id]["rect"].collidepoint((wx, wy)):
            selection = ("object", item_id)
            return
    for item_id in reversed(list(floors.keys())):
        if floors[item_id][0].collidepoint((wx, wy)):
            selection = ("floor", item_id)
            return
    selection = None

def ui_element_at(pos):
    local = ui_local(pos)
    for element_id in reversed(list(ui_elements.keys())):
        if ui_elements[element_id]["rect"].collidepoint(local):
            return element_id
    return None


VIEWS = [("top", "2D Adventure"), ("side", "2D Jumping"), ("3d", "3D First Person")]
JUMP_POWER = 640
GRAVITY = 1600
velocity_y = 0.0
on_ground = False
look_angle = 0.0
RAY_STEP = 3
shade_cache = {}

def reset_motion():
    global velocity_y, on_ground, look_angle
    velocity_y = 0.0
    on_ground = False
    look_angle = -math.pi / 2
    shade_cache.clear()

def body_rect():
    size = int(clamp(hero["size"] // 2, 12, TILE_SIZE - 8))
    rect = pygame.Rect(0, 0, size, size)
    rect.center = (round(player_pos.x), round(player_pos.y))
    return rect

def slide(dx, dy):
    """Move the hero, stopping at solid things. Returns (hit_sideways, hit_updown)."""
    hits = [False, False]
    rect = body_rect()
    for axis, amount in enumerate((dx, dy)):
        if not amount:
            continue
        if axis == 0:
            player_pos.x += amount
            rect.centerx = round(player_pos.x)
        else:
            player_pos.y += amount
            rect.centery = round(player_pos.y)
        for wall in get_nearby_objects(rect):
            w = wall["rect"]
            if not rect.colliderect(w):
                continue
            hits[axis] = True
            if axis == 0:
                if amount > 0:
                    rect.right = w.left
                else:
                    rect.left = w.right
                player_pos.x = rect.centerx
            else:
                if amount > 0:
                    rect.bottom = w.top
                else:
                    rect.top = w.bottom
                player_pos.y = rect.centery
    player_pos.x = clamp(player_pos.x, 0, WORLD_WIDTH)
    player_pos.y = clamp(player_pos.y, 0, WORLD_HEIGHT)
    return hits

def check_spots(dt):
    rect = body_rect()
    for item in list(triggers.values()):
        item["cooldown_timer"] = max(0.0, item["cooldown_timer"] - dt)
    for item in list(triggers.values()):
        if item["armed"] and item["cooldown_timer"] <= 0 and rect.colliderect(item["rect"]):
            fire_trigger(item)
            if item["once"]:
                item["armed"] = False
            else:
                item["cooldown_timer"] = max(0.2, item["cooldown"])
            break

def jump():
    global velocity_y, on_ground
    if on_ground and not dialogue_active:
        velocity_y = -JUMP_POWER
        on_ground = False
        play_sound("builtin:whoosh", 0.25)

def update_side(dt):
    global moving, sprite_direction, velocity_y, on_ground
    if cutscene is not None or dialogue_active:
        moving = False
        update_animation(dt)
        update_camera()
        return
    keys = pygame.key.get_pressed()
    run = int(bool(keys[pygame.K_d] or keys[pygame.K_RIGHT])) - int(bool(keys[pygame.K_a] or keys[pygame.K_LEFT]))
    moving = run != 0 and on_ground
    if run:
        sprite_direction = "right" if run > 0 else "left"
    velocity_y = min(900, velocity_y + GRAVITY * dt)
    _, landed = slide(run * player_speed * dt, velocity_y * dt)
    if landed:
        velocity_y = 0.0
    feet = body_rect().move(0, 2)
    on_ground = velocity_y >= 0 and any(w["rect"].colliderect(feet) for w in get_nearby_objects(feet))
    if on_ground:
        velocity_y = 0.0
        player_pos.y = round(player_pos.y)
    walls = [o["rect"].bottom for o in objects.values() if o["solid"]]
    if player_pos.y > (max(walls) if walls else scenes[current_scene]["spawn"][1]) + 600:
        player_pos.update(scenes[current_scene]["spawn"])
        velocity_y = 0.0
        play_slot("monster")
    check_spots(dt)
    update_animation(dt)
    update_camera()

def side_monsters(dt):
    """Monsters patrol toward the hero; jumping on one squashes it."""
    global velocity_y
    if dialogue_active:
        return
    me = body_rect()
    for item in objects.values():
        if item["type"] != "chaser" or item.get("dead"):
            continue
        rect = item["rect"]
        if "pos" not in item:
            item["pos"] = pygame.Vector2(rect.center)
        gap = player_pos.x - item["pos"].x
        if 2 < abs(gap) < 600:
            old = item["pos"].x
            item["pos"].x += math.copysign(item.get("speed", 85) * dt, gap)
            rect.centerx = round(item["pos"].x)
            if any(o is not item and o["solid"] and o["rect"].colliderect(rect) for o in objects.values()):
                item["pos"].x = old
                rect.centerx = round(old)
        if me.colliderect(rect):
            if velocity_y > 60 and me.centery < rect.centery:
                item["dead"] = True
                velocity_y = -JUMP_POWER * 0.6
                spawn_particles(pygame.Vector2(rect.center), 24, item["color"])
                play_sound("builtin:ding", 0.5)
            else:
                play_slot("monster")
                apply_fx("shake", 0.8, 0.5)
                player_pos.update(scenes[current_scene]["spawn"])
                velocity_y = 0.0
            break

def update_3d(dt):
    global moving, look_angle
    if cutscene is not None or dialogue_active:
        moving = False
        update_animation(dt)
        return
    keys = pygame.key.get_pressed()
    turn = int(bool(keys[pygame.K_RIGHT] or keys[pygame.K_e])) - int(bool(keys[pygame.K_LEFT] or keys[pygame.K_q]))
    look_angle += turn * 2.4 * dt
    ahead = int(bool(keys[pygame.K_w] or keys[pygame.K_UP])) - int(bool(keys[pygame.K_s] or keys[pygame.K_DOWN]))
    side = int(bool(keys[pygame.K_d])) - int(bool(keys[pygame.K_a]))
    moving = bool(ahead or side)
    if moving:
        length = math.hypot(ahead, side)
        step = player_speed * 0.8 * dt / length
        c, s = math.cos(look_angle), math.sin(look_angle)
        slide((c * ahead - s * side) * step, (s * ahead + c * side) * step)
    check_spots(dt)
    update_animation(dt)
    update_camera()

def turn_with_mouse(dx):
    global look_angle
    look_angle += dx * 0.005

def wall_map():
    cells = {}
    for item in objects.values():
        if item["type"] == "wall" and item["solid"]:
            r = item["rect"]
            for gx in range(r.left // TILE_SIZE, (r.right - 1) // TILE_SIZE + 1):
                for gy in range(r.top // TILE_SIZE, (r.bottom - 1) // TILE_SIZE + 1):
                    cells[(gx, gy)] = item
    return cells

def cast(cells, px, py, angle, reach=40):
    """Walk a ray across the grid. Returns (distance, wall, where on the wall 0-1, side)."""
    dx, dy = math.cos(angle) or 1e-9, math.sin(angle) or 1e-9
    gx, gy = int(px), int(py)
    sx, sy = (1 if dx > 0 else -1), (1 if dy > 0 else -1)
    tx, ty = abs(1 / dx), abs(1 / dy)
    nx = ((gx + 1 - px) if dx > 0 else (px - gx)) * tx
    ny = ((gy + 1 - py) if dy > 0 else (py - gy)) * ty
    for _ in range(reach * 2):
        if nx < ny:
            gx += sx
            dist, side = nx, 0
            nx += tx
        else:
            gy += sy
            dist, side = ny, 1
            ny += ty
        wall = cells.get((gx, gy))
        if wall is not None:
            hit = py + dist * dy if side == 0 else px + dist * dx
            return dist, wall, hit - math.floor(hit), side
        if dist > reach:
            break
    return reach, None, 0.0, 0

def fog(dist):
    dark = clamp(scene_light() / 235, 0.0, 1.0)
    return clamp(1.0 - dist * (0.035 + dark * 0.2), 0.04, 1.0)

def shaded_texture(name, level):
    key = (name, level)
    if key not in shade_cache:
        texture = scaled_image(name, 64, 64).copy()
        v = int(255 * level / 15)
        texture.fill((v, v, v), special_flags=pygame.BLEND_RGB_MULT)
        shade_cache[key] = texture
    return shade_cache[key]

def tint(color, k):
    return tuple(int(clamp(c * k, 0, 255)) for c in color[:3])

def draw_3d():
    w, h = screen.get_size()
    half = h // 2
    sky = scenes[current_scene].get("bg", DEFAULT_BG)
    cell = (int(player_pos.x // TILE_SIZE) * TILE_SIZE, int(player_pos.y // TILE_SIZE) * TILE_SIZE)
    ground = next((c for r, c in floors.values() if r.topleft == cell and not isinstance(c, str)), (70, 62, 56))
    for i in range(16):
        top = i * half // 16
        band = half // 16 + 1
        pygame.draw.rect(screen, tint(sky, 1.6 - i / 14), (0, top, w, band))
        pygame.draw.rect(screen, tint(ground, fog(16 - i) if i < 15 else 1.0), (0, half + top, w, band))
    cells = wall_map()
    px, py = player_pos.x / TILE_SIZE, player_pos.y / TILE_SIZE
    focal = (w / 2) / math.tan(math.radians(33))
    depth = []
    for x in range(0, w, RAY_STEP):
        angle = look_angle + math.atan((x - w / 2) / focal)
        dist, wall, where, side = cast(cells, px, py, angle)
        dist = max(0.05, dist * math.cos(angle - look_angle))
        depth.append(dist if wall else 1e9)
        if wall is None:
            continue
        tall = int(focal / dist)
        light = fog(dist) * (0.72 if side else 1.0)
        top = half - tall // 2
        if wall.get("image") in images:
            texture = shaded_texture(wall["image"], int(light * 15))
            # only stretch the part of the picture that is on screen
            first = int(clamp(-top * 64 / max(1, tall), 0, 31))
            rows = 64 - first * 2
            shown = int(tall * rows / 64)
            strip = texture.subsurface((int(where * 63), first, 1, rows))
            screen.blit(pygame.transform.scale(strip, (RAY_STEP, max(1, shown))), (x, half - shown // 2))
        else:
            edge = 0.7 if where < 0.04 or where > 0.96 else 1.0
            pygame.draw.rect(screen, tint(wall["color"], light * edge), (x, max(0, top), RAY_STEP, min(h, tall)))
    things = []
    for item in objects.values():
        if item["type"] in ("decoration", "chaser", "light", "emitter") and not item.get("dead"):
            dx = item["rect"].centerx / TILE_SIZE - px
            dy = item["rect"].centery / TILE_SIZE - py
            ahead = dx * math.cos(look_angle) + dy * math.sin(look_angle)
            across = -dx * math.sin(look_angle) + dy * math.cos(look_angle)
            if ahead > 0.25:
                things.append((ahead, across, item))
    for ahead, across, item in sorted(things, key=lambda t: -t[0]):
        scale = item["rect"].width / TILE_SIZE
        size = int(min(h * 2, focal / ahead * scale))
        if size < 2:
            continue
        cx = int(w / 2 + across / ahead * focal)
        left = cx - size // 2
        floor_y = half + int(focal / ahead / 2)
        top = floor_y - size
        columns = [x for x in range(max(0, left), min(w, left + size), RAY_STEP) if ahead < depth[x // RAY_STEP]]
        if not columns:
            continue
        light = fog(ahead)
        if item.get("image") in images:
            picture = shaded_texture(item["image"], int(light * 15))
        else:
            picture = pygame.Surface((64, 64), pygame.SRCALPHA)
            color = item["color"] if item["type"] in ("light", "emitter") else tint(item["color"], light)
            if item["type"] == "chaser":
                pygame.draw.ellipse(picture, color, pygame.Rect(12, 2, 40, 62))
                pygame.draw.circle(picture, (255, 30, 30), (24, 20), 5)
                pygame.draw.circle(picture, (255, 30, 30), (40, 20), 5)
            elif item["type"] == "decoration":
                pygame.draw.ellipse(picture, color, pygame.Rect(14, 24, 36, 40))
            else:
                pygame.draw.circle(picture, color, (32, 14), 7)
        for x in columns:
            tx = int(clamp((x - left) * 64 / size, 0, 63))
            screen.blit(pygame.transform.scale(picture.subsurface((tx, 0, 1, 64)), (RAY_STEP, size)), (x, top))
    # small map, top left
    mx, my = 16, h - 156
    pygame.draw.rect(screen, (10, 10, 20), (mx, my, 140, 140), border_radius=8)
    for gx, gy in cells:
        dx, dy = (gx + 0.5 - px) * 8, (gy + 0.5 - py) * 8
        if abs(dx) < 64 and abs(dy) < 64:
            pygame.draw.rect(screen, (120, 130, 170), (int(mx + 66 + dx), int(my + 66 + dy), 8, 8))
    pygame.draw.circle(screen, (80, 255, 200), (mx + 70, my + 70), 4)
    pygame.draw.line(screen, (80, 255, 200), (mx + 70, my + 70), (int(mx + 70 + math.cos(look_angle) * 14), int(my + 70 + math.sin(look_angle) * 14)), 2)
    pygame.draw.circle(screen, (255, 255, 255), (w // 2, half), 3, 1)



INK = (236, 240, 255)
PAPER = (22, 20, 40)
CARD = (42, 38, 72)
LINE = (92, 84, 142)
GREEN = (0, 150, 112)
BLUE = (84, 70, 220)
RED = (190, 42, 92)
GOLD = (255, 200, 60)
DARK = (24, 18, 36)
NEON = (0, 232, 255)

def backdrop():
    w, h = screen.get_size()
    for i in range(24):
        k = i / 23
        pygame.draw.rect(screen, (int(12 + 30 * k), int(10 + 6 * k), int(30 + 40 * k)), (0, i * h // 24, w, h // 24 + 1))
    t = pygame.time.get_ticks() / 1000
    for i in range(70):
        x = (i * 197 + int(t * (6 + i % 5 * 4))) % w
        y = (i * 113) % h
        pygame.draw.circle(screen, (110 + i % 4 * 35, 150, 255), (x, y), 1 + (i % 11 == 0))

buttons = []         
modal = None         
page = "home"
tool = "ground"
brush_image = ""      
ground_image = ""     
deco_scale = 1
deco_solid = False
deco_front = False
deco_page = 0
list_page = 0
sound_page = 0
event_target = "main"
event_scroll = 0
adding_step = False
pixel_mode = False
help_page = 0

def label(text, x, y, color=INK, size=26, width=None):
    text = str(text)
    f = get_font(size)
    if width:
        while len(text) > 1 and f.size(text)[0] > width:
            text = text[:-1]
    screen.blit(f.render(text, True, color), (x, y))

def paragraph(text, x, y, width, color=INK, size=24):
    f = get_font(size)
    line = ""
    for word in text.split(" "):
        test = (line + " " + word).strip()
        if line and f.size(test)[0] > width:
            label(line, x, y, color, size)
            y += size
            line = word
        else:
            line = test
    label(line, x, y, color, size)
    return y + size

def button(rect, text, action, color=None, on=False, size=26):
    rect = pygame.Rect(rect)
    fill = color or (GOLD if on else CARD)
    hover = rect.collidepoint(pygame.mouse.get_pos())
    if hover:
        fill = tuple(max(0, c - 18) for c in fill)
    if hover or on:
        pygame.draw.rect(screen, GOLD if on else NEON, rect.inflate(6, 6), 2, border_radius=13)
    pygame.draw.rect(screen, tuple(c // 2 for c in fill), rect.move(0, 3), border_radius=10)
    pygame.draw.rect(screen, fill, rect, border_radius=10)
    pygame.draw.rect(screen, NEON if hover else GOLD if on else LINE, rect, 2, border_radius=10)
    f = get_font(size)
    text = str(text)
    while size > 16 and f.size(text)[0] > rect.width - 10:
        size -= 2
        f = get_font(size)
    while len(text) > 1 and f.size(text)[0] > rect.width - 10:
        text = text[:-1]
    dark = sum(fill) < 420
    image = f.render(text, True, (255, 255, 255) if dark else DARK)
    screen.blit(image, image.get_rect(center=rect.center))
    buttons.append((rect, action))

def stepper(x, y, title, value, minus, plus, width=230):
    ink = INK
    label(title, x, y, ink, 22)
    button((x, y + 22, 52, 42), "-", minus, size=36)
    label(value, x + 64, y + 33, ink, 26, width - 128)
    button((x + width - 52, y + 22, 52, 42), "+", plus, size=36)

def textbox(rect, title, value, on_done):
    rect = pygame.Rect(rect)
    label(title, rect.x, rect.y - 19, INK, 20, rect.width)
    button(rect, value if str(value) else "(click to type)", lambda: ask_text(title, value, on_done), size=24)

def ask_text(title, value, on_done):
    global modal
    modal = {"kind": "text", "title": title, "buf": str(value), "done": on_done, "fresh": True}
    pygame.key.start_text_input()

def confirm(title, on_yes):
    global modal
    modal = {"kind": "yes", "title": title, "done": on_yes}

def close_modal(accept):
    global modal
    m = modal
    modal = None
    if m and accept:
        if m["kind"] == "text":
            m["done"](m["buf"])
        else:
            m["done"]()

def go(name):
    global page, adding_step, list_page, pixel_mode, ui_selected, rect_anchor
    if page == "play":
        start_edit()
    page = name
    adding_step = False
    list_page = 0
    pixel_mode = False
    rect_anchor = None
    update_layout()

def update_layout():
    global UI_WIDTH
    if PLAY_ONLY or page == "play":
        UI_WIDTH = 0
    else:
        UI_WIDTH = PANEL_WIDTH
    update_camera()

def change(obj, key, value):
    push_undo()
    obj[key] = value

def cycle(options, current, step=1):
    if not options:
        return current
    if current not in options:
        return options[0]
    return options[(options.index(current) + step) % len(options)]

def to_number(text, fallback=0):
    try:
        return float(text)
    except ValueError:
        return fallback

def pick_file(title, kinds):
    path = ""
    try:
        import tkinter as tk
        from tkinter import filedialog
        root = tk.Tk()
        root.withdraw()
        root.attributes("-topmost", True)
        path = filedialog.askopenfilename(title=title, filetypes=[("Files", " ".join("*" + k for k in kinds)), ("All files", "*.*")])
        root.destroy()
    except Exception as error:
        print(error)
        set_status("Drag the file from your folder onto this window instead.")
    return path or ""

def import_picture(path=None):
    global brush_image, ground_image, tool
    path = path or pick_file("Choose a picture", IMAGE_TYPES)
    if not path:
        return
    name = copy_into(path, IMAGE_DIR, IMAGE_TYPES)
    if not name:
        return
    scan_images()
    brush_image = name
    if tool != "ground":
        tool = "deco"
    else:
        ground_image = name
    set_status("Picture added! Now click in your world to place it.")

def import_sound(path=None, slot=None):
    path = path or pick_file("Choose a sound", SOUND_TYPES)
    if not path:
        return
    name = copy_into(path, SOUND_DIR, SOUND_TYPES)
    if not name:
        return
    scan_sounds()
    name = os.path.splitext(name)[0]
    if slot:
        audio[slot]["name"] = name
    set_status("Sound added: " + name)

def import_hero(path=None):
    path = path or pick_file("Choose your character picture or sprite sheet", IMAGE_TYPES)
    if not path:
        return
    name = copy_into(path, IMAGE_DIR, IMAGE_TYPES)
    if not name:
        return
    scan_images()
    image = images.get(name)
    if image is None:
        return
    w, h = image.get_size()
    cols, rows = guess_grid(w, h)
    hero.update({"file": name, "cols": cols, "rows": rows,
                 "dirs": {d: min(i, rows - 1) for i, d in enumerate(animation_directions)},
                 "size": 64, "flip_left": False})
    build_hero()
    set_status("Check the green boxes: each one should hold ONE pose.")

def handle_drop(path):
    ext = os.path.splitext(path)[1].lower()
    if ext in SOUND_TYPES:
        import_sound(path, SOUND_SLOTS[sound_page][0] if page == "sounds" else None)
    elif ext in IMAGE_TYPES:
        if page == "hero":
            import_hero(path)
        else:
            if page != "build":
                go("build")
            import_picture(path)
    else:
        set_status("I can use PNG, JPG, BMP, GIF, WAV, OGG or MP3 files.")

def room_step(step):
    switch_scene(cycle(sorted(scenes), current_scene, step))

def add_room():
    switch_scene(new_scene(f"Room {len(scenes) + 1}"))
    set_status("New empty room. Paint some ground!")

def rename_room(text):
    if text.strip():
        scenes[current_scene]["name"] = text.strip()

def delete_room():
    if len(scenes) < 2:
        set_status("You need at least one room.")
        return
    del scenes[current_scene]
    undo_stack.clear()
    redo_stack.clear()
    switch_scene(min(scenes))


def reset_look():
    hero.clear()
    hero.update(default_hero())
    audio.clear()
    audio.update(default_audio())
    build_hero()

def fresh_game():
    global next_id, project_name, game_view
    game_view = "top"
    reset_look()
    scenes.clear()
    variables.clear()
    undo_stack.clear()
    redo_stack.clear()
    next_id = 1
    project_name = "My Game"
    switch_scene(new_scene("Room 1"))
    cx, cy = WORLD_WIDTH // 2 // TILE_SIZE, WORLD_HEIGHT // 2 // TILE_SIZE
    for gx in range(-8, 9):
        for gy in range(-6, 7):
            x, y = (cx + gx) * TILE_SIZE, (cy + gy) * TILE_SIZE
            if abs(gx) == 8 or abs(gy) == 6:
                create_object(x, y, TILE_SIZE, "wall", (110, 80, 60))
            else:
                create_floor(x, y, TILE_SIZE, (110, 170, 90))
    scenes[current_scene]["spawn"] = (cx * TILE_SIZE, cy * TILE_SIZE)
    player_pos.update(scenes[current_scene]["spawn"])
    go("build")

def backup_then(action):
    def run():
        if os.path.exists(PROJECT_FILE):
            shutil.copyfile(PROJECT_FILE, f"backup_{int(time.time())}.json")
        action()
    if os.path.exists(PROJECT_FILE):
        confirm("Start over? A backup copy of your old game is kept.", run)
    else:
        action()

def new_game(view):
    def run():
        global game_view
        fresh_game()
        game_view = view
        T = TILE_SIZE
        cx, cy = WORLD_WIDTH // 2 // T, WORLD_HEIGHT // 2 // T
        if view == "side":
            objects.clear()
            floors.clear()
            for gx in range(-14, 30):
                if gx not in (6, 7):
                    create_object(*((cx + gx) * T, (cy + 3) * T), T, "wall", (150, 90, 50))
            for gx, gy in ((2, 1), (3, 1), (9, 0), (10, 0), (11, 0), (15, -2), (16, -2)):
                create_object((cx + gx) * T, (cy + gy) * T, T, "wall", (220, 150, 50))
            create_object((cx + 18) * T, (cy + 2) * T, T, "chaser", (170, 70, 60))
            scenes[current_scene]["bg"] = (100, 170, 240)
            scenes[current_scene]["ambient"] = 0
        elif view == "3d":
            for gx, gy in ((-4, -3), (-3, -3), (-2, -3), (3, -2), (3, -1), (3, 0), (3, 1), (-4, 2), (-3, 2), (0, -3)):
                create_object((cx + gx) * T, (cy + gy) * T, T, "wall", (130, 50, 60))
            create_object((cx - 6) * T, (cy - 4) * T, T, "chaser", (190, 190, 200))
            scenes[current_scene]["bg"] = (20, 16, 40)
            scenes[current_scene]["ambient"] = 90
        player_pos.update(scenes[current_scene]["spawn"])
        undo_stack.clear()
        go("build")
    backup_then(run)

def draw_new_page():
    backdrop()
    cx = screen.get_width() // 2
    label("What kind of game?", cx - 190, 60, INK, 60)
    cards = [("top", "2D Adventure", "Seen from above. Explore, talk and solve puzzles."),
             ("side", "2D Jumping", "Seen from the side. Run, jump and squash monsters."),
             ("3d", "3D First Person", "Walk inside your world. Good for horror and mazes.")]
    for i, (view, title, text) in enumerate(cards):
        x = cx - 510 + i * 345
        pygame.draw.rect(screen, PAPER, (x, 170, 330, 350), border_radius=16)
        pygame.draw.rect(screen, NEON, (x, 170, 330, 350), 2, border_radius=16)
        label(title, x + 20, 195, GOLD, 40)
        paragraph(text, x + 20, 260, 290, INK, 30)
        button((x + 20, 430, 290, 68), "Make this", lambda v=view: new_game(v), color=GREEN, size=36)
    button((cx - 120, 560, 240, 56), "Back", lambda: go("home"))

def set_view():
    global game_view
    game_view = cycle([v for v, _ in VIEWS], game_view)

def example_game():
    global next_id, game_view
    game_view = "top"
    reset_look()
    scenes.clear()
    variables.clear()
    next_id = 1
    switch_scene(new_scene("Little Shop"))
    build_template()
    undo_stack.clear()
    go("build")

def dream_game():
    global game_view
    game_view = "top"
    reset_look()
    build_dream_sample()
    go("build")

def play_game():
    global page
    page = "play"
    update_layout()
    reset_motion()
    start_play()

def stop_game():
    global page
    start_edit()
    page = "build"
    update_layout()

# ---------------- pages ------------------------------------------------
NAV = [("build", "1. Build"), ("hero", "2. My Hero"), ("events", "3. Story"),
       ("sounds", "4. Sounds"), ("screen", "5. Words"), ("settings", "Settings")]

def draw_nav():
    pygame.draw.rect(screen, (13, 11, 26), (0, 0, NAV_WIDTH, screen.get_height()))
    pygame.draw.line(screen, NEON, (NAV_WIDTH - 1, 0), (NAV_WIDTH - 1, screen.get_height()), 2)
    y = 12
    for key, text in NAV:
        button((10, y, NAV_WIDTH - 20, 58), text, lambda k=key: go(k), on=page == key, size=28)
        y += 66
    y += 6
    button((10, y, NAV_WIDTH - 20, 76), "PLAY", play_game, color=GREEN, size=44)
    y += 86
    button((10, y, 62, 44), "Undo", undo, size=22)
    button((78, y, 62, 44), "Redo", redo, size=22)
    y += 52
    button((10, y, 62, 44), "Save", save_project, color=BLUE, size=22)
    button((78, y, 62, 44), "Help", lambda: go("help"), size=22)

def panel_back(title, hint):
    pygame.draw.rect(screen, PAPER, (NAV_WIDTH, 0, PANEL_WIDTH - NAV_WIDTH, screen.get_height()))
    label(title, NAV_WIDTH + 14, 12, NEON, 38)
    return paragraph(hint, NAV_WIDTH + 14, 46, PANEL_WIDTH - NAV_WIDTH - 28, (166, 160, 205), 21)

TOOLS = [("ground", "Ground"), ("wall", "Wall"), ("deco", "Decoration"), ("talk", "Story spot"),
         ("light", "Lamp"), ("emitter", "Sparkles"), ("chaser", "Monster"), ("erase", "Eraser"),
         ("select", "Change it"), ("start", "Hero start")]
HINTS = {"ground": "Click and drag in the world to paint the ground.",
         "wall": "Walls stop the hero. Click and drag to build.",
         "deco": "Add your own pictures, pick one, then click to place it.",
         "talk": "Click to put a spot where something happens.",
         "light": "Lamps glow when it is dark.",
         "emitter": "Makes floating sparkles.",
         "chaser": "A monster that follows the hero.",
         "erase": "Click or drag to remove things.",
         "select": "Click a thing to change or delete it.",
         "start": "Click where your hero should begin."}

def set_tool(name):
    global tool, selection
    tool = name
    selection = None

def set_ground(name):
    global ground_image
    ground_image = name

def set_brush_image(name):
    global brush_image
    brush_image = name

def bump_brush(step):
    global brush_size
    brush_size = int(clamp(brush_size + step, 1, 6))

def bump_deco(step):
    global deco_scale
    deco_scale = int(clamp(deco_scale + step, 1, 8))

def flip_deco(which):
    global deco_solid, deco_front
    if which == "solid":
        deco_solid = not deco_solid
    else:
        deco_front = not deco_front

def deco_turn(step):
    global deco_page
    deco_page = max(0, deco_page + step)

def swatches(x, y, current, choose):
    for i, c in enumerate(palette):
        rect = pygame.Rect(x + (i % 8) * 31, y + (i // 8) * 31, 28, 28)
        pygame.draw.rect(screen, c, rect, border_radius=6)
        pygame.draw.rect(screen, INK if tuple(current) == c else LINE, rect, 4 if tuple(current) == c else 1, border_radius=6)
        buttons.append((rect, lambda col=c: choose(col)))
    return y + 66

def mix_color(x, y, color, choose):
    for i, name in enumerate(("Red", "Green", "Blue")):
        bx = x + i * 84
        label(name, bx, y, INK, 20)
        for j, (sign, step) in enumerate((("-", -25), ("+", 25))):
            new = list(color)
            new[i] = int(clamp(new[i] + step, 0, 255))
            button((bx + j * 38, y + 18, 36, 30), sign, lambda n=tuple(new): choose(n))
    pygame.draw.rect(screen, color, (x, y + 54, 248, 18), border_radius=6)

def picture_grid(x, y, chosen, choose, rows=2):
    global deco_page
    names = sorted(images)
    per = rows * 4
    deco_page = min(deco_page, max(0, (len(names) - 1) // per))
    for i, name in enumerate(names[deco_page * per:(deco_page + 1) * per]):
        rect = pygame.Rect(x + (i % 4) * 63, y + (i // 4) * 63, 59, 59)
        pygame.draw.rect(screen, CARD, rect, border_radius=8)
        screen.blit(scaled_image(name, 50, 50), (rect.x + 4, rect.y + 4))
        pygame.draw.rect(screen, GOLD if name == chosen else LINE, rect, 5 if name == chosen else 2, border_radius=8)
        buttons.append((rect, lambda n=name: choose(n)))
    y += rows * 63
    if len(names) > per:
        button((x, y, 120, 30), "< Back", lambda: deco_turn(-1), size=20)
        button((x + 128, y, 120, 30), "More >", lambda: deco_turn(1), size=20)
    return y + 36

def draw_build_panel():
    x = NAV_WIDTH + 14
    panel_back("Build", HINTS[tool])
    for i, (key, text) in enumerate(TOOLS):
        button((x + (i % 2) * 127, 92 + (i // 2) * 43, 121, 39), text, lambda k=key: set_tool(k), on=tool == key, size=25)
    y = 314
    if tool == "select" and selection and entity_exists(selection):
        draw_selected(x, y)
    elif tool == "deco":
        button((x, y, 248, 36), "+ Add my picture", import_picture, color=BLUE)
        y = picture_grid(x, y + 40, brush_image, set_brush_image)
        y -= 2
        stepper(x, y, "Size (squares)", deco_scale, lambda: bump_deco(-1), lambda: bump_deco(1), 248)
        button((x, y + 66, 121, 32), "Blocks: " + ("YES" if deco_solid else "NO"), lambda: flip_deco("solid"), size=22)
        button((x + 127, y + 66, 121, 32), "On top: " + ("YES" if deco_front else "NO"), lambda: flip_deco("front"), size=22)
    elif tool in ("ground", "wall", "light", "emitter", "chaser"):
        label("Colour", x, y, INK, 22)
        y = swatches(x, y + 20, current_color(), set_color)
        if tool != "ground":
            mix_color(x, y, current_color(), set_color)
            y += 78
        stepper(x, y, "Brush size", brush_size, lambda: bump_brush(-1), lambda: bump_brush(1), 248)
        if tool == "ground":
            y += 68
            button((x, y, 121, 34), "Plain colour", lambda: set_ground(""), on=not ground_image, size=21)
            button((x + 127, y, 121, 34), "+ Picture", import_picture, color=BLUE, size=21)
            picture_grid(x, y + 40, ground_image, set_ground, rows=1)
    # room bar
    y = screen.get_height() - 90
    label("Room: " + scenes[current_scene]["name"], x, y, INK, 24, 248)
    button((x, y + 22, 40, 30), "<", lambda: room_step(-1))
    button((x + 44, y + 22, 40, 30), ">", lambda: room_step(1))
    button((x + 90, y + 22, 74, 30), "New", add_room, color=GREEN, size=22)
    button((x + 170, y + 22, 78, 30), "Rename", lambda: ask_text("Name of this room", scenes[current_scene]["name"], rename_room), size=22)
    button((x, y + 56, 248, 28), "Delete this room", lambda: confirm("Delete this whole room?", delete_room), size=20)

def delete_selected():
    global selection
    if selection and entity_exists(selection):
        push_undo()
        kind, eid = selection
        {"floor": floors, "object": objects, "trigger": triggers}[kind].pop(eid, None)
        selection = None

def resize_object(item, step):
    push_undo()
    size = int(clamp(item["rect"].width + step * TILE_SIZE, TILE_SIZE, TILE_SIZE * 8))
    item["rect"].size = (size, size)

def draw_selected(x, y):
    kind, eid = selection
    ent = get_entity(selection)
    if kind == "trigger":
        label("Story spot", x, y, INK, 30)
        button((x, y + 34, 248, 60), "Write what happens", lambda: go("events"), color=BLUE)
        y += 104
    elif kind == "object":
        names = {"wall": "Wall", "decoration": "Decoration", "light": "Lamp", "emitter": "Sparkles", "chaser": "Monster", "teleport": "Marker"}
        label(names.get(ent["type"], ent["type"]), x, y, INK, 30)
        y = swatches(x, y + 30, ent["color"], lambda c: change(ent, "color", c))
        button((x, y, 121, 36), "Blocks: " + ("YES" if ent["solid"] else "NO"), lambda: change(ent, "solid", not ent["solid"]), size=22)
        button((x + 127, y, 121, 36), "On top: " + ("YES" if ent.get("front") else "NO"), lambda: change(ent, "front", not ent.get("front")), size=22)
        y += 40
        button((x, y, 248, 34), "Picture: " + (ent.get("image") or "none"), lambda: change(ent, "image", cycle([""] + sorted(images), ent.get("image", ""))), size=22)
        y += 40
        if ent["type"] == "light":
            stepper(x, y, "Glow size", ent["light_radius"], lambda: change(ent, "light_radius", max(40, ent["light_radius"] - 40)),
                    lambda: change(ent, "light_radius", min(800, ent["light_radius"] + 40)), 248)
        elif ent["type"] == "chaser":
            stepper(x, y, "Monster speed", ent.get("speed", 85), lambda: change(ent, "speed", max(20, ent.get("speed", 85) - 15)),
                    lambda: change(ent, "speed", min(400, ent.get("speed", 85) + 15)), 248)
        else:
            stepper(x, y, "Size", ent["rect"].width // TILE_SIZE, lambda: resize_object(ent, -1), lambda: resize_object(ent, 1), 248)
        y += 72
    else:
        label("Ground", x, y, INK, 30)
        y = swatches(x, y + 34, ent[1] if not isinstance(ent[1], str) else (), lambda c: set_floor(eid, c))
    button((x, y, 248, 38), "Delete it", delete_selected, color=RED)

def set_floor(eid, color):
    push_undo()
    floors[eid] = (floors[eid][0], color)


def hero_set(key, value):
    hero[key] = value
    if key in ("cols", "rows"):
        for d in animation_directions:
            hero["dirs"][d] = min(hero["dirs"].get(d, 0), hero["rows"] - 1)
    build_hero()

def hero_row(direction):
    hero["dirs"][direction] = (hero["dirs"].get(direction, 0) + 1) % hero["rows"]
    build_hero()

def use_drawn_hero():
    hero.update({"file": "", "size": 32, "flip_left": False})
    build_hero()

def toggle_pixels():
    global pixel_mode
    pixel_mode = not pixel_mode
    if pixel_mode:
        use_drawn_hero()

def pixel_move(key, step):
    global sprite_editor_direction, sprite_editor_frame
    if key == "dir":
        sprite_editor_direction = (sprite_editor_direction + step) % 4
    else:
        sprite_editor_frame = (sprite_editor_frame + step) % 4

def pixel_clear():
    drawn_frames[sprite_editor_direction][sprite_editor_frame].fill((0, 0, 0, 0))
    build_hero()

def pixel_copy_all():
    source = drawn_frames[sprite_editor_direction][sprite_editor_frame].copy()
    for f in range(4):
        drawn_frames[sprite_editor_direction][f] = source.copy()
    build_hero()

PIXEL_GRID = (PANEL_WIDTH + 30, 90, 30)

def paint_pixel(pos, erase):
    gx, gy, z = PIXEL_GRID
    px, py = (pos[0] - gx) // z, (pos[1] - gy) // z
    if 0 <= px < SPRITE_SIZE and 0 <= py < SPRITE_SIZE:
        drawn_frames[sprite_editor_direction][sprite_editor_frame].set_at((px, py), (0, 0, 0, 0) if erase else (*current_color(), 255))
        build_hero()

def draw_hero_page():
    x = NAV_WIDTH + 14
    panel_back("My Hero", "Use your own sprite sheet, a single picture, or draw one.")
    button((x, 96, 248, 48), "+ Use my sprite sheet", import_hero, color=BLUE)
    button((x, 150, 248, 40), "Stop drawing" if pixel_mode else "Draw my own", toggle_pixels, on=pixel_mode)
    button((x, 196, 248, 40), "Back to simple hero", use_drawn_hero)
    stepper(x, 246, "How big in the game", hero["size"], lambda: hero_set("size", max(16, hero["size"] - 8)), lambda: hero_set("size", min(256, hero["size"] + 8)), 248)
    stepper(x, 318, "Animation speed", f"{round(1 / ANIMATION_SPEED)} per sec", lambda: anim_speed(0.02), lambda: anim_speed(-0.02), 248)
    ox = PANEL_WIDTH + 30
    if pixel_mode:
        label("Left click draws, right click erases", ox, 20, INK, 30)
        label(f"Facing {animation_directions[sprite_editor_direction]}, pose {sprite_editor_frame + 1} of 4", ox, 55, INK, 26)
        gx, gy, z = PIXEL_GRID
        frame = drawn_frames[sprite_editor_direction][sprite_editor_frame]
        for py in range(16):
            for px in range(16):
                c = frame.get_at((px, py))
                pygame.draw.rect(screen, (90, 88, 100) if c.a == 0 else c, (gx + px * z, gy + py * z, z - 1, z - 1))
        button((x, 394, 121, 38), "Turn", lambda: pixel_move("dir", 1))
        button((x + 127, 394, 121, 38), "Next pose", lambda: pixel_move("frame", 1))
        button((x, 438, 121, 38), "Copy to all", pixel_copy_all, size=22)
        button((x + 127, 438, 121, 38), "Wipe", pixel_clear)
        swatches(x, 486, current_color(), set_color)
        mix_color(x, 556, current_color(), set_color)
        return
    image = images.get(hero["file"])
    if image is None:
        paragraph("Press the blue button, or drag a picture onto this window. A sprite sheet is one picture with many poses in a grid.", ox, 40, 600, INK, 30)
    else:
        stepper(x, 394, "Poses across", hero["cols"], lambda: hero_set("cols", max(1, hero["cols"] - 1)), lambda: hero_set("cols", min(32, hero["cols"] + 1)), 248)
        stepper(x, 466, "Rows down", hero["rows"], lambda: hero_set("rows", max(1, hero["rows"] - 1)), lambda: hero_set("rows", min(32, hero["rows"] + 1)), 248)
        for i, d in enumerate(animation_directions):
            button((x + (i % 2) * 127, 540 + (i // 2) * 42, 121, 38), f"{d.title()}: row {hero['dirs'].get(d, 0) + 1}", lambda n=d: hero_row(n), size=22)
        button((x, 626, 248, 36), "Mirror right for left: " + ("YES" if hero["flip_left"] else "NO"), lambda: hero_set("flip_left", not hero["flip_left"]), size=22)
        w, h = image.get_size()
        fit = min((screen.get_width() - ox - 30) / w, 400 / h)
        sw, sh = max(1, int(w * fit)), max(1, int(h * fit))
        screen.blit(pygame.transform.scale(image, (sw, sh)), (ox, 30))
        for c in range(hero["cols"]):
            for r in range(hero["rows"]):
                pygame.draw.rect(screen, (80, 255, 120), (ox + c * sw // hero["cols"], 30 + r * sh // hero["rows"], sw // hero["cols"] + 1, sh // hero["rows"] + 1), 2)
    t = pygame.time.get_ticks()
    for i, d in enumerate(animation_directions):
        frames = hero_frames[i]
        frame = frames[int(t / 1000 / ANIMATION_SPEED) % len(frames)]
        bx = ox + i * 150
        label(d.title(), bx + 40, 460, INK, 28)
        screen.blit(fit_surface(frame, 120), (bx, 490))

def anim_speed(step):
    global ANIMATION_SPEED
    ANIMATION_SPEED = round(clamp(ANIMATION_SPEED + step, 0.04, 0.5), 2)


def sound_choices():
    return [""] + list(BUILTIN_SOUNDS) + sorted(sounds)

def nice_sound(name):
    return name.replace("builtin:", "built-in ") if name else "silent"

def pick_slot(index):
    global sound_page
    sound_page = index

def audio_set(slot, key, value):
    audio[slot][key] = value
    if key == "name" and slot != "music":
        play_slot(slot)

def draw_sounds_page():
    x = NAV_WIDTH + 14
    panel_back("Sounds", "Pick a moment, then choose what you hear.")
    for i, (slot, title) in enumerate(SOUND_SLOTS):
        button((x, 96 + i * 52, 248, 46), title, lambda n=i: pick_slot(n), on=sound_page == i)
    slot, title = SOUND_SLOTS[sound_page]
    data = audio[slot]
    ox = PANEL_WIDTH + 30
    label(title, ox, 24, INK, 44)
    label("Now playing: " + nice_sound(data["name"]), ox, 76, INK, 30, 620)
    button((ox, 116, 300, 54), "+ Use my own sound file", lambda: import_sound(slot=slot), color=BLUE)
    button((ox + 312, 116, 140, 54), "Listen", lambda: preview(slot), color=GREEN)
    button((ox + 464, 116, 140, 54), "Silent", lambda: audio_set(slot, "name", ""))
    names = sound_choices()[1:]
    if slot == "music":
        names = sorted(sounds)
    global list_page
    list_page = min(list_page, max(0, (len(names) - 1) // 12))
    for i, name in enumerate(names[list_page * 12:list_page * 12 + 12]):
        button((ox + (i % 2) * 306, 190 + (i // 2) * 48, 300, 42), nice_sound(name), lambda n=name: audio_set(slot, "name", n), on=data["name"] == name)
    if len(names) > 12:
        button((ox, 482, 140, 38), "< Back", lambda: turn_list(-1))
        button((ox + 150, 482, 140, 38), "More >", lambda: turn_list(1))
    stepper(ox, 534, "Loudness", f"{int(round(data['volume'] * 100))}%", lambda: audio_set(slot, "volume", round(max(0.0, data["volume"] - 0.1), 1)),
            lambda: audio_set(slot, "volume", round(min(1.0, data["volume"] + 0.1), 1)), 300)
    if slot == "step":
        stepper(ox + 312, 534, "Time between steps", f"{audio['step_gap']:.2f}s", lambda: step_gap(-0.04), lambda: step_gap(0.04), 292)
    if slot in ("step", "music"):
        key = "step_sound" if slot == "step" else "music"
        room = scenes[current_scene]
        what = room.get(key) or "same as everywhere"
        options = [""] + (sorted(sounds) if slot == "music" else list(BUILTIN_SOUNDS) + sorted(sounds))
        button((ox, 612, 604, 46), f"Only in '{room['name']}': {nice_sound(what)}  (click to change)", lambda: room.update({key: cycle(options, room.get(key, ""))}), size=24)

def step_gap(delta):
    audio["step_gap"] = round(clamp(audio["step_gap"] + delta, 0.12, 1.2), 2)

def turn_list(step):
    global list_page
    list_page = max(0, list_page + step)

def preview(slot):
    if slot == "music":
        start_music(audio["music"]["name"], force=True)
    else:
        play_slot(slot)


STEP_NAMES = {"say": "Someone says", "rsay": "Says one at random", "choice": "Add an answer",
              "set": "Set a counter", "add": "Add to a counter", "if": "Only if...",
              "end": "End of the 'only if'", "fx": "Screen effect", "shake": "Shake screen",
              "sound": "Play a sound", "warp": "Go to a room", "rwarp": "Go to random room",
              "teleport": "Move the hero", "wait": "Wait", "ambient": "Change darkness", "log": "Secret note"}
FIELD_NAMES = {"say": ["Who", "Words"], "rsay": ["Who", "Lines, split with |"], "choice": ["Answer", "Reply", "Spot number"],
               "set": ["Counter", "Value"], "add": ["Counter", "How much"], "if": ["Counter", "Test", "Value"],
               "fx": ["Effect", "Strength 0-1", "Seconds"], "shake": ["Strength 0-1", "Seconds"], "sound": ["Sound"],
               "warp": ["Room"], "rwarp": ["Room numbers, like 1,2"], "teleport": ["Across", "Down"],
               "wait": ["Seconds"], "ambient": ["Darkness 0-235"], "log": ["Note"], "end": []}
OP_WORDS = {"==": "is", "!=": "is not", ">": "more than", "<": "less than", ">=": "at least", "<=": "at most"}
DEFAULTS = {"say": ("Friend", "Hello!", ""), "set": ("coins", "10", ""), "add": ("coins", "1", ""),
            "if": ("coins", ">=", "5"), "fx": ("wobble", "0.7", "2"), "shake": ("0.6", "0.5", ""),
            "sound": ("builtin:ding", "", ""), "wait": ("1", "", ""), "ambient": ("100", "", "")}

def selected_spot():
    if selection and selection[0] == "trigger" and selection[1] in triggers:
        return triggers[selection[1]]
    return None

def open_spot(tid):
    global selection, event_target, event_scroll, adding_step
    selection = ("trigger", tid)
    event_target = "main"
    event_scroll = 0
    adding_step = False

def open_steps(target):
    global event_target, event_scroll, adding_step
    event_target = target
    event_scroll = 0
    adding_step = False

def current_steps():
    spot = selected_spot()
    if spot is None:
        return None
    if event_target != "main" and event_target < len(spot["choices"]):
        return spot["choices"][event_target]["script"]
    return spot["script"]

def show_adder():
    global adding_step
    adding_step = not adding_step

def add_step(kind):
    global adding_step, event_scroll
    steps = current_steps()
    if steps is None:
        return
    push_undo()
    a, b, c = DEFAULTS.get(kind, ("", "", ""))
    if kind == "warp":
        a = str(current_scene)
    steps = current_steps()
    steps.append({"type": kind, "a": a, "b": b, "c": c})
    if kind in ("set", "add", "if") and a not in variables:
        variables[a] = "0"
    adding_step = False
    event_scroll = max(0, len(steps) - 5)

def move_step(index, delta):
    steps = current_steps()
    other = index + delta
    if 0 <= other < len(steps):
        push_undo()
        steps = current_steps()
        steps[index], steps[other] = steps[other], steps[index]

def remove_step(index):
    push_undo()
    current_steps().pop(index)

def scroll_steps(delta):
    global event_scroll
    steps = current_steps() or []
    event_scroll = int(clamp(event_scroll + delta, 0, max(0, len(steps) - 1)))

def add_answer():
    spot = selected_spot()
    if len(spot["choices"]) >= 4:
        set_status("Four answers is the most for one spot.")
        return
    push_undo()
    selected_spot()["choices"].append({"text": "Yes", "response": "", "goto": 0, "script": []})

def remove_answer(index):
    push_undo()
    selected_spot()["choices"].pop(index)
    open_steps("main")

def field_widget(rect, block, slot, index):
    kind = block["type"]
    title = FIELD_NAMES[kind][index]
    value = block.get(slot, "")
    def put(v):
        block[slot] = v
    if kind == "if" and slot == "b":
        label(title, rect.x, rect.y - 19, INK, 20)
        button(rect, OP_WORDS.get(value or "==", value), lambda: put(cycle(OPS, value or "==")))
    elif kind in ("fx", "sound", "warp") and slot == "a":
        label(title, rect.x, rect.y - 19, INK, 20)
        if kind == "fx":
            options, shown = list(fx_state), value
        elif kind == "sound":
            options, shown = sound_choices()[1:], nice_sound(value)
        else:
            options = [str(i) for i in sorted(scenes)]
            shown = scenes[int(value)]["name"] if value in options else "choose"
        def nxt():
            put(cycle(options, value))
            if kind == "sound":
                play_sound(block["a"])
        button(rect, shown, nxt)
    else:
        textbox(rect, title, value, put)

def draw_events_page():
    x = NAV_WIDTH + 14
    panel_back("Story", "Pick a story spot in this room.")
    ids = list(triggers)
    global list_page
    list_page = min(list_page, max(0, (len(ids) - 1) // 8))
    for i, tid in enumerate(ids[list_page * 8:list_page * 8 + 8]):
        spot = triggers[tid]
        first = next((s.get("b", "") for s in spot["script"] if s["type"] == "say"), spot["text"])
        button((x, 96 + i * 48, 248, 42), f"#{tid} {first or 'empty spot'}", lambda t=tid: open_spot(t), on=selection == ("trigger", tid), size=22)
    if len(ids) > 8:
        button((x, 484, 121, 36), "< Back", lambda: turn_list(-1))
        button((x + 127, 484, 121, 36), "More >", lambda: turn_list(1))
    button((x, 530, 248, 44), "+ Place a new spot", lambda: (go("build"), set_tool("talk")), color=GREEN)
    button((x, screen.get_height() - 90, 121, 34), "< Room", lambda: room_step(-1))
    button((x + 127, screen.get_height() - 90, 121, 34), "Room >", lambda: room_step(1))
    label(scenes[current_scene]["name"], x, screen.get_height() - 46, INK, 26, 248)
    ox = PANEL_WIDTH + 14
    width = screen.get_width() - ox - 14
    pygame.draw.rect(screen, PAPER, (ox - 6, 6, width + 12, screen.get_height() - 12), border_radius=12)
    spot = selected_spot()
    if spot is None:
        paragraph("A story spot is a square in your world. When the hero steps on it, your steps happen from top to bottom. Place one, then click it in the list.", ox + 16, 30, width - 32, INK, 32)
        return
    button((ox, 14, 120, 38), "Main", lambda: open_steps("main"), on=event_target == "main", size=22)
    for i, answer in enumerate(spot["choices"][:4]):
        button((ox + 126 + i * 126, 14, 120, 38), "If: " + answer["text"], lambda n=i: open_steps(n), on=event_target == i, size=22)
    button((ox, 58, 150, 34), "+ Answer", add_answer, size=22)
    button((ox + 156, 58, 210, 34), "Happens: " + ("only once" if spot["once"] else "every time"), lambda: change(spot, "once", not spot["once"]), size=22)
    button((ox + 372, 58, 130, 34), "Delete spot", lambda: confirm("Delete this story spot?", delete_selected), color=RED, size=22)
    top = 104
    if event_target != "main" and event_target < len(spot["choices"]):
        answer = spot["choices"][event_target]
        textbox((ox, 120, 190, 38), "Answer button", answer["text"], lambda v: answer.update({"text": v or "Yes"}))
        textbox((ox + 198, 120, width - 330, 38), "Hero replies", answer["response"], lambda v: answer.update({"response": v}))
        button((ox + width - 124, 120, 124, 38), "Remove", lambda: remove_answer(event_target), color=RED, size=22)
        top = 168
    elif spot["text"]:
        textbox((ox, 120, width, 38), "Opening words", spot["text"], lambda v: spot.update({"text": v}))
        top = 168
    if adding_step:
        label("What should happen next?", ox, top, INK, 32)
        kinds = [k for k in BLOCK_ORDER if k != "log"]
        for i, kind in enumerate(kinds):
            button((ox + (i % 3) * (width // 3), top + 40 + (i // 3) * 62, width // 3 - 8, 54), STEP_NAMES[kind], lambda k=kind: add_step(k))
        button((ox, screen.get_height() - 66, 200, 48), "Cancel", show_adder)
        return
    steps = current_steps()
    visible = max(1, (screen.get_height() - top - 80) // 92)
    y = top
    for index in range(event_scroll, min(len(steps), event_scroll + visible)):
        block = steps[index]
        pygame.draw.rect(screen, CARD, (ox, y, width, 86), border_radius=10)
        label(f"{index + 1}. {STEP_NAMES.get(block['type'], block['type'])}", ox + 10, y + 7, BLUE, 26)
        button((ox + width - 150, y + 4, 44, 28), "Up", lambda i=index: move_step(i, -1), size=20)
        button((ox + width - 102, y + 4, 52, 28), "Down", lambda i=index: move_step(i, 1), size=20)
        button((ox + width - 46, y + 4, 40, 28), "X", lambda i=index: remove_step(i), color=RED, size=22)
        specs = BLOCK_SPECS.get(block["type"], [])
        fx = ox + 10
        total = sum(s[2] for s in specs) or 1
        for n, (slot, _, w) in enumerate(specs):
            fw = int((width - 20) * w / total) - 6
            field_widget(pygame.Rect(fx, y + 50, fw, 31), block, slot, n)
            fx += fw + 6
        y += 92
    if not steps:
        label("Nothing happens yet. Press the green button.", ox + 10, top + 10, INK, 28)
    button((ox, screen.get_height() - 66, 240, 48), "+ Add a step", show_adder, color=GREEN)
    if len(steps) > visible:
        button((ox + 250, screen.get_height() - 66, 100, 48), "Up", lambda: scroll_steps(-1))
        button((ox + 356, screen.get_height() - 66, 100, 48), "Down", lambda: scroll_steps(1))


def add_widget(kind):
    global ui_selected
    push_undo()
    create_ui_element(60, 60 + (len(ui_elements) % 8) * 50, kind)
    ui_elements[ui_selected]["text_color"] = (255, 255, 255)

def delete_widget():
    global ui_selected
    if ui_selected in ui_elements:
        push_undo()
        ui_elements.pop(ui_selected, None)
        ui_selected = None

def draw_screen_page():
    x = NAV_WIDTH + 14
    panel_back("Words", "Put words, boxes and buttons on the game screen. Drag to move.")
    for i, (kind, text) in enumerate((("text", "+ Words"), ("panel", "+ Box"), ("button", "+ Button"))):
        button((x, 120 + i * 48, 248, 42), text, lambda k=kind: add_widget(k), color=GREEN)
    if ui_selected not in ui_elements:
        paragraph("Tip: type {coins} inside words to show a counter.", x, 280, 248)
        return
    e = ui_elements[ui_selected]
    y = 290
    if e["type"] != "panel":
        textbox((x, y, 248, 38), "Words shown", e["text"], lambda v: e.update({"text": v}))
        y += 48
        stepper(x, y, "Letter size", e["font_size"], lambda: change(e, "font_size", max(14, e["font_size"] - 4)), lambda: change(e, "font_size", min(96, e["font_size"] + 4)), 248)
        y += 72
    label("Colour", x, y, INK, 22)
    key = "text_color" if e["type"] == "text" else "color"
    y = swatches(x, y + 20, e[key], lambda c: change(e, key, c))
    button((x, y, 121, 34), "Wider", lambda: e["rect"].__setattr__("width", e["rect"].width + 20))
    button((x + 127, y, 121, 34), "Narrower", lambda: e["rect"].__setattr__("width", max(20, e["rect"].width - 20)))
    y += 40
    if e["type"] == "button":
        options = [0] + list(triggers)
        button((x, y, 248, 36), "Runs spot: " + (f"#{e['action']}" if e["action"] else "none"), lambda: change(e, "action", cycle(options, e["action"])), size=22)
        y += 42
    button((x, y, 248, 36), "Delete it", delete_widget, color=RED)


def set_speed(step):
    global player_speed
    player_speed = int(clamp(player_speed + step, 40, 1000))

def set_dark(step):
    global ambient_override, ambient_backup
    value = int(clamp(scene_light() + step, 0, 235))
    scenes[current_scene]["ambient"] = value
    ambient_override = ambient_backup = value

def rename_game(text):
    global project_name
    project_name = text.strip() or "My Game"

def toggle_cycle_day():
    global day_locked
    day_locked = not day_locked

def toggle_full():
    global is_fullscreen, WIDTH, HEIGHT
    is_fullscreen = not is_fullscreen
    if not is_fullscreen:
        WIDTH, HEIGHT = BASE_WIDTH, BASE_HEIGHT
    apply_settings()

def new_counter():
    ask_text("Name of the new counter (like coins)", "", lambda v: variables.setdefault(v.strip(), "0") if v.strip() else None)

def draw_settings_page():
    x = NAV_WIDTH + 14
    panel_back("Settings", "Change how your whole game works.")
    textbox((x, 110, 248, 40), "Game name", project_name, rename_game)
    stepper(x, 164, "Walking speed", player_speed, lambda: set_speed(-20), lambda: set_speed(20), 248)
    stepper(x, 236, "Darkness in this room", scene_light(), lambda: set_dark(-20), lambda: set_dark(20), 248)
    button((x, 312, 248, 40), "Day and night: " + ("OFF" if day_locked else "ON"), toggle_cycle_day)
    button((x, 358, 248, 40), "Full screen", toggle_full)
    button((x, 412, 248, 52), "Make a shareable copy", export_game, color=BLUE)
    button((x, 476, 248, 40), "Start screen", lambda: go("home"))
    button((x, 526, 248, 46), "Type: " + dict(VIEWS)[game_view], set_view, color=BLUE)
    ox = PANEL_WIDTH + 30
    label("Room background colour", ox, 24, INK, 30)
    room = scenes[current_scene]
    swatches(ox, 58, room.get("bg", DEFAULT_BG), lambda c: room.update({"bg": c}))
    label("Counters (coins, keys, days...)", ox, 150, INK, 30)
    button((ox, 184, 240, 40), "+ New counter", new_counter, color=GREEN)
    for i, name in enumerate(list(variables)[:9]):
        y = 234 + i * 46
        button((ox, y, 380, 40), f"{name} starts at {show_val(variables[name])}", lambda n=name: ask_text("Starting value of " + n, variables[n], lambda v: variables.update({n: v})))
        button((ox + 390, y, 90, 40), "Delete", lambda n=name: variables.pop(n, None), color=RED, size=22)

HELP = [
    ("Make a game in 5 steps", ["1. BUILD: pick Ground or Wall, then click and drag in the world.",
        "2. MY HERO: use your own character picture, or keep the simple one.",
        "3. STORY: place a Story spot, then add steps like 'Someone says'.",
        "4. SOUNDS: choose footsteps, music and other noises.",
        "5. Press the big green PLAY button. Walk with the arrow keys.",
        "Made a mistake? Press Undo. Nothing to fear."]),
    ("Your own pictures and sounds", ["Press a blue button to choose a file, or drag a file onto the window.",
        "Pictures: PNG, JPG, BMP or GIF. Sounds: WAV, OGG or MP3.",
        "A PNG with a see-through background looks best.",
        "Sprite sheet: set 'Poses across' and 'Rows down' until each green box",
        "holds exactly one pose. Then pick which row faces which way.",
        "Decorations can block the hero, or sit on top (good for tree tops)."]),
    ("While playing", ["Arrow keys or W A S D: walk.", "Space or mouse click: keep reading.",
        "Number keys or click: choose an answer.", "Esc: pause.",
        "Mouse wheel in the editor: zoom in and out.",
        "While building, arrow keys move around the world.",
        "Jumping game: Space or Up to jump. Land on a monster to squash it.",
        "3D game: W S walk, A D step sideways, arrows or mouse to turn."])]

def help_turn():
    global help_page
    help_page = (help_page + 1) % len(HELP)

def draw_help_page():
    backdrop()
    title, lines = HELP[help_page]
    label(title, 60, 50, INK, 56)
    y = 140
    for line in lines:
        y = paragraph(line, 60, y, screen.get_width() - 120, INK, 34) + 24
    button((60, screen.get_height() - 100, 260, 64), "Next page", help_turn, color=BLUE, size=34)
    button((340, screen.get_height() - 100, 260, 64), "Start building", lambda: go("build"), color=GREEN, size=34)

def draw_home():
    backdrop()
    cx = screen.get_width() // 2
    for offset, color in ((4, (255, 40, 170)), (-3, NEON), (0, INK)):
        label("LSD ENGINE", cx - 190 + offset, 56, color, 86)
    label("Make your own 2D or 3D game.", cx - 170, 138, INK, 32)
    y = 190
    choices = []
    if os.path.exists(PROJECT_FILE):
        choices.append(("Carry on with my game", lambda: go("build"), GREEN))
    choices += [("Start a new game", lambda: go("new"), BLUE),
                ("Show me an example (little shop)", lambda: backup_then(example_game), CARD),
                ("Show me the dream world example", lambda: backup_then(dream_game), CARD),
                ("How does it work?", lambda: go("help"), CARD)]
    for text, action, color in choices:
        button((cx - 270, y, 540, 74), text, action, color=color, size=38)
        y += 90

def toggle_pause(value):
    global paused
    paused = value

def ask_quit():
    global running
    running = False

def draw_play():
    if game_view == "3d":
        draw_3d()
    else:
        screen.fill(scenes[current_scene].get("bg", DEFAULT_BG))
        draw_world()
        draw_lighting()
    apply_screen_fx()
    draw_dialogue()
    draw_ui_elements(False)
    draw_banner()
    for element in ui_elements.values():
        if element["type"] == "button" and element["action"]:
            buttons.append((ui_rect(element), lambda t=element["action"]: None if dialogue_active else jump_to_trigger(t)))
    if dialogue_active and dialogue_choices:
        for i, rect in enumerate(choice_rects()):
            buttons.append((rect, lambda n=i: select_choice(n)))
    if not PLAY_ONLY:
        button((screen.get_width() - 220, 12, 206, 48), "Stop playing", stop_game, color=RED)
    if paused:
        buttons.clear()
        shade = pygame.Surface(screen.get_size(), pygame.SRCALPHA)
        shade.fill((0, 0, 0, 200))
        screen.blit(shade, (0, 0))
        cx, y = screen.get_width() // 2 - 170, 180
        label("Paused", cx + 105, 110, INK, 52)
        items = [("Keep playing", lambda: toggle_pause(False)), ("Save my place", save_state),
                 ("Load my place", load_state), ("Full screen", toggle_full),
                 ("Quit game", ask_quit) if PLAY_ONLY else ("Back to building", stop_game)]
        for text, action in items:
            button((cx, y, 340, 64), text, action, size=34)
            y += 78

def draw_world_area():
    screen.fill(scenes[current_scene].get("bg", DEFAULT_BG))
    draw_grid()
    draw_world()
    if page == "screen":
        draw_ui_elements(True)
        return
    mouse = pygame.mouse.get_pos()
    if mouse[0] > UI_WIDTH and modal is None:
        x, y = get_mouse_tile(mouse)
        size = brush_size if tool in ("ground", "wall", "erase") else deco_scale if tool == "deco" else 1
        off = (size // 2) * TILE_SIZE if tool in ("ground", "wall", "erase") else 0
        rect = rect_to_screen(pygame.Rect(x - off, y - off, size * TILE_SIZE, size * TILE_SIZE))
        if tool == "deco" and brush_image in images:
            ghost = scaled_image(brush_image, rect.width, rect.height).copy()
            ghost.set_alpha(150)
            screen.blit(ghost, rect)
        pygame.draw.rect(screen, (255, 255, 255), rect, 3)

def draw_modal():
    if modal is None:
        return
    buttons.clear()
    shade = pygame.Surface(screen.get_size(), pygame.SRCALPHA)
    shade.fill((0, 0, 0, 170))
    screen.blit(shade, (0, 0))
    box = pygame.Rect(0, 0, 760, 300)
    box.center = (screen.get_width() // 2, screen.get_height() // 2)
    pygame.draw.rect(screen, PAPER, box, border_radius=16)
    y = paragraph(modal["title"], box.x + 30, box.y + 28, box.width - 60, INK, 34)
    if modal["kind"] == "text":
        field = pygame.Rect(box.x + 30, box.y + 110, box.width - 60, 60)
        pygame.draw.rect(screen, CARD, field, border_radius=8)
        pygame.draw.rect(screen, BLUE, field, 3, border_radius=8)
        shown = modal["buf"]
        while len(shown) > 1 and get_font(34).size(shown)[0] > field.width - 30:
            shown = shown[1:]
        label(shown + "_", field.x + 12, field.y + 18, INK, 34)
        label("Type, then press Enter or OK.", box.x + 30, box.y + 180, INK, 24)
        yes, no = "OK", "Cancel"
    else:
        yes, no = "Yes", "No"
    button((box.x + 30, box.bottom - 84, 330, 60), yes, lambda: close_modal(True), color=GREEN, size=34)
    button((box.right - 360, box.bottom - 84, 330, 60), no, lambda: close_modal(False), size=34)

def render():
    buttons.clear()
    if page == "home":
        draw_home()
    elif page == "help":
        draw_help_page()
    elif page == "new":
        draw_new_page()
    elif page == "play":
        draw_play()
    else:
        if page in ("build", "screen", "settings"):
            if page == "settings":
                backdrop()
            else:
                draw_world_area()
        else:
            backdrop()
        draw_nav()
        {"build": draw_build_panel, "hero": draw_hero_page, "events": draw_events_page,
         "sounds": draw_sounds_page, "screen": draw_screen_page, "settings": draw_settings_page}[page]()
    draw_modal()
    if status_timer > 0:
        image = get_font(28).render(status_message, True, DARK)
        box = image.get_rect(midtop=((screen.get_width() + UI_WIDTH) // 2, 10)).inflate(28, 16)
        box.top = 8
        pygame.draw.rect(screen, GOLD, box, border_radius=10)
        screen.blit(image, image.get_rect(center=box.center))


def place_decoration(x, y):
    if brush_image not in images:
        set_status("First press '+ Add my picture' and pick one.")
        return
    size = deco_scale * TILE_SIZE
    rect = pygame.Rect(x, y, size, size)
    for item_id, item in list(objects.items()):
        if item["type"] == "decoration" and item["rect"].topleft == rect.topleft:
            del objects[item_id]
    objects[alloc_id()] = {"rect": rect, "type": "decoration", "color": (255, 255, 255), "solid": deco_solid,
                           "light_radius": 180, "link": 0, "image": brush_image, "front": deco_front}

def paint_at(pos):
    x, y = get_mouse_tile(pos)
    half = brush_size // 2
    if tool in ("ground", "wall", "erase"):
        for ox in range(-half, brush_size - half):
            for oy in range(-half, brush_size - half):
                cx, cy = x + ox * TILE_SIZE, y + oy * TILE_SIZE
                if tool == "ground":
                    create_floor(cx, cy, TILE_SIZE, ground_image or current_color())
                elif tool == "wall":
                    create_object(cx, cy, TILE_SIZE, "wall", current_color())
                else:
                    erase_world(pygame.Rect(cx, cy, TILE_SIZE, TILE_SIZE))

def world_click(event):
    global selection
    x, y = get_mouse_tile(event.pos)
    if event.button == 3:
        push_undo()
        erase_world(pygame.Rect(x, y, TILE_SIZE, TILE_SIZE))
        return
    if event.button != 1:
        return
    if tool == "select":
        select_at(event.pos)
        return
    push_undo()
    selection = None
    if tool == "talk":
        existing = next((i for i, t in triggers.items() if t["rect"].collidepoint((x + 1, y + 1))), None)
        if existing is None:
            create_trigger(x, y, TILE_SIZE)
            existing = selection[1]
        go("events")
        open_spot(existing)
    elif tool == "deco":
        place_decoration(x, y)
    elif tool == "start":
        scenes[current_scene]["spawn"] = (x + TILE_SIZE // 2, y + TILE_SIZE // 2)
        player_pos.update(scenes[current_scene]["spawn"])
        set_status("Your hero will start here.")
    elif tool in ("light", "emitter", "chaser"):
        create_object(x, y, TILE_SIZE, tool, current_color())
    else:
        paint_at(event.pos)

def mouse_down(event):
    global ui_selected, ui_drag
    if event.button == 1:
        for rect, action in reversed(buttons):
            if rect.collidepoint(event.pos):
                play_slot("click") if page != "play" else None
                action()
                return
    if modal:
        return
    if page == "play":
        if event.button == 1 and not paused and dialogue_active and not dialogue_choices:
            advance_dialogue()
    elif page == "hero" and pixel_mode and event.button in (1, 3):
        paint_pixel(event.pos, event.button == 3)
    elif page == "build" and event.pos[0] > UI_WIDTH:
        world_click(event)
    elif page == "screen" and event.pos[0] > UI_WIDTH and event.button == 1:
        ui_selected = ui_element_at(event.pos)
        if ui_selected is not None:
            push_undo()
            r = ui_elements[ui_selected]["rect"]
            ui_drag = (event.pos[0] - r.x, event.pos[1] - r.y)

def mouse_move(event):
    pressed = pygame.mouse.get_pressed()
    if modal:
        return
    if page == "play" and game_view == "3d" and not paused and pressed[2]:
        turn_with_mouse(event.rel[0])
    if page == "hero" and pixel_mode and (pressed[0] or pressed[2]) and event.pos[0] > UI_WIDTH:
        paint_pixel(event.pos, pressed[2])
    elif page == "build" and event.pos[0] > UI_WIDTH:
        if pressed[2]:
            erase_world(pygame.Rect(*get_mouse_tile(event.pos), TILE_SIZE, TILE_SIZE))
        elif pressed[0]:
            paint_at(event.pos)
    elif page == "screen" and pressed[0] and ui_drag and ui_selected in ui_elements:
        r = ui_elements[ui_selected]["rect"]
        r.topleft = (max(0, event.pos[0] - ui_drag[0]), max(0, event.pos[1] - ui_drag[1]))

def advance_dialogue():
    global dialogue_shown
    if dialogue_shown < len(dialogue_text):
        dialogue_shown = len(dialogue_text)
    else:
        close_dialogue()

def key_down(event):
    global paused, running
    if modal:
        if event.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
            close_modal(True)
        elif event.key == pygame.K_ESCAPE:
            close_modal(False)
        elif modal["kind"] == "text" and event.key == pygame.K_BACKSPACE:
            modal["buf"] = "" if modal["fresh"] else modal["buf"][:-1]
            modal["fresh"] = False
        elif modal["kind"] == "text" and event.unicode and event.unicode.isprintable() and len(modal["buf"]) < 200:
            modal["buf"] += event.unicode
            modal["fresh"] = False
        return
    if page == "play":
        if event.key == pygame.K_ESCAPE:
            paused = not paused
        elif event.key == pygame.K_TAB and not PLAY_ONLY:
            stop_game()
        elif event.key == pygame.K_F11:
            toggle_full()
        elif not paused and dialogue_active and dialogue_choices and pygame.K_1 <= event.key <= pygame.K_9:
            select_choice(event.key - pygame.K_1)
        elif not paused and dialogue_active and not dialogue_choices and event.key in (pygame.K_SPACE, pygame.K_RETURN):
            advance_dialogue()
        elif not paused and game_view == "side" and event.key in (pygame.K_SPACE, pygame.K_w, pygame.K_UP):
            jump()
        return
    ctrl = pygame.key.get_mods() & pygame.KMOD_CTRL
    if ctrl and event.key == pygame.K_z:
        undo()
    elif ctrl and event.key == pygame.K_y:
        redo()
    elif ctrl and event.key == pygame.K_s:
        save_project()
    elif ctrl and event.key == pygame.K_c:
        copy_selection()
    elif ctrl and event.key == pygame.K_v:
        paste_clipboard(*get_mouse_tile(pygame.mouse.get_pos()))
    elif event.key == pygame.K_TAB and page not in ("home", "new"):
        play_game()
    elif event.key == pygame.K_F1:
        go("help")
    elif event.key == pygame.K_DELETE and page == "build":
        delete_selected()
    elif event.key == pygame.K_ESCAPE and page != "home":
        go("build")


def main():
    global running, status_timer, banner_timer, screen, WIDTH, HEIGHT, zoom, autosave_timer, ui_drag
    scan_sounds()
    scan_images()
    switch_scene(new_scene("Room 1"))
    load_project()
    if PLAY_ONLY:
        pygame.display.set_caption(project_name)
        player_pos.update(scenes[current_scene]["spawn"])
        play_game()
    else:
        go("home")
    while running:
        dt = min(clock.tick(target_fps or 0) / 1000, 0.05)
        status_timer = max(0, status_timer - dt)
        banner_timer = max(0, banner_timer - dt)
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.VIDEORESIZE and not is_fullscreen:
                WIDTH, HEIGHT = max(1100, event.w), max(720, event.h)
                apply_settings()
            elif event.type == pygame.DROPFILE and not PLAY_ONLY and page not in ("play", "home", "new"):
                handle_drop(event.file)
            elif event.type == pygame.KEYDOWN:
                key_down(event)
            elif event.type == pygame.MOUSEBUTTONDOWN:
                mouse_down(event)
            elif event.type == pygame.MOUSEBUTTONUP:
                ui_drag = None
            elif event.type == pygame.MOUSEMOTION:
                mouse_move(event)
            elif event.type == pygame.MOUSEWHEEL:
                if page == "build":
                    zoom = clamp(zoom + event.y * 0.1, 0.4, 3.0)
                    update_camera()
                elif page == "events":
                    scroll_steps(-event.y)
        if page == "play" and not paused:
            if game_view == "side":
                update_side(dt)
            elif game_view == "3d":
                update_3d(dt)
            else:
                update_player(dt)
            update_dialogue(dt)
            update_day(dt)
            update_fx(dt)
            update_emitters(dt)
            if game_view == "side":
                side_monsters(dt)
            else:
                update_chasers(dt)
            update_scripts(dt)
        elif page == "build" and not modal:
            update_player(dt, play=False)
        update_particles(dt)
        if page not in ("play", "home", "new") and not PLAY_ONLY:
            autosave_timer += dt
            if autosave_timer > 60:
                autosave_timer = 0
                save_project(AUTOSAVE_FILE)
        render()
        pygame.display.flip()
    if not PLAY_ONLY and page not in ("home", "new"):
        if not editor_mode:
            start_edit()
        save_project()
    pygame.quit()

if __name__ == "__main__":
    main()
