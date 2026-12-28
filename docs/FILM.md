# The film

`python film/render.py` makes `site/public/film/ai-data-profiler.mp4` at 1920 × 1080 and 30 frames a second. It needs FFmpeg, Google Chrome or Chromium, `npm ci` in `site/` for the fonts, and `pip install playwright numpy duckdb`. `python film/render.py 5 24 41` draws stills at those seconds instead.

- **Picture.** `film/film.html` draws any moment from a time in seconds.
- **Numbers.** `film/render.py` reads every result and AI's quote from the project's saved results. The opening ride is made up.
- **Timing.** `film/timeline.json` holds every cue. The picture and the sound both read it, so moving a moment moves its sound.
- **Sound.** `film/score.py` makes the music and effects from scratch. Nothing is sampled or licensed.

It's 54 seconds long and has no speech.
