"""
Tests for markdownyaml: the spec example, scalars, blocks, errors and round trips.
"""

import math
import random
import pytest
import markdownyaml as mdy

example = """---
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
"""


def test_example():
    """ The spec's example parses to the spec's YAML, and the canonical form reads back unchanged """
    data = mdy.loads(example)
    assert data == {
        'name': 'althaus2014-ebola-west-africa',
        'version': 1,
        'title': 'Ebola in West Africa',
        'cases_guinea': {
            'observes': 'cum_cases',
            'time_unit': 'day',
            'likelihood': {'dist': 'negbin', 'k': 0.5},
            'table': {'t': [0, 7, 14], 'value': [49, 86, 103]},
        },
        'cluster_sizes': {
            'observes': 'cluster_size',
            'table': {'size': [1, 2], 'count': [32, 7]},
        },
    }
    for align in [False, True]:
        text = mdy.dumps(data, align=align)
        assert mdy.dumps(mdy.loads(text), align=align) == text


def test_scalars():
    """ Section 9: YAML 1.2 core resolution, quoting, and no inline Markdown """
    cells = ['1e-3', 'no', 'NA', '0012', '1:30', '0x1F', '0o17', '.inf', '-.inf', 'True', '~', '"0012"', "'it''s'", '**x**', '`x`', '#x', 'a: b', '-', '']
    rows = '\n'.join(f'| {c} |' for c in cells)
    data = mdy.loads(f'## s\n\n| v |\n|---|\n{rows}\n')
    assert data['s']['table']['v'] == [0.001, 'no', 'NA', 12, '1:30', 31, 15, math.inf, -math.inf, True, None, '0012', "it's", '**x**', '`x`', '#x', 'a: b', '-', None]

    # Bullet values: scalars, flow lists and mappings, and escaped pipes in cells
    data = mdy.loads('## s\n\n- a: [1, no, "x"]\n- b: {c: 1}\n- "d: e": f # g\n- h:\n\n| x |\n|---|\n| a\\|b |\n')
    assert data == {'s': {'a': [1, 'no', 'x'], 'b': {'c': 1}, 'd: e': 'f # g', 'h': None, 'table': {'x': ['a|b']}}}


def test_blocks():
    """ YAML, JSON and CSV blocks, comments, nesting, and front matter """
    text = '''---
a: [1, 2]
---

Intro prose. <!-- inline -->

> A quote
> - with a bullet that is ignored

<!--
a comment
-->

## s

Prose.

```yaml
y: |
  two
  lines
```

```python
ignored = True
```

---

```csv
name,n
"0012",0012
ab c,
"say ""hi""",null
```

### t

```json
{"j": [1, {"k": null}]}
```

#### u
'''
    data = mdy.loads(text)
    assert data == {
        'a': [1, 2],
        's': {
            'y': 'two\nlines\n',
            'table': {'name': ['0012', 'ab c', 'say "hi"'], 'n': [12, None, None]},
            't': {'j': [1, {'k': None}], 'u': {}},
        },
    }


@pytest.mark.parametrize('text, line', [
    ('---\na: 1\n', 1),                             # Unclosed front matter
    ('---\ntitle: x\n---\n# y\n', 4),               # Title twice
    ('## a\n\n#### b\n', 3),                        # Skipped level
    ('## a\n## a\n', 2),                            # Duplicate section
    ('## a\n\n- b: 1\n\n- c: 2\n', 5),              # Two bullet blocks
    ('## a\n\n- b: 1\n\n```yaml\nb: 2\n```\n', 5),  # Bullet key collides with YAML key
    ('## a\n\n* b: 1\n', 3),                        # Wrong list marker
    ('## a\n\n- b\n', 3),                           # Bullet without a colon
    ('## a\n\n- b:\n    - c: 1\n', 4),              # Nested by 4 spaces
    ('## a\n\n- b: 1\n  more\n', 4),                # Multi-line bullet
    ('## a\n\n| x | y |\n|---|---|\n| 1 |\n', 5),   # Wrong cell count
    ('## a\n\n| x |\n|---|\n| [1] |\n', 5),         # List in a cell
    ('## a\n\n| x |\n|---|\n| "a" b |\n', 5),       # Text after a quoted cell
    ('- a: 1\n', 1),                                # Root bullets
    ('## a\n\ntext\n===\n', 4),                     # Setext heading
    ('## a\n\ntext\n- b: 1\n', 4),                  # Bullet right after a paragraph
    ('## a\n\n    code\n', 3),                      # Indented code
    ('## a\n\n<div>\n', 3),                         # Raw HTML
    ('## a #\n', 1),                                # Closing hashes
    ('## a\n\n```yaml\n- 1\n```\n', 3),             # YAML block that isn't a mapping
    ('## a\n\n```yaml\nb: 1\nb: 2\n```\n', 5),      # Duplicate YAML key
    ('## a\n\n```json\n{"b": 1, "b": 2}\n```\n', 4),
    ('## a\n\n```csv\nx\n1\n\n2\n```\n', 6),       # Blank line in CSV
    ('## a\n\n```\nunclosed\n', 3),
    ('## a\n\n```csv\nx\n1\n\n```\n', 6),         # Blank line at the end of a CSV block
    ('## a\n\n- b: x\x01y\n', 3),                   # Raw control character
    ('## a\n\n```YAML\nb: 1\n```\n', 3),            # Data fence in the wrong case
    ('## a\n\n```yaml title\nb: 1\n```\n', 3),      # Data fence with extra words
    ('## a\n\nx | y\n--|--\n1 | 2\n', 4),           # Table without leading pipes
    ('## a\n\n- b: 1e999\n', 3),                     # Float overflow
    ('## a\n\n```json\n{"b": 1e999}\n```\n', 4),
    ('## a\n\n- b: "\\ud800"\n', 3),                # Lone surrogate
    ('## a\n\n```json\n{"b": "\\ud800"}\n```\n', 4),
    ('## a\n\n```yaml\nb: &x [1, 1, 1, 1, 1, 1, 1, 1, 1, 1]\nc: &y [*x, *x, *x, *x, *x, *x, *x, *x, *x, *x]\nd: &z [*y, *y, *y, *y, *y, *y, *y, *y, *y, *y]\ne: [*z, *z, *z, *z, *z, *z, *z, *z, *z, *z]\n```\n', 4),  # Aliases that expand too far
])
def test_errors(text, line):
    """ Invalid text raises a ParseError naming the line """
    with pytest.raises(mdy.ParseError) as e:
        mdy.loads(text)
    assert e.value.line == line, str(e.value)


def test_write():
    """ Writer choices: what becomes front matter, bullets, tables, YAML blocks and sections """
    data = {
        'title': 'T',
        'n': 1,
        'odd key ': {'x': 1},  # Can't be a heading, so front matter
        's': {
            'empty': {},
            'none': None,
            'strs': ['a b', 'no', '1', 'x, y'],
            'quoted': '0012',
            'table': {'name': ['a|b', None, ''], 'v': [1, 2.5, None]},
            'deep': {'records': [{'a': 1}]},
            'multi': 'one\ntwo',
        },
    }
    text = mdy.dumps(data)
    assert text == '''---
n: 1
'odd key ':
  x: 1
---

# T

## s

- empty: {}
- none: null
- strs: [a b, no, "1", "x, y"]
- quoted: "0012"
- multi: "one\\ntwo"

| name | v |
|---|--:|
| a\\|b | 1 |
|  | 2.5 |
| "" |  |

### deep

```yaml
records:
- a: 1
```
'''
    assert mdy.loads(text) == data

    # Nesting deeper than 6 levels goes into a YAML block
    deep = {'x': 1}
    for k in range(7):
        deep = {f'l{k}': deep, 'list': [[1]]}
    assert mdy.loads(mdy.dumps(deep)) == deep

    with pytest.raises(TypeError):
        mdy.dumps({'a': (1, 2)})
    with pytest.raises(TypeError):
        mdy.dumps({1: 'a'})


def test_text_details():
    """ Byte order marks, line endings, whitespace, surrogate pairs and aliases """
    assert mdy.loads('\ufeff---\na: 1\n---\n') == {'a': 1}
    assert mdy.loads('---\ra: 1\r---\r\r## s\r\r- b: 2\r') == {'a': 1, 's': {'b': 2}}
    assert mdy.loads('## s\n\n- a\u00a0: \u00a0x\n') == {'s': {'a\u00a0': '\u00a0x'}}  # Only spaces and tabs are trimmed
    assert mdy.loads('## s\n\n- a: "\\ud83d\\ude00"\n') == {'s': {'a': '\U0001f600'}}
    assert mdy.loads('## s\n\n```python\nb: 1\n```\n') == {'s': {}}
    data = mdy.loads('## s\n\n```yaml\na: &x [1]\nb: *x\n```\n')
    data['s']['a'].append(2)
    assert data['s']['b'] == [1]  # An alias is a copy


def test_roundtrip():
    """ parse(write(x)) == x and write is idempotent, for random awkward values """
    atoms = ['a', 'b c', ' ', ':', ': ', '#', ' #', '|', '\\', '"', "'", '- ', '[', '{', '*', '`', '\n', '\t', 'null', 'no', '0012', '1e3', '1:30', '---', '```', '<!--', 'table', 'title', '', '\r', '\x85', '\x7f', '\u2028', '\u00a0', '1e999']
    rng = random.Random(1)

    def string():
        return ''.join(rng.choice(atoms) for _ in range(rng.randint(0, 3)))

    def scalar():
        return rng.choice([string(), string(), rng.randint(-99, 99), rng.choice([0.5, -1e-5, 1e16, math.inf]), rng.choice([True, False]), None])

    def value(depth):
        r = rng.random()
        if depth > 7 or r < 0.4:
            return scalar()
        if r < 0.55:
            return [value(depth + 1) for _ in range(rng.randint(0, 3))]
        if r < 0.65:
            n = rng.randint(0, 3)
            return {'table': {string() or 'x': [scalar() for _ in range(n)] for _ in range(rng.randint(1, 3))}}
        return {string(): value(depth + 1) for _ in range(rng.randint(0, 4))}

    for _ in range(500):
        data = {string(): value(0) for _ in range(rng.randint(0, 5))}
        text = mdy.dumps(data, align=rng.random() < 0.5)
        assert mdy.loads(text) == data, text
        assert mdy.dumps(mdy.loads(text)) == mdy.dumps(data)


def test_files(tmp_path):
    """ load and dump work with filenames and file objects, and accept CRLF """
    path = tmp_path / 'data.md'
    mdy.dump({'s': {'a': 1}}, path)
    assert mdy.load(path) == {'s': {'a': 1}}
    path.write_bytes(b'## s\r\n\r\n- a: 1\r\n')
    with open(path, encoding='utf-8', newline='') as f:
        assert mdy.load(f) == {'s': {'a': 1}}
