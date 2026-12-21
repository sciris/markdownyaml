# Markdown YAML: specification

Version 0.1 (draft, 2026-12-20)

Markdown YAML is a way of writing structured data as an ordinary Markdown file. The file reads well as plain text, renders well on GitHub, and maps 1:1 onto a YAML 1.2 document (equivalently, onto JSON-compatible data: mappings, lists and scalars). Tables hold the bulk data; headings, bullets and front matter hold the structure and metadata; YAML, JSON and CSV blocks hold whatever is clearest in those forms; prose is allowed anywhere as comments.

The syntax is strict. A file is either valid, and parses to exactly one value, or it is invalid and the parser raises an error naming the line. Nothing is guessed.

## 1. Example

````markdown
---
name: althaus2014-ebola-west-africa
version: 1
---

# Ebola in West Africa

Cases are cumulative counts from WHO situation reports. This paragraph is a comment.

## cases_guinea

- observes: cum_cases
- time_unit: day
- likelihood:
  - dist: negbin
  - k: 0.5

| t | value |
|--:|------:|
| 0 | 49 |
| 7 | 86 |
| 14 | 103 |

## cluster_sizes

- observes: cluster_size

| size | count |
|-----:|------:|
| 1 | 32 |
| 2 | 7 |
````

This parses to the same value as this YAML:

```yaml
name: althaus2014-ebola-west-africa
version: 1
title: Ebola in West Africa
cases_guinea:
  observes: cum_cases
  time_unit: day
  likelihood: {dist: negbin, k: 0.5}
  table:
    t: [0, 7, 14]
    value: [49, 86, 103]
cluster_sizes:
  observes: cluster_size
  table:
    size: [1, 2]
    count: [32, 7]
```

## 2. File

- Encoding is UTF-8. Line endings are LF (CRLF is accepted and treated as LF).
- The extension is `.md`.
- The value of a file is always a mapping (the root).

## 3. Structure

A file consists of, in this order:

1. Optional front matter (section 4).
2. Optional title: one level-1 heading (section 5).
3. The root section's body: comments only (no bullets, tables or data blocks at the root; root fields go in front matter).
4. Zero or more sections (section 6).

## 4. Front matter

- If the first line of the file is exactly `---`, the lines up to the next line that is exactly `---` are front matter.
- Front matter is a YAML block mapping, parsed with the scalar rules of section 9 (YAML 1.2 core schema).
- Its keys become keys of the root mapping.
- Front matter may contain any YAML value (nested mappings, lists, flow or block style).

## 5. Title

- A level-1 heading (`# Text`) sets the root key `title` to the string `Text` (trimmed; inline Markdown is not interpreted).
- At most one level-1 heading is allowed, and it must come before any other heading.
- It is an error to give `title` in both front matter and a heading.

## 6. Sections

- A heading of level 2 to 6 (`##` to `######`) starts a section. The section is a key in its parent mapping, and its value is a mapping.
- The heading text (trimmed, taken literally) is the key. Keys must be unique within their parent mapping, including against front matter keys and bullet keys.
- Level 2 sections are children of the root. A level n+1 section is a child of the nearest preceding level n section. Skipping a level (e.g. `##` followed directly by `####`) is an error.
- A section ends at the next heading of the same or higher level, or at the end of the file.
- A section's body may contain, in any order and separated by blank lines:
  - at most one bullet block (section 7);
  - at most one table, written as a pipe table (section 8) or a CSV block (section 10);
  - at most one YAML or JSON block (section 10);
  - any number of comments (section 11);
  - then its subsections.
- A section with an empty body and no subsections has the value `{}`.
- Keys from the bullets, the table (`table`), the YAML or JSON block and the subsections must not collide.
- Blocks are separated by blank lines. A heading may directly follow or precede any block. A line that would start a new Markdown block directly after a paragraph (e.g. `- x` or `| x |` with no blank line before it) is an error, since Markdown and the parser could read it differently.
- A heading must not end with a closing `#` sequence (`## a #`), which Markdown would hide from the key.

## 7. Bullets

A bullet block is a contiguous run of lines (no blank lines) that start with `- `. Each bullet sets one key of the section's mapping.

- `- key: value` sets `key` to `value`. The value is the rest of the line after `: `, parsed as a YAML 1.2 flow value: a scalar (section 9), a flow list `[a, b]` or a flow mapping `{a: 1}`.
- `- key:` with nothing after the colon, followed by bullets indented by exactly 2 more spaces, sets `key` to the mapping given by those indented bullets. Nesting may repeat.
- `- key:` with nothing after it and no indented bullets sets `key` to `null`.
- A key is the text before the first `: ` (or before the final `:`), trimmed. A key containing `: `, starting with `"`, empty, or with leading or trailing spaces, is written in double quotes with JSON escapes: `- "a: b": 1`.
- A value starting with `[` or `{` is a YAML flow list or mapping, and YAML flow syntax applies inside it (so strings like `a, b` or `**x**` must be quoted there). Any other value is a scalar under section 9, so `#` does not start a comment: `- color: #f00` is the string `#f00`.
- Values run to the end of the line. There are no multi-line values in bullets; use a YAML block for those (or a double-quoted string with `\n`).
- A line starting with `- ` that is not of these forms is an error. Other list markers (`*`, `+`, `1.`) inside a section are errors.

## 8. Tables

A table is a GitHub-flavored Markdown pipe table. It sets the key `table` of its section to a mapping from column name to a list of column values (column-oriented).

- The first row is the header. Each header cell (trimmed, taken literally) is a column name. Names must be unique and non-empty.
- The second row is the delimiter row (`|---|`, `|:--|`, `|--:|`, `|:-:|`). Alignment is ignored by the parser.
- Every later row is a data row. Each row must have exactly as many cells as the header.
- Leading and trailing pipes are required on every row.
- Each cell is trimmed and parsed as a scalar (section 9). An empty cell is `null`. A cell starting with `[` or `{` is an error (flow lists and mappings are not allowed in cells; quote the text).
- A literal `|` inside a cell is written `\|`.
- A table with a header and no data rows gives a list of length 0 for each column.

## 9. Scalars

Scalars follow the YAML 1.2 core schema exactly. An unquoted scalar is resolved as:

| type | form |
|---|---|
| null | `null`, `Null`, `NULL`, `~`, or empty (empty only in table cells and after `- key:`) |
| bool | `true`, `True`, `TRUE`, `false`, `False`, `FALSE` |
| int | `[-+]?[0-9]+`, `0o[0-7]+`, `0x[0-9a-fA-F]+` |
| float | `[-+]?(\.[0-9]+\|[0-9]+(\.[0-9]*)?)([eE][-+]?[0-9]+)?`, `[-+]?(\.inf\|\.Inf\|\.INF)`, `.nan`, `.NaN`, `.NAN` |
| string | anything else |

- So `1e-3` is a float, `no` and `NA` are strings, `0012` is the int 12, and `1:30` is a string. (YAML 1.1 parsers such as PyYAML's default loader differ on several of these; a conforming parser must not.)
- A double-quoted scalar (`"..."`) is a string, with JSON escapes. A single-quoted scalar (`'...'`) is a string, with `''` for a literal `'`. Quote any string that would otherwise resolve to another type (e.g. `"0012"`, `"true"`) or that starts or ends with spaces.
- Inline Markdown is not interpreted: `**x**` is the string `**x**`, and `` `x` `` is the string `` `x` ``.
- In bullet values and table cells, these rules are the whole grammar: an unquoted scalar is any text not starting with a quote (or `[`/`{`), resolved by the table above. YAML's plain-scalar restrictions (no leading `*`, `` ` ``, `#`, `- `, no `: ` inside) do not apply there; they apply only in front matter, YAML blocks and flow values, which are YAML.

## 10. Data blocks

A fenced code block whose info string is exactly `yaml`, `json` or `csv` is a data block. A fence must be closed.

- **YAML block** (`yaml`): must contain a YAML mapping, parsed with the rules of section 9. Its keys are merged into the section's mapping. Duplicate keys are errors.
- **JSON block** (`json`): must contain a JSON object. Its keys are merged into the section's mapping, as for a YAML block. Duplicate keys, `NaN` and `Infinity` are errors. A section has at most one YAML or JSON block.
- **CSV block** (`csv`): an alternative to a pipe table, for data that is clearer or easier to paste as CSV. It sets the key `table` exactly as a pipe table does, and a section may not have both. The first row is the header (names taken literally, trimmed unless quoted). Fields are separated by commas. A quoted field (`"..."`, with `""` for a literal `"`) is always a string, and may span lines. An unquoted field is trimmed and parsed as a table cell (section 8), so an empty field is `null`. Every row must have as many fields as the header. Blank lines are errors.

YAML and JSON blocks are the escape hatch for values that bullets and tables cannot hold: lists of mappings, nested lists, multi-line strings, and nesting deeper than six heading levels. With them, any JSON-compatible value whose root is a mapping can be written as Markdown YAML.

## 11. Comments

These are comments: they are allowed in any section body (and before the first section) and do not affect the value.

- Paragraphs of prose.
- Block quotes (`> ...`).
- HTML comments (`<!-- ... -->`).
- Fenced code blocks with any info string other than `yaml`, `json` or `csv`.
- Thematic breaks (`---`, `***`) outside front matter.

Anything else (other list styles, indented code blocks, raw HTML other than comments, setext headings, lines indented at the start of a block) is an error.

## 12. Writing (canonical form)

A conforming writer turns a value into canonical Markdown YAML. For a root mapping:

1. Keys whose values are not mappings go in front matter, in their original order. `title`, if a string that can be a heading, becomes the level-1 heading instead.
2. Each key whose value is a mapping becomes a level-2 section, in order, if the key can be a heading; otherwise it goes in front matter.

A key can be a heading if it is non-empty, has no leading or trailing spaces, no control characters (including newlines), and does not end with a closing `#` sequence.

For the mapping of a section at level n:

1. A `table` key whose value is a non-empty mapping of equal-length lists of scalars becomes a pipe table (this rule comes first).
2. Keys whose values are scalars, flat lists of scalars, or mappings that contain only such values (recursively) become bullets: mappings as nested bullets, lists in flow style (`[1, 2]`), empty mappings as `{}` (since `- key:` alone is `null`), and `null` as `null`.
3. Keys whose values are other mappings become sections at level n+1, if n < 6 and the key can be a heading.
4. Everything else goes into one YAML block. The writer never emits JSON or CSV blocks.

Within a section the writer emits bullets, then the table, then the YAML block, then subsections, separated by single blank lines. Numbers are written so they parse back to the same type (floats always contain `.`, `e`, `inf` or `nan`), and strings are quoted (double quotes, JSON escapes) only when section 9 requires it. In tables, `null` is an empty cell and the empty string is `""`; columns whose values are all numbers are right-aligned (`--:`). Table columns are padded to align only if the writer is asked to; by default cells are separated by `| ` and ` |`.

## 13. Guarantees

- `parse(write(x)) == x` for every value `x` whose root is a mapping and whose contents are JSON-compatible (mappings with string keys, lists, strings, ints, floats, bools, null). Mapping equality ignores key order; key order within each part of a section is preserved. (A float NaN reads back as NaN, but `nan != nan`, so a value containing NaN never compares equal.)
- `write(parse(text)) == text` for every text in canonical form.
- Comments are not part of the value and are not preserved by `parse` then `write`, just as YAML comments are not.

## 14. Open questions

- Whether to allow links to other files (e.g. a table loaded from `data.csv`) for datasets too large for a readable table. Deferred from v0.1 so that parsing stays a function of the text alone.
- Whether `table` should be the fixed key name, or configurable per file in front matter.
- Whether the writer should preserve comments (a round-trip mode that keeps the source text and edits only the values).
- Whether to allow block lists of scalars as bullets (`- a`, `- b`), at the cost of ambiguity with mappings.
