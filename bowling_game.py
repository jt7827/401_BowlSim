import random


class BowlingGame:
    """
    Deterministic bowling simulation engine.

    All randomness is driven by self.rng, which must be a seeded
    random.Random instance supplied by the caller.  This guarantees
    that identical (skill, seed) pairs always produce identical results.
    """

    def __init__(self, skill: float, rng: random.Random):
        """
        Parameters
        ----------
        skill : float in [0, 1]
            0 = weakest bowler, 1 = perfect bowler.
        rng : random.Random
            Pre-seeded RNG instance.  Must NOT be re-seeded inside this class.
        """
        self.skill = skill
        self.rng = rng
        self.frames: list[dict] = []

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _strike_probability(self) -> float:
        """Map skill to the probability of rolling a strike."""
        # skill=0 → ~5 %   skill=0.5 → ~30 %   skill=1 → ~80 %
        return 0.05 + 0.75 * (self.skill ** 1.5)

    def _spare_probability(self) -> float:
        """Map skill to the probability of converting any spare."""
        # skill=0 → ~10 %   skill=0.5 → ~55 %   skill=1 → ~95 %
        return 0.10 + 0.85 * (self.skill ** 0.8)

    def _first_roll_pins(self) -> int:
        """
        Simulate the first roll of a frame.
        Returns an integer in [0, 10].
        """
        if self.rng.random() < self._strike_probability():
            return 10

        # Non-strike: draw from a skill-skewed distribution over 0–9
        # Higher skill shifts expected pins upward.
        expected = 5 + 4 * self.skill          # 5 at skill=0, 9 at skill=1
        std_dev = 2.5 - 1.5 * self.skill       # less variance at higher skill

        raw = self.rng.gauss(expected, std_dev)
        return max(0, min(9, round(raw)))       # clamp to [0, 9]

    def _second_roll_pins(self, first: int) -> int:
        """
        Simulate the second roll given `first` pins already knocked down.
        Returns an integer in [0, 10 - first].
        """
        remaining = 10 - first
        if remaining == 0:
            return 0

        if self.rng.random() < self._spare_probability():
            return remaining                   # convert the spare

        # Miss spare: draw a fraction of remaining pins
        fraction = self.rng.betavariate(1 + self.skill * 3, 1 + (1 - self.skill) * 3)
        return max(0, min(remaining - 1, round(fraction * remaining)))

    def _bonus_roll_pins(self, max_pins: int = 10) -> int:
        """
        Simulate a bonus roll in the 10th frame.
        `max_pins` is the number of pins available (10 after a strike,
        remaining after a non-strike first roll in a spare situation).
        """
        if max_pins == 10:
            return self._first_roll_pins()
        return self._second_roll_pins(10 - max_pins)

    # ------------------------------------------------------------------
    # Public simulation methods
    # ------------------------------------------------------------------

    def simulate_frame(self, is_last_frame: bool) -> dict:
        """
        Simulate a single bowling frame and return a result dict.

        For frames 1–9 the dict contains:
            { is_last_frame, roll1, roll2 (if applicable) }

        For frame 10 the dict additionally contains roll3 when earned
        (strike on roll1, or spare after roll1+roll2).

        Note: frame_score is intentionally omitted per the spec —
        scoring context (look-ahead for strikes/spares) belongs in
        simulate_game().
        """
        roll1 = self._first_roll_pins()

        if not is_last_frame:
            # Frames 1–9
            if roll1 == 10:
                # Strike — no second roll
                return {"is_last_frame": False, "roll1": roll1}
            roll2 = self._second_roll_pins(roll1)
            return {"is_last_frame": False, "roll1": roll1, "roll2": roll2}

        # --- 10th frame ---
        if roll1 == 10:
            # Strike on first roll → two bonus rolls
            roll2 = self._first_roll_pins()
            if roll2 == 10:
                roll3 = self._first_roll_pins()
            else:
                roll3 = self._second_roll_pins(roll2)
            return {
                "is_last_frame": True,
                "roll1": roll1,
                "roll2": roll2,
                "roll3": roll3,
            }

        roll2 = self._second_roll_pins(roll1)
        if roll1 + roll2 == 10:
            # Spare → one bonus roll
            roll3 = self._first_roll_pins()
            return {
                "is_last_frame": True,
                "roll1": roll1,
                "roll2": roll2,
                "roll3": roll3,
            }

        # Open frame in the 10th — no bonus roll
        return {"is_last_frame": True, "roll1": roll1, "roll2": roll2}

    def simulate_game(self) -> dict:
        """
        Simulate a full 10-frame game.

        Returns a dict with:
            skill, total_score, frames (list of 10 frame dicts)

        Each frame dict contains:
            frame_number, rolls, frame_score, cumulative_score
        """
        self.frames = []

        # Collect all raw frame results first
        raw_frames = []
        for i in range(10):
            raw = self.simulate_frame(is_last_frame=(i == 9))
            raw_frames.append(raw)

        # Build a flat roll list for look-ahead scoring
        roll_list: list[int] = []
        for i, f in enumerate(raw_frames):
            if i < 9:
                roll_list.append(f["roll1"])
                if "roll2" in f:
                    roll_list.append(f["roll2"])
            else:
                # 10th frame: include all rolls as-is (no look-ahead needed)
                roll_list.append(f["roll1"])
                roll_list.append(f["roll2"])
                if "roll3" in f:
                    roll_list.append(f["roll3"])

        # Score each frame using standard look-ahead rules
        roll_idx = 0
        cumulative = 0
        result_frames = []

        for i in range(10):
            f = raw_frames[i]
            frame_number = i + 1

            if i < 9:
                r1 = roll_list[roll_idx]
                if r1 == 10:
                    # Strike
                    frame_score = 10 + roll_list[roll_idx + 1] + roll_list[roll_idx + 2]
                    rolls = [r1]
                    roll_idx += 1
                else:
                    r2 = roll_list[roll_idx + 1]
                    if r1 + r2 == 10:
                        # Spare
                        frame_score = 10 + roll_list[roll_idx + 2]
                    else:
                        frame_score = r1 + r2
                    rolls = [r1, r2]
                    roll_idx += 2
            else:
                # 10th frame: score is just sum of rolls (no bonus look-ahead)
                rolls = [f["roll1"], f["roll2"]]
                if "roll3" in f:
                    rolls.append(f["roll3"])
                frame_score = sum(rolls)
                roll_idx += len(rolls)

            cumulative += frame_score
            result_frames.append(
                {
                    "frame_number": frame_number,
                    "rolls": rolls,
                    "frame_score": frame_score,
                    "cumulative_score": cumulative,
                }
            )

        self.frames = result_frames
        return {
            "skill": self.skill,
            "total_score": cumulative,
            "frames": result_frames,
        }
