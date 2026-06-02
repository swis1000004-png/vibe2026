import pygame
import random
import sys

COLS = 10
ROWS = 20
CELL_SIZE = 30
BOARD_WIDTH = COLS * CELL_SIZE
BOARD_HEIGHT = ROWS * CELL_SIZE
SIDE_PANEL_WIDTH = 220
SCREEN_WIDTH = BOARD_WIDTH + SIDE_PANEL_WIDTH
SCREEN_HEIGHT = BOARD_HEIGHT
FPS = 60

TETROMINOES = {
    'I': {
        'shape': [[0, 0, 0, 0], [1, 1, 1, 1], [0, 0, 0, 0], [0, 0, 0, 0]],
        'color': (0, 240, 255)
    },
    'O': {
        'shape': [[1, 1], [1, 1]],
        'color': (255, 255, 0)
    },
    'T': {
        'shape': [[0, 1, 0], [1, 1, 1], [0, 0, 0]],
        'color': (255, 0, 255)
    },
    'S': {
        'shape': [[0, 1, 1], [1, 1, 0], [0, 0, 0]],
        'color': (0, 255, 0)
    },
    'Z': {
        'shape': [[1, 1, 0], [0, 1, 1], [0, 0, 0]],
        'color': (255, 0, 0)
    },
    'J': {
        'shape': [[1, 0, 0], [1, 1, 1], [0, 0, 0]],
        'color': (0, 0, 255)
    },
    'L': {
        'shape': [[0, 0, 1], [1, 1, 1], [0, 0, 0]],
        'color': (255, 136, 0)
    }
}

BACKGROUND_COLOR = (26, 26, 46)
GRID_COLOR = (0, 212, 255)
CELL_COLOR = (15, 52, 96)
TEXT_COLOR = (255, 255, 255)
BOMB_COLOR = (255, 20, 147)

class Piece:
    def __init__(self, type_, shape, color):
        self.type = type_
        self.shape = [row[:] for row in shape]
        self.color = color
        self.row = 0
        self.col = COLS // 2 - len(self.shape[0]) // 2

    def rotate(self):
        old_shape = self.shape
        rows = len(old_shape)
        cols = len(old_shape[0])
        new_shape = [[0] * rows for _ in range(cols)]
        for r in range(rows):
            for c in range(cols):
                new_shape[c][rows - 1 - r] = old_shape[r][c]
        self.shape = new_shape


def create_board():
    return [[None for _ in range(COLS)] for _ in range(ROWS)]


def get_random_piece():
    key = random.choice(list(TETROMINOES.keys()))
    data = TETROMINOES[key]
    return Piece(key, data['shape'], data['color'])


def can_move(board, piece, new_row, new_col):
    for r, row in enumerate(piece.shape):
        for c, cell in enumerate(row):
            if cell:
                board_row = new_row + r
                board_col = new_col + c
                if board_col < 0 or board_col >= COLS or board_row >= ROWS:
                    return False
                if board_row >= 0 and board[board_row][board_col] is not None:
                    return False
    return True


def place_piece(board, piece):
    for r, row in enumerate(piece.shape):
        for c, cell in enumerate(row):
            if cell:
                board_row = piece.row + r
                board_col = piece.col + c
                if 0 <= board_row < ROWS and 0 <= board_col < COLS:
                    board[board_row][board_col] = piece.color


def clear_lines(board):
    lines_cleared = 0
    new_board = [row for row in board if any(cell is None for cell in row)]
    lines_cleared = ROWS - len(new_board)
    for _ in range(lines_cleared):
        new_board.insert(0, [None] * COLS)
    return new_board, lines_cleared


def draw_text(surface, text, size, x, y, color=TEXT_COLOR):
    font = pygame.font.SysFont('Arial', size, bold=True)
    rendered = font.render(text, True, color)
    surface.blit(rendered, (x, y))


def draw_board(surface, board):
    for r in range(ROWS):
        for c in range(COLS):
            rect = pygame.Rect(c * CELL_SIZE, r * CELL_SIZE, CELL_SIZE, CELL_SIZE)
            pygame.draw.rect(surface, CELL_COLOR, rect)
            pygame.draw.rect(surface, GRID_COLOR, rect, 1)
            if board[r][c] is not None:
                pygame.draw.rect(surface, board[r][c], rect.inflate(-2, -2))


def draw_piece(surface, piece):
    for r, row in enumerate(piece.shape):
        for c, cell in enumerate(row):
            if cell:
                board_row = piece.row + r
                board_col = piece.col + c
                if 0 <= board_row < ROWS and 0 <= board_col < COLS:
                    rect = pygame.Rect(board_col * CELL_SIZE, board_row * CELL_SIZE, CELL_SIZE, CELL_SIZE)
                    pygame.draw.rect(surface, piece.color, rect.inflate(-2, -2))
                    pygame.draw.rect(surface, GRID_COLOR, rect, 1)


def draw_next_piece(surface, next_piece):
    next_x = BOARD_WIDTH + 30
    next_y = 200
    cell_size = 24
    for r in range(4):
        for c in range(4):
            rect = pygame.Rect(next_x + c * cell_size, next_y + r * cell_size, cell_size, cell_size)
            pygame.draw.rect(surface, CELL_COLOR, rect)
            pygame.draw.rect(surface, GRID_COLOR, rect, 1)

    for r, row in enumerate(next_piece.shape):
        for c, cell in enumerate(row):
            if cell:
                rect = pygame.Rect(next_x + c * cell_size, next_y + r * cell_size, cell_size, cell_size)
                pygame.draw.rect(surface, next_piece.color, rect.inflate(-2, -2))
                pygame.draw.rect(surface, GRID_COLOR, rect, 1)


def draw_info_panel(surface, score, level, lines, bomb_count, game_running, game_paused, game_over):
    panel_x = BOARD_WIDTH + 20
    draw_text(surface, 'TETRIS', 32, panel_x, 20)
    draw_text(surface, f'Score: {score}', 24, panel_x, 80)
    draw_text(surface, f'Level: {level}', 24, panel_x, 120)
    draw_text(surface, f'Lines: {lines}', 24, panel_x, 160)
    draw_text(surface, f'Bombs: {bomb_count}', 24, panel_x, 240, BOMB_COLOR)
    draw_text(surface, 'Controls:', 20, panel_x, 300)
    draw_text(surface, '← → : move', 18, panel_x, 330)
    draw_text(surface, '↓ : soft drop', 18, panel_x, 355)
    draw_text(surface, 'W : rotate', 18, panel_x, 380)
    draw_text(surface, 'Space : hard drop', 18, panel_x, 405)
    draw_text(surface, 'B : bomb', 18, panel_x, 430)
    draw_text(surface, 'P : pause', 18, panel_x, 455)
    draw_text(surface, 'S : start', 18, panel_x, 480)
    if not game_running and not game_over:
        draw_text(surface, 'Press S to start', 24, panel_x, 520, (255, 255, 0))
    if game_paused:
        draw_text(surface, 'PAUSED', 32, SCREEN_WIDTH // 2 - 60, SCREEN_HEIGHT // 2 - 20, (255, 255, 0))


def use_bomb(board, bomb_count):
    if bomb_count <= 0:
        return board, bomb_count
    for r in range(ROWS - 1, max(ROWS - 3, -1), -1):
        board[r] = [None] * COLS
    return board, bomb_count - 1


def main():
    pygame.init()
    screen = pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT))
    pygame.display.set_caption('Tetris - 폭탄 모드')
    clock = pygame.time.Clock()

    board = create_board()
    current_piece = None
    next_piece = get_random_piece()
    game_running = False
    game_paused = False
    game_over = False
    score = 0
    level = 1
    lines = 0
    bomb_count = 0
    drop_timer = 0
    drop_interval = 1000

    def reset_game():
        nonlocal board, current_piece, next_piece, game_running, game_paused, game_over
        nonlocal score, level, lines, bomb_count, drop_timer, drop_interval
        board = create_board()
        current_piece = None
        next_piece = get_random_piece()
        game_running = False
        game_paused = False
        game_over = False
        score = 0
        level = 1
        lines = 0
        bomb_count = 0
        drop_timer = 0
        drop_interval = 1000

    while True:
        delta_ms = clock.tick(FPS)
        drop_timer += delta_ms

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit()
                sys.exit()
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_s:
                    if not game_running:
                        if game_over or current_piece is None:
                            reset_game()
                        game_running = True
                        game_paused = False
                        if current_piece is None:
                            current_piece = next_piece
                            next_piece = get_random_piece()
                    continue
                if event.key == pygame.K_p and game_running:
                    game_paused = not game_paused
                    continue
                if not game_running or game_paused or current_piece is None:
                    continue

                if event.key == pygame.K_LEFT:
                    if can_move(board, current_piece, current_piece.row, current_piece.col - 1):
                        current_piece.col -= 1
                elif event.key == pygame.K_RIGHT:
                    if can_move(board, current_piece, current_piece.row, current_piece.col + 1):
                        current_piece.col += 1
                elif event.key == pygame.K_DOWN:
                    if can_move(board, current_piece, current_piece.row + 1, current_piece.col):
                        current_piece.row += 1
                        score += 1
                elif event.key == pygame.K_w:
                    current_piece.rotate()
                    if not can_move(board, current_piece, current_piece.row, current_piece.col):
                        current_piece.rotate()
                        current_piece.rotate()
                        current_piece.rotate()
                elif event.key == pygame.K_SPACE:
                    while can_move(board, current_piece, current_piece.row + 1, current_piece.col):
                        current_piece.row += 1
                        score += 2
                    drop_timer = drop_interval
                elif event.key == pygame.K_b:
                    if bomb_count > 0:
                        board, bomb_count = use_bomb(board, bomb_count)

        if game_running and not game_paused:
            if current_piece is None:
                current_piece = next_piece
                next_piece = get_random_piece()
                if not can_move(board, current_piece, current_piece.row, current_piece.col):
                    game_running = False
            if drop_timer >= drop_interval:
                drop_timer = 0
                if can_move(board, current_piece, current_piece.row + 1, current_piece.col):
                    current_piece.row += 1
                else:
                    place_piece(board, current_piece)
                    board, lines_cleared = clear_lines(board)
                    if lines_cleared > 0:
                        lines += lines_cleared
                        score += lines_cleared * lines_cleared * 100
                        if random.random() < 0.05:
                            bomb_count += lines_cleared
                        level = lines // 10 + 1
                        drop_interval = max(100, 1000 - (level - 1) * 50)
                    current_piece = next_piece
                    next_piece = get_random_piece()
                    if not can_move(board, current_piece, current_piece.row, current_piece.col):
                        game_running = False
                        game_paused = False
                        game_over = True

        screen.fill(BACKGROUND_COLOR)
        draw_board(screen, board)
        if current_piece is not None and game_running:
            draw_piece(screen, current_piece)
        pygame.draw.rect(screen, GRID_COLOR, pygame.Rect(0, 0, BOARD_WIDTH, BOARD_HEIGHT), 4)
        draw_info_panel(screen, score, level, lines, bomb_count, game_running, game_paused, game_over)
        draw_next_piece(screen, next_piece)

        if game_over:
            draw_text(screen, 'GAME OVER', 48, BOARD_WIDTH // 2 - 120, SCREEN_HEIGHT // 2 - 80, (255, 85, 85))
            draw_text(screen, f'Final Score: {score}', 28, BOARD_WIDTH // 2 - 115, SCREEN_HEIGHT // 2 - 20, (255, 255, 255))
            draw_text(screen, 'Press S to restart', 24, BOARD_WIDTH // 2 - 115, SCREEN_HEIGHT // 2 + 30, (255, 255, 0))

        pygame.display.flip()


if __name__ == '__main__':
    main()
