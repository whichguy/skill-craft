import re
START = re.compile(r'^(\s*)(?:await\s+)?(?:(t)\.test|test|it)(?:\.(skip|only|todo))?\(\s*([\'"`])(.*?)\4')
def cases_with_text(path):
    lines = open(path, encoding='utf8').read().split('\n')
    starts = [(i, m) for i, l in enumerate(lines) if (m := START.match(l))]
    out = []
    for k, (i, m) in enumerate(starts):
        end = starts[k+1][0] if k+1 < len(starts) else len(lines)
        out.append(dict(line=i+1, sub=bool(m.group(2)), name=m.group(5), text='\n'.join(lines[i:end])))
    return out
