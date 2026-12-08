# First run

ordnung works with no config: it orders by [the default preset](presets.md#ordnung).

## Run it

| Command | What it does |
| --- | --- |
| `ordnung check` | reports the members out of order |
| `ordnung check --diff` | shows what would change |
| `ordnung check --fix` | reorders the files |
| `ordnung format` | reorders the files and says how many changed |
| `ordnung groups PATHS` | shows the group of each member, and what keeps it in place |
| `ordnung rule ORD001` | explains a code |
| `ordnung server` | the language server of [the editor](guide/tools.md#in-the-editor) |

Every option is in [Commands](reference/commands.md).

## A first config

```toml
[tool.ordnung]
preset = "ordnung"           # the order to start from: see Presets
formatter = "ruff"           # each file ordnung changed goes through ruff format

[tool.ordnung.class]
group-order = ["field", "property", "method", "*"]
```

| Key | What it sets | Told in |
| --- | --- | --- |
| `preset` | a whole order to start from | [Presets](presets.md) |
| `formatter` | the formatter of each file ordnung changed | [With other tools](guide/tools.md#a-formatter) |
| `class.group-order` | the order of the groups of a class | [The order of groups](guide/group-order.md) |

## With pre-commit or prek

```yaml
repos:
  - repo: https://github.com/eugeneliukindev/ordnung
    rev: v0.5.0
    hooks:
      - id: ordnung-format    # or ordnung-check, which only reports; add `args: [--fix]` to reorder too
```

## See also

- [How it works](guide/how-it-works.md): members, groups and the order.
- [The config](guide/configuration.md): where ordnung finds its settings.
