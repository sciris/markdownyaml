# MarkdownYAML

MarkdownYAML is a way to write structured data as an ordinary Markdown file. The aim is to provide a strictly defined, structured data file that reads as easily as possible to humans.

Specifically, MarkdownYAML files are intended to read well as plain text, in every IDE and text editor, render well on GitHub, and map 1:1 onto YAML (or JSON-compatible data). Think of it like a Jupyter/Quarto notebook, but for prose + data rather than prose + code. (And since Markdown is bent on world domination, we might as well use it as a format for storing data, too.)

The spec in a nutshell: Markdown sections map onto top-level keys, bulleted lists map onto subkeys, and Markdown tables replace both CSV and dicts-of-lists. Everything else (pretty much) is treated as a comment.

The spec is strictly enforced; you can't just use any old Markdown file and expect to parse it as YAML.

## Installation

```bash
pip install markdownyaml
```

This needs Python 3.10+ and PyYAML.

## Quick start

```python
import markdownyaml as mdy

data = mdy.load('data.md')          # Read a file into a dict
mdy.dump(data, 'data.md')           # Write a dict (canonical form)
text = mdy.dumps(data, align=True)  # Pad table columns to line up
data = mdy.loads(text)              # Parse text; raises mdy.ParseError naming the line
```

`help(mdy)` prints a one-page summary of the format and the API.

## Example

This file:

````markdown
---
name: pelican-bay-2031
version: 2
---

# Pelican Bay reef survey

Eight sites, each surveyed once by the same two divers. **Coral cover is the mean of three 20 m transects**, so treat differences of under 5 points as noise.

## survey

- vessel: Second Wind
- divers: [Ana, Tomas]
- transects:
  - count: 3
  - length_m: 20

## sites

The two shallowest sites were hit by the March storm. `temp_c` is missing where the logger failed.

| site          | depth_m | temp_c | coral_pct | fish_species | notes                                    |
|:--------------|--------:|-------:|----------:|-------------:|:-----------------------------------------|
| Anchor Point  |       4 |   28.1 |        12 |           19 | Storm damage, mostly rubble              |
| The Shelf     |       5 |   28.0 |        15 |           23 | Storm damage; new growth on north side   |
| Lantern Rock  |       8 |   27.6 |        38 |           41 | Two green turtles                        |
| Old Mooring   |       9 |        |        31 |           36 | Abandoned chain, should be removed       |
| Coral Gardens |      12 |   27.1 |        57 |           64 | Healthiest site                          |
| Cathedral     |      15 |   26.7 |        52 |           58 | Strong current, third transect cut short |
| Deep Ledge    |      21 |   25.9 |        34 |           45 | Some bleaching below 20 m                |
| Pelican Wall  |      28 |        |        22 |           30 | Poor visibility: repeat next year        |
````

parses to the same thing as this YAML:

```yaml
name: pelican-bay-2031
version: 2
title: Pelican Bay reef survey
survey: # Eight sites, each surveyed once by the same two divers. **Coral cover is the mean of three 20 m transects**, so treat differences of under 5 points as noise.
  vessel: Second Wind
  divers: [Ana, Tomas]
  transects: {count: 3, length_m: 20}
sites: # The two shallowest sites were hit by the March storm. `temp_c` is missing where the logger failed.
  table:
    site: [Anchor Point, The Shelf, Lantern Rock, Old Mooring, Coral Gardens, Cathedral, Deep Ledge, Pelican Wall]
    depth_m: [4, 5, 8, 9, 12, 15, 21, 28]
    temp_c: [28.1, 28.0, 27.6, null, 27.1, 26.7, 25.9, null]
    coral_pct: [12, 15, 38, 31, 57, 52, 34, 22]
    fish_species: [19, 23, 41, 36, 64, 58, 45, 30]
    notes:
      - Storm damage, mostly rubble
      - Storm damage; new growth on north side
      - Two green turtles
      - Abandoned chain, should be removed
      - Healthiest site
      - Strong current, third transect cut short
      - Some bleaching below 20 m
      - "Poor visibility: repeat next year"
```

and which looks like this rendered (NB, heading nesting increased to avoid breaking this doc!):

---

### Pelican Bay reef survey

Eight sites, each surveyed once by the same two divers. **Coral cover is the mean of three 20 m transects**, so treat differences of under 5 points as noise.

#### survey

- vessel: Second Wind
- divers: [Ana, Tomas]
- transects:
  - count: 3
  - length_m: 20

#### sites

The two shallowest sites were hit by the March storm. `temp_c` is missing where the logger failed.

| site          | depth_m | temp_c | coral_pct | fish_species | notes                                    |
|:--------------|--------:|-------:|----------:|-------------:|:-----------------------------------------|
| Anchor Point  |       4 |   28.1 |        12 |           19 | Storm damage, mostly rubble              |
| The Shelf     |       5 |   28.0 |        15 |           23 | Storm damage; new growth on north side   |
| Lantern Rock  |       8 |   27.6 |        38 |           41 | Two green turtles                        |
| Old Mooring   |       9 |        |        31 |           36 | Abandoned chain, should be removed       |
| Coral Gardens |      12 |   27.1 |        57 |           64 | Healthiest site                          |
| Cathedral     |      15 |   26.7 |        52 |           58 | Strong current, third transect cut short |
| Deep Ledge    |      21 |   25.9 |        34 |           45 | Some bleaching below 20 m                |
| Pelican Wall  |      28 |        |        22 |           30 | Poor visibility: repeat next year        |

---

## The format

### Files

- A file is UTF-8 text with the extension `.md`. CRLF line endings are read as LF.
- The value of a file is always a mapping (the root).
- A file has, in order: optional front matter, an optional title, comments, then zero or more sections. Root keys go in front matter, not in bullets or tables before the first section.

### Front matter

If the first line is exactly `---`, the lines up to the next `---` line are front matter. It is a YAML mapping, and its keys become keys of the root. It may hold any YAML value: nested mappings, lists, flow or block style.

### Title

A level-1 heading (`# Text`) sets the root key `title` to `Text`. There can be at most one, and it must come before any other heading. Giving `title` in both front matter and a heading is an error.

### Sections

A heading of level 2 to 6 starts a section. The heading text is a key in the parent mapping, and its value is a mapping.

- `##` sections are children of the root; a `###` section is a child of the `##` section above it, and so on. Skipping a level (`##` then `####`) is an error.
- A section ends at the next heading of the same or higher level.
- Keys must be unique within their parent, including against front matter keys and bullet keys.
- A section body may hold, in any order: at most one bullet block, at most one table (pipe table or CSV block), at most one YAML or JSON block, and any number of comments. Subsections come after these.
- A section with nothing in it is `{}`.
- Blocks are separated by blank lines. A bullet or table line straight after a paragraph, with no blank line between, is an error, since Markdown would read it differently.
- A heading must not end with a closing `#` sequence (`## a #`).

### Bullets

Each bullet sets one key of the section.

```markdown
- name: SIR model
- beta: 0.3
- tags: [fast, simple]
- options: {verbose: true}
- color: #f00
- params:
  - beta: 0.3
  - gamma: 0.1
- unset:
- "a: b": 1
```

```yaml
name: SIR model
beta: 0.3
tags: [fast, simple]
options: {verbose: true}
color: '#f00'
params: {beta: 0.3, gamma: 0.1}
unset: null
'a: b': 1
```

- `- key: value` sets `key` to a scalar, a flow list (`[a, b]`) or a flow mapping (`{a: 1}`). Inside `[...]` and `{...}`, YAML flow syntax applies, so strings like `a, b` must be quoted there.
- Outside flow lists and mappings, the value is the rest of the line, read as a scalar. `#` does not start a comment.
- `- key:` followed by bullets indented 2 more spaces is a nested mapping. With nothing indented below it, the value is `null`.
- Values are one line long. Use a YAML block for multi-line values (or a double-quoted string with `\n`).
- Quote a key (`"..."`, JSON escapes) if it contains `: `, starts with `"`, is empty, or has leading or trailing spaces.
- Other list markers (`*`, `+`, `1.`) are errors.

### Tables

A GitHub-flavored pipe table sets the key `table` of its section, column by column: each column name maps to a list of values.

```markdown
| t | value | note |
|--:|------:|------|
| 0 | 49 | first report |
| 7 |  | "0012" |
```

```yaml
table:
  t: [0, 7]
  value: [49, null]
  note: [first report, '0012']
```

- The first row is the header; names must be unique and non-empty. The second row is the delimiter row; its alignment is ignored.
- Every row needs leading and trailing pipes and the same number of cells as the header.
- Each cell is a scalar. An empty cell is `null`. Write a literal `|` as `\|`. A cell starting with `[` or `{` is an error (quote it).
- A table with no data rows gives an empty list for each column.

### Scalars

Scalars in bullets and table cells follow the YAML 1.2 core schema:

| type | written as |
|---|---|
| null | `null`, `Null`, `NULL`, `~`, or empty (in a table cell or after `- key:`) |
| bool | `true`, `True`, `TRUE`, `false`, `False`, `FALSE` |
| int | `42`, `-7`, `0o17`, `0xff` |
| float | `1.5`, `1e-3`, `.5`, `.inf`, `-.inf`, `.nan` |
| string | anything else |

- So `no`, `NA` and `1:30` are strings, and `0012` is the int 12. (PyYAML's default YAML 1.1 loader differs on several of these; markdownyaml uses YAML 1.2 everywhere, including front matter and YAML blocks.)
- `"..."` is a string with JSON escapes; `'...'` is a string with `''` for a literal `'`. Quote strings that would otherwise read as another type (`"true"`, `"0012"`) or that start or end with spaces.
- Inline Markdown is not interpreted: `**x**` is the string `**x**`.

### Data blocks

A fenced code block whose info string is exactly `yaml`, `json` or `csv` holds data.

- **YAML** (`yaml`): a mapping whose keys are merged into the section.
- **JSON** (`json`): an object whose keys are merged into the section. `NaN` and `Infinity` are errors. A section has at most one YAML or JSON block.
- **CSV** (`csv`): an alternative to a pipe table, setting `table` the same way; a section can't have both. Quoted fields (`"..."`, `""` for `"`) are strings and may span lines. Unquoted fields are read like table cells, so an empty field is `null`. Blank lines are errors.

Duplicate keys are errors in all of them. YAML and JSON blocks hold what bullets and tables can't: lists of mappings, nested lists, multi-line strings, and nesting deeper than six heading levels. With them, any JSON-compatible mapping can be written as MarkdownYAML.

````markdown
## runs

```yaml
scenarios:
  - name: baseline
    beta: 0.3
  - name: lockdown
    beta: 0.1
```

```csv
t,value
0,49
7,86
```
````

### Comments

These don't affect the value: paragraphs, block quotes (`> ...`), HTML comments (`<!-- ... -->`), fenced code blocks with any other info string, and thematic breaks (`---`, `***`) outside front matter. Anything else (other list styles, indented code blocks, other raw HTML, setext headings, indented lines at the start of a block) is an error.

## Writing

`dump()` and `dumps()` write canonical MarkdownYAML. For the root:

1. Keys whose values are not mappings go in front matter, in order. A string `title` becomes the `#` heading instead.
2. Keys whose values are mappings become `##` sections, if the key can be a heading (non-empty, no leading or trailing spaces, no control characters, no closing `#` sequence); otherwise they go in front matter.

For each section:

1. A `table` key holding a mapping of equal-length lists of scalars becomes a pipe table.
2. Scalars, flat lists of scalars, and mappings of only these (recursively) become bullets. Lists are written in flow style, `{}` stays `{}`, and `None` is `null`.
3. Other mappings become subsections, down to level 6.
4. Everything else goes into one YAML block. The writer never writes JSON or CSV blocks.

Within a section, the order is bullets, table, YAML block, subsections. Strings are quoted only when needed. Floats always look like floats (`1.0`, not `1`). In tables, `None` is an empty cell, `''` is `""`, and all-number columns are right-aligned. Pass `align=True` to pad columns so they line up in plain text.

## Guarantees

- `loads(dumps(x)) == x` for every dict `x` of JSON-compatible data: dicts with string keys, lists, `str`, `int`, `float`, `bool` and `None`. Key order within each part of a section is kept. (NaN reads back as NaN, but `nan != nan`.)
- `dumps(loads(text)) == text` for any text already in canonical form.
- Comments are not part of the value, so they are lost when a file is read and written again, as with YAML comments.

## API

| function | does |
|---|---|
| `load(file)` | Read a file (a filename, path or open text file) into a dict |
| `loads(text)` | Parse a string into a dict |
| `dump(data, file, align=False)` | Write a dict to a file (a filename, path or open text file) |
| `dumps(data, align=False)` | Write a dict to a string |
| `ParseError` | Raised for invalid text; a `ValueError` with `.message` and `.line` (1-based, or `None`) |

`dump()` and `dumps()` raise `TypeError` if the data is not a dict of JSON-compatible values.

```python
import markdownyaml as mdy

try:
    mdy.loads('## a\n\n* b: 1\n')
except mdy.ParseError as e:
    print(e.line, e.message)
```

## Contributing

Contributions and suggestions are welcome! Please open an [issue](https://github.com/sciris/markdownyaml/issues) or a pull request. See the [contributing guide](https://github.com/sciris/markdownyaml/blob/main/CONTRIBUTING.md) for details, and the [changelog](https://github.com/sciris/markdownyaml/blob/main/CHANGELOG.md) for what's new.

## License

MarkdownYAML is released under the [MIT license](https://github.com/sciris/markdownyaml/blob/main/LICENSE).

## AI disclosure

You don't think I actually wrote all this, did you?! Aside from the first and last sections of this file, this project was 100% AI-generated (via Claude Opus 5.5).
