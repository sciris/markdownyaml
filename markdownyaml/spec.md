# Markdown YAML: specification

Version 0.1 (draft, 2026-12-20)

Markdown YAML is a way of writing structured data as an ordinary Markdown file. The file reads well as plain text, renders well on GitHub, and maps 1:1 onto a YAML 1.2 document (equivalently, onto JSON-compatible data: mappings, lists and scalars). Tables hold the bulk data; headings, bullets and front matter hold the structure and metadata; YAML, JSON and CSV blocks hold whatever is clearest in those forms; prose is allowed anywhere as comments.

The syntax is strict. A file is either valid, and parses to exactly one value, or it is invalid and the parser raises an error naming the line. Nothing is guessed.

## Contents

1. Introduction
2. Conventions
3. Data model
4. Text
5. Document structure
6. Front matter
7. Headings
8. Bullets
9. Tables
10. Scalars
11. Data blocks
12. Comments
13. Errors
14. Writing (canonical form)
15. Guarantees
16. Conformance
17. Security considerations
18. File names and media type

Appendices: A. Grammar summary; B. What renders differently from the value; C. Differences from YAML and CommonMark; D. Open questions.

## 1. Introduction

### 1.1 Goals

In order of priority:

1. **Readable.** A person reading the raw text, or the rendered page on GitHub, sees the data and its structure without knowing this spec.
2. **Exact.** Every valid file means exactly one value, and every JSON-compatible value with a mapping at the root can be written as a file.
3. **Strict.** Anything that Markdown would render differently from how this spec reads it is an error, not a guess.
4. **Simple to implement.** A parser is a line-based block scanner plus an existing YAML, JSON and CSV library.

### 1.2 Non-goals

- Representing arbitrary Markdown documents. Most Markdown is not valid Markdown YAML.
- Preserving comments or layout through a read and a write (see section 15).
- YAML features beyond JSON-compatible data: custom tags, non-string keys, timestamps, sets, and anchors as graph structure.

### 1.3 Relation to other specifications

A Markdown YAML file is a CommonMark 0.31.2 document that uses the GitHub Flavored Markdown (GFM) table extension and YAML front matter. This spec allows only a subset of that syntax, and gives each allowed construct a meaning as data. Scalars follow the YAML 1.2.2 core schema, and the parts of a file written in YAML (front matter, YAML blocks and flow values) are YAML 1.2.2.

### 1.4 Example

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

## 2. Conventions

### 2.1 Requirement words

"Must" and "must not" state requirements on files, parsers and writers. "Should" states a recommendation. "May" states a permission. "Is an error" means a conforming parser must reject the file (section 13).

### 2.2 Characters and lines

- A **character** is a Unicode scalar value.
- A **line ending** is a line feed (U+000A), a carriage return (U+000D) followed by a line feed, or a carriage return not followed by a line feed.
- A **line** is a sequence of zero or more characters other than line feed and carriage return, followed by a line ending or by the end of the file. A file that ends with a line ending does not have an extra empty line after it. Lines are numbered from 1.
- A **space** is U+0020 and a **tab** is U+0009. **Whitespace** in this spec means only spaces and tabs.
- A **blank line** contains only whitespace, or nothing.
- To **trim** text is to remove whitespace (spaces and tabs only) from both ends.
- A line **starts with** a string if its first characters are that string, with no indentation before it. The **indentation** of a line is the number of spaces at its start.

These match CommonMark's definitions (CommonMark section 2.1), except that this spec's whitespace never includes other Unicode space characters.

### 2.3 Notation

Patterns are regular expressions in the common syntax shared by Python, JavaScript and PCRE, and always match a whole line (or a whole cell, or a whole scalar) unless the text says "starts with". Examples in this spec are informative; the rules are normative.

### 2.4 References

Normative:

- YAML Ain't Markup Language, version 1.2.2 (2021-10-01): https://yaml.org/spec/1.2.2/
- CommonMark Spec, version 0.31.2: https://spec.commonmark.org/0.31.2/
- GitHub Flavored Markdown Spec, tables extension: https://github.github.com/gfm/#tables-extension-
- RFC 8259, The JavaScript Object Notation (JSON) Data Interchange Format: https://www.rfc-editor.org/rfc/rfc8259
- RFC 3629, UTF-8: https://www.rfc-editor.org/rfc/rfc3629
- IEEE 754-2019, binary64 floating point.

Informative:

- RFC 4180, Common Format and MIME Type for CSV Files: https://www.rfc-editor.org/rfc/rfc4180
- RFC 7763, The text/markdown Media Type: https://www.rfc-editor.org/rfc/rfc7763

## 3. Data model

The value of a file is a **mapping**. Values are built from:

| kind | description |
|---|---|
| mapping | an ordered collection of key-value pairs, with unique string keys |
| list | an ordered sequence of values |
| string | a sequence of characters |
| int | an integer of any size |
| float | an IEEE 754 binary64 number, including infinities and NaN |
| bool | `true` or `false` |
| null | the absence of a value |

This is the JSON data model (RFC 8259), with ints and floats kept apart, and with infinities and NaN allowed. It is also the data of a YAML 1.2 document under the core schema whose mapping keys are all strings.

- Two values are **equal** if they are of the same kind and: for mappings, have the same keys with equal values, in any order; for lists, have equal items in the same order; for scalars, are the same value. An int is never equal to a float. Following IEEE 754, NaN is not equal to itself.
- Key order is information that parsers keep (section 13) and writers use (section 14), but it is not part of equality.
- A parser must represent every int exactly. A parser that cannot must reject the file with an error, not round.

## 4. Text

- A file is UTF-8 (RFC 3629). Invalid UTF-8 is an error.
- A byte order mark (U+FEFF) at the very start of the file is ignored. Anywhere else it is an ordinary character.
- All three line endings (section 2.2) are accepted and mean the same thing. Within data block contents and quoted CSV fields, every line ending is read as a line feed.
- The file must not contain the control characters U+0000 to U+0008, U+000B, U+000C, U+000E to U+001F, or U+007F. (Tab, line feed and carriage return are allowed.) To put a control character in a string, use an escape in a double-quoted scalar.
- Tabs are not indentation: a block whose first line starts with a tab is an error (section 5.2), and bullets are indented with spaces only (section 8). (CommonMark expands tabs to tab stops; disallowing them as indentation removes that ambiguity.)
- The conventional extension is `.md` (section 18).

## 5. Document structure

### 5.1 Parts of a file

A file consists of, in order:

1. Optional front matter (section 6).
2. The root body: comments (section 12) and at most one level-1 heading, the title (section 7.2). No bullets, tables or data blocks may appear at the root; root keys go in front matter.
3. Zero or more sections (section 7.3), each with its own body.

An empty file, or one with only comments, has the value `{}`.

### 5.2 Blocks

After the front matter, the file is a sequence of **blocks** separated by blank lines. The first line of a block decides its kind, by the first matching rule:

| # | first line | block |
|---|---|---|
| 1 | starts with a space or a tab | error (indented code blocks and indented blocks are not allowed) |
| 2 | matches `#+([ \t].*)?` | heading (section 7) |
| 3 | starts with three or more backticks, or three or more tildes, and is not a backtick fence whose info string contains a backtick | fenced code block (section 11.1) |
| 4 | matches `([-*_])[ \t]*(\1[ \t]*){2,}` | thematic break (comment) |
| 5 | starts with `- ` | bullet block (section 8) |
| 6 | starts with `*`, `+`, `-`, or 1 to 9 digits then `.` or `)`, followed by whitespace or the end of the line | error (other list styles) |
| 7 | starts with `\|` | table (section 9) |
| 8 | starts with `<!--` | HTML comment (comment) |
| 9 | starts with `<` then a letter, `/`, `!` or `?`, and does not start with an autolink | error (raw HTML) |
| 10 | starts with `>` | block quote (comment) |
| 11 | anything else | paragraph (comment) |

An **autolink** is `<`, a scheme (a letter, then 1 to 31 letters, digits, `+`, `.` or `-`), `:`, then any characters other than whitespace, `<` and `>`, then `>`, as in CommonMark section 6.5.

Rule 4 comes before rule 5, so `- - -` is a thematic break, not a bullet.

### 5.3 Where blocks end

- A **heading** is one line.
- A **fenced code block** ends at its closing fence (section 11.1).
- A **thematic break** is one line.
- An **HTML comment** ends at the first line that contains `-->` (after the opening `<!--` on the first line).
- A **bullet block** or **table** ends just before the next blank line or heading, or at the end of the file. Every line in between belongs to it and must be valid for it.
- A **paragraph** or **block quote** ends just before the next blank line or heading, or at the end of the file. The lines after its first line are **continuation lines**.

After a fenced code block, a thematic break or an HTML comment, the next line must be blank, a heading, or the end of the file.

A heading needs no blank line before or after it.

### 5.4 Continuation lines

In CommonMark some lines start a new block even straight after a paragraph line, while others continue the paragraph. To keep the two readings from differing, a continuation line of a paragraph or block quote is an error if, after removing up to three spaces of indentation, it:

- matches `(=+|-+)[ \t]*` (a setext heading underline);
- starts a heading, a fenced code block, or a thematic break (rules 2 to 4 of section 5.2);
- starts with `-`, `*` or `+` followed by whitespace and then a non-whitespace character, or with `1.` or `1)` followed by whitespace or the end of the line (list items that can interrupt a paragraph);
- starts with `>`, `|` or `<!--`, or is raw HTML (rule 9 of section 5.2).

In a block quote, continuation lines that start with `>` are exempt. A continuation line indented by four or more spaces is never an error (CommonMark reads it as paragraph text).

A continuation line made only of `|`, `-`, `:` and whitespace, with at least one `|` and at least one `-`, is also an error: GFM would read the paragraph as a table without leading pipes, which this spec does not allow.

### 5.5 Assembling the value

Each section's mapping (and the root mapping) gets its keys from several parts: front matter (root only), the title (root only), bullets, a table, a YAML or JSON block, and subsections. All of these share one set of keys, and a key given twice is an error, wherever the two come from. Within each part, keys keep the order they are written in; the parts are combined in the order they appear in the file.

## 6. Front matter

- If the first line of the file (after any byte order mark) is exactly `---`, the file has front matter. It runs to the next line that is exactly `---` (no trailing whitespace). If there is no such line, it is an error.
- The lines between the two markers are a YAML document under the profile of section 11.2.
- Its value must be a mapping, or empty (or only YAML comments), which means `{}`. Any other value is an error.
- Its keys become keys of the root mapping.
- The line after the closing `---` may be anything; no blank line is needed.
- A `---` line anywhere else in the file is a thematic break (or, after a paragraph line, an error).

YAML's other document markers have no meaning here: `...` does not close front matter.

## 7. Headings

### 7.1 Heading syntax

A heading is a line that starts with 1 to 6 `#` characters followed by whitespace or the end of the line (an ATX heading, CommonMark section 4.2). Unlike CommonMark:

- A heading must not be indented.
- A line of 7 or more `#` characters followed by whitespace or the end of the line is an error, not a paragraph. Use a YAML block for nesting deeper than six levels.
- The heading text is the rest of the line after the `#` characters, trimmed. It must not be empty.
- The heading text must not end with a closing sequence: a run of `#` characters that is the whole text or is preceded by whitespace (`## a ##`). CommonMark would drop it from the rendered heading. A `#` inside or attached to a word is fine (`## C#`).
- The text is taken literally. Backslash escapes, entity references and inline Markdown are not interpreted: `## *a*` is the key `*a*`.

A line such as `#5` is not a heading (there is no whitespace after the `#`), so it is a paragraph.

Setext headings (text underlined with `===` or `---`) are errors (section 5.4).

### 7.2 Title

- A level-1 heading sets the root key `title` to its text.
- There can be at most one level-1 heading, and it must come before every other heading.
- It is an error to give `title` in front matter and also as a heading.

### 7.3 Sections

- A heading of level 2 to 6 starts a section. Its text is a key in the parent mapping, and its value is a mapping.
- Level 2 sections are children of the root. A level n+1 section is a child of the nearest preceding level n section. A level n+1 heading with no level n heading above it in its branch (such as `##` followed directly by `####`, or a `###` before any `##`) is an error.
- A section ends at the next heading of the same or a higher level (a smaller number of `#`), or at the end of the file. Its subsections are part of it.
- A section's body is the blocks between its heading and its first subsection (or its end). The body may contain, in any order:
  - at most one bullet block (section 8);
  - at most one table, written as a pipe table (section 9) or a CSV block (section 11.5);
  - at most one YAML or JSON block (sections 11.3 and 11.4);
  - any number of comments (section 12).
- A section with an empty body and no subsections has the value `{}`.

## 8. Bullets

A bullet block is a run of lines that each match `( *)- (.*)`: some indentation, then `- `, then the **content**. Each line is a **bullet**, and each bullet sets one key of a mapping.

### 8.1 Nesting

- The bullets at indentation 0 set keys of the section's mapping.
- A bullet whose value is empty (8.2) may be followed by bullets indented by exactly 2 more spaces. These set the keys of a nested mapping, which is the bullet's value. Nesting may repeat.
- A bullet's indentation must be 0, or 2 more than the empty-valued bullet just above it, or equal to that of an enclosing level. Any other indentation is an error, as is a line in a bullet block that is not a bullet (so bullet values cannot span lines).

### 8.2 Keys and values

The content is split into a key and an optional value:

- **Quoted key.** If the content starts with `"`, it starts with a JSON string (RFC 8259 section 7), which is the key. After it comes either `:` and optional whitespace to the end of the line (no value), or `: ` and the value. Anything else is an error.
- **Plain key.** Otherwise, if the content contains `: `, the key is the text before the first `: `, and the value is the text after it. If it does not, the content (with trailing whitespace removed) must end with `:`, and the key is the text before that final `:`, with no value. Anything else (such as `- a:1` or `- note`) is an error.
- A plain key is trimmed and must not be empty. It may contain any other characters, including `:` (`- http://x: 1` has the key `http://x`). A key that is empty, starts with `"`, contains `: `, or starts or ends with whitespace must be written quoted.

The value text is trimmed. Then:

| value text | value |
|---|---|
| absent or empty, with indented bullets below | the nested mapping (8.1) |
| absent or empty, with no indented bullets below | null |
| starts with `[` or `{` | a YAML flow sequence or flow mapping, under the profile of section 11.2; it must take up the whole value text (so a trailing `# comment` is an error) |
| anything else | a scalar (section 10) |

Inside `[...]` and `{...}`, YAML flow syntax applies, so strings such as `a, b` must be quoted there. Outside them, `#` does not start a comment: `- color: #f00` is the string `#f00`.

## 9. Tables

A table is a GFM pipe table (GFM tables extension) under stricter rules. It sets the key `table` of its section to a mapping from each column name to the list of that column's values.

### 9.1 Rows and cells

- Every line of the table is a **row**. With trailing whitespace removed, a row must start with `|` and end with an unescaped `|`.
- A row is split into cells at each unescaped `|`. The two-character sequence `\|` is a literal `|` in the cell; every other backslash is a literal backslash. This applies inside code spans too, as in GFM.
- Each cell's text is trimmed.

### 9.2 Header, delimiter and data rows

- The first row is the **header**. Each header cell's text is a column name, taken literally (it is not a scalar: `| 1 |` is the name `"1"`, and `| "a" |` is the name `"a"` with its quotes). Names must be non-empty and unique.
- The second row is the **delimiter row**. It must have as many cells as the header, and each must match `:?-+:?`. The colons give the rendered alignment and do not affect the value.
- Every later row is a **data row**, and must have exactly as many cells as the header. (GFM pads short rows and drops extra cells; this spec does not.)
- Each data cell is a scalar (section 10), except that an empty cell is null and a cell starting with `[` or `{` is an error (quote it to make it a string).
- A table with a header, a delimiter row and no data rows gives an empty list for each column. A table with fewer than two rows is an error.

## 10. Scalars

Bullet values, table cells and unquoted CSV fields hold scalars. Their grammar is this section alone: a scalar is a double-quoted string, a single-quoted string, or plain text.

### 10.1 Plain scalars

Plain text is resolved by the YAML 1.2.2 core schema (YAML section 10.3.2), matched against the whole trimmed text:

| type | pattern |
|---|---|
| null | `null\|Null\|NULL\|~`, or empty (only in a table cell, an unquoted CSV field, or after `- key:`) |
| bool | `true\|True\|TRUE\|false\|False\|FALSE` |
| int | `[-+]?[0-9]+` (decimal), `0o[0-7]+` (octal), `0x[0-9a-fA-F]+` (hexadecimal) |
| float | `[-+]?(\.[0-9]+\|[0-9]+(\.[0-9]*)?)([eE][-+]?[0-9]+)?`, `[-+]?(\.inf\|\.Inf\|\.INF)`, `\.nan\|\.NaN\|\.NAN` |
| string | anything else: the text itself |

So `1e-3` is a float, `1.` is the float 1.0, `0012` is the int 12, `-0x1` is a string, and `no`, `yes`, `NA`, `1:30` and `2020-01-01` are strings. (YAML 1.1 parsers, such as PyYAML's default loader, differ on several of these; a conforming parser must not.)

YAML's restrictions on plain scalars (no leading `*`, `&`, `!`, `#`, `` ` ``, `- `, and no `: ` or ` #` inside) do not apply here. They apply only in front matter, YAML blocks and flow values, which are YAML.

### 10.2 Numbers

- An int is the exact integer the text denotes, of any size.
- A float is the binary64 value nearest to the decimal the text denotes, with ties to even. A finite decimal too large to round to a finite binary64 (such as `1e999`) is an error; write `.inf` for infinity. `-0.0` is negative zero.

### 10.3 Quoted scalars

- A **double-quoted** scalar is a JSON string (RFC 8259 section 7), except that a raw tab is allowed, as in YAML: `"`, then characters other than `"`, `\` and control characters (other than tab), or the escapes `\" \\ \/ \b \f \n \r \t \uXXXX`, then `"`. A pair of `\uXXXX` escapes may encode a surrogate pair. An escape for a lone surrogate is an error. These escapes are a subset of YAML's double-quoted escapes, and mean the same in both. YAML-only escapes (such as `\x41` or `\e`) are errors.
- A **single-quoted** scalar is `'`, then characters, with `''` for a literal `'`, then `'`, as in YAML. It has no other escapes.
- A quoted scalar is always a string, and must take up the whole trimmed text: `"a" b` is an error.
- Quote a string that would otherwise resolve to another type (`"true"`, `"0012"`, `"null"`), that starts with a quote, `[` or `{`, that starts or ends with whitespace, or that contains a character that cannot appear raw (section 4).

### 10.4 Inline Markdown

Inline Markdown is not interpreted. `**x**` is the string `**x**`, `` `x` `` is the string `` `x` ``, `&amp;` is the string `&amp;`, and `\*` is the string `\*`. (See Appendix B for how these render.)

## 11. Data blocks

### 11.1 Fenced code blocks

This spec allows a subset of CommonMark fenced code blocks (CommonMark section 4.5):

- The **opening fence** is a line that starts with 3 or more backticks or 3 or more tildes (with no indentation). The rest of the line, trimmed, is the **info string**. After a backtick fence, the info string must not contain a backtick, or the line is not a fence (it is a paragraph).
- The **closing fence** is the first later line that, after up to 3 spaces of indentation, consists of at least as many of the same character as the opening fence, followed only by optional whitespace.
- The **content** is the lines between the fences, unchanged. A fence that is never closed is an error. (CommonMark would run it to the end of the file.)
- To put a fence inside a code block, make the outer fence longer: a block opened with ```` ```` ```` can contain lines of ```` ``` ````.

The info string decides what the block is:

| info string | block |
|---|---|
| exactly `yaml` | YAML block (11.3) |
| exactly `json` | JSON block (11.4) |
| exactly `csv` | CSV block (11.5) |
| first word is `yaml`, `json` or `csv` in any letter case, but the string is not exactly one of them (`YAML`, `yaml title`, `csv {.x}`) | error |
| anything else, including empty | comment (section 12) |

The error case catches data that would otherwise be silently dropped as a comment.

### 11.2 The YAML profile

Front matter, YAML blocks and flow values in bullets are YAML 1.2.2, restricted as follows:

- The text is a single YAML document. A second document is an error.
- Plain scalars are resolved by the core schema (section 10.1), with the float rule of section 10.2.
- Every mapping key must be a string. A key that resolves to another type (`1: a`, `~: a`, `true: a`) or is a collection (`? [1]`) is an error; quote it to make a string key.
- A duplicate key in any mapping is an error.
- Explicit tags may be `!!str`, `!!int`, `!!float`, `!!bool`, `!!null`, `!!seq` and `!!map`. `!!int`, `!!float`, `!!bool` and `!!null` apply the matching rule of section 10.1 to the scalar's text, and the text must match it (`!!float 1` is 1.0; `!!int x` is an error). Any other tag (`!!binary`, `!!timestamp`, `!!set`, `!local`) is an error.
- Anchors and aliases are allowed. An alias stands for a copy of the anchored value; the result is a tree, not a graph.
- The merge key `<<` has no special meaning: it is an ordinary string key.

### 11.3 YAML blocks

A YAML block's content is a YAML document under the profile of 11.2, whose value must be a mapping. Its keys are added to the section's mapping. An empty YAML block is an error.

### 11.4 JSON blocks

A JSON block's content must be a JSON text (RFC 8259) whose value is an object. Its keys are added to the section's mapping.

- Duplicate names in any object are errors.
- `NaN`, `Infinity` and `-Infinity` are errors (they are not JSON).
- A number with no fraction and no exponent is an int; any other number is a float, under section 10.2 (so `1e999` is an error).

A section has at most one YAML or JSON block in total.

### 11.5 CSV blocks

A CSV block is an alternative to a pipe table, for data that is clearer or easier to paste as CSV. It sets the key `table` exactly as a pipe table does, and a section must not have both.

The content is a sequence of **records** separated by line endings; a final line ending is optional. Each record is a sequence of **fields** separated by commas:

- A **quoted field** is optional whitespace, `"`, any characters (including commas and line endings) with `""` for a literal `"`, `"`, then optional whitespace. Its value is always a string.
- An **unquoted field** is any characters other than commas and line endings. It must not contain `"`. Its text is trimmed and read as a table cell (section 9.2), so an empty field is null.

The first record is the header: the column names are the fields' texts (a quoted field's text as written, an unquoted field's text trimmed), and must be non-empty and unique. Every later record must have as many fields as the header. A blank line inside the content is an error (write `null`, or leave fields empty between commas). An empty CSV block is an error.

Compared with RFC 4180, this format trims unquoted fields, gives unquoted fields types, accepts any line ending, and always has a header. The separator is always a comma.

## 12. Comments

These blocks are comments. They are allowed in the root body and in any section body, and do not affect the value:

- Paragraphs, including link reference definitions (which CommonMark does not render).
- Block quotes.
- HTML comments (`<!-- ... -->`).
- Fenced code blocks whose info string is not a data block (section 11.1).
- Thematic breaks (`---`, `***`, `___`) outside front matter.

Everything else that CommonMark allows at the block level is an error: other list styles, indented code blocks, setext headings, and HTML blocks other than comments (sections 5.2 and 5.4).

## 13. Errors

- A parser must reject every file that this spec says is an error, and must not return a partial value for it.
- A parser should report the number of the line where it found the error. For a construct that is never closed (front matter, a fence, an HTML comment, a quoted CSV field), that is the line where it opened. For errors inside YAML, JSON and CSV, it is the line within the file, not within the block.
- A parser should say how to fix the error, when there is an obvious fix.
- A parser must not turn an error into a warning, or repair the file.

## 14. Writing (canonical form)

A conforming writer turns a value into **canonical** Markdown YAML text. Its input is a mapping of JSON-compatible data (section 3); any other input is an error.

### 14.1 The root

1. Keys whose values are not mappings go in front matter, in their order. If `title` is a string that can be a heading, it becomes the level-1 heading instead.
2. Each key whose value is a mapping becomes a level-2 section, in order, if the key can be a heading; otherwise it goes in front matter.

A string **can be a heading** if it is non-empty, does not start or end with whitespace, contains no control characters (U+0000 to U+001F, U+007F), and does not end with a closing `#` sequence (section 7.1).

The text is: the front matter (if any keys go there), the title heading (if any), then the sections, separated by single blank lines, ending with one line feed. All line endings are line feeds. An empty mapping is written as empty text.

### 14.2 Sections

For the mapping of a section at level n, each key goes to the first of these that applies:

1. The key `table`, if its value is a **writable table**: a non-empty mapping whose names are non-empty, do not start or end with whitespace, and contain no control characters, and whose values are lists of scalars, all of the same length. It becomes a pipe table.
2. A key whose value is a scalar, a list of scalars, or a mapping whose values all meet this rule (recursively) becomes a bullet.
3. A key whose value is a mapping becomes a level n+1 section, if n < 6 and the key can be a heading.
4. Any other key goes into the section's YAML block.

The section is written as its heading line, then its bullets (as one bullet block), then its table, then its YAML block, then its subsections, separated by single blank lines. The writer never writes JSON or CSV blocks, comments, or thematic breaks.

### 14.3 Bullets

- A bullet is `- `, the key, `:`, then ` ` and the value, at 2 spaces of indentation per level of nesting.
- A key is written quoted (as a JSON string) if it is empty, starts with `"`, contains `: `, starts or ends with whitespace, or contains a control character. Otherwise it is written as is.
- A non-empty mapping is written as `- key:` followed by its bullets, nested. An empty mapping is `- key: {}` (since `- key:` alone is null).
- A list is written as a YAML flow sequence: `[`, the items separated by `, `, `]`. A string item is written plain if it matches `[A-Za-z_][A-Za-z0-9_ .-]*`, does not end with a space, and resolves to a string; otherwise as a JSON string, with U+007F to U+009F escaped as `\uXXXX`. Other items are written as scalars (14.5), with null as `null`.
- Any other value is a scalar (14.5), with null as `null`.

### 14.4 Tables

- The header row is `| ` + the names joined by ` | ` + ` |`, with `|` in a name written `\|`.
- A column is **numeric** if it has at least one non-null value and all its non-null values are ints or floats. The delimiter cell is `--:` for a numeric column and `---` otherwise; the delimiter row is `|` + the cells joined by `|` + `|`.
- Each data row is written like the header, with each value written as a scalar (14.5), null as an empty cell, and `|` written `\|`.
- With alignment requested (off by default), each column is padded with spaces to the width of its widest cell (at least 3): numeric columns right-aligned, others left-aligned. The delimiter cells are then `-` repeated (width + 1) then `:` for numeric columns, and `-` repeated (width + 2) for others.

### 14.5 Scalars

- null is `null` in bullets and empty in table cells; `true` and `false` are written so.
- An int is written in decimal, with a leading `-` if negative.
- A finite float is written with the fewest significant digits that read back as the same float. If its decimal exponent e (as in d.ddd × 10^e) satisfies -4 ≤ e < 16, it is written in positional notation with at least one digit after the point (`1.0`, `0.0001`, `-2.5`); otherwise as the digits with a point after the first if there are several, `e`, a sign, and at least two exponent digits (`1e-05`, `1.5e+20`). This is the format of Python's `repr` and always contains `.` or `e`, so it reads back as a float. Infinities and NaN are `.inf`, `-.inf` and `.nan`.
- A string is written plain unless it is empty, starts or ends with whitespace, contains a control character, starts with `"`, `'`, `[` or `{`, or would resolve to a non-string (section 10.1). Then it is written as a JSON string, with U+007F written `\u007f` and any non-ASCII characters written raw.

### 14.6 Front matter and YAML blocks

Front matter is `---`, a line feed, the YAML text, then `---`. A YAML block is a fence of backticks, `yaml`, a line feed, the YAML text, then the same fence. The fence is three backticks, or one more than the longest run of backticks that starts a line of the YAML text after up to 3 spaces of indentation, so that no line can close it.

The YAML text is block style with no flow collections, 2-space indentation for nested mappings, sequence items at the same indentation as their parent key, multi-line strings in literal style (`|`) unless they contain a carriage return, U+0085, U+2028 or U+2029 (which YAML 1.1 readers take as line breaks; such strings are double-quoted with escapes), no anchors or aliases, non-ASCII characters raw, no line wrapping, and quoting such that it reads back to the same value under section 11.2. Beyond these rules, the exact YAML text is up to the writer's YAML emitter.

## 15. Guarantees

- **Round trip of values.** `parse(write(x))` equals `x` for every mapping `x` of JSON-compatible data. Key order is kept within each part of each section (section 5.5); keys that the writer moves to another part (such as from before a section to the front matter) change position. A value containing NaN never compares equal (section 3), but each NaN reads back as NaN.
- **Round trip of text.** `write(parse(text)) == text` for every text that the same writer produced. Because section 14.6 leaves some YAML formatting to the writer, two conforming writers may produce different canonical text for a value that has front matter or a YAML block; for values that have neither, their output is identical.
- **Comments are not data.** Comments and non-canonical layout are not part of the value, and are lost when a file is read and written again, as with YAML comments.

## 16. Conformance

- A **conforming parser** accepts exactly the valid files, returns the value this spec gives each one (keeping key order as in section 5.5), and rejects every invalid file (section 13).
- A **conforming writer** accepts every mapping of JSON-compatible data, and writes the canonical text of section 14.
- A conforming parser may limit the size of its input, its nesting depth, and the size of the values aliases expand to (section 17), as long as it reports each limit as an error.
- The reference implementation is the Python package `markdownyaml`.

## 17. Security considerations

- Parsing constructs only the data of section 3. A parser must not construct objects of other types from tags, as some YAML loaders do.
- Aliases can make a small file expand to a large value ("billion laughs"). A parser should limit the total size of expanded values.
- A Markdown YAML file is also a Markdown file, and a Markdown renderer may show things the parser does not read (such as images in comments, or links). Data comes only from the parts this spec defines.

## 18. File names and media type

This section is informative.

- Files use the `.md` extension, so that editors and GitHub render them as Markdown. There is no marker inside a file that says it is Markdown YAML; the application decides which files to read this way.
- The media type is `text/markdown` (RFC 7763) with `charset=UTF-8`. This spec does not register a variant.

## Appendix A. Grammar summary

This appendix is informative: it summarizes the rules above in an EBNF-like notation. Where it and the text disagree, the text governs. `EOL` is a line ending, `WS` is a space or tab, and `/re/` is a regular expression matching within one line.

```
file          = [ BOM ] [ front-matter ] body
front-matter  = "---" EOL yaml-lines "---" EOL
body          = { blank-line | block }
block         = heading | fenced-block | thematic-break | bullet-block
              | table | html-comment | block-quote | paragraph

heading       = /#{1,6}/ WS text EOL
bullet-block  = bullet { bullet }
bullet        = { "  " } "- " ( quoted-key ":" [ " " value ] | plain-key ":" [ " " value ] ) EOL
value         = scalar | flow-sequence | flow-mapping
table         = row delimiter-row { row }
row           = "|" cell { "|" cell } "|" EOL
delimiter-row = "|" /[ \t]*:?-+:?[ \t]*/ { "|" /[ \t]*:?-+:?[ \t]*/ } "|" EOL
fenced-block  = fence info-string EOL { content-line } closing-fence EOL
scalar        = double-quoted | single-quoted | plain
```

The rules that this grammar cannot show (the block classification order of 5.2, block endings of 5.3, continuation lines of 5.4, the nesting of headings, and key uniqueness) are in the text.

## Appendix B. What renders differently from the value

This appendix is informative. A rendered file shows the data's structure, but the rendered text of some values differs from the value, because the parser reads text literally and a renderer interprets inline Markdown:

| written | rendered as | value |
|---|---|---|
| `## a\#` | a# | key `a\#` |
| `## *a*` | *a* in italics | key `*a*` |
| `- x: **b**` | **b** in bold | `**b**` |
| `- x: &amp;` | & | `&amp;` |
| `- x: "true"` | "true" with quotes | the string `true` |
| `\| a\|b \|` | a\|b | `a\|b` (the `\|` escape is read by both) |
| front matter | a table on GitHub; on some renderers, a thematic break and text | YAML |

Authors who want the rendered page to match the data exactly should avoid Markdown punctuation and entity references in keys and string values, or put such values in a YAML or JSON block.

## Appendix C. Differences from YAML and CommonMark

This appendix is informative.

From YAML 1.2.2:

- Bullet values and table cells are not YAML plain scalars: they may contain `: `, ` #`, and leading `*`, `&`, `!`, `` ` `` (section 10.1).
- Double-quoted scalars in bullets and cells use only JSON escapes (section 10.3).
- Only string keys, only core schema types, and only the tags of section 11.2.
- Block sequences cannot be written as bullets; use a flow sequence, a table or a YAML block.

From CommonMark 0.31.2 and GFM:

- No indentation at the start of a block (so no indented code blocks), no tabs as indentation.
- Only `-` bullets, and each bullet is `key: value`.
- No setext headings, no headings beyond level 6, no closing `#` sequences.
- No HTML blocks other than comments.
- A blank line is needed in places where CommonMark would start a new block anyway (section 5.4).
- Fences must be closed and not indented.
- Table rows need leading and trailing pipes and exactly as many cells as the header.

## Appendix D. Open questions

- Whether to allow links to other files (for example, a table loaded from `data.csv`) for datasets too large for a readable table. Deferred so that parsing stays a function of the text alone.
- Whether `table` should be the fixed key name, or configurable per file in front matter.
- Whether the writer should preserve comments (a round-trip mode that keeps the source text and edits only the values).
- Whether to allow block lists of scalars as bullets (`- a`, `- b`), at the cost of ambiguity with mappings.
- Whether section 14.6 should fix the YAML text exactly, so that all writers agree on canonical text.
- Whether to add a marker (such as a front matter key) that identifies a file as Markdown YAML, and a media type variant.
