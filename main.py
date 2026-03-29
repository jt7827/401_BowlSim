import random
from fastapi import FastAPI, Query, HTTPException
from fastapi.responses import JSONResponse, HTMLResponse

from bowling_game import BowlingGame

app = FastAPI(title="Bowling Simulation Engine")


# ── helpers ────────────────────────────────────────────────────────────

def make_game(skill: float, seed: int) -> BowlingGame:
    """Return a freshly seeded BowlingGame instance."""
    rng = random.Random(seed)
    return BowlingGame(skill, rng)


def validate_skill(skill: float):
    if not (0.0 <= skill <= 1.0):
        raise HTTPException(status_code=400, detail="skill must be in [0, 1]")


# ── single entry-point ─────────────────────────────────────────────────

@app.get("/")
def simulate(
    mode:        str   = Query(...,  description="frame | game | viz"),
    skill:       float = Query(...,  description="float in [0, 1]"),
    seed:        int   = Query(...,  description="integer seed for RNG"),
    isLastFrame: int   = Query(0,    description="0 or 1 (frame mode only)"),
):
    validate_skill(skill)

    # ── MODE: frame ────────────────────────────────────────────────────
    if mode == "frame":
        is_last = bool(isLastFrame)
        game = make_game(skill, seed)
        result = game.simulate_frame(is_last_frame=is_last)
        return JSONResponse({
            "skill": skill,
            "seed":  seed,
            **result,
        })

    # ── MODE: game ─────────────────────────────────────────────────────
    elif mode == "game":
        game = make_game(skill, seed)
        result = game.simulate_game()
        return JSONResponse({
            "skill": skill,
            "seed":  seed,
            **result,
        })

    # ── MODE: viz ──────────────────────────────────────────────────────
    elif mode == "viz":
        game = make_game(skill, seed)
        result = game.simulate_game()
        html = _render_viz(skill, seed, result)
        return HTMLResponse(html)

    else:
        raise HTTPException(status_code=400, detail="mode must be frame, game, or viz")


# ── viz renderer ───────────────────────────────────────────────────────

def _roll_symbol(rolls: list[int], frame_idx: int, all_frames: list[dict]) -> list[str]:
    """Return display symbols for a frame's rolls."""
    symbols = []
    r = rolls[:]

    if frame_idx < 9:
        if r[0] == 10:
            symbols = ["X"]
        elif len(r) == 2 and r[0] + r[1] == 10:
            symbols = [str(r[0]), "/"]
        else:
            symbols = [str(r[0]), str(r[1])]
    else:
        # 10th frame
        for i, val in enumerate(r):
            if i == 0:
                symbols.append("X" if val == 10 else str(val))
            elif i == 1:
                if r[0] == 10:
                    symbols.append("X" if val == 10 else str(val))
                elif r[0] + val == 10:
                    symbols.append("/")
                else:
                    symbols.append(str(val))
            elif i == 2:
                if val == 10:
                    symbols.append("X")
                elif len(r) == 3 and r[1] != 10 and r[1] + val == 10:
                    symbols.append("/")
                else:
                    symbols.append(str(val))
    return symbols


def _render_viz(skill: float, seed: int, result: dict) -> str:
    frames = result["frames"]

    rows_symbols = ""
    rows_score   = ""

    for i, f in enumerate(frames):
        syms = _roll_symbol(f["rolls"], i, frames)
        sym_str = " ".join(syms)
        is_strike = (i < 9 and f["rolls"][0] == 10)
        is_spare  = (i < 9 and len(f["rolls"]) == 2 and sum(f["rolls"]) == 10)
        cell_class = "strike" if is_strike else ("spare" if is_spare else "")

        rows_symbols += f'<td class="{cell_class}">{sym_str}</td>'
        rows_score   += f'<td>{f["cumulative_score"]}</td>'

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<title>Bowling Simulation</title>
<style>
  body {{ font-family: monospace; padding: 2rem; background: #f9f9f9; color: #222; }}
  h2   {{ margin-bottom: 0.25rem; }}
  p    {{ margin-top: 0; color: #555; font-size: 0.9rem; }}
  table {{
    border-collapse: collapse;
    margin-top: 1.5rem;
    min-width: 600px;
  }}
  th, td {{
    border: 1px solid #ccc;
    padding: 0.5rem 0.9rem;
    text-align: center;
    min-width: 48px;
  }}
  th   {{ background: #333; color: #fff; }}
  .strike {{ background: #ffe0b2; font-weight: bold; }}
  .spare  {{ background: #e0f2f1; font-weight: bold; }}
  .total  {{ background: #efefef; font-weight: bold; font-size: 1.1rem; }}
</style>
</head>
<body>
<h2>🎳 Bowling Simulation</h2>
<p>skill = {skill} &nbsp;|&nbsp; seed = {seed} &nbsp;|&nbsp; total score = <strong>{result["total_score"]}</strong></p>
<table>
  <thead>
    <tr>
      <th>Frame</th>
      {''.join(f'<th>{f["frame_number"]}</th>' for f in frames)}
    </tr>
  </thead>
  <tbody>
    <tr>
      <th>Rolls</th>
      {rows_symbols}
    </tr>
    <tr>
      <th>Score</th>
      {rows_score}
    </tr>
  </tbody>
</table>
<p style="margin-top:1rem; font-size:0.8rem; color:#888;">
  X = strike &nbsp;|&nbsp; / = spare &nbsp;|&nbsp; orange = strike &nbsp;|&nbsp; teal = spare
</p>
</body>
</html>"""
    return html
