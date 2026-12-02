"""Extract the Webflow interactions (IX2) data from the live site's JS chunk
into client-docs/live/ix2.json, WITHOUT executing any of the downloaded code:
the chunk embeds the data as a JavaScript object literal, which is tokenized
here and converted to JSON.

Usage: python -I scripts/extract-ix2.py client-docs/live/js/chunk-<hash>.js client-docs/live/ix2.json
"""
import json, re, sys

src = open(sys.argv[1], encoding='utf-8').read()


def balanced(s, start):
    """Index just past the {...} / [...] literal that begins at s[start]."""
    depth, i, q = 0, start, None
    while i < len(s):
        c = s[i]
        if q:
            if c == '\\':
                i += 1
            elif c == q:
                q = None
        elif c in '"\'`':
            q = c
        elif c in '{[':
            depth += 1
        elif c in '}]':
            depth -= 1
            if depth == 0:
                return i + 1
        i += 1
    raise ValueError('unbalanced')


def to_json(lit):
    out, i, n = [], 0, len(lit)
    while i < n:
        c = lit[i]
        if c in '"\'':
            j = i + 1
            while lit[j] != c:
                j += 2 if lit[j] == '\\' else 1
            body = lit[i + 1:j]
            out.append(json.dumps(body if c == '"' else body.replace("\\'", "'"), ensure_ascii=False) if c == "'" else lit[i:j + 1])
            i = j + 1
        elif lit.startswith('!0', i):
            out.append('true'); i += 2
        elif lit.startswith('!1', i):
            out.append('false'); i += 2
        elif lit.startswith('void 0', i):
            out.append('null'); i += 6
        elif lit.startswith('1/0', i):
            out.append('1e999'); i += 3
        elif c.isdigit() or (c in '-.' and lit[i + 1:i + 2].isdigit()):
            m = re.match(r'-?0[xX][0-9a-fA-F]+|-?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?', lit[i:])
            num = m.group(0)
            out.append(str(int(num, 16)) if 'x' in num.lower() else (num if not num.startswith('.') else '0' + num))
            i += len(num)
        elif c.isalpha() or c in '_$':
            m = re.match(r'[A-Za-z_$][\w$]*', lit[i:])
            word = m.group(0)
            j = i + len(word)
            k = j
            while lit[k] in ' \n':
                k += 1
            if lit[k] == ':' and (not out or out[-1][-1:] in '{,'):
                out.append(json.dumps(word))
            elif word in ('null', 'true', 'false'):
                out.append(word)
            else:
                out.append(json.dumps(word))
            i = j
        else:
            out.append(c); i += 1
    return ''.join(out)


i = src.index('events:{')
# the literal begins at the '{' that holds events/actionLists/site
start = src.rfind('{', 0, i)
end = balanced(src, start)
data = json.loads(to_json(src[start:end]))
json.dump(data, open(sys.argv[2], 'w', encoding='utf-8'), indent=1)
print({k: (len(v) if hasattr(v, '__len__') else v) for k, v in data.items()})
