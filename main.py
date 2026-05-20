import os
import random
import math
import pygame
import csv
import sys
from os import listdir
from os.path import isfile, join






pygame.init()




pygame.display.set_caption("Ninja Frog")

pygame.mixer.music.load('main loop music.mp3') 

pygame.mixer.music.play(-1) 
pygame.mixer.music.set_volume(.06)


BG_COLOR = (255, 255, 255)
WIDTH, HEIGHT = 800, 900
FPS = 60
PLAYER_VEL = 5
TILE_SIZE = 16
GRAVITY = .8
window   = pygame.display.set_mode((WIDTH, HEIGHT))




def flip(sprites):
    return [pygame.transform.flip(sprite, True, False) for sprite in sprites]




def load_sprite_sheets(dir1, dir2, width, height, direction=False):
    path = join("assets", dir1, dir2)
    images = [f for f in listdir(path) if isfile(join(path, f))]




    all_sprites = {}




    for image in images:
        sprite_sheet = pygame.image.load(join(path, image)).convert_alpha()




        sprites = []
        for i in range(sprite_sheet.get_width() // width):
            surface = pygame.Surface((width, height), pygame.SRCALPHA, 32)
            rect = pygame.Rect(i * width, 0, width, height)
            surface.blit(sprite_sheet, (0, 0), rect)
            sprites.append(surface)




        if direction:
            all_sprites[image.replace(".png", "") + "_right"] = sprites
            all_sprites[image.replace(".png", "") + "_left"] = flip(sprites)
        else:
            all_sprites[image.replace(".png", "")] = sprites




    return all_sprites




# --- Tiled Map FUNCTIONS ---
def load_csv_map(filename):
    with open(filename, "r") as file:
        return [row for row in csv.reader(file)]




def load_tilesheet(filename, size):
    sheet = pygame.image.load(filename).convert_alpha()
    tiles = []
    for y in range(0, sheet.get_height(), size):
        for x in range(0, sheet.get_width(), size):
            tiles.append(sheet.subsurface(pygame.Rect(x, y, size, size)))
    return tiles




def draw_map(surface, map_data, tiles, size, offset_x):
    for r, row in enumerate(map_data):
        for c, tile_id in enumerate(row):
            tile_id = tile_id.strip()
            if tile_id != "-1":
                idx = int(tile_id)
                if idx < len(tiles):  # ← Guard against out-of-range IDs
                    surface.blit(tiles[idx], (c * size - offset_x, r * size))
                else:
                    print(f"Warning: tile ID {idx} out of range (max {len(tiles)-1}) at row {r}, col {c}")


# load collisions
def load_collisions(csv_path, TILE_SIZE):
    walls = []
    with open(csv_path, newline='') as f:
        reader = csv.reader(f)
        for row_index, row in enumerate(reader):
            for col_index, tile_id in enumerate(row):
                tile_id = tile_id.strip()
                if tile_id == "-1":
                    continue
                x = col_index * TILE_SIZE
                y = row_index * TILE_SIZE
                walls.append(pygame.Rect(x, y, TILE_SIZE, TILE_SIZE))
    return walls

def load_coins(csv_path, TILE_SIZE):
    coins = []
    with open(csv_path, newline='') as f:
        reader = csv.reader(f)
        for row_index, row in enumerate(reader):
            for col_index, tile_id in enumerate(row):
                tile_id = tile_id.strip()
                if tile_id in ["568", "569"]:   # ← your coin tile IDs
                    x = col_index * TILE_SIZE
                    y = row_index * TILE_SIZE
                    coins.append({
                        "rect": pygame.Rect(x, y, TILE_SIZE, TILE_SIZE),
                        "tile_id": tile_id
                    })
    return coins


def load_water(csv_path, TILE_SIZE):
    water_tiles = []
    with open(csv_path, newline='') as f:
        reader = csv.reader(f)
        for row_index, row in enumerate(reader):
            for col_index, tile_id in enumerate(row):
                tile_id = tile_id.strip()
                if tile_id in ["124", "125"]:
                    x = col_index * TILE_SIZE
                    y = row_index * TILE_SIZE
                    water_tiles.append(pygame.Rect(x, y, TILE_SIZE, TILE_SIZE))
    return water_tiles

def load_portal(csv_path, TILE_SIZE, portal_tile_id):
    """
    Returns a list of Rects for any tile matching portal_tile_id.
    portal_tile_id should be a string, e.g. "42"
    """
    portals = []
    with open(csv_path, newline='') as f:
        reader = csv.reader(f)
        for row_index, row in enumerate(reader):
            for col_index, tile_id in enumerate(row):
                tile_id = tile_id.strip()
                if tile_id == portal_tile_id:
                    x = col_index * TILE_SIZE
                    y = row_index * TILE_SIZE
                    portals.append(pygame.Rect(x, y, TILE_SIZE, TILE_SIZE))
    return portals

def load_level(map_path, tileset_path, collision_path, water_path, portal_tile_id, coin_path=None):
    """
    Loads and returns all data needed to run a level.
    """
    return {
        "map":     load_csv_map(map_path),
        "tiles":   load_tilesheet(tileset_path, TILE_SIZE),
        "walls":   load_collisions(collision_path, TILE_SIZE),
        "water":   load_water(water_path, TILE_SIZE),
        "portals": load_portal(map_path, TILE_SIZE, portal_tile_id) if portal_tile_id else [],
       "coins":   load_coins(coin_path or map_path, TILE_SIZE) #
    }
def check_portal(player, portals):
    # Extend rect 4px downward so standing on top of the tile triggers it
    detection_rect = pygame.Rect(
        player.rect.x,
        player.rect.y,
        player.rect.width,
        player.rect.height + 4   # ← reach down into the tile below
    )
    for portal in portals:
        if detection_rect.colliderect(portal):
            return True
    return False

COIN_VALUES = {
    "119": 10,   # tile 119 worth 10 points
    "103": 25,   # tile 103 worth 25 points (portal tile — see note below)
}

def check_coins(player, coins):
    """
    Returns the points earned this frame and removes collected coins in place.
    Uses a feet-only detection rect so jumping through doesn't count.
    """
    points_earned = 0
    feet_rect = pygame.Rect(
        player.rect.x,
        player.rect.bottom - 4,   # just the bottom 4px of the player
        player.rect.width,
        8                          # 8px tall detection band
    )
    coins_to_remove = []
    for coin in coins:
        if feet_rect.colliderect(coin["rect"]):
            points_earned += COIN_VALUES.get(coin["tile_id"], 10)
            coins_to_remove.append(coin)
    for coin in coins_to_remove:
        coins.remove(coin)
    return points_earned







class Bullet:
    SPEED = 10          # How fast the bullet travels (pixels per frame)
    WIDTH = 8           # Visual width of the bullet rect
    HEIGHT = 4          # Visual height of the bullet rect

    def __init__(self, x, y, direction):
        self.rect = pygame.Rect(x, y, self.WIDTH, self.HEIGHT)
        self.direction = direction

    def loop(self):
        if self.direction == "right":
            self.rect.x += self.SPEED
        else:
            self.rect.x -= self.SPEED

        # Tell the main loop to remove this bullet if it's off-screen
        if self.rect.right < 0 or self.rect.left > WIDTH:
            return True   # "I'm done, delete me"
        return False      # "Still active, keep me"

    def draw(self, win, offset_x):
        """Draw the bullet as a yellow rectangle."""
        pygame.draw.rect(
            win,
            (255, 255, 0),                          # Yellow colour
            (self.rect.x - offset_x, self.rect.y,   # Adjust for camera scroll
             self.WIDTH, self.HEIGHT)
        )



class Player(pygame.sprite.Sprite):
    SPRITES = load_sprite_sheets("MainCharacters", "NinjaFrog", 32, 32, True)
    ANIMATION_DELAY = 3 # Adjusted for smoother movement




    def __init__(self, x, y, width, height):
        self.rect = pygame.Rect(x, y, width, height)
        self.x_vel = 0
        self.y_vel = 0
        self.direction = "left"
        self.animation_count = 0
        self.sprite = self.SPRITES["idle_left"][0]
        self.fall_count = 0 # Track how long we've been falling
        self.in_water = False  # NEW
        self.shoot_cooldown = 0     # Counts down frames between shots
        self.SHOOT_DELAY = 20       # Minimum frames between each bullet (prevents spamming)





    def move(self, dx, dy):
        self.rect.x += dx
        self.rect.y += dy




    def move_left(self, vel):
        self.x_vel = -vel
        if self.direction != "left":
            self.direction = "left"
            self.animation_count = 0
       


    def move_right(self, vel):
        self.x_vel = vel
        if self.direction != "right":
            self.direction = "right"
            self.animation_count = 0


    def jump(self):
        if self.fall_count == 0:
            self.y_vel = -PLAYER_VEL * 2  
            self.rect.y -= 2              
            self.fall_count = 1
            self.animation_count = 0


    def loop(self, fps, walls, water_tiles):
    
        feet_rect = pygame.Rect(self.rect.x - 1, self.rect.y, self.rect.width + 2, self.rect.height + 2)

        self.in_water = False
        for water in water_tiles:
            if feet_rect.colliderect(water):  # 👈 feet_rect
                self.in_water = True
                break

        if self.in_water:
            self.x_vel = 0
            self.y_vel = 2
            self.rect.y += self.y_vel
            self.update_sprite()
            return True  # 👈 Signal game over to main loop

    # Normal physics
        self.y_vel += GRAVITY
        if self.y_vel > 8:
            self.y_vel = 8

        self.rect.x += self.x_vel
        self.check_collision(walls, self.x_vel, 0)

        self.rect.y += self.y_vel
        self.check_collision(walls, 0, self.y_vel)

        if self.fall_count > 0:
            self.fall_count += 1

        # Check if player has entered water
        for tile in water_tiles:
            if self.rect.colliderect(tile):
                self.in_water = True
                break
        if self.shoot_cooldown > 0:
            self.shoot_cooldown -= 1
        self.update_sprite()

    def shoot(self):
        if self.shoot_cooldown > 0:
            return None   # Not ready to shoot yet

        self.shoot_cooldown = self.SHOOT_DELAY

        # Spawn the bullet at the player's center, vertically centered
        bullet_x = self.rect.right if self.direction == "right" else self.rect.left - Bullet.WIDTH
        bullet_y = self.rect.centery - Bullet.HEIGHT // 2

        return Bullet(bullet_x, bullet_y, self.direction)


    def check_collision(self, walls, dx, dy):
        for wall in walls:
            if self.rect.colliderect(wall):
                if dx > 0: # Hit right wall
                    self.rect.right = wall.left
                elif dx < 0: # Hit left wall
                    self.rect.left = wall.right
               
                if dy > 0: # Hit ground
                    self.rect.bottom = wall.top
                    self.y_vel = 0
                    self.fall_count = 0  # CRITICAL: Reset this so we can jump again
                elif dy < 0: # Hit ceiling
                    self.rect.top = wall.bottom
                    self.y_vel = 0


   


    def update_sprite(self):
        sprite_sheet = "run" if self.x_vel != 0 else "idle"
        sprite_sheet_name = sprite_sheet + "_" + self.direction
        sprites = self.SPRITES[sprite_sheet_name]
        sprite_index = (self.animation_count // self.ANIMATION_DELAY) % len(sprites)
        self.sprite = sprites[sprite_index]
        self.animation_count += 1




    def draw(self, win, offset_x):
        sprite_x = self.rect.centerx - self.sprite.get_width() // 2 - offset_x
        sprite_y = self.rect.top -7
        win.blit(self.sprite, (sprite_x, sprite_y))
        pygame.draw.rect(win, (255, 0, 0),  # 👈 this line draws the red box
                        (self.rect.x - offset_x, self.rect.y, self.rect.width, self.rect.height), 2)





class Enemy(pygame.sprite.Sprite):
    SPRITES = load_sprite_sheets("MainCharacters", "Enemy", 32, 32, True)
    ANIMATION_DELAY = 5


    def __init__(self, x, y, width, height, patrol_left, patrol_right):
        self.rect = pygame.Rect(x, y, width, height)
        self.x_vel = 2                      # Starting speed, moves right first
        self.y_vel = 0
        self.direction = "right"
        self.animation_count = 0
        self.patrol_left = patrol_left      # Left boundary x (world coords)
        self.patrol_right = patrol_right    # Right boundary x (world coords)
        self.sprite = self.SPRITES["run_right"][0]  # 👈 add this line


    def loop(self, walls):
        # Gravity
        self.y_vel += GRAVITY
        if self.y_vel > 8:
            self.y_vel = 8


        # Horizontal patrol movement
        self.rect.x += self.x_vel
        if self.rect.left <= self.patrol_left:
            self.rect.left = self.patrol_left
            self.x_vel = 2
            self.direction = "right"
        elif self.rect.right >= self.patrol_right:
            self.rect.right = self.patrol_right
            self.x_vel = -2
            self.direction = "left"


        # Apply gravity and resolve vertical collisions
        self.rect.y += self.y_vel
        for wall in walls:
            if self.rect.colliderect(wall):
                if self.y_vel > 0:
                    self.rect.bottom = wall.top
                    self.y_vel = 0
                elif self.y_vel < 0:
                    self.rect.top = wall.bottom
                    self.y_vel = 0
        self.update_sprite()


    def update_sprite(self):
        sprites = self.SPRITES.get("walk_" + self.direction) \
                  or self.SPRITES.get("run_" + self.direction) \
                  or self.SPRITES.get("idle_" + self.direction)
        sprite_index = (self.animation_count // self.ANIMATION_DELAY) % len(sprites)
        self.sprite = sprites[sprite_index]
        self.animation_count += 1


    def draw(self, win, offset_x):
        sprite_x = self.rect.centerx - self.sprite.get_width() // 2 - offset_x
        sprite_y = self.rect.top -8
        win.blit(self.sprite, (sprite_x, sprite_y))
        pygame.draw.rect(win, (255, 0, 0),  # 👈 this line draws the red box
                        (self.rect.x - offset_x, self.rect.y, self.rect.width, self.rect.height), 2)

        

def handle_move(player, bullets):
    keys = pygame.key.get_pressed()
    player.x_vel = 0

    if keys[pygame.K_LEFT]:
        player.move_left(PLAYER_VEL)
    if keys[pygame.K_RIGHT]:
        player.move_right(PLAYER_VEL)
    if keys[pygame.K_SPACE]:
        player.jump()

    # --- NEW: Z key shoots ---
    if keys[pygame.K_z]:
        bullet = player.shoot()
        if bullet:                  # shoot() returns None during cooldown
            bullets.append(bullet)  # Add to the shared list
   


       




def get_background(name):
    image = pygame.image.load(join("assets", "Background", name))
    _, _, width, height = image.get_rect()
    tiles = []
    for i in range(WIDTH // width + 1):
        for j in range(HEIGHT // height + 1):
            pos = (i * width, j * height)
            tiles.append(pos)
    return tiles, image

def show_start_screen(window):
    clock = pygame.time.Clock()
    bg_image = pygame.image.load(join("assets", "Background", "IntroOutro.png")).convert()
    bg_image = pygame.transform.scale(bg_image, (WIDTH, HEIGHT))


    # Load a font — None uses pygame's default, or use a .ttf file path
    title_font = pygame.font.SysFont(None, 80)
    subtitle_font = pygame.font.SysFont(None, 40)

    # Pre-render the text surfaces (do this once, not every frame)
    title_text = title_font.render("Ninja Frog", True, (255, 255, 255))
    subtitle_text = subtitle_font.render("Press any key to start", True, (200, 200, 200))

    waiting = True
    while waiting:
        clock.tick(FPS)

        # 1. Handle events
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit()
                sys.exit()
            if event.type == pygame.KEYDOWN:  # Any key press exits the start screen
                waiting = False

        # 2. Draw the background
        window.blit(bg_image, (0, 0))


        # 3. Draw the title (centered horizontally)
        title_x = WIDTH // 2 - title_text.get_width() // 2
        title_y = HEIGHT // 3
        window.blit(title_text, (title_x, title_y))

        # 4. Draw the subtitle below it
        sub_x = WIDTH // 2 - subtitle_text.get_width() // 2
        sub_y = title_y + title_text.get_height() + 20
        window.blit(subtitle_text, (sub_x, sub_y))

        pygame.display.update()


def show_end_screen(window, won):
    clock = pygame.time.Clock()
    bg_image = pygame.image.load(join("assets", "Background", "IntroOutro.png")).convert()
    bg_image = pygame.transform.scale(bg_image, (WIDTH, HEIGHT))

    title_font   = pygame.font.SysFont(None, 80)
    subtitle_font = pygame.font.SysFont(None, 40)

    # Pick the message based on how the game ended
    if won:
        title_text    = title_font.render("You Win!", True, (255, 220, 50))
        subtitle_text = subtitle_font.render("Press R to play again  |  ESC to quit", True, (200, 200, 200))
    else:
        title_text    = title_font.render("Game Over", True, (220, 60, 60))
        subtitle_text = subtitle_font.render("Press R to play again  |  ESC to quit", True, (200, 200, 200))

    waiting = True
    while waiting:
        clock.tick(FPS)

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit()
                sys.exit()
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_r:
                    return "restart"   # Signal: restart the game
                if event.key == pygame.K_ESCAPE:
                    pygame.quit()
                    sys.exit()

        window.blit(bg_image, (0, 0))

        title_x = WIDTH // 2 - title_text.get_width() // 2
        title_y = HEIGHT // 3
        window.blit(title_text, (title_x, title_y))

        sub_x = WIDTH // 2 - subtitle_text.get_width() // 2
        sub_y = title_y + title_text.get_height() + 20
        window.blit(subtitle_text, (sub_x, sub_y))

        pygame.display.update()


def draw_hud(window, score):
    font = pygame.font.SysFont(None, 48)

    # Coin icon (simple yellow circle)
    pygame.draw.circle(window, (255, 215, 0), (28, 28), 14)
    pygame.draw.circle(window, (200, 160, 0), (28, 28), 14, 2)  # outline

    # Score text
    text = font.render(str(score), True, (255, 255, 255))
    # Drop shadow for readability over any background
    shadow = font.render(str(score), True, (0, 0, 0))
    window.blit(shadow, (49, 12))
    window.blit(text,   (47, 10))


# Updated draw function to include the map parameters
def draw(window, background, bg_image, player, enemy, bullets, level_map, tile_list, offset_x,score):
    for tile in background:
        window.blit(bg_image, tuple(tile))

    draw_map(window, level_map, tile_list, TILE_SIZE, offset_x)

    # Draw every active bullet
    for bullet in bullets:
        bullet.draw(window, offset_x)

    player.draw(window, offset_x)
    if enemy:
    	enemy.draw(window, offset_x)
    draw_hud(window, score)    
    pygame.display.update()



def main(window): 
    clock = pygame.time.Clock()
    background, bg_image = get_background("New Piskel.png")

    # --- Load both levels up front ---
    try:
        TILESET_PATH = join("assets", "Terrain", "Terrain-and-Props-OLD.png")

        level1 = load_level(
            map_path       = join("assets", "Terrain", "FirstMap.csv"),
            tileset_path   = TILESET_PATH,
            collision_path = join("assets", "Terrain", "FirstMap.csv"),
            water_path     = join("assets", "Terrain", "FirstMap.csv"),
            portal_tile_id = "65"   # <-- Change this to your actual portal tile ID
        )

        level2 = load_level(
            map_path       = join("assets", "Terrain", "SecondMap.csv"),
            tileset_path   = TILESET_PATH,
            collision_path = join("assets", "Terrain", "SecondMap.csv"),
            water_path     = join("assets", "Terrain", "SecondMap.csv"),
            portal_tile_id = "484"   # No portal needed on level 2 (or add one for level 3!)
        )

        levels = [level1, level2]

    except FileNotFoundError as e:
        print(f"Error loading files: {e}")
        return

    # --- Game state ---
    current_level_index = 0
    current_level = levels[current_level_index]

    # Spawn positions per level — tweak these to match your maps
    spawn_positions = [
        (100, 100),   # Level 1 start
        (100, 100),   # Level 2 start
    ]

    player = Player(*spawn_positions[0], 32, 32)
    enemy  = Enemy(450, 100, 32, 32, 450, 650)
    offset_x = 0
    bullets = []
    enemy_alive = True
    score      = 0

    run = True
    while run:
        clock.tick(FPS)

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                run = False
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_SPACE:
                    player.jump()

        # Pass bullets list into handle_move
        handle_move(player, bullets)

        game_over = player.loop(FPS, current_level["walls"], current_level["water"])
        if game_over:
            return "lose"      # ← was: print("Game Over!"); run = False


        if enemy_alive:
            enemy.loop(current_level["walls"])

            # Check player-enemy collision (touching the enemy kills player)
        if player.rect.colliderect(enemy.rect):
            return "lose"      # ← was: print("Game Over!"); run = False


        # --- NEW: Update all bullets and check for hits ---
        bullets_to_remove = []

        for bullet in bullets:
            off_screen = bullet.loop()   # Move bullet; returns True if gone

            if off_screen:
                bullets_to_remove.append(bullet)
                continue

            # Did this bullet hit the enemy?
            if enemy_alive and bullet.rect.colliderect(enemy.rect):
                print("Enemy hit!")
                enemy_alive = False              # Enemy is defeated
                bullets_to_remove.append(bullet) # Remove the bullet that hit

        # Clean up spent bullets (never modify a list while iterating it!)
        for b in bullets_to_remove:
            bullets.remove(b)

        score += check_coins(player, current_level["coins"])   # ← NEW


        # --- Portal check ---
        if check_portal(player, current_level["portals"]):
            next_index = current_level_index + 1
            if next_index < len(levels):
                current_level_index = next_index
                current_level = levels[current_level_index]
                spawn = spawn_positions[current_level_index]
                player.rect.topleft = spawn
                player.x_vel = 0
                player.y_vel = 0
                player.fall_count = 0
                offset_x = 0
                bullets = []        # Clear bullets on level change
                enemy_alive = True  # Reset enemy for new level
            else:
                return "win"       # ← was: print("You Win!"); run = False

        # Pass bullets into draw
        draw(window, background, bg_image, player,
            enemy if enemy_alive else None,
            bullets, current_level["map"], current_level["tiles"], offset_x, score)

        if ((player.rect.right - offset_x >= WIDTH - 200) and player.x_vel > 0) or \
        ((player.rect.left  - offset_x <= 200)         and player.x_vel < 0):
            offset_x += player.x_vel




if __name__ == "__main__":
    while True:
        show_start_screen(window)
        result = main(window)           # "win" or "lose"

        outcome = show_end_screen(window, won=(result == "win"))

        if outcome == "restart":
            continue    # Loop back to show_start_screen → main
        else:
            break       # Shouldn't happen (ESC calls sys.exit), but safe fallback

    pygame.quit()
    sys.exit()
