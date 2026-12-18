# Contributing

Start with a question SideNote answers poorly. Reproduce it with fictional code and a minimal transcript.

## Local checks

Install the [desktop dependencies](docs/usage.md), then run from the repository root.

```sh
python3 -m venv --system-site-packages .venv
.venv/bin/python -m pip install -e '.[dev]'
.venv/bin/ruff format --check src tests examples
.venv/bin/ruff check src tests examples
.venv/bin/python -m unittest discover -v
python3 examples/trace.py
python3 examples/compare.py
```

The window test needs a display. On headless Linux use `env GDK_BACKEND=x11 xvfb-run -a .venv/bin/python -m unittest tests.test_window -v`. Build a wheel with `.venv/bin/python -m pip wheel --no-deps . -w dist`.

## Where to start

| Change | Code | Regression test |
| --- | --- | --- |
| Transcript matching and source selection | [context](src/sidenote/context) | [Context](tests/test_context.py) · [HTTP](tests/test_http.py) |
| Reuse and access scope | [session.py](src/sidenote/session.py) | [Session](tests/test_session.py) |
| Provider permissions and transport | [providers](src/sidenote/providers) | [Workspace](tests/test_workspace.py) |
| Window and rendering | [desktop](src/sidenote/desktop) | [GTK](tests/test_window.py) · [Markdown](tests/test_markdown.py) |
| Local installation | [niri.py](src/sidenote/desktop/niri.py) | [Launcher](tests/test_niri.py) |

## Before submitting

- Keep parent sessions read-only. Test duplicate selections, project changes and stale previews.
- Keep automated checks offline. Use [simulated providers](tests/support.py) and temporary homes.
- Document changes to transmitted data or permissions in [privacy.md](docs/privacy.md).
- For a screenshot, capture only the GTK window running `./run --example` with Pygments. Keep the **Offline example** label visible and exclude private material.
