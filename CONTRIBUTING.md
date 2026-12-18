# Contributing

[SideNote](README.md) / Contributing · [Design decisions](docs/decisions.md)

Start with a question SideNote answers poorly. Reproduce it with fictional code and a minimal transcript.

## Find the change

| Area | Implementation | Tests |
| --- | --- | --- |
| Transcript and source lookup | [context](src/sidenote/context) | [Matching](tests/test_context.py) · [HTTP](tests/test_http.py) |
| Conversation reuse | [session.py](src/sidenote/session.py) | [Session](tests/test_session.py) |
| Tool permissions | [providers](src/sidenote/providers) | [Workspace](tests/test_workspace.py) |
| GTK and Markdown | [desktop](src/sidenote/desktop) | [Window](tests/test_window.py) · [Rendering](tests/test_markdown.py) |
| Shortcut and launcher | [niri.py](src/sidenote/desktop/niri.py) | [Installation](tests/test_niri.py) |

## Run checks

Install the [desktop dependencies](docs/usage.md#install), then run from the repository root.

```sh
python3 -m venv --system-site-packages .venv
.venv/bin/python -m pip install -e '.[dev]'
.venv/bin/ruff format --check src tests examples
.venv/bin/ruff check src tests examples
.venv/bin/python -m unittest discover -v
python3 examples/trace.py
python3 examples/compare.py
```

<details>
<summary>Headless GTK test and wheel build</summary>

```sh
env GDK_BACKEND=x11 xvfb-run -a .venv/bin/python -m unittest tests.test_window -v
.venv/bin/python -m pip wheel --no-deps . -w dist
```

</details>

## Before submitting

- Keep parent sessions read-only. Check duplicate selections and stale previews.
- Use [simulated providers](tests/support.py) and temporary homes in automated tests.
- Document changes to [permissions and data sharing](docs/privacy.md).
- Capture real GTK windows with fictional data. The README uses the [translation example](examples/trace.py) and `./run --example` with Pygments.
