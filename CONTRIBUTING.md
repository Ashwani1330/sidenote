# Working on SideNote

Start with the [architecture walkthrough](docs/architecture.md) and [engineering decisions](docs/decisions.md). The included examples and tests use fictional workspaces. No credentials are needed.

## Development setup

Use Python 3.11 or newer. Install the GTK dependencies from the [setup guide](docs/usage.md) for desktop work. From the repository root, create a virtual environment that can see system PyGObject.

```sh
python3 -m venv --system-site-packages .venv
.venv/bin/python -m pip install -e '.[dev]'
.venv/bin/sidenote --example
```

The launcher `./run` uses the checkout directly. The package also installs the `sidenote` command. Keeping imports under `src/` lets tests exercise the installed wheel without accidentally importing a package from the top-level directory.

## Run checks

```sh
.venv/bin/ruff format --check src tests examples
.venv/bin/ruff check src tests examples
.venv/bin/python -m unittest discover -v
python3 examples/trace.py
```

With system packages already installed, use `env PYTHONPATH=src python3 -m unittest discover -v` to test without an editable install. The GTK buffer test requires PyGObject. The window test additionally needs a display. On a headless machine with Xvfb, run `env GDK_BACKEND=x11 xvfb-run -a .venv/bin/python -m unittest tests.test_window -v`.

To build a wheel locally, run `.venv/bin/python -m pip wheel --no-deps . -w dist`. Build and test commands never publish it.

## Refresh the README screenshot

Quit any existing SideNote window before starting the preview. Run `./run --example` with Pygments installed and capture the application window only. Save the PNG as [docs/assets/sidenote.png](docs/assets/sidenote.png). Check that the whole example fits and the **Offline example** label is visible. Keep workspaces, clipboard text and real account data out of the image.

## Where to make a change

| Goal | Code | Regression check |
| --- | --- | --- |
| Support a different transcript format | [context/transcripts.py](src/sidenote/context/transcripts.py) | [test_context.py](tests/test_context.py) |
| Improve which lines reach the model | [context/repository.py](src/sidenote/context/repository.py) | [Evaluation guide](docs/evaluation.md) |
| Change session scope or replay | [session.py](src/sidenote/session.py) and [payload.py](src/sidenote/context/payload.py) | [test_session.py](tests/test_session.py) |
| Add an answering backend | [providers](src/sidenote/providers) and [CLI](src/sidenote/cli.py) | Add a fake executable to [support.py](tests/support.py) |
| Change the layout, formatting or shortcuts | [layout.py](src/sidenote/desktop/layout.py), [theme.css](src/sidenote/desktop/theme.css), [window.py](src/sidenote/desktop/window.py) and [markdown.py](src/sidenote/desktop/markdown.py) | [test_markdown.py](tests/test_markdown.py) and [test_window.py](tests/test_window.py) |
| Change shortcuts or installation | [niri.py](src/sidenote/desktop/niri.py) | [test_niri.py](tests/test_niri.py) |

## Review checklist

- Explain which question or failure the change addresses. Add a synthetic regression case.
- Keep parent sessions read-only. Check duplicate passages, two workspaces, and stale source content when changing retrieval.
- Keep model calls behind explicit user interaction. Avoid automatic requests during indexing, startup, tests and previews.
- Document changes to what leaves the machine, provider flags, and memory lifetime in [privacy.md](docs/privacy.md).
- Use a temporary home directory for installation tests. Keep personal transcripts, screenshots, credentials and identifying paths out of commits.
