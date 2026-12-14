set shell := ["bash", "-eu", "-o", "pipefail", "-c"]
set minimum-version := '1.55.0' # of this setting; the attributes below are older
set positional-arguments # an argument goes as "$@", never into the text of a command

export UV_NO_SYNC := '1'

[default]
[private]
help:
    @just --list --unsorted

[doc('Install every dependency group')]
[group('dev')]
install *args:
    uv sync --all-groups "$@"

[doc('Order the members and format the code')]
[group('dev')]
fmt:
    uv run ordnung format --quiet
    uv run ruff format
    uv run ruff check --fix
    uv run tombi format

[doc('Run every check: the linters, the type checkers and the dependencies')]
[group('dev')]
[parallel]
check: lint types deps

[doc('Run everything: the checks and every session of nox')]
[group('dev')]
all: check nox

[doc('Run every linter, one recipe each')]
[group('lint')]
[parallel]
lint: ruff ordnung flake8 pydoclint slotscheck import-linter deptry dead-fixtures typos rumdl tombi actionlint zizmor

[doc('Lint and check the format of the code with ruff')]
[group('lint: code')]
ruff:
    uv run ruff check --exit-non-zero-on-fix
    uv run ruff format --check --diff
    # preview rules, so apart, and over src: no name of another module that starts with _, and no Returns of a function
    # that returns nothing, which pydoclint sees in part
    uv run ruff check --preview --select PLC2701,DOC202 src

[doc('Check the order of the members of our own code with ordnung itself')]
[group('lint: code')]
ordnung:
    uv run ordnung check --output-format concise

[doc('Run wemake-python-styleguide and the plugins of flake8 that ruff has no rules for')]
[group('lint: code')]
flake8:
    uv run flake8 src

[doc('Check that the docstrings match the signatures')]
[group('lint: code')]
pydoclint:
    uv run pydoclint --quiet src

[doc('Check the __slots__ of every class')]
[group('lint: code')]
slotscheck:
    uv run slotscheck -m ordnung

[doc('Check that the modules import one another in the allowed directions')]
[group('lint: code')]
import-linter:
    uv run lint-imports

[doc('Check that the dependencies are declared as they are imported')]
[group('lint: code')]
deptry:
    uv run deptry src

[doc('Find fixtures of the tests that no test uses')]
[group('lint: code')]
dead-fixtures:
    uv run pytest --dead-fixtures -p no:randomly --quiet

[doc('Find typos with typos')]
[group('lint: text')]
typos:
    uv run typos

[doc('Lint the Markdown with rumdl')]
[group('lint: text')]
rumdl:
    uv run rumdl check README.md CONTRIBUTING.md SECURITY.md docs

[doc('Check the format of the TOML files, and lint them')]
[group('lint: config')]
tombi:
    uv run tombi format --check
    uv run tombi lint

[doc('Lint the GitHub workflows with actionlint')]
[group('lint: config')]
actionlint:
    uv run actionlint

[doc('Audit the GitHub workflows for security with zizmor')]
[group('lint: config')]
zizmor:
    uv run zizmor --no-progress .github

[doc('Run every type checker, one recipe each')]
[group('types')]
[parallel]
types: mypy basedpyright pyrefly ty

[doc('Check the types with ty')]
[group('types')]
ty:
    uv run ty check

[doc('Check the types with mypy, strict')]
[group('types')]
mypy:
    uv run mypy src tests noxfile.py

[doc('Check the types with basedpyright, strict')]
[group('types')]
basedpyright:
    uv run basedpyright

[doc('Check the types with pyrefly, strict')]
[group('types')]
pyrefly:
    uv run pyrefly check

[doc('Validate the lock file and the installed dependencies, and look for known vulnerabilities in them')]
[group('dependencies')]
deps:
    uv lock --check
    uv pip check
    uv audit --locked --preview-features audit-command

[doc('Run every test; reports in coverage/')]
[group('test')]
[no-exit-message]
test *args:
    uv run pytest --cov --cov-report=term --cov-report=xml --cov-report=html --junitxml=coverage/junit.xml "$@"
    # strict-no-cover reads the data with a config of its own, which does not know data_file
    COVERAGE_FILE=coverage/.coverage uv run strict-no-cover

[doc('Run the sessions of noxfile.py, as the jobs of CI do')]
[group('test')]
[arg('session', help='a session or a run of one, such as tests or tests-3.12; every one without it')]
[arg('args', help='arguments of pytest, in place of the paths of the tests')]
[no-exit-message]
nox session='' *args:
    uv run nox ${1:+--session "$1"} -- "${@:2}"

[doc('Build the sdist and the wheel into dist/, check what PyPI reads of them, and import the wheel alone')]
[group('release')]
build:
    uv build
    uvx twine@7.0.0 check --strict dist/*
    uv run --isolated --no-project --with dist/*.whl python -c "import ordnung; print(ordnung.__version__)"

[doc('Serve the documentation with live reload')]
[group('docs')]
docs-serve:
    uv run zensical serve

[doc('Build the documentation into site/; a warning fails the build')]
[group('docs')]
docs:
    uv run zensical build --clean --strict

[doc('Check every link of the docs')]
[group('docs')]
docs-links:
    uv run lychee --no-progress --extensions md docs README.md
