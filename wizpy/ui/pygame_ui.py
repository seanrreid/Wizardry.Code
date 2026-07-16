"""pygame frontend — renders the 40x24 console grid, Apple II style.

The game engine runs on a daemon thread (engine/game.py); this module owns
the pygame window, repaints the character grid, and feeds keystrokes to
the Console.  Green-phosphor-on-black by default.
"""

from __future__ import annotations

import threading

from wizpy.ui.console import COLS, ROWS, Console

CELL_W = 14
CELL_H = 22
FG = (51, 255, 102)      # phosphor green
BG = (8, 12, 8)


def run_game() -> None:
    import pygame

    from wizpy.engine.game import Game

    pygame.init()
    pygame.display.set_caption("Wizardry: Proving Grounds of the Mad Overlord")
    screen = pygame.display.set_mode((COLS * CELL_W, ROWS * CELL_H))
    font = pygame.font.SysFont("Menlo, Monaco, Courier New, monospace",
                               CELL_H - 4, bold=True)

    console = Console()
    game = Game(console)

    def engine_main() -> None:
        try:
            game.run()
        except SystemExit:
            pass
        finally:
            pygame.event.post(pygame.event.Event(pygame.QUIT))

    thread = threading.Thread(target=engine_main, daemon=True)
    thread.start()

    glyph_cache: dict[str, pygame.Surface] = {}
    clock = pygame.time.Clock()
    cursor_on = True
    frame = 0
    running = True
    while running:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.KEYDOWN:
                ch = _translate_key(event)
                if ch:
                    console.feed_key(ch)

        frame += 1
        if frame % 30 == 0:
            cursor_on = not cursor_on

        rows = console.snapshot()
        screen.fill(BG)
        for y, row in enumerate(rows):
            for x, ch in enumerate(row):
                if ch == " ":
                    continue
                surf = glyph_cache.get(ch)
                if surf is None:
                    surf = font.render(ch, True, FG)
                    glyph_cache[ch] = surf
                screen.blit(surf, (x * CELL_W + 1, y * CELL_H + 1))
        # wireframe maze viewport — 82x80 picture space scaled into the
        # 3D-view box (interior cols 1-11, rows 1-9 of the maze frame)
        pic = console.pic_snapshot() if console.in_graphics else []
        if pic:
            ox, oy = CELL_W, CELL_H
            sx = (11 * CELL_W) / 82.0
            sy = (9 * CELL_H) / 80.0
            import pygame.draw
            for x1, y1, x2, y2 in pic:
                pygame.draw.line(
                    screen, FG,
                    (ox + x1 * sx, oy + y1 * sy),
                    (ox + x2 * sx, oy + y2 * sy), 2)
        # cursor
        if cursor_on and console.x < COLS:
            cx, cy = console.x, console.y
            import pygame.draw
            pygame.draw.rect(
                screen, FG,
                (cx * CELL_W, cy * CELL_H + CELL_H - 4, CELL_W - 2, 3))
        pygame.display.flip()
        clock.tick(60)

    console.quit_requested = True
    pygame.quit()


def _translate_key(event) -> str | None:
    import pygame
    if event.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
        return chr(13)
    if event.key == pygame.K_ESCAPE:
        return chr(27)
    if event.key == pygame.K_BACKSPACE:
        return chr(8)
    if event.unicode and event.unicode.isprintable():
        return event.unicode
    return None
