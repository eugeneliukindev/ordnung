# FAQ

## Can I keep Ruff or Black?

Yes. Use ordnung for declaration order and your existing formatter for layout.
You can also [call the formatter from ordnung](../integrations/formatters.md).

## Do I need the libraries imported by my application?

No. The reader parses the file without importing your project. It can recognize a direct
import and its alias. Dynamic class factories and re-exports can hide the original name.
See [what recognition can see](../advanced/orders.md#what-recognition-can-see).

## Will sorting change a positional constructor?

For recognized models, constraints keep the relative order of declarations used to
generate constructors. Custom decorators can introduce semantics that static analysis
cannot see. Review the [safety limits](../advanced/safety.md) before a bulk edit.

## Can I use a different order just in tests?

Yes. [Use a file override](../advanced/files.md) for `tests/**`. A separate configuration
in that directory replaces the parent configuration, including its exclusion rules.

## Does check write to my files?

`ordnung check` leaves source files alone unless you pass `--fix`. It may update
`.ordnung_cache`. Add `--no-cache` to avoid reading and updating the cache.

## How do I skip a declaration?

Use `# noqa: ORD002` on a class member or `# noqa: ORD001` on a module member.
For a block or a whole file, see [skip code](../advanced/safety.md#skip-code).

## Troubleshooting

Start with the exact path that behaves unexpectedly. These commands leave the file unchanged.

```sh { .copy }
ordnung version
ordnung check --show-settings orders.py
ordnung groups orders.py
ordnung format --diff orders.py
```

### The configuration key is unknown

Compare `ordnung version` with the documentation header. In 0.6, [`class.order`](../reference/configuration.md#class-order)
replaces `class.group-order`. In `ordnung.toml` and `.ordnung.toml`, omit the `tool.ordnung` prefix.
[Check all renamed keys](../advanced/migration.md).

### My settings have no effect

Run `ordnung check --show-settings orders.py` and check the reported file.
In the same directory, `ordnung.toml` takes priority over `.ordnung.toml`, then `pyproject.toml`.
[Check which configuration wins](../tutorial/configuration.md#find-the-active-configuration).

### My custom group never matches

Read the class header in `groups`. A named order can have its own groups.
Check the spelling of the full imported decorator and the [filter conditions](../reference/filters.md).
Several fields in one filter must all match.

### A method refuses to move

Look for a constraint in `groups`. A decorator evaluated when Python imports the
module may depend on an earlier declaration. Check [dependencies](../advanced/safety.md#preserve-an-import-time-dependency)
and suppression comments before changing the order.

### A field appears as an attribute

The report shows the selected group. Add `field` to the order to give it a separate
position. See [the same declarations with two different orders](../tutorial/built-in-groups.md#split-one-group).

### The editor and CI disagree

Compare `ordnung version` in the two environments and the project root used by each.
Run `ordnung check --show-files` from the CI working directory. Hooks often pass paths
explicitly, so check [exclusions and configuration discovery](../tutorial/configuration.md).
Use `--no-cache` for a fresh check.

### The command failed without changing a file

A diff that reports changes exits with code 1. This is expected in a preview.
For code 2, check the TOML path, source syntax and running Python version.
See the [exit code reference](../reference/cli.md#exit-codes).
