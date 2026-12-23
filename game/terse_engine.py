"""Cabinet credits, shared mission rounds and numerical score tables."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum, auto

RANKS: tuple[str, ...] = (
    "SPACE CADET",
    "SPACE CAPTAIN",
    "SPACE COLONEL",
    "SPACE GENERAL",
    "SPACE WARRIOR",
    "SPACE AVENGER",
)

MISSION_NAMES: dict[int, str] = {
    1: "ASTRO BATTLES",
    2: "LASER ATTACK",
    3: "GALAXIANS",
    4: "SPACE WARP",
    5: "FLAG SHIP",
}

MISSION_START_TAUNTS: tuple[str, ...] = (
    "I AM THE GORFIAN EMPIRE",
    "GORFIAN ROBOTS ATTACK",
    "MEET A GORFIAN DOOM",
    "SURVIVAL IS IMPOSSIBLE",
    "YOU CANNOT ESCAPE",
    "ROBOT WARRIORS ATTACK",
    "MY ROBOTS ARE UNBEATABLE",
    "GORFIAN CONSCIOUSNESS",
    "PREPARE FOR ANNIHILATION",
    "GORFIANS TAKE NO PRISONERS",
)


class GamePhase(Enum):
    ATTRACT = auto()
    MISSION_INTRO = auto()
    PLAYING = auto()
    PLAYER_DYING = auto()
    MISSION_CLEAR = auto()
    GAME_OVER = auto()
    RECORDS = auto()
    TURN_OVER = auto()


@dataclass
class PlayerState:
    player_id: int
    score: int = 0
    lives: int = 3
    mission: int = 1
    mission_counter: int = 0
    skill_factor: int = 0  # 0..5+

    @property
    def rank_name(self) -> str:
        """Mirrors TERSE `GETRANK`: SKILLFACTOR clamped to 5."""
        return RANKS[min(self.skill_factor, len(RANKS) - 1)]

    def add_score(self, points: int) -> None:
        self.score += points

    def advance_mission(self, max_playable_mission: int = 1) -> bool:
        """
        Mirrors `W_B561` (Mission/Rank progression in Gorf_Disassembly.asm):
        Advances MISSION; when wrapping past the final mission, increments SKILLFACTOR
        (promoting the player's rank) and wraps back to Mission 1.
        Returns True if the player was promoted to a new rank.
        """
        self.mission_counter += 1
        if self.mission >= max_playable_mission:
            self.mission = 1
            self.skill_factor += 1
            return True
        self.mission += 1
        return False


@dataclass
class GorfSession:
    """Top-level arcade cabinet state machine (credits, 1P/2P turns, high score)."""

    credits: int = 0
    high_score: int = 0
    boards: dict = field(default_factory=lambda: {3: [0] * 5, 6: [0] * 5})
    badges: dict = field(default_factory=dict)
    ships: int = 3
    bonus_paid: bool = False
    num_players: int = 1
    active_player_idx: int = 0
    phase: GamePhase = GamePhase.ATTRACT
    phase_timer: int = 0
    paused: bool = False
    players: list[PlayerState] = field(default_factory=lambda: [PlayerState(1)])

    @property
    def current_player(self) -> PlayerState:
        return self.players[self.active_player_idx]

    def insert_coin(self) -> None:
        if self.credits < 99:
            self.credits += 1

    def cold_reset(self) -> None:
        """F3: Cold reset (clears game state, preserves credits & high score)."""
        self.phase = GamePhase.ATTRACT
        self.phase_timer = 0
        self.paused = False
        self.num_players = 1
        self.active_player_idx = 0
        self.players = [PlayerState(1)]

    def start_game(self, num_players: int) -> bool:
        """Keys 1 / 2: Start a 1P or 2P game if enough credits exist."""
        if self.phase != GamePhase.ATTRACT:
            return False
        if num_players not in (1, 2) or self.credits < num_players:
            return False
        # $B64C and $B66A buy a second set only for the whole party.
        packs = 2 if self.credits >= 2 * num_players else 1
        self.credits -= num_players * packs
        self.ships = 3 * packs
        self.high_score = self.boards[self.ships][0]
        self.bonus_paid = False
        self.badges.clear()
        self.num_players = num_players
        self.active_player_idx = 0
        self.players = [
            PlayerState(i + 1, lives=self.ships) for i in range(num_players)
        ]
        self.phase = GamePhase.MISSION_INTRO
        self.phase_timer = 150  # 2.5 seconds at 60 FPS
        return True

    def record_score(self, points: int) -> None:
        self.current_player.add_score(points)

    def rank_scores(self):
        """SCANHST and $B952. A later insertion can move the first badge."""
        rows = [(score, None) for score in self.boards[self.ships]]
        for player in self.players:
            for i, (old, _) in enumerate(rows):
                if player.score > old:
                    rows.insert(i, (player.score, player.player_id))
                    rows.pop()
                    break
        self.boards[self.ships] = [value for value, _ in rows]
        self.badges = {i: owner for i, (_, owner) in enumerate(rows) if owner}
        self.high_score = rows[0][0]

    @property
    def alternating(self):
        return self.num_players == 2 and all(p.lives for p in self.players)

    def advance(self):
        # $B561 runs once per shared round. Store each player's next mission
        # separately so P2 plays the same round before catching up with P1.
        promoted = self.current_player.advance_mission(5)
        if (
            promoted
            and not self.bonus_paid
            and (not self.alternating or self.active_player_idx == 1)
        ):
            for player in self.players:
                if player.lives:
                    player.lives += 1
            self.bonus_paid = True

    def switch_turn(self):
        # $B9B3 increments the shared mission when control returns to P1.
        if self.num_players == 2 and self.players[1 - self.active_player_idx].lives:
            self.active_player_idx = 1 - self.active_player_idx
            return True
        return False

    def on_player_died(self, *, advance=False):
        """$3405 resumes the same base formation unless the mission returned."""
        self.current_player.lives -= 1
        if self.current_player.lives:
            if advance:
                self.advance()
                self.switch_turn()
            return False
        if self.switch_turn():
            # A defeated P2 has just finished the joint round.
            if (
                self.active_player_idx == 0
                and self.current_player.skill_factor
                and not self.bonus_paid
            ):
                self.current_player.lives += 1
                self.bonus_paid = True
            return False
        self.rank_scores()
        return True
