.PHONY: install format lint test check build osv clean

install:
	python -m pip install -e ".[dev]"

format:
	ruff check --fix .
	ruff format .

lint:
	ruff check .
	ruff format --check .
	mypy eboekhouden eboekhouden_mcp
	bandit -q -r eboekhouden eboekhouden_mcp

test:
	pytest --cov --cov-report=term-missing -q

check: lint test build

build:
	python -m build
	python -m twine check dist/*

osv:
	@tmpdir=$$(mktemp -d); trap 'rm -rf "$$tmpdir"' EXIT; \
	python -c 'import importlib.metadata as m; print("\n".join(sorted(f"{n}=={d.version}" for d in m.distributions() if (n := d.metadata["Name"]) and n != "eboekhouden-mcp")))' > "$$tmpdir/requirements-resolved.txt"; \
	python -c 'import pathlib, tomllib; p = tomllib.loads(pathlib.Path("pyproject.toml").read_text()); sep = ">="; comma = ","; print("\n".join(f"{s.split(sep, 1)[0].strip()}=={s.split(sep, 1)[1].split(comma)[0].strip()}" for s in p["project"]["dependencies"] + p["project"]["optional-dependencies"]["dev"]))' > "$$tmpdir/requirements-min.txt"; \
	docker run --rm -v "$$PWD:/src:ro" -v "$$tmpdir/requirements-resolved.txt:/requirements-resolved.txt:ro" -v "$$tmpdir/requirements-min.txt:/requirements-min.txt:ro" ghcr.io/google/osv-scanner:v2.7.1@sha256:a70ffffc2bfd33482953e5d6b64c6fcdb30239717a07b0f0d3ab2859ce3e4cde scan source --no-resolve -r /src -L requirements.txt:/requirements-resolved.txt -L requirements.txt:/requirements-min.txt

clean:
	rm -rf build dist .coverage htmlcov
