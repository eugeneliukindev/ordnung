# GitHub Actions and GitLab CI

Run the same read-only check locally and in CI. These examples assume a uv project with
ordnung in the development dependencies and a committed `uv.lock`.

```sh { .copy }
uv run --locked ordnung check .
```

=== ":simple-github: GitHub Actions"

    ```yaml { .copy title=".github/workflows/ordnung.yml" }
    name: Python order
    on: [push, pull_request]

    permissions:
      contents: read

    jobs:
      check:
        runs-on: ubuntu-24.04
        steps:
          - uses: actions/checkout@v7.0.1
          - uses: astral-sh/setup-uv@v10.4.0
          - run: uv run --locked ordnung check --output-format github .
    ```

    The GitHub output format creates annotations at the affected lines.

=== ":simple-gitlab: GitLab CI"

    ```yaml { .copy title=".gitlab-ci.yml" }
    ordnung:
      image: ghcr.io/astral-sh/uv:python3.14-bookworm-slim
      script:
        - uv run --locked ordnung check --output-format concise .
    ```

    The job log includes the path, line, column and rule for each issue.

## Fix a failed check

Exit code 1 means the check found an issue. Preview and apply the changes locally,
then review the patch before committing.

```sh { .copy }
uv run --locked ordnung format --diff .
```

```sh { .copy }
uv run --locked ordnung format .
git diff
```

For exit code 2, check [configuration, source syntax and arguments](../reference/cli.md#exit-codes).
For earlier feedback, [run a hook before committing](pre-commit.md).
