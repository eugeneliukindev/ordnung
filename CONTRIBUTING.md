# Contributing

Thanks for your help. You need [uv](https://docs.astral.sh/uv/) and [just](https://just.systems/).

```sh
just install   # every dependency group
just fmt       # format the code and fix what ruff can
just check     # the linters, the type checkers and the dependencies
just test      # every test, with coverage
just nox       # the tests on each Python ordnung supports
```

`uv run prek install` runs the checks before each commit.

A release goes out when a release is published on GitHub with a tag such as `v1.2.3`: the version in `pyproject.toml`
must match the tag, and every check must pass first.
