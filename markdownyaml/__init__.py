"""
MarkdownYAML: structured data written as an ordinary Markdown file.

A MarkdownYAML file reads well as plain text, renders well on GitHub, and maps
1:1 onto YAML (JSON-compatible data: dicts, lists, str, int, float, bool, None).
The API mirrors the `json` module:

```python
import markdownyaml as mdy

data = mdy.load('data.md')          # Read a file (path or open file) into a dict
data = mdy.loads(text)              # Parse a string into a dict
mdy.dump(data, 'data.md')           # Write a dict to a file
text = mdy.dumps(data)              # Write a dict to a string
text = mdy.dumps(data, align=True)  # Pad table columns so they line up
# Invalid text raises mdy.ParseError (a ValueError) with .line and .message
```

The format, in one example. This file:

````markdown
---
name: demo
version: 1
---

# My dataset

Any paragraph is a comment.

## cases

- unit: day
- tags: [a, b]
- fit:
  - dist: negbin
  - k: 0.5

| t | value |
|--:|------:|
| 0 | 49 |
| 7 |  |

### details

```yaml
runs:
  - {name: a, beta: 0.3}
```
````

gives:

```python
{'name': 'demo', 'version': 1, 'title': 'My dataset',
 'cases': {'unit': 'day', 'tags': ['a', 'b'], 'fit': {'dist': 'negbin', 'k': 0.5},
           'table': {'t': [0, 7], 'value': [49, None]},
           'details': {'runs': [{'name': 'a', 'beta': 0.3}]}}}
```

What each part does:

- Front matter (between `---` lines, at the very top) is YAML; its keys are root keys.
- The level-1 heading (`# My dataset`) sets the root key 'title'.
- Paragraphs, `>` quotes, `<!-- -->` comments and code blocks other than yaml,
  json and csv are comments: they don't change the data.
- A `##` heading is a key whose value is a dict; `###` nests inside it, and so on
  to `######`.
- Bullets are `- key: value`, one per line. A bullet with nothing after the colon,
  followed by bullets indented 2 more spaces, holds a nested dict.
  `[a, b]` and `{k: v}` values are YAML flow lists and mappings.
- A pipe table sets the key 'table' to a dict of columns. An empty cell is None.
- A fenced yaml or json block adds its keys to the section. A csv block sets
  'table', like a pipe table.

Rules worth knowing:

- Scalars (bullet values, table cells) follow YAML 1.2: `null`/`~`, `true`/`false`,
  ints (`12`, `0x1f`), floats (`1.5`, `1e-3`, `.inf`, `.nan`), else strings.
  `no`, `NA`, `1:30` and `2020-01-01` are strings; `0012` is the int 12.
- Quote with "..." (JSON escapes) or '...' to force a string: `- id: "0012"`.
- Markdown is not interpreted inside values: `- x: **b**` is the string '**b**'.
- Values are one line; put multi-line strings, lists of dicts and nested lists in
  a yaml block. Each section has at most one bullet block, one table, and one
  yaml or json block; keys must not repeat anywhere in a mapping.
- Bullets, tables and data blocks must be inside a ## section; root keys go in
  front matter. Heading levels can't be skipped (## then ####).
- Blocks are separated by blank lines. Only '- ' bullets are allowed (not * or 1.),
  table rows need leading and trailing pipes, and code fences must be closed.
- Errors name the line and usually the fix, e.g. `mdy.ParseError: line 3: only
  '- key: value' bullets are allowed; other list styles are errors`.

Writing: `dumps()` puts non-dict root values in front matter, dicts in ## sections,
'table' keys holding equal-length lists of scalars in pipe tables, scalars and
flat lists in bullets, and anything else in a yaml block. `loads(dumps(x)) == x`
for any dict of JSON-compatible data. Comments are not kept on a round trip.

Full documentation: the README of the markdownyaml package (also its PyPI page).
The full specification is installed with the package; to read it:

```python
import importlib.resources
print(importlib.resources.files('markdownyaml').joinpath('spec.md').read_text())
```
"""

from .core import loads, dumps, load, dump, ParseError

__version__ = '0.2.0'
__all__ = ['loads', 'dumps', 'load', 'dump', 'ParseError']
