# From Signal to Dollars — interactive project course

Open [the course](index.html) in a desktop or mobile browser. The lessons, films, captions, transcripts, exercises and answer checks work from local files. Course progress is stored in the browser when local storage is available. The project source links resolve inside this checkout. To serve the course over localhost, run `python3 -m http.server 8093 --bind 127.0.0.1` from the repository root and visit `http://127.0.0.1:8093/course/`.

## What to study

Follow the seven numbered lessons in order, or select a workstream from the contents. Each chapter includes an original narrated film, a hands-on exercise using project data or an explicitly labeled example, two questions with feedback, and links to the implementation or evidence.

1. Compound monthly total returns and compare the company with the benchmark.
2. Walk a real accounting disclosure through its fiscal, publication, decision and holding dates.
3. Inspect all fourteen trials, coverage, monthly spreads and uncertainty.
4. Connect actual standardized inputs to alpha and first-rebalance positions.
5. Reconcile a selected month of the $1bn development ledger, including trading costs.
6. Decompose monthly gross active return by sector and experiment with a single order’s impact.
7. Rehearse the five parts of the November checkpoint and defend each claim.

The development snapshot is project revision `8e2c621`. The half-percent order in lesson six is illustrative. Sector contribution is arithmetic computed from the saved ledger. Formal factor attribution, a whole-portfolio capacity sweep and validation remain future work.

## Reproduce the teaching assets

The ready-to-view course includes all media. To rebuild the local data snapshot, install the project's NumPy and pandas dependencies, then run `python3 course/tools/extract.py` from the repository root. It reuses the development-only loader, the checkpoint alpha implementation, the course cost model and saved ledgers. The exporter verifies each sector sum against gross active return and the example forecasts against the model equation.

The films use [Grant Sanderson’s Manim engine](https://github.com/3b1b/manim/tree/fafa083a4fb274bba9cabde0b6e2f50ba6da0622). The [published scene repository](https://github.com/3b1b/videos/tree/31f8ffe785e860477a6051fde983c02c7d165bc2) was consulted for its scene-based teaching workflow. Its scenes are licensed CC BY-NC-SA 4.0. The project films use original scripts, diagrams, and project numbers. Manim is MIT-licensed. Renderer and narrative sources are in [scenes.py](tools/scenes.py) and [story.json](tools/story.json).

To rerender on macOS, install FFmpeg and make the Samantha system voice available. In a Python 3.12 environment, install the pinned engine and PyAV, then run the render script. It generates all seven local films, poster frames, transcript and caption timing data.

```sh
python -m pip install 'manimgl @ git+https://github.com/3b1b/manim.git@fafa083a4fb274bba9cabde0b6e2f50ba6da0622' av
python course/tools/render.py
```
