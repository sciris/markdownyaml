"""
Read and write MarkdownYAML: structured data written as an ordinary Markdown file.

The format is defined in spec.md, which is installed with this package. The API mirrors the json module.

Examples:
```python
import markdownyaml as mdy

text = mdy.dumps({'name': 'demo', 'cases': {'unit': 'day', 'table': {'t': [0, 7], 'value': [49, 86]}}})
print(text)
# ---
# name: demo
# ---
#
# ## cases
#
# - unit: day
#
# | t | value |
# |--:|--:|
# | 0 | 49 |
# | 7 | 86 |
data = mdy.loads(text)
```
"""

import os
import re
import json
import math
import yaml
from yaml.nodes import ScalarNode, SequenceNode, MappingNode

__all__ = ['loads', 'dumps', 'load', 'dump', 'ParseError']


class ParseError(ValueError):
    """
    Raised when text is not valid MarkdownYAML.

    Attributes:
        message (str): what is wrong, and usually how to fix it
        line (int/None): the 1-based line number in the file where the problem was found

    Examples:
    ```python
    try:
        mdy.loads('## a\n\n* b: 1\n')
    except mdy.ParseError as e:
        print(e.line, e.message)  # 3 only '- key: value' bullets are allowed; other list styles are errors
    ```
    """
    def __init__(self, message, line=None):
        self.message = message
        self.line = line
        prefix = f'line {line}: ' if line is not None else ''
        super().__init__(prefix + message)


#%% Scalars (spec section 10: the YAML 1.2 core schema)

NULL_RE = re.compile(r'(?:null|Null|NULL|~)\Z')
BOOL_RE = re.compile(r'(?:true|True|TRUE|false|False|FALSE)\Z')
INT_RE = re.compile(r'(?:[-+]?[0-9]+|0o[0-7]+|0x[0-9a-fA-F]+)\Z')
FLOAT_RE = re.compile(r'(?:[-+]?(?:\.[0-9]+|[0-9]+(?:\.[0-9]*)?)(?:[eE][-+]?[0-9]+)?|[-+]?(?:\.inf|\.Inf|\.INF)|\.nan|\.NaN|\.NAN)\Z')
CONTROL_RE = re.compile(r'[\x00-\x1f\x7f]')
FORBIDDEN_RE = re.compile(r'[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]')  # Control characters not allowed raw anywhere in a file
SURROGATE_RE = re.compile(r'[\ud800-\udfff]')
YAML_BREAKS_RE = re.compile(r'[\r\x85\u2028\u2029]')  # Line breaks in YAML 1.1 (as PyYAML reads it), other than LF
WS = ' \t'  # Whitespace in the spec: only spaces and tabs (not other Unicode spaces)
MAX_ALIAS_NODES_PER_CHAR = 10  # Aliases may expand YAML to at most this many values per character of its text...
MIN_ALIAS_NODE_LIMIT = 10_000  # ...or this many values, whichever is more


def resolve_plain(text):
    """ Resolve an unquoted scalar by the YAML 1.2 core schema: null, bool, int, float, else the string itself """
    if text == '' or NULL_RE.match(text):
        return None
    if BOOL_RE.match(text):
        return text.lower() == 'true'
    if INT_RE.match(text):
        if text.startswith('0o'):
            return int(text[2:], 8)
        if text.startswith('0x'):
            return int(text[2:], 16)
        return int(text)
    if FLOAT_RE.match(text):
        lower = text.lower()
        if lower == '.nan':
            return math.nan
        if lower.endswith('.inf'):
            return -math.inf if lower.startswith('-') else math.inf
        value = float(text)
        if math.isinf(value):
            raise ValueError(f'the number {text} is too large for a float; write .inf for infinity')
        return value
    return text


def _is_plain_string(text):
    """ Whether unquoted text reads back as this string (and not as null, a bool, a number, or a too-large number) """
    try:
        return isinstance(resolve_plain(text), str)
    except ValueError:
        return False


_json_decoder = json.JSONDecoder(strict=False)  # Allow raw tabs inside double-quoted strings, as YAML does


def parse_scalar(text, line):
    """ Parse a trimmed, non-empty scalar from a bullet value or a table cell (spec section 10) """
    if text.startswith('"'):
        try:
            value, end = _json_decoder.raw_decode(text)
        except ValueError as e:
            raise ParseError(f'invalid double-quoted string {text!r}: {e.msg}', line) from None
        if end != len(text):
            raise ParseError(f'unexpected text after the closing quote in {text!r}', line)
        if SURROGATE_RE.search(value):
            raise ParseError(f'invalid double-quoted string {text!r}: lone surrogate escape (\\ud800 to \\udfff)', line)
        return value
    if text.startswith("'"):
        m = re.fullmatch(r"'((?:[^']|'')*)'", text)
        if not m:
            raise ParseError(f"invalid single-quoted string {text!r} (write '' for a literal ')", line)
        return m[1].replace("''", "'")
    try:
        return resolve_plain(text)
    except ValueError as e:
        raise ParseError(str(e), line) from None


#%% YAML (front matter, YAML blocks, flow values), with YAML 1.2 core resolution

def _set_resolvers(cls):
    """ Replace PyYAML's YAML 1.1 implicit types with the YAML 1.2 core schema (so 'no' is a string and '0012' is 12) """
    cls.yaml_implicit_resolvers = {}
    cls.add_implicit_resolver('tag:yaml.org,2002:null', re.compile(r'(?:null|Null|NULL|~|)\Z'), None)
    cls.add_implicit_resolver('tag:yaml.org,2002:bool', BOOL_RE, None)
    cls.add_implicit_resolver('tag:yaml.org,2002:int', INT_RE, None)
    cls.add_implicit_resolver('tag:yaml.org,2002:float', FLOAT_RE, None)


class _Loader(yaml.SafeLoader):
    """ Safe loader with YAML 1.2 core resolution, string keys only and no duplicate keys """

    def construct_mapping(self, node, deep=False):
        mapping = {}
        for key_node, value_node in node.value:
            key = self.construct_object(key_node, deep=deep)
            if not isinstance(key, str):
                raise yaml.constructor.ConstructorError(None, None, f'keys must be strings, not {key!r}', key_node.start_mark)
            if key in mapping:
                raise yaml.constructor.ConstructorError(None, None, f'duplicate key {key!r}', key_node.start_mark)
            mapping[key] = self.construct_object(value_node, deep=deep)
        return mapping


def _scalar_constructor(kind):
    """ Construct a null, bool, int or float scalar by the YAML 1.2 rules (also used for explicit tags like !!int) """
    def construct(loader, node):
        try:
            value = resolve_plain(loader.construct_scalar(node))
        except ValueError as e:
            raise yaml.constructor.ConstructorError(None, None, str(e), node.start_mark) from None
        if kind is float and type(value) is int:
            value = float(value)
        if type(value) is not kind:
            raise yaml.constructor.ConstructorError(None, None, f'cannot read {node.value!r} as {node.tag}', node.start_mark)
        return value
    return construct


_set_resolvers(_Loader)
_Loader.add_constructor('tag:yaml.org,2002:null', _scalar_constructor(type(None)))
_Loader.add_constructor('tag:yaml.org,2002:bool', _scalar_constructor(bool))
_Loader.add_constructor('tag:yaml.org,2002:int', _scalar_constructor(int))
_Loader.add_constructor('tag:yaml.org,2002:float', _scalar_constructor(float))


class _Dumper(yaml.SafeDumper):
    """ Safe dumper that quotes strings by the YAML 1.2 rules, writes multi-line strings as | blocks, and never uses aliases """

    def ignore_aliases(self, data):
        return True


def _represent_str(dumper, data):
    if YAML_BREAKS_RE.search(data):
        style = '"'  # PyYAML would write these raw in other styles, then read them back as line breaks
    elif '\n' in data:
        style = '|'
    else:
        style = None
    return dumper.represent_scalar('tag:yaml.org,2002:str', data, style=style)


_set_resolvers(_Dumper)
_Dumper.add_representer(str, _represent_str)


def _yaml_error(e, first_line, what):
    """ Convert a PyYAML error to a ParseError at the right line of the file """
    mark = getattr(e, 'problem_mark', None) or getattr(e, 'context_mark', None)
    line = first_line + mark.line if mark is not None else first_line
    problem = getattr(e, 'problem', None) or str(e)
    return ParseError(f'invalid {what}: {problem}', line)


def _load_yaml(text, first_line, what):
    """ Load YAML text whose first line is line `first_line` of the file """
    try:
        value = yaml.load(text + '\n', Loader=_Loader)  # The final newline matters to a trailing | block
    except yaml.YAMLError as e:
        raise _yaml_error(e, first_line, what) from None
    try:
        value = _copy_tree(value, len(text))
        check_value(value)
    except (TypeError, ValueError) as e:
        raise ParseError(f'invalid {what}: {e}', first_line) from None
    return value


def _load_flow(text, line):
    """ Load a one-line YAML flow list or mapping from a bullet value """
    loader = _Loader(text)
    try:
        node = loader.get_single_node()
        if not isinstance(node, (SequenceNode, MappingNode)) or not node.flow_style:
            raise ParseError(f'expected a flow list [...] or mapping {{...}}, not {text!r}', line)
        if text[node.end_mark.index:].strip(WS):
            raise ParseError(f'unexpected text after {text[:node.end_mark.index]!r} (comments are not allowed in values)', line)
        value = loader.construct_document(node)
    except yaml.YAMLError as e:
        raise _yaml_error(e, line, 'flow value') from None
    finally:
        loader.dispose()
    try:
        value = _copy_tree(value, len(text))
        check_value(value)
    except (TypeError, ValueError) as e:
        raise ParseError(str(e), line) from None
    return value


def _copy_tree(value, nchars):
    """
    Copy loaded YAML so that each alias becomes its own copy (the spec's data is a tree, not a graph).

    Raises ValueError if aliases expand the value past a size limit set by the YAML's length,
    so that a small file can't expand to a huge value ("billion laughs").
    """
    limit = max(MIN_ALIAS_NODE_LIMIT, MAX_ALIAS_NODES_PER_CHAR * nchars)
    count = 0

    def copy(item):
        nonlocal count
        count += 1
        if count > limit:
            raise ValueError(f'aliases expand this YAML to more than {limit} values')
        if isinstance(item, list):
            return [copy(x) for x in item]
        if isinstance(item, dict):
            return {k: copy(x) for k, x in item.items()}
        return item

    return copy(value)


def _dump_yaml(data):
    """ Dump a mapping as block-style YAML (ends with a newline) """
    return yaml.dump(data, Dumper=_Dumper, sort_keys=False, allow_unicode=True, default_flow_style=False, width=float('inf'))


def check_value(value):
    """ Raise TypeError unless the value is JSON-compatible: dicts with str keys, lists, str, int, float, bool, None """
    if type(value) is str:
        if SURROGATE_RE.search(value):
            raise TypeError(f'strings must not contain lone surrogates: {value!r}')
        return
    if value is None or type(value) in (int, float, bool):
        return
    if isinstance(value, list):
        for item in value:
            check_value(item)
        return
    if isinstance(value, dict):
        for key, item in value.items():
            if type(key) is not str:
                raise TypeError(f'mapping keys must be strings, not {key!r}')
            if SURROGATE_RE.search(key):
                raise TypeError(f'keys must not contain lone surrogates: {key!r}')
            check_value(item)
        return
    raise TypeError(f'values of type {type(value).__name__} are not supported ({value!r}); use dict, list, str, int, float, bool or None')


#%% Reading: block scanning

HEADING_START_RE = re.compile(r'#+(?:[ \t]|\Z)')
HEADING_RE = re.compile(r'(#+)(?:[ \t](.*))?')
FENCE_RE = re.compile(r'(`{3,}|~{3,})(.*)')
THEMATIC_RE = re.compile(r'([-*_])[ \t]*(?:\1[ \t]*){2,}')
LIST_RE = re.compile(r'(?:[*+-]|[0-9]{1,9}[.)])(?:[ \t]|\Z)')
INTERRUPTING_LIST_RE = re.compile(r'(?:[*+-][ \t]+\S|1[.)](?:[ \t]|\Z))')  # List items that can interrupt a paragraph
SETEXT_RE = re.compile(r'(?:=+|-+)[ \t]*')
HTML_RE = re.compile(r'<[A-Za-z/!?]')
AUTOLINK_RE = re.compile(r'<[A-Za-z][A-Za-z0-9+.-]{1,31}:[^\s<>]*>')
BULLET_RE = re.compile(r'( *)- (.*)')
DELIMITER_RE = re.compile(r':?-+:?')
DELIMITER_LINE_RE = re.compile(r'[|:\- \t]*')  # A table delimiter row, possibly without leading and trailing pipes
DATA_FENCES = ('yaml', 'json', 'csv')


def _is_blank(line):
    return not line.strip(' \t')


def _is_heading(line):
    return bool(HEADING_START_RE.match(line))


def _parse_heading(line, lineno):
    """ Return (level, text) for a heading line """
    m = HEADING_RE.fullmatch(line)
    level = len(m[1])
    text = (m[2] or '').strip(WS)
    if level > 6:
        raise ParseError('headings can have at most 6 levels; use a YAML block for deeper nesting', lineno)
    if not text:
        raise ParseError('empty heading', lineno)
    if re.search(r'(?:^|[ \t])#+\Z', text):
        raise ParseError(f'heading {text!r} ends with a closing "#" sequence, which Markdown would hide; remove it', lineno)
    return level, text


def _interrupts(line):
    """ Whether a line would start a new Markdown block if it came right after a paragraph line """
    indent = len(line) - len(line.lstrip(' '))
    if indent >= 4:
        return False
    s = line[indent:]
    return bool(
        HEADING_START_RE.match(s)
        or FENCE_RE.match(s)
        or THEMATIC_RE.fullmatch(s)
        or INTERRUPTING_LIST_RE.match(s)
        or s.startswith(('>', '|', '<!--'))
        or (HTML_RE.match(s) and not AUTOLINK_RE.match(s))
    )


def _check_continuation(line, lineno):
    """ Raise if a line continuing a paragraph or block quote would really start another block """
    indent = len(line) - len(line.lstrip(' '))
    if indent < 4 and SETEXT_RE.fullmatch(line[indent:]):
        raise ParseError('setext headings (text underlined with === or ---) are not allowed; use # headings, or put a blank line before ---', lineno)
    if indent < 4 and '|' in line and '-' in line and DELIMITER_LINE_RE.fullmatch(line):
        raise ParseError('GitHub would show the paragraph above as a table; tables need "|" at the start and end of every row', lineno)
    if _interrupts(line):
        raise ParseError('a blank line is needed before this line (in Markdown it starts a new block)', lineno)


def _run_end(lines, i):
    """ Index of the first blank line or heading at or after line index i """
    while i < len(lines) and not _is_blank(lines[i]) and not _is_heading(lines[i]):
        i += 1
    return i


def _end_block(lines, i):
    """ After a block, require a blank line, a heading or the end of the file """
    if i < len(lines) and not _is_blank(lines[i]) and not _is_heading(lines[i]):
        raise ParseError('a blank line is needed between blocks', i + 1)
    return i


def _is_closing_fence(line, fence):
    indent = len(line) - len(line.lstrip(' '))
    s = line[indent:].rstrip(' \t')
    return indent <= 3 and len(s) >= len(fence) and s == fence[0] * len(s)


def _scan(lines, i):
    """ Yield (kind, lineno, data) for each block from line index i; kinds are heading, bullets, table, yaml, json; comments are skipped """
    n = len(lines)
    while i < n:
        line = lines[i]
        lineno = i + 1

        if _is_blank(line):
            i += 1
            continue

        if line[0] in ' \t':
            raise ParseError('unexpected indentation (indented code blocks are not allowed)', lineno)

        if _is_heading(line):
            yield 'heading', lineno, _parse_heading(line, lineno)
            i += 1
            continue

        m = FENCE_RE.fullmatch(line)
        if m and not (m[1][0] == '`' and '`' in m[2]):
            fence = m[1]
            info = m[2].strip(WS)
            j = i + 1
            while j < n and not _is_closing_fence(lines[j], fence):
                j += 1
            if j == n:
                raise ParseError('code fence is never closed', lineno)
            word = re.split(r'[ \t]', info, maxsplit=1)[0].lower()
            if info not in DATA_FENCES and word in DATA_FENCES:
                raise ParseError(f'code block info string {info!r} is not a data block, so its contents would be ignored; write exactly {word!r} to read it as data, or use another info string for a comment', lineno)
            if info in DATA_FENCES:
                yield info, lineno, '\n'.join(lines[i+1:j])
            i = _end_block(lines, j + 1)
            continue

        if THEMATIC_RE.fullmatch(line):
            i = _end_block(lines, i + 1)
            continue

        if line.startswith('- '):
            j = _run_end(lines, i)
            yield 'bullets', lineno, _parse_bullets(lines, i, j)
            i = j
            continue

        if LIST_RE.match(line):
            raise ParseError("only '- key: value' bullets are allowed; other list styles are errors", lineno)

        if line.startswith('|'):
            j = _run_end(lines, i)
            yield 'table', lineno, _parse_table(lines, i, j)
            i = j
            continue

        if line.startswith('<!--'):
            j = i
            while j < n and '-->' not in (lines[j][4:] if j == i else lines[j]):
                j += 1
            if j == n:
                raise ParseError('HTML comment is never closed', lineno)
            i = _end_block(lines, j + 1)
            continue

        if HTML_RE.match(line) and not AUTOLINK_RE.match(line):
            raise ParseError('raw HTML is not allowed (only <!-- comments -->)', lineno)

        # A paragraph or block quote: a comment, running to the next blank line or heading
        quote = line.startswith('>')
        j = i + 1
        while j < n and not _is_blank(lines[j]) and not _is_heading(lines[j]):
            if not (quote and lines[j].startswith('>')):
                _check_continuation(lines[j], j + 1)
            j += 1
        i = j


#%% Reading: bullets, tables and data blocks

def _split_bullet(content, lineno):
    """ Split bullet content into (key, value text or None) """
    if content.startswith('"'):
        m = re.match(r'"(?:[^"\\]|\\.)*"', content)
        if not m:
            raise ParseError(f'unterminated quoted key in {content!r}', lineno)
        key = parse_scalar(m[0], lineno)
        rest = content[m.end():]
        if rest.rstrip(' \t') == ':':
            value = None
        elif rest.startswith(': '):
            value = rest[2:]
        else:
            raise ParseError(f'expected ": " after the quoted key in {content!r}', lineno)
    else:
        idx = content.find(': ')
        if idx >= 0:
            key, value = content[:idx], content[idx+2:]
        elif content.rstrip(' \t').endswith(':'):
            key, value = content.rstrip(' \t')[:-1], None
        else:
            raise ParseError(f"expected '- key: value' or '- key:', not '- {content}'", lineno)
        key = key.strip(WS)
        if not key:
            raise ParseError('empty bullet key (quote it: - "": value)', lineno)
    if value is not None:
        value = value.strip(WS)
        if not value:
            value = None
    return key, value


def _bullet_mapping(items, i, indent):
    """ Parse bullets at one indent level, from items[i], into a mapping; return (mapping, next i) """
    mapping = {}
    while i < len(items):
        lineno, item_indent, content = items[i]
        if item_indent < indent:
            break
        if item_indent > indent:
            raise ParseError("unexpected indentation: nested bullets must follow a '- key:' line with nothing after the colon", lineno)
        key, text = _split_bullet(content, lineno)
        i += 1
        if text is None:
            if i < len(items) and items[i][1] > indent:
                if items[i][1] != indent + 2:
                    raise ParseError('nested bullets must be indented by exactly 2 more spaces', items[i][0])
                value, i = _bullet_mapping(items, i, indent + 2)
            else:
                value = None
        elif text[0] in '[{':
            value = _load_flow(text, lineno)
        else:
            value = parse_scalar(text, lineno)
        _add(mapping, key, value, lineno)
    return mapping, i


def _parse_bullets(lines, i, j):
    items = []
    for k in range(i, j):
        m = BULLET_RE.fullmatch(lines[k])
        if not m:
            raise ParseError("expected a bullet ('- key: value') or a blank line (bullet values cannot span lines)", k + 1)
        items.append((k + 1, len(m[1]), m[2]))
    mapping, _ = _bullet_mapping(items, 0, 0)
    return mapping


def _split_row(line, lineno):
    """ Split a pipe-table row into trimmed cell texts, with \\| as a literal pipe """
    text = line.rstrip(' \t')
    if len(text) < 2 or not text.startswith('|') or not text.endswith('|'):
        raise ParseError('table rows must start and end with "|"', lineno)
    cells = []
    cell = []
    i = 1
    while i < len(text):
        ch = text[i]
        if ch == '\\' and text[i+1:i+2] == '|':
            cell.append('|')
            i += 2
            continue
        if ch == '|':
            cells.append(''.join(cell).strip(WS))
            cell = []
        else:
            cell.append(ch)
        i += 1
    if cell:
        raise ParseError('table rows must end with an unescaped "|"', lineno)
    return cells


def _parse_cell(text, lineno):
    """ Parse a trimmed table cell: empty is null, else a scalar """
    if text == '':
        return None
    if text[0] in '[{':
        raise ParseError(f'lists and mappings are not allowed in table cells; quote the text: "{text}"', lineno)
    return parse_scalar(text, lineno)


def _build_table(names, rows, first_line):
    """ Turn a header and rows of values into a column-oriented mapping; rows are (lineno, values) """
    for name in names:
        if not name:
            raise ParseError('empty column name', first_line)
    if len(set(names)) != len(names):
        raise ParseError(f'duplicate column names in {names}', first_line)
    table = {name: [] for name in names}
    for lineno, values in rows:
        if len(values) != len(names):
            raise ParseError(f'row has {len(values)} cells but the header has {len(names)}', lineno)
        for name, value in zip(names, values):
            table[name].append(value)
    return table


def _parse_table(lines, i, j):
    rows = [(k + 1, _split_row(lines[k], k + 1)) for k in range(i, j)]
    if len(rows) < 2:
        raise ParseError('a table needs a header row and a delimiter row (|---|)', i + 1)
    names = rows[0][1]
    lineno, delims = rows[1]
    if len(delims) != len(names) or not all(DELIMITER_RE.fullmatch(d) for d in delims):
        raise ParseError(f'invalid delimiter row: expected {len(names)} cells like ---, :--, --: or :-:', lineno)
    data = [(lineno, [_parse_cell(c, lineno) for c in cells]) for lineno, cells in rows[2:]]
    return _build_table(names, data, i + 1)


def _split_csv(text, first_line):
    """ Split CSV text into rows of (field, quoted) pairs; returns a list of (lineno, row) """
    rows = []
    row = []
    lineno = first_line
    row_line = first_line
    i = 0
    n = len(text)
    while True:
        # Read one field
        start = i
        while i < n and text[i] in ' \t':
            i += 1
        if i < n and text[i] == '"':
            i += 1
            chars = []
            while True:
                if i >= n:
                    raise ParseError('unterminated quoted CSV field', row_line)
                if text[i] == '"':
                    if text[i+1:i+2] == '"':
                        chars.append('"')
                        i += 2
                        continue
                    i += 1
                    break
                if text[i] == '\n':
                    lineno += 1
                chars.append(text[i])
                i += 1
            while i < n and text[i] in ' \t':
                i += 1
            if i < n and text[i] not in ',\n':
                raise ParseError('unexpected text after a quoted CSV field', lineno)
            row.append((''.join(chars), True))
        else:
            while i < n and text[i] not in ',\n':
                i += 1
            field = text[start:i]
            if '"' in field:
                raise ParseError(f'a CSV field containing " must be quoted, with "" for each ": {field.strip(WS)!r}', lineno)
            row.append((field.strip(WS), False))
        # Then a separator
        if i < n and text[i] == ',':
            i += 1
            continue
        if row == [('', False)]:
            raise ParseError('blank line in a CSV block (write null for a missing value)', row_line)
        rows.append((row_line, row))
        row = []
        if i >= n:
            return rows
        i += 1  # Skip the newline
        lineno += 1
        row_line = lineno
        if i >= n:
            raise ParseError('blank line in a CSV block (write null for a missing value)', row_line)  # The text ended with a blank line


def _parse_csv(text, first_line):
    """ Parse a CSV block into a column-oriented table: quoted fields are strings, unquoted ones are scalars """
    if not text.strip(' \t\n'):
        raise ParseError('empty CSV block', first_line)
    rows = _split_csv(text, first_line)
    names = [field for field, quoted in rows[0][1]]
    data = []
    for lineno, row in rows[1:]:
        values = [field if quoted else _parse_cell(field, lineno) for field, quoted in row]
        data.append((lineno, values))
    return _build_table(names, data, first_line)


def _reject_duplicates(pairs):
    mapping = {}
    for key, value in pairs:
        if key in mapping:
            raise ValueError(f'duplicate key {key!r}')
        mapping[key] = value
    return mapping


def _reject_constant(name):
    raise ValueError(f'{name} is not valid JSON')


def _parse_json_float(text):
    value = float(text)
    if math.isinf(value):
        raise ValueError(f'the number {text} is too large for a float')
    return value


def _parse_json(text, first_line):
    try:
        value = json.loads(text, object_pairs_hook=_reject_duplicates, parse_constant=_reject_constant, parse_float=_parse_json_float)
        check_value(value)  # For lone surrogates
    except json.JSONDecodeError as e:
        raise ParseError(f'invalid JSON block: {e.msg}', first_line + e.lineno - 1) from None
    except (TypeError, ValueError) as e:
        raise ParseError(f'invalid JSON block: {e}', first_line) from None
    return value


def _add(mapping, key, value, lineno):
    if key in mapping:
        raise ParseError(f'duplicate key {key!r}', lineno)
    mapping[key] = value


#%% Reading: the file

def loads(text):
    """
    Parse MarkdownYAML text into a dict.

    Front matter keys and the `# title` go in the root; each `## heading` is a
    nested dict; bullets, tables and yaml/json/csv blocks fill a section's dict.
    Comments (prose, quotes, other code blocks) are ignored. Keys keep their order.

    Args:
        text (str): the whole file's text

    Returns:
        A dict of JSON-compatible data (dict, list, str, int, float, bool, None)

    Raises `ParseError` (a ValueError) naming the line if the text is not valid.

    Examples:
    ```python
    mdy.loads('## a\\n\\n- b: 1\\n')  # {'a': {'b': 1}}
    mdy.loads('## s\\n\\n| x | y |\\n|---|---|\\n| 1 | no |\\n')  # {'s': {'table': {'x': [1], 'y': ['no']}}}
    ```
    """
    if not isinstance(text, str):
        raise TypeError(f'expected str, not {type(text).__name__}')
    if text.startswith('\ufeff'):
        text = text[1:]  # Ignore a byte order mark
    text = text.replace('\r\n', '\n').replace('\r', '\n')  # CRLF and a lone CR are both line endings, as in CommonMark
    m = FORBIDDEN_RE.search(text)
    if m:
        raise ParseError(f'control character {m[0]!r} is not allowed; to put one in a string, use an escape in double quotes (such as "\\u0001")', text.count('\n', 0, m.start()) + 1)
    lines = text.split('\n')
    root = {}
    start = 0

    # Front matter
    if lines[0] == '---':
        end = next((j for j in range(1, len(lines)) if lines[j] == '---'), None)
        if end is None:
            raise ParseError('front matter is never closed (no second "---" line)', 1)
        front = _load_yaml('\n'.join(lines[1:end]), 2, 'front matter')
        if front is None:
            front = {}
        if not isinstance(front, dict):
            raise ParseError('front matter must be a YAML mapping', 2)
        root.update(front)
        start = end + 1

    # Blocks
    stack = [dict(level=1, mapping=root, seen=set())]  # The root acts as level 1
    seen_heading = False
    names = dict(bullets='bullet block', table='table', data='YAML or JSON block')
    for kind, lineno, data in _scan(lines, start):
        if kind == 'heading':
            level, text = data
            if level == 1:
                if seen_heading:
                    raise ParseError('only one level-1 heading (the title) is allowed, before any other heading', lineno)
                if 'title' in root:
                    raise ParseError("the title is given in both front matter and a level-1 heading", lineno)
                root['title'] = text
                seen_heading = True
                continue
            seen_heading = True
            while stack[-1]['level'] >= level:
                stack.pop()
            parent = stack[-1]
            if parent['level'] != level - 1:
                raise ParseError(f'a level-{level} heading must come under a level-{level-1} heading (levels cannot be skipped)', lineno)
            section = dict(level=level, mapping={}, seen=set())
            _add(parent['mapping'], text, section['mapping'], lineno)
            stack.append(section)
            continue

        # A bullet block, table or data block
        section = stack[-1]
        if section['level'] == 1:
            raise ParseError('bullets, tables and data blocks must be inside a ## section; put root fields in front matter', lineno)
        if kind == 'bullets':
            group, value = 'bullets', data
        elif kind == 'table':
            group, value = 'table', {'table': data}
        elif kind == 'csv':
            group, value = 'table', {'table': _parse_csv(data, lineno + 1)}
        elif kind == 'yaml':
            group, value = 'data', _load_yaml(data, lineno + 1, 'YAML block')
        elif kind == 'json':
            group, value = 'data', _parse_json(data, lineno + 1)
        else:
            raise RuntimeError(f'unknown block kind {kind!r}')
        if kind in ('yaml', 'json') and not isinstance(value, dict):
            raise ParseError(f'a {kind.upper()} block must contain a mapping', lineno)
        if group in section['seen']:
            raise ParseError(f'a section can have at most one {names[group]}', lineno)
        section['seen'].add(group)
        for key, item in value.items():
            _add(section['mapping'], key, item, lineno)

    return root


def load(file):
    """
    Read a MarkdownYAML file into a dict; see `loads()` for what it returns and raises.

    Args:
        file (str/path/file): a filename, or an open text file

    Examples:
    ```python
    data = mdy.load('data.md')
    ```
    """
    if isinstance(file, (str, os.PathLike)):
        with open(file, encoding='utf-8', newline='') as f:  # newline='' so that only CRLF and LF count as line ends
            return loads(f.read())
    if hasattr(file, 'read'):
        return loads(file.read())
    raise TypeError(f'expected a filename or a file object, not {type(file).__name__}')


#%% Writing

def _is_scalar(value):
    return value is None or type(value) in (str, int, float, bool)


def _is_bulletable(value):
    """ Scalars, flat lists of scalars, and mappings of only such values can be written as bullets """
    if _is_scalar(value):
        return True
    if isinstance(value, list):
        return all(_is_scalar(item) for item in value)
    return all(_is_bulletable(item) for item in value.values())


def _is_table(value):
    """ A mapping of equal-length lists of scalars, with names that fit in a header cell """
    if not isinstance(value, dict) or not value:
        return False
    lengths = set()
    for name, column in value.items():
        if not name or name != name.strip(WS) or CONTROL_RE.search(name):
            return False
        if not isinstance(column, list) or not all(_is_scalar(item) for item in column):
            return False
        lengths.add(len(column))
    return len(lengths) == 1


def _is_heading_text(text):
    """ Whether a string reads back unchanged as heading text """
    return bool(text) and text == text.strip(WS) and not CONTROL_RE.search(text) and not re.search(r'(?:^|[ \t])#+\Z', text)


def _format_float(value):
    if math.isnan(value):
        return '.nan'
    if math.isinf(value):
        return '.inf' if value > 0 else '-.inf'
    return repr(value)  # Always contains '.' or 'e'


def _needs_quotes(text):
    """ Whether a string must be quoted in a bullet value or table cell (spec section 14.5) """
    return (
        text == ''
        or text != text.strip(WS)
        or bool(CONTROL_RE.search(text))
        or text[0] in '"\'[{'
        or not _is_plain_string(text)
    )


def _quote(text):
    return json.dumps(text, ensure_ascii=False).replace('\x7f', '\\u007f')  # JSON leaves DEL raw, but the spec forbids it


def _format_scalar(value, null=''):
    if value is None:
        return null
    if type(value) is bool:
        return 'true' if value else 'false'
    if type(value) is int:
        return str(value)
    if type(value) is float:
        return _format_float(value)
    return _quote(value) if _needs_quotes(value) else value


def _format_flow_item(value):
    """ Format a scalar inside a YAML flow list: plain only if clearly safe, else double-quoted """
    if isinstance(value, str):
        if re.fullmatch(r'[A-Za-z_][A-Za-z0-9_ .-]*', value) and not value.endswith(' ') and _is_plain_string(value):
            return value
        text = _quote(value)
        return re.sub(r'[\x7f-\x9f]', lambda m: f'\\u{ord(m[0]):04x}', text)  # YAML forbids raw DEL and C1 controls
    return _format_scalar(value, null='null')


def _format_key(key):
    if not key or key != key.strip(WS) or ': ' in key or key.startswith('"') or CONTROL_RE.search(key):
        return _quote(key)
    return key


def _bullet_lines(key, value, indent):
    prefix = ' ' * indent + '- ' + _format_key(key) + ':'
    if isinstance(value, dict):
        if not value:
            return [prefix + ' {}']
        lines = [prefix]
        for k, v in value.items():
            lines.extend(_bullet_lines(k, v, indent + 2))
        return lines
    if isinstance(value, list):
        return [prefix + ' [' + ', '.join(_format_flow_item(item) for item in value) + ']']
    return [prefix + ' ' + _format_scalar(value, null='null')]


def _write_table(table, align):
    names = list(table)
    columns = list(table.values())
    header = [name.replace('|', '\\|') for name in names]
    cells = [[_format_scalar(item).replace('|', '\\|') for item in column] for column in columns]
    numeric = [any(item is not None for item in column) and all(item is None or type(item) in (int, float) for item in column) for column in columns]
    nrows = len(columns[0])
    if align:
        widths = [max([3, len(h)] + [len(c) for c in col]) for h, col in zip(header, cells)]
        header = [h.ljust(w) for h, w in zip(header, widths)]
        cells = [[c.rjust(w) if num else c.ljust(w) for c in col] for col, w, num in zip(cells, widths, numeric)]
        delims = ['-' * (w + 1) + ':' if num else '-' * (w + 2) for w, num in zip(widths, numeric)]
    else:
        delims = ['--:' if num else '---' for num in numeric]
    lines = ['| ' + ' | '.join(header) + ' |', '|' + '|'.join(delims) + '|']
    for r in range(nrows):
        lines.append('| ' + ' | '.join(col[r] for col in cells) + ' |')
    return '\n'.join(lines)


def _write_yaml_block(data):
    text = _dump_yaml(data)
    runs = [len(m[1]) for m in re.finditer(r'^ {0,3}(`+)', text, flags=re.M)]
    fence = '`' * max([3] + [run + 1 for run in runs])  # Longer than any backtick run that could close it
    return fence + 'yaml\n' + text + fence


def _write_section(key, mapping, level, align):
    parts = ['#' * level + ' ' + key]
    bullets = []
    table = None
    rest = {}
    subsections = []
    for k, v in mapping.items():
        if k == 'table' and _is_table(v):
            table = v
        elif _is_bulletable(v):
            bullets.extend(_bullet_lines(k, v, 0))
        elif isinstance(v, dict) and level < 6 and _is_heading_text(k):
            subsections.append((k, v))
        else:
            rest[k] = v
    if bullets:
        parts.append('\n'.join(bullets))
    if table is not None:
        parts.append(_write_table(table, align))
    if rest:
        parts.append(_write_yaml_block(rest))
    for k, v in subsections:
        parts.extend(_write_section(k, v, level + 1, align))
    return parts


def dumps(data, align=False):
    """
    Write a dict as canonical MarkdownYAML text.

    Root values that aren't dicts go in front matter (a string 'title' becomes
    the `# heading`); root dicts become `## sections`. In a section, a 'table'
    key holding equal-length lists of scalars becomes a pipe table; scalars,
    flat lists and dicts of these become bullets; other dicts become subsections;
    anything else goes in a yaml block. `loads(dumps(data)) == data` (except that NaN != NaN).

    Args:
        data (dict): JSON-compatible data: dicts with string keys, lists, str, int, float, bool and None
        align (bool): pad table columns so they line up in plain text (by default cells are not padded, so diffs stay small)

    Raises `TypeError` if the data is not a dict of JSON-compatible values.

    Examples:
    ```python
    mdy.dumps({'a': {'b': 1}})  # '## a\\n\\n- b: 1\\n'
    ```
    """
    if not isinstance(data, dict):
        raise TypeError(f'the root must be a dict, not {type(data).__name__}')
    check_value(data)
    front = {}
    title = None
    sections = []
    for key, value in data.items():
        if key == 'title' and isinstance(value, str) and _is_heading_text(value):
            title = value
        elif isinstance(value, dict) and _is_heading_text(key):
            sections.append((key, value))
        else:
            front[key] = value
    parts = []
    if front:
        parts.append('---\n' + _dump_yaml(front) + '---')
    if title is not None:
        parts.append('# ' + title)
    for key, value in sections:
        parts.extend(_write_section(key, value, 2, align))
    if not parts:
        return ''
    return '\n\n'.join(parts) + '\n'


def dump(data, file, align=False):
    """
    Write a dict to a MarkdownYAML file (UTF-8, LF line endings); see `dumps()` for the layout.

    Args:
        data (dict): see `dumps()`
        file (str/path/file): a filename, or an open text file
        align (bool): pad table columns so they line up in plain text

    Examples:
    ```python
    mdy.dump({'name': 'demo', 'cases': {'table': {'t': [0, 7], 'value': [49, 86]}}}, 'data.md')
    ```
    """
    text = dumps(data, align=align)
    if isinstance(file, (str, os.PathLike)):
        with open(file, 'w', encoding='utf-8', newline='') as f:  # newline='' so the file has LF line ends on every platform
            f.write(text)
        return
    if hasattr(file, 'write'):
        file.write(text)
        return
    raise TypeError(f'expected a filename or a file object, not {type(file).__name__}')
