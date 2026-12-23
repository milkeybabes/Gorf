"""GOS, GOSHOW and the five mission demonstrations on the upright cabinet."""

from sprites import decode_2bpp_sprite, render_rom_text
from video import SPACE, SKY, rgb
from mission1_astro import AstroBattlesMission
from mission2_laser import LaserAttackMission
from mission3_galaxians import GalaxiansMission
from mission4_warp import SpaceWarpMission
from mission5_flagship import FlagShipMission
from mission_display import fade
from terse_engine import GamePhase

MISSIONS = {
    1: AstroBattlesMission,
    2: LaserAttackMission,
    3: GalaxiansMission,
    4: SpaceWarpMission,
    5: FlagShipMission,
}

# $BC68, with vertical intervals from $BC5A in two-pixel units.
STORY = (
    (0, "THE EVIL"),
    (16, "GORFIAN ROBOT"),
    (32, "EMPIRE HAS ATTACKED"),
    (52, "YOUR ASSIGNMENT IS TO"),
    (68, "REPEL THE INVASION AND"),
    (84, "LAUNCH A COUNTERATTACK"),
    (116, "YOU WILL"),
    (132, "ENGAGE VARIOUS"),
    (148, "HOSTILE SPACECRAFT"),
    (164, "AS YOU JOURNEY TOWARD"),
    (180, "A DRAMATIC CONFRONTATION"),
    (196, "WITH THE ENEMY FLAG SHIP"),
    (228, "THE HIGH"),
    (244, "SCORES ARE:"),
    (488, "©1981 MIDWAY MFG CO"),
    (504, "ALL RIGHTS RESERVED"),
)
# $BF74 dispatches in mission order. Windows calibrated to the first AVI loop.
REEL = ((1304, 1534), (1554, 1700), (1738, 2026), (2058, 2442), (2464, 2820))


class Cabinet:
    def __init__(self, rom, panel, sfx):
        self.rom, self.panel, self.sfx = rom, panel, sfx
        self.cache = {}
        self.robot = [
            decode_2bpp_sprite(rom, a).to_surface(SPACE) for a in (0x2281, 0x22CE)
        ]
        self.logo = [render_rom_text(rom, c, SPACE, 3, scale=4) for c in "GORF"]
        self.reset()

    def reset(self):
        self.sfx.demo = False
        self.sfx.volume()
        self.tick = 0
        self.demo = None
        self.number = 0

    def text(self, screen, msg, y, pen=1, x=None):
        if not -12 < y < 320:
            return
        if (msg, pen) not in self.cache:
            if len(self.cache) >= 256:
                self.cache.clear()
            self.cache[msg, pen] = render_rom_text(self.rom, msg, SPACE, pen)
        label = self.cache[msg, pen]
        screen.blit(label, ((192 - label.get_width()) // 2 if x is None else x, y - 4))

    def tables(self, screen, session, y):
        for ships in (3, 6):
            self.text(screen, f"{ships} SHIPS", y)
            for i, score in enumerate(session.boards[ships]):
                top = y + 20 + i * 16
                value = str(score or "000000")
                self.text(screen, value, top, x=117 - 7 * len(value))
                if ships == session.ships and i in session.badges:
                    owner = session.badges[i] - 1
                    screen.blit(self.panel.badges[SPACE, owner], (120, top))
            y += 104

    def credits(self, screen, session):
        amount = session.credits
        self.text(
            screen,
            "SELECT 1 PLAYER GAME" if amount == 1 else "SELECT 1 OR 2 PLAYER GAME",
            68,
        )
        if amount < 4:
            for y, msg in (
                (92, "OR"),
                (116, "INSERT ADDITIONAL COIN"),
                (140, "FOR 2 PLAYER GAME"),
                (164, "OR FOR EXTRA SHIPS" if amount == 1 else "WITH EXTRA SHIPS"),
            ):
                self.text(screen, msg, y)
        self.text(screen, f"CREDIT SHIPS: {amount*3:2d}", 236, 3)
        pair = amount >= 2 and self.tick % 360 >= 180
        self.text(screen, "2 PLAYERS" if pair else "1 PLAYER", 284)
        count = 6 if amount >= (4 if pair else 2) else 3
        for side in range(1 + pair):
            x = side * 100
            screen.blit(self.panel.badges[SPACE, side], (x + 18, 288))
            for i in range(count):
                screen.blit(self.panel.icons[SPACE], (x + 14 * i, 308))

    def update(self, session):
        self.tick += 1
        if session.credits:
            return
        if self.tick >= 2844:
            self.reset()
        for n, (start, end) in enumerate(REEL, 1):
            if self.tick == start:
                self.number = n
                self.demo = MISSIONS[n](self.rom, sfx=self.sfx)
                if n == 1:
                    # The demo starts with all three ranks already on screen.
                    m = self.demo
                    for slot in m.order:
                        m.land(slot)
                    m.order.clear()
                    m.flights.clear()
                    m.building = False
                    m.shield.timer = 0
                    m.bonus_timer = 0
                elif n == 3:
                    # The demonstration goes straight into sorties.
                    self.demo.age = 180
                    for alien in self.demo.aliens.values():
                        alien.settle(self.demo.home(alien))
                self.sfx.demo = True
                self.sfx.volume()
                self.sfx.enter(n)
            if self.tick == end:
                self.sfx.stop_effects()
                self.sfx.demo = False
                self.sfx.volume()
                self.demo = None
                self.number = 0
        if self.demo:
            event = self.demo.update(0, 0)
            if event["player_hit"]:
                self.sfx.effect("player_explosion")

    def title(self, screen, offset):
        # $BA99 changes direction every sixteen ticks. The letters come to
        # rest eight ticks apart as the gaps close from 40 to 32 pixels.
        for i, image in enumerate([self.robot[0], *self.logo]):
            remaining = max(0, 189 + 8 * i - self.tick)
            x = (0 if not i else i * 32) + remaining
            bounce = min(remaining % 32, 32 - remaining % 32)
            y = offset - 2 * bounce
            if i == 0:
                image = self.robot[int(remaining % 32 > 16)]
                y += 110
            else:
                y += 66
            screen.blit(image, (x, y))
        for i, ch in enumerate("INSERT COIN"):
            age = self.tick - 215 - i * 16
            if age < 0 or ch == " ":
                continue
            distance = min(1, age / 48)
            x = int(8 + (50 + i * 7) * distance)
            self.text(screen, ch, offset + int(124 + 88 * distance), x=x)

    def idle(self, screen, session, frame):
        if self.demo:
            if self.number == 1:
                screen.fill(rgb(SKY[0]))
                self.demo.render(screen, frame)
            else:
                self.demo.render(screen)
            self.panel.draw(screen, session, self.number, 0, frame, idle=True)
            start, end = REEL[self.number - 1]
            edge = min(self.tick - start, end - self.tick)
            if edge < 12:
                fade(screen, edge // 2)
            return
        if self.tick >= 1286 and not session.credits:
            return
        scroll = (
            0 if session.credits else min(520, max(0, (self.tick - 460) * 12 // 35) * 2)
        )
        self.panel.draw(screen, session, 0, 0, frame, offset=-scroll, idle=True)
        if session.credits:
            self.credits(screen, session)
            return
        self.title(screen, -scroll)
        if self.tick < 460:
            return
        for dy, msg in STORY:
            self.text(screen, msg, 308 + dy - scroll)
        self.tables(screen, session, 576 - scroll)

    def message(self, screen, session, frame):
        p = session.current_player
        if session.phase in (GamePhase.GAME_OVER, GamePhase.RECORDS):
            self.panel.draw(screen, session, 0, p.mission_counter + 1, frame, idle=True)
            if session.phase == GamePhase.RECORDS:
                self.tables(screen, session, 52)
            return
        if session.phase == GamePhase.TURN_OVER:
            p = session.players[1 - session.active_player_idx]
        self.panel.draw(
            screen,
            session,
            0,
            p.mission_counter + 1,
            frame,
            show_lives=session.phase != GamePhase.TURN_OVER,
        )
        self.text(screen, "PLAYER", 68)
        self.text(screen, str(p.player_id), 108)
        if session.phase == GamePhase.TURN_OVER:
            self.text(screen, "GAME", 148)
            self.text(screen, "OVER", 188)
        else:
            self.text(screen, "GET", 148)
            self.text(screen, "READY", 188)
