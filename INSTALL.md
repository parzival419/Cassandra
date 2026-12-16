# Installing Cassandra from source

The verified environment is Windows x64 with 64-bit CPython 3.12.10.
The wheel hashes target CPython 3.12 on Windows x64. Other platforms and
Python versions have not been verified. The desktop sensors use pywin32
and Pillow. Live desktop collection needs an interactive Windows session.
Use a local filesystem that supports hard links, such as NTFS, for atomic
research and Farmer run storage.

## Runtime

From the repository root in PowerShell, use a fresh virtual environment.
If `.venv` already exists, choose an unused directory in both commands.
The Python launcher must select 64-bit Python 3.12. The first install needs
access to the pinned wheels through PyPI or a trusted package cache.

```powershell
py -3.12 -m venv .venv
$python = ".\.venv\Scripts\python.exe"
& $python -c "import platform; print(platform.python_version(), platform.machine())"
& $python -m pip install --only-binary=:all: --require-hashes -r requirements.txt
& $python -m pip check
& $python -B -m cassandra
```

The last command should report one successful time sensor. It does not
save observations or contact a model. Review [privacy and retention](ARCHITECTURE.md#observation-privacy-and-retention)
before enabling desktop sensors or storage. Run commands from the checkout
so Python can import the local package.

## Development and testing

The development manifest includes the runtime, pytest and its Windows
dependencies. It can also be installed directly in a fresh environment.

```powershell
& $python -m pip install --only-binary=:all: --require-hashes -r requirements-dev.txt
& $python -m pip check
& $python -B -m pytest -q -p no:cacheprovider
```

Tests use synthetic inputs and mocks. No game, GPU or model service is
required. Before publishing a release, recheck all pinned versions against
[PyPI release advisories](https://docs.pypi.org/api/json/#get-a-release),
or run `pip-audit -r requirements-dev.txt` from a separate tooling environment.
Refresh hashes for any changed wheels and rerun the suite. A passing
`pip check` verifies dependency compatibility only.

## Optional integrations

For live model work, provide a trusted Ollama service and a model available
on that service. Image tasks require a vision-capable model. Cassandra uses
standard-library HTTP clients, so no Ollama Python package is needed. Use
`--base-url` and `--model` for the [color benchmark](VISION_BENCHMARK_HANDOFF.md).
Only send approved images and prompts. The benchmark retains response data
and endpoint configuration locally.

Live Farmer experiments require a separate game installation and the
[supervised workflow](experiments/the-farmer-was-replaced/README.md).
Game screenshots are not distributed or required by the tests. The solid
color fixtures under `experiments/vision-colors/` are included.
