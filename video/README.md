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
| Myth vs fact | `title`, `myth`, `question` | a belief struck through and stamped, then the sum that corrects it |
| Quiz | `title`, `quiz`, `question` | A or B with a 3-second countdown, reveal with yearly totals; a small figure reacts |
| Money word | `word`, `bars`, `title`, `question` | one term defined like a dictionary entry, then shown on a chart |

Quiz options carry `calc: [amount, times]`; the render refuses to start if the
product isn't the `yearly` figure or `winner` isn't the bigger one.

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

## Voiceover, captions and motion

Each scene can carry `vo`: a list of lines, spoken by Kokoro (an open-weights
TTS model run locally, Apache-2.0; setup in `bhvideo/voice.py`). The scene
then lasts as long as its voiceover. Any time in the scene can be written as
`vo2` (line 2 starts), `vo2e` (line 2 ends) or `vo2+0.4`, so the visuals land
on the words. A line can be `{"say": "...", "gap": 3.3}` to leave a pause, as
the quiz does for its countdown. Write lines as they should be said
("fifteen hundred rand"). Pick the voice with `"voice"` (`af_heart`,
`af_bella`, `am_michael`, `bf_emma`...) and pace with `"speed"` (1.15).

Spoken words also appear as captions, three or four words at a time with the
current word in green (`"captions": false` on a scene turns them off where the
screen already shows the words; `cap_y` moves them).

Between scenes the frame slides across; inside a scene there is a slow
push-in and a quick punch-in on every ding and thud; the background drifts.

`--no-voice` renders without the model (timings estimated).

## Sound

Every video gets a generated music bed (`bhvideo/music.py`) plus ticks,
dings, whooshes and thuds on the cues, mixed and loudness-normalised to about
-14 LUFS, which is where TikTok and Reels content sits. Nothing needs
licensing. Pick the bed with `"music"` in the spec: `amapiano` (default),
`gameshow` or `lofi`; `null` gives effects only. The beds put their energy in
the range phone speakers actually play (claps, hats, plucked chords, a
saturated log drum); an earlier sine pad was inaudible on a phone. A trending
sound can still be added in the app; each spec's `sound` field says what fits.

## Rules carried over from the carousels

- Amounts as `R6 200`, a space as the thousands separator, never a comma (checked).
- Caption ends in a real question; exactly 5 hashtags (checked).
- Describe, never direct: no telling viewers what to do with their money.
- Only features that exist (statement upload, recurring debit orders, Money
  Rhythm, budgets, debt payoff). No bank feeds, no invented testimonials.
- Problem first, product last, and no AI talking heads.
