import pygame
import random
import sys


class Settings:
    WIDTH = 640
    HEIGHT = 480
    CELL_SIZE = 20
    FPS = 10
    FOOD_COUNT = 5
    STUN_TICKS = 10
    BG_COLOR = (10, 10, 10)
    SNAKE_COLOR = (80, 200, 120)
    FOOD_COLOR = (200, 80, 80)
    GRID_COLOR = (30, 30, 30)


class Snake:
    def __init__(self, cols, rows, body=None, color=None):
        if body:
            self.body = body
        else:
            start_x = cols // 2
            start_y = rows // 2
            self.body = [(start_x, start_y), (start_x - 1, start_y), (start_x - 2, start_y)]
        self.direction = (1, 0)
        self.grow_pending = 0
        self.alive = True
        self.color = color or Settings.SNAKE_COLOR
        self.cols = cols
        self.rows = rows
        self.paused_ticks = 0

    def set_direction(self, dx, dy):
        if (dx, dy) == (-self.direction[0], -self.direction[1]):
            return
        self.direction = (dx, dy)

    def head(self):
        return self.body[0]

    def move(self):
        if not self.alive:
            return
        if self.paused_ticks > 0:
            self.paused_ticks -= 1
            return
        hx, hy = self.head()
        dx, dy = self.direction
        new_head = ((hx + dx) % self.cols, (hy + dy) % self.rows)
        self.body.insert(0, new_head)
        if self.grow_pending > 0:
            self.grow_pending -= 1
        else:
            self.body.pop()

    def grow(self, amount=1):
        self.grow_pending += amount

    def collides_with_self(self):
        return self.head() in self.body[1:]

    def kill(self):
        self.alive = False

    def pause(self, ticks):
        self.paused_ticks = max(self.paused_ticks, ticks)

    def is_paused(self):
        return self.paused_ticks > 0


class Food:
    def __init__(self, cols, rows, snakes):
        self.cols = cols
        self.rows = rows
        self.position = None
        self.spawn(snakes)

    def spawn(self, snakes):
        occupied = set()
        for s in snakes:
            occupied.update(s.body)
        choices = [(x, y) for x in range(self.cols) for y in range(self.rows) if (x, y) not in occupied]
        if not choices:
            self.position = None
            return
        self.position = random.choice(choices)


class Game:
    def __init__(self):
        pygame.init()
        self.settings = Settings()
        self.cols = self.settings.WIDTH // self.settings.CELL_SIZE
        self.rows = self.settings.HEIGHT // self.settings.CELL_SIZE
        self.screen = pygame.display.set_mode((self.settings.WIDTH, self.settings.HEIGHT))
        pygame.display.set_caption('Snake Game')
        self.clock = pygame.time.Clock()
        self.font = pygame.font.SysFont(None, 28)
        self.reset()

    def reset(self):
        # player snake (left side)
        player_body = [(self.cols // 4 + i, self.rows // 2) for i in range(0, -3, -1)]
        self.player = Snake(self.cols, self.rows, body=player_body, color=(80,200,120))
        # ai snake (right side)
        ai_body = [(3 * self.cols // 4 + i, self.rows // 2) for i in range(0, -3, -1)]
        self.ai = Snake(self.cols, self.rows, body=ai_body, color=(80,120,200))
        # create multiple food items avoiding both snakes
        self.foods = [Food(self.cols, self.rows, [self.player, self.ai]) for _ in range(self.settings.FOOD_COUNT)]
        self.player_score = 0
        self.ai_score = 0
        self.score = 0
        self.game_over = False
        self.fps = self.settings.FPS

    def handle_events(self):
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit()
                sys.exit()
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_UP or event.key == pygame.K_w:
                    self.player.set_direction(0, -1)
                elif event.key == pygame.K_DOWN or event.key == pygame.K_s:
                    self.player.set_direction(0, 1)
                elif event.key == pygame.K_LEFT or event.key == pygame.K_a:
                    self.player.set_direction(-1, 0)
                elif event.key == pygame.K_RIGHT or event.key == pygame.K_d:
                    self.player.set_direction(1, 0)
                elif event.key == pygame.K_r and self.game_over:
                    self.reset()

    def ai_choose_direction(self):
        if not self.ai.alive:
            return
        # choose closest food
        foods = [f for f in self.foods if f.position]
        if not foods:
            return
        hx, hy = self.ai.head()
        # find nearest food by manhattan distance
        fx, fy = min(((f.position[0], f.position[1]) for f in foods), key=lambda p: abs(p[0]-hx)+abs(p[1]-hy))
        # try moves in priority towards food
        candidates = []
        if fx > hx:
            candidates.append((1,0))
        if fx < hx:
            candidates.append((-1,0))
        if fy > hy:
            candidates.append((0,1))
        if fy < hy:
            candidates.append((0,-1))
        # add lateral moves as fallback
        candidates += [(0,1),(0,-1),(1,0),(-1,0)]

        # helper to check safety
        def safe_move(dir):
            dx, dy = dir
            nx, ny = (hx + dx) % self.cols, (hy + dy) % self.rows
            # avoid moving into own body, but allow moving into opponent (to enable bump)
            occupied = set(self.ai.body)
            if (nx, ny) in occupied:
                return False
            # avoid immediate self-reverse
            if dir == (-self.ai.direction[0], -self.ai.direction[1]):
                return False
            return True

        for d in candidates:
            if safe_move(d):
                self.ai.set_direction(*d)
                return
        # if no safe move, keep current or pick any non-reverse
        for d in [(1,0),(-1,0),(0,1),(0,-1)]:
            if d != (-self.ai.direction[0], -self.ai.direction[1]):
                if safe_move(d):
                    self.ai.set_direction(*d)
                    return

    def update(self):
        if self.game_over:
            return
        # AI chooses direction
        self.ai_choose_direction()

        # move snakes
        self.player.move()
        self.ai.move()

        # check self-collisions (still fatal)
        if self.player.alive and self.player.collides_with_self():
            self.player.kill()
        if self.ai.alive and self.ai.collides_with_self():
            self.ai.kill()

        # check collisions between snakes
        p_head = self.player.head()
        a_head = self.ai.head()
        # head-on collision: both turn left/right to avoid
        if self.player.alive and self.ai.alive and p_head == a_head:
            # rotate both directions left or right (same choice)
            import random
            turn_left = random.choice([True, False])
            def rotate(dir, left):
                dx, dy = dir
                return (-dy, dx) if left else (dy, -dx)
            self.player.set_direction(*rotate(self.player.direction, turn_left))
            self.ai.set_direction(*rotate(self.ai.direction, turn_left))
        else:
            # bumper pauses, target keeps moving
            if self.player.alive and p_head in self.ai.body:
                # player bumped into ai -> player pauses, ai continues
                self.player.pause(self.settings.STUN_TICKS)
            if self.ai.alive and a_head in self.player.body:
                # ai bumped into player -> ai pauses, player continues
                self.ai.pause(self.settings.STUN_TICKS)

        # check foods for both snakes
        for f in self.foods:
            if not f.position:
                continue
            if self.player.alive and self.player.head() == f.position:
                self.player_score += 1
                self.player.grow()
                f.spawn([self.player, self.ai])
                if self.player_score % 5 == 0:
                    self.fps += 1
            elif self.ai.alive and self.ai.head() == f.position:
                self.ai_score += 1
                self.ai.grow()
                f.spawn([self.player, self.ai])
                if self.ai_score % 5 == 0:
                    self.fps += 1

    def draw_grid(self):
        for x in range(0, self.settings.WIDTH, self.settings.CELL_SIZE):
            pygame.draw.line(self.screen, self.settings.GRID_COLOR, (x, 0), (x, self.settings.HEIGHT))
        for y in range(0, self.settings.HEIGHT, self.settings.CELL_SIZE):
            pygame.draw.line(self.screen, self.settings.GRID_COLOR, (0, y), (self.settings.WIDTH, y))

    def draw(self):
        self.screen.fill(self.settings.BG_COLOR)
        self.draw_grid()
        # draw both snakes
        for snake in (self.player, self.ai):
            for idx, (x, y) in enumerate(snake.body):
                rect = pygame.Rect(x * self.settings.CELL_SIZE, y * self.settings.CELL_SIZE, self.settings.CELL_SIZE, self.settings.CELL_SIZE)
                if idx == 0:
                    color = snake.color
                else:
                    color = (max(snake.color[0] - 30, 0), max(snake.color[1] - 30, 0), max(snake.color[2] - 30, 0))
                pygame.draw.rect(self.screen, color, rect)
        for f in getattr(self, 'foods', []):
            if f.position:
                fx, fy = f.position
                frect = pygame.Rect(fx * self.settings.CELL_SIZE, fy * self.settings.CELL_SIZE, self.settings.CELL_SIZE, self.settings.CELL_SIZE)
                pygame.draw.rect(self.screen, self.settings.FOOD_COLOR, frect)
        # draw scores
        p_surf = self.font.render(f'Player: {self.player_score}', True, (230, 230, 230))
        a_surf = self.font.render(f'AI: {self.ai_score}', True, (230, 230, 230))
        self.screen.blit(p_surf, (10, 10))
        a_rect = a_surf.get_rect(topright=(self.settings.WIDTH - 10, 10))
        self.screen.blit(a_surf, a_rect)
        if self.game_over:
            over_surf = self.font.render('Game Over - R to restart', True, (240, 80, 80))
            rect = over_surf.get_rect(center=(self.settings.WIDTH // 2, self.settings.HEIGHT // 2))
            self.screen.blit(over_surf, rect)
        pygame.display.flip()

    def run(self):
        while True:
            self.handle_events()
            self.update()
            self.draw()
            self.clock.tick(self.fps)


if __name__ == '__main__':
    Game().run()
