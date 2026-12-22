# Beyond Horizon short-form video

Vertical 1080x1920 videos for TikTok, Instagram Reels and Facebook Reels, made
from a JSON spec. It is the video version of the carousels: same brand, same
voice and compliance rules (see `.claude/skills/beyond-horizon-carousels`).

```bash
python3 video/render.py video/specs/debit-orders.json media/video
python3 video/render.py video/specs/debit-orders.json media/video --stills   # key frames only, fast
```

Writes `<name>.mp4` (h264 + AAC, 30 fps, yuv420p, bt709), `<name>_cover.jpg`
and `<name>_caption.txt`. Needs Python 3 with Pillow and numpy, and ffmpeg.
There is no browser in the loop, so it renders the same on a laptop, in CI or
in a remote session (about 35 to 45 seconds per video on 2 cores).

Specs live in `video/specs/`, **not** under `content/`: the publish workflow
treats every folder in `content/` as a week and would try to publish it.

## Formats

| Format | Scene types | Use it for |
|---|---|---|
| Explainer (kinetic type) | `title`, `list`, `calendar`, `bigstat`, `upload`, `question` | one money idea, shown with numbers that move |
| Stick figure story | `stick_beat`, `stick_story` | a relatable money situation told as a short story |

Every scene takes `seconds`. Times inside a scene (`at`, `first_at`, `every`)
are seconds from the start of that scene.

**Copy markup.** `*R1 195*` draws in brand green, `!R212!` in the warm coral
reserved for the number the persona isn't proud of. Write `\n` where a line
should break; the renderer shrinks text before it adds a break of its own, and
it never splits an amount like `R18 400`.

**Stick figure poses** (`bhvideo/stick.py`): `stand`, `cheer`, `phone`,
`phone_happy`, `phone_worry`, `wince`, `slump`, `shrug`, `point`, `think`.
`poses` is a list of `[seconds, pose]`; the figure eases between them and
carries its last pose into the next scene. `sweat_at` adds a sweat drop and a
low thud.

**Story arithmetic** is checked: in a `stick_story`, `balance` minus every
event `amount` must equal `ends_at`, or the render refuses to start. A `list`
with `total` is checked the same way.

## Sound

The render carries a quiet synthesised pad plus ticks, dings, whooshes and a
thud on the cues, so it is never silent and nothing needs licensing. Each spec
has a `sound` brief: the intended sound is a platform track added in the
TikTok or Instagram app (or through Buffer's Instagram audio search), with the
built-in bed turned down. Set `"bed": false` in a spec for effects only.

## Rules carried over from the carousels

- Amounts as `R6 200`, a space as the thousands separator, never a comma (checked).
- Caption ends in a real question; exactly 5 hashtags (checked).
- Describe, never direct: no telling viewers what to do with their money.
- Only features that exist (statement upload, recurring debit orders, Money
  Rhythm, budgets, debt payoff). No bank feeds, no invented testimonials.
- Problem first, product last, and no AI talking heads.
