"""Build the Python libraries course (stage 2) from its Jupyter notebooks.

Reads the executed notebooks in the PythonLibraries_Materials repository and writes the
same files the other courses use:
    data/libs/manifest.json   chapters, parts, sections
    data/libs/chNN.json       chapter content (HTML)
    data/libs/graph.json      section graph and chapter dependencies (from cross-references)
    data/libs/cards.json      flashcards and quiz questions
    data/libs/search.json     search index
    img/libs/*.png            figures taken from the notebook outputs

Run it from the repository folder, then run tools/build_seo.py:
    python tools/build_libs.py [path/to/PythonLibraries_Materials]
"""
import html
import json
import random
import re
import shutil
import sys
from base64 import b64decode
from pathlib import Path

import markdown
from pygments import highlight
from pygments.formatters import HtmlFormatter
from pygments.lexers import PythonLexer

ROOT = Path(__file__).resolve().parent.parent
SRC = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT.parent / 'PythonLibraries_Materials'
OUT = ROOT / 'data/libs'
IMG = ROOT / 'img/libs'
REPO = 'https://github.com/Chandrima2005/PythonLibraries_Materials/blob/main/'
PFX = 'libs/'

PARTS = [
    ('I', 'NumPy', [1, 2, 3, 4]),
    ('II', 'pandas', [5, 6, 7, 8, 9]),
    ('III', 'Visualisation', [10, 11]),
    ('IV', 'SciPy and a full project', [12, 13]),
]
PART_OF = {n: k for k, _, ns in PARTS for n in ns}

FMT = HtmlFormatter(nowrap=True)
LEX = PythonLexer()
esc = lambda s: html.escape(s, quote=False)
strip_tags = lambda s: html.unescape(re.sub(r'<[^>]+>', '', s))


def src(cell):
    s = cell['source']
    return ''.join(s) if isinstance(s, list) else s


def md_html(text):
    out = markdown.markdown(text, extensions=['tables', 'fenced_code', 'sane_lists'])
    out = re.sub(r'<pre><code class="language-(\w+)">', r'<pre class="fence" data-lang="\1"><code>', out)
    out = out.replace('<pre><code>', '<pre class="fence" data-lang="text"><code>')
    out = out.replace('<table>', '<div class="tbl"><table>').replace('</table>', '</table></div>')
    return out


def code_html(code):
    return highlight(code, LEX, FMT)


class Chapter:
    def __init__(self, n, path):
        self.n, self.path = n, path
        self.nb = json.loads(path.read_text(encoding='utf-8'))
        self.title = self.scope = ''
        self.sections = []      # {id, num, title, lvl}
        self.parts = []         # html pieces
        self.code = self.figs = self.words = 0
        self.refs = []          # (from section id, to id)
        self.text = {}          # section id -> plain text for search
        self.first_para = {}    # section id -> first paragraph html
        self.snippets = []      # (section id, code, output) for flashcards
        self.tables = []        # (section id, table html)

    @property
    def sec(self):
        return self.sections[-1]['id'] if self.sections else f's{self.n}'


def link_refs(h, ch, known):
    """Turn "see 1.5", "(2.3)" and "Chapter 3" into links, outside code, links and headings."""
    out, skip = [], 0
    for tok in re.split(r'(<[^>]+>)', h):
        if tok.startswith('<'):
            m = re.match(r'</?(code|pre|a|h\d)\b', tok)
            if m:
                skip += -1 if tok.startswith('</') else 1
            out.append(tok)
            continue
        if skip or not tok:
            out.append(tok)
            continue

        def sec(m):
            pre, num = m.group(1), m.group(2)
            sid = 's' + num.replace('.', '-')
            if sid not in known:
                return m.group(0)
            ch.refs.append((ch.sec, sid))
            return f'{pre}<a class="xref" href="#{PFX}{sid}">{num}</a>'

        def chap(m):
            k = int(m.group(1))
            if not 1 <= k <= 13 or k == ch.n:
                return m.group(0)
            ch.refs.append((ch.sec, f'c{k}'))
            return f'<a class="xref" href="#{PFX}ch{k}">{m.group(0)}</a>'

        tok = re.sub(r'((?:see|See|in|In|Section|section|and|or|,)\s+|\()(\d{1,2}\.\d{1,2}(?:\.\d{1,2})?)(?=[\s),.;:]|$)', sec, tok)
        tok = re.sub(r'\bChapters? (\d{1,2})(?:(?: to |-|–| and )\d{1,2})?\b', chap, tok)
        out.append(tok)
    return ''.join(out)


def fix_links(h):
    def rep(m):
        href = m.group(1)
        if href.startswith(('http', '#', 'mailto:')):
            return m.group(0)
        k = re.match(r'(\d\d)_\w+\.ipynb$', href)
        if k:
            return f'href="#{PFX}ch{int(k.group(1))}"'
        return f'href="{REPO}{href}" target="_blank" rel="noopener"'
    return re.sub(r'href="([^"]+)"', rep, h)


def build_chapter(ch, known):
    sub = 0
    for cell in ch.nb['cells']:
        s = src(cell)
        if cell['cell_type'] == 'markdown':
            lines, body = s.split('\n'), []
            for ln in lines:
                m = re.match(r'^# Chapter (\d+):\s*(.+)$', ln)
                if m:
                    ch.title = m.group(2).strip()
                    continue
                m = re.match(r'^## (\d+)\.(\d+)\s+(.+)$', ln)
                if m:
                    sid, num = f's{ch.n}-{m.group(2)}', f'{ch.n}.{m.group(2)}'
                    ch.sections.append(dict(id=sid, num=num, title=m.group(3).strip(), lvl=3))
                    sub = 0
                    body.append(f'\n<h3 id="{sid}">{num} {esc(m.group(3).strip())}</h3>\n')
                    continue
                m = re.match(r'^### (.+)$', ln)
                if m and ch.sections:
                    parent = next(x for x in reversed(ch.sections) if x['lvl'] == 3)
                    sub += 1
                    sid, num = f"{parent['id']}-{sub}", f"{parent['num']}.{sub}"
                    ch.sections.append(dict(id=sid, num=num, title=m.group(1).strip(), lvl=4))
                    body.append(f'\n<h4 id="{sid}">{num} {esc(m.group(1).strip())}</h4>\n')
                    continue
                body.append(ln)
            text = '\n'.join(body)
            # headings were added as raw html; convert the markdown between them
            pieces = re.split(r'(\n<h[34] id="[^"]+">.*?</h[34]>\n)', text)
            h = ''
            for p in pieces:
                if re.match(r'\n<h[34] ', p):
                    h += p.strip() + '\n'
                    sid = re.search(r'id="([^"]+)"', p).group(1)
                    ch.text.setdefault(sid, strip_tags(p).strip())
                    continue
                if not p.strip():
                    continue
                ph = fix_links(md_html(p))
                ph = link_refs(ph, ch, known)
                if not ch.sections and not ch.scope:
                    # the chapter's opening paragraph becomes its scope line
                    m = re.match(r'\s*<p>(.*?)</p>\s*', ph, re.S)
                    if m:
                        ch.scope, ph = m.group(1), ph[m.end():]
                        if not ph.strip():
                            continue
                ch.words += len(strip_tags(ph).split())
                ch.text[ch.sec] = ch.text.get(ch.sec, '') + ' ' + strip_tags(ph)
                fp = re.search(r'<p>(.*?)</p>', ph, re.S)
                if fp and ch.sections:
                    ch.first_para.setdefault(ch.sec, fp.group(1))
                for t in re.findall(r'<table>.*?</table>', ph, re.S):
                    ch.tables.append((ch.sec, t))
                h += f'<div class="md">{ph}</div>\n'
            ch.parts.append(h)
        elif cell['cell_type'] == 'code' and s.strip():
            ch.code += 1
            outs, plain = [], []
            for o in cell.get('outputs', []):
                t = o['output_type']
                if t == 'stream':
                    txt = ''.join(o['text']) if isinstance(o['text'], list) else o['text']
                    outs.append(f'<pre class="out-text">{esc(txt.rstrip())}</pre>')
                    if o.get('name') == 'stdout':
                        plain.append(txt)
                elif t in ('execute_result', 'display_data'):
                    d = o.get('data', {})
                    if 'image/png' in d:
                        ch.figs += 1
                        name = f'c{ch.n:02d}_{ch.figs:02d}.png'
                        b = d['image/png']
                        (IMG / name).write_bytes(b64decode(''.join(b) if isinstance(b, list) else b))
                        outs.append(f'<figure class="out-img"><img src="img/libs/{name}" alt="Figure produced by the cell above" loading="lazy"></figure>')
                    elif 'text/html' in d and '<table' in ''.join(d['text/html']):
                        tb = ''.join(d['text/html'])
                        tb = re.sub(r'<style.*?</style>', '', tb, flags=re.S)
                        tb = re.sub(r'<table[^>]*>', '<table>', tb)
                        tb = re.sub(r'</?div[^>]*>', '', tb).strip()
                        outs.append(f'<div class="tbl">{tb}</div>')
                    elif 'text/plain' in d:
                        txt = ''.join(d['text/plain'])
                        outs.append(f'<pre class="out-text">{esc(txt.rstrip())}</pre>')
                        plain.append(txt)
                elif t == 'error':
                    outs.append(f'<pre class="out-text">{esc(o["ename"] + ": " + o["evalue"])}</pre>')
            n_lines = s.rstrip().count('\n') + 1
            ch.parts.append(
                f'<div class="cell"><div class="cell-bar"><span class="cell-tag">In [{ch.code}]</span>'
                f'<span class="cell-lines">{n_lines} line{"s" if n_lines != 1 else ""}</span>'
                f'<button class="copy" type="button" aria-label="Copy code">Copy</button></div>'
                f'<pre class="code"><code>{code_html(s.rstrip())}</code></pre>'
                + (f'<div class="outs">{"".join(outs)}</div>' if outs else '') + '</div>\n')
            ch.text[ch.sec] = ch.text.get(ch.sec, '') + ' ' + s
            out_txt = ''.join(plain).rstrip()
            if ch.sections and out_txt and len(outs) == len(plain) and 2 <= n_lines <= 7 and out_txt.count('\n') < 7 \
                    and len(out_txt) < 360 and 'import ' not in s and 'Solution' not in s and 'read_csv' not in s \
                    and 'random' not in s and 'rng' not in s:
                ch.snippets.append((ch.sec, s.rstrip(), out_txt))


def table_rows(t):
    head = [strip_tags(x).strip() for x in re.findall(r'<th[^>]*>(.*?)</th>', t, re.S)]
    rows = [re.findall(r'<td[^>]*>(.*?)</td>', r, re.S) for r in re.findall(r'<tr>(.*?)</tr>', t, re.S)]
    return head, [r for r in rows if len(r) == len(head)]


def main():
    nbs = sorted(p for p in SRC.glob('[0-9][0-9]_*.ipynb') if not p.name.startswith('00_'))
    if not nbs:
        sys.exit(f'No notebooks found in {SRC}')
    shutil.rmtree(OUT, ignore_errors=True)
    shutil.rmtree(IMG, ignore_errors=True)
    OUT.mkdir(parents=True)
    IMG.mkdir(parents=True)

    chapters = [Chapter(int(p.name[:2]), p) for p in nbs]
    # every section id first, so links to later chapters resolve too
    known = set()
    for c in chapters:
        sub = {}
        for cell in c.nb['cells']:
            if cell['cell_type'] != 'markdown':
                continue
            for ln in src(cell).split('\n'):
                m = re.match(r'^## (\d+)\.(\d+)\s', ln)
                if m:
                    cur = f's{c.n}-{m.group(2)}'
                    known.add(cur)
                    sub[cur] = 0
                elif ln.startswith('### ') and sub:
                    cur3 = list(sub)[-1]
                    sub[cur3] += 1
                    known.add(f'{cur3}-{sub[cur3]}')
    for c in chapters:
        build_chapter(c, known)

    manifest = dict(parts=[dict(key=k, name=nm, chapters=ns) for k, nm, ns in PARTS], chapters=[])
    search, nodes, edges, deps = [], [], {}, {}
    rnd = random.Random(7)
    flash, quiz = [], []
    for c in chapters:
        minutes = round(c.words / 200 + c.code * 0.6)
        manifest['chapters'].append(dict(n=c.n, title=c.title, scope=c.scope, covers='', part=PART_OF[c.n],
                                         sections=c.sections, code=c.code, figs=c.figs, words=c.words, minutes=minutes))
        (OUT / f'ch{c.n:02d}.json').write_text(json.dumps(dict(n=c.n, title=c.title, scope=c.scope, html=''.join(c.parts)),
                                                          ensure_ascii=False), encoding='utf-8')
        nodes.append(dict(id=f'c{c.n}', c=c.n, hub=1, t=c.title))
        for s in c.sections:
            nodes.append(dict(id=s['id'], c=c.n, hub=0, t=s['title']))
            x = re.sub(r'\s+', ' ', c.text.get(s['id'], '')).strip()
            search.append(dict(c=c.n, id=s['id'], num=s['num'], t=s['title'], x=x[:1500]))
        for a, b in c.refs:
            edges[(a, b)] = edges.get((a, b), 0) + 1
            to = int(re.match(r'[sc](\d+)', b).group(1))
            if to != c.n:
                d = deps.setdefault(str(c.n), {})
                d[str(to)] = d.get(str(to), 0) + 1
        # flashcards: one per numbered section, plus short "predict the output" cells
        for s in c.sections:
            if s['lvl'] == 3 and s['id'] in c.first_para and not re.search(r'Exercises|Cheat sheet|Common mistakes', s['title']):
                flash.append(dict(id=f'f{s["id"]}', c=c.n, sec=s['id'], type='concept',
                                  front=f"{s['num']} {s['title']}", back=c.first_para[s['id']]))
        for i, (sec, code, out) in enumerate(c.snippets):
            flash.append(dict(id=f'k{c.n}-{i}', c=c.n, sec=sec, type='code',
                              front=f'<code>{code_html(code)}</code>', back=esc(out)))
        # quizzes from tables: name the row from its other columns
        for sec, t in c.tables:
            head, rows = table_rows(t)
            if len(head) < 2 or len(rows) < 4:
                continue
            firsts = [r[0].strip() for r in rows]
            if len(set(firsts)) != len(firsts):
                continue
            for r in rows:
                others = [x for x in firsts if x != r[0].strip()]
                opts = rnd.sample(others, 3) + [r[0].strip()]
                rnd.shuffle(opts)
                quiz.append(dict(id=f'q{len(quiz)}', c=c.n, sec=sec, h0=head[0],
                                 clues=[[head[i], r[i].strip()] for i in range(1, len(head))],
                                 opts=opts, a=opts.index(r[0].strip())))

    # lay out the section network the same way as the other courses
    try:
        import networkx as nx
        g = nx.Graph()
        for nd in nodes:
            g.add_node(nd['id'])
            if not nd['hub']:
                g.add_edge(nd['id'], f"c{nd['c']}", weight=3)
        for (a, b), w in edges.items():
            g.add_edge(a, b, weight=w)
        for i in range(1, len(chapters)):
            g.add_edge(f'c{chapters[i - 1].n}', f'c{chapters[i].n}', weight=2)
        pos = nx.spring_layout(g, seed=7, weight='weight')
    except ImportError:
        pos = {}
    indeg = {}
    for (a, b), w in edges.items():
        indeg[b] = indeg.get(b, 0) + w
    for nd in nodes:
        x, y = pos.get(nd['id'], (0, 0))
        nd.update(x=round(float(x), 4), y=round(float(y), 4), **{'in': indeg.get(nd['id'], 0)})

    w = lambda name, obj: (OUT / name).write_text(json.dumps(obj, ensure_ascii=False), encoding='utf-8')
    w('manifest.json', manifest)
    w('graph.json', dict(nodes=nodes, edges=[[a, b, n] for (a, b), n in edges.items()], deps=deps))
    w('cards.json', dict(quiz=quiz, flash=flash))
    w('search.json', search)
    total = sum(x['minutes'] for x in manifest['chapters'])
    print(f"{len(chapters)} chapters, {len(search)} sections, {sum(c.code for c in chapters)} code cells, "
          f"{sum(c.figs for c in chapters)} figures, {len(flash)} flashcards, {len(quiz)} quiz questions, "
          f"{len(edges)} links, ~{total / 60:.1f} h")


if __name__ == '__main__':
    main()
