"""Convert the manuscript Markdown to a standalone HTML file for html-to-doc conversion.

Deliberately does NOT rewrite any prose: it only maps Markdown structure (headings, bold,
tables, numbered reference lists) to HTML and applies academic typography. Every character of
content is passed through unchanged, so the resulting .docx is the same manuscript, not a
regenerated one.
"""
import html
import re
import sys

SRC = r'E:\work\HistoPrognostics-main\_workspace\04_manuscript.md'
OUT = r'E:\work\HistoPrognostics-main\_workspace\04_manuscript_for_docx.html'


def inline(t):
    """Inline formatting. Escape first, then apply markers (markers are ASCII so safe).

    Escaped asterisks (\\*) are literal: protect them with a placeholder before emphasis
    parsing, otherwise two author initials or two footnote marks pair up as italics.
    """
    t = html.escape(t)
    t = t.replace('\\*', '@@AST@@')
    t = re.sub(r'`([^`]+)`', r'<code>\1</code>', t)
    t = re.sub(r'\*\*([^*]+)\*\*', r'<strong>\1</strong>', t)
    t = re.sub(r'(?<![\*\w])\*([^*\n]+)\*(?![\*\w])', r'<em>\1</em>', t)
    t = re.sub(r'(?<![\w_])_([^_\n]+)_(?![\w_])', r'<em>\1</em>', t)
    t = t.replace('@@AST@@', '*')
    return t


def is_table_row(line):
    s = line.strip()
    return s.startswith('|') and s.endswith('|') and s.count('|') >= 2


def split_row(line):
    return [c.strip() for c in line.strip().strip('|').split('|')]


def build_table(rows):
    """rows[0] = header, rows[1] = separator, rest = body."""
    head = split_row(rows[0])
    body = [split_row(r) for r in rows[2:]]
    out = ['<table>', '<thead><tr>']
    for c in head:
        out.append(f'<th>{inline(c)}</th>')
    out.append('</tr></thead><tbody>')
    for r in body:
        # pad/truncate to header width so the grid stays rectangular
        r = (r + [''] * len(head))[:len(head)]
        out.append('<tr>' + ''.join(f'<td>{inline(c)}</td>' for c in r) + '</tr>')
    out.append('</tbody></table>')
    return '\n'.join(out)


def convert(md):
    lines = md.splitlines()
    out = []
    i = 0
    in_ol = in_ul = False

    def close_lists():
        nonlocal in_ol, in_ul
        if in_ol:
            out.append('</ol>')
            in_ol = False
        if in_ul:
            out.append('</ul>')
            in_ul = False

    while i < len(lines):
        line = lines[i]
        s = line.strip()

        # table block
        if is_table_row(line) and i + 1 < len(lines) and re.match(r'^\|[\s:\-\|]+\|$', lines[i + 1].strip()):
            close_lists()
            block = []
            while i < len(lines) and is_table_row(lines[i]):
                block.append(lines[i])
                i += 1
            out.append(build_table(block))
            continue

        if not s:
            close_lists()
            i += 1
            continue

        # horizontal rule
        if re.match(r'^-{3,}$', s):
            close_lists()
            out.append('<hr/>')
            i += 1
            continue

        # headings
        m = re.match(r'^(#{1,6})\s+(.*)$', s)
        if m:
            close_lists()
            lvl = len(m.group(1))
            txt = m.group(2)
            # the first H1 is a draft banner, not the paper title -> render as small note
            if lvl == 1 and txt.lower().startswith('manuscript draft'):
                out.append(f'<p class="draftnote">{inline(txt)}</p>')
            else:
                out.append(f'<h{lvl}>{inline(txt)}</h{lvl}>')
            i += 1
            continue

        # ordered list (references: "1. Author...")
        m = re.match(r'^(\d+)\.\s+(.*)$', s)
        if m:
            if not in_ol:
                close_lists()
                out.append('<ol>')
                in_ol = True
            # preserve the printed number so reference numbers match the manuscript
            out.append(f'<li value="{m.group(1)}">{inline(m.group(2))}</li>')
            i += 1
            continue

        # unordered list
        m = re.match(r'^[-*]\s+(.*)$', s)
        if m:
            if not in_ul:
                close_lists()
                out.append('<ul>')
                in_ul = True
            out.append(f'<li>{inline(m.group(1))}</li>')
            i += 1
            continue

        # the paper title line: **Title:** ... -> real H1 so it reads as the title in Word
        if s.startswith('**Title:**'):
            close_lists()
            out.append(f'<h1 class="papertitle">{inline(s[len("**Title:**"):].strip())}</h1>')
            i += 1
            continue

        # paragraph
        close_lists()
        buf = [s]
        i += 1
        while i < len(lines):
            nxt = lines[i]
            ns = nxt.strip()
            if (not ns or re.match(r'^#{1,6}\s', ns) or is_table_row(nxt)
                    or re.match(r'^-{3,}$', ns) or re.match(r'^(\d+)\.\s', ns)
                    or re.match(r'^[-*]\s', ns)):
                break
            buf.append(ns)
            i += 1
        out.append(f'<p>{inline(" ".join(buf))}</p>')

    close_lists()
    return '\n'.join(out)


CSS = """
@page { size: A4; margin: 2.2cm 2.0cm; }
body { font-family: "Times New Roman", "Songti SC", serif; font-size: 12pt;
       line-height: 1.55; color: #111; }
h1.papertitle { font-size: 17pt; text-align: left; margin: 6pt 0 12pt; }
h1 { font-size: 17pt; font-weight: bold; margin: 18pt 0 10pt; line-height: 1.3; }
h2 { font-size: 14pt; font-weight: bold; margin: 16pt 0 8pt; }
h3 { font-size: 12.5pt; font-weight: bold; margin: 13pt 0 6pt; }
h4 { font-size: 12pt; font-weight: bold; font-style: italic; margin: 11pt 0 5pt; }
p  { margin: 0 0 8pt; text-align: justify; }
p.draftnote { font-size: 9pt; color: #777; font-style: italic; margin-bottom: 12pt; }
strong { font-weight: bold; }
em { font-style: italic; }
code { font-family: "Courier New", monospace; font-size: 10.5pt; }
hr { border: none; border-top: 0.5pt solid #bbb; margin: 14pt 0; }
table { border-collapse: collapse; width: 100%; margin: 10pt 0 12pt; font-size: 10pt; }
th, td { border: 0.5pt solid #888; padding: 3.5pt 5pt; text-align: left; vertical-align: top; }
th { background: #f0f0f0; font-weight: bold; }
ol, ul { margin: 0 0 8pt 0; padding-left: 22pt; }
li { margin-bottom: 3.5pt; text-align: justify; font-size: 10.5pt; }
"""


def main():
    md = open(SRC, encoding='utf-8').read()
    body = convert(md)
    doc = f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"/>
<title>Manuscript</title><style>{CSS}</style></head>
<body>
{body}
</body></html>"""
    open(OUT, 'w', encoding='utf-8').write(doc)
    print(f'wrote {OUT}')
    print(f'  source chars: {len(md)}  |  html chars: {len(doc)}')
    # sanity: count structural elements so nothing is silently dropped
    for tag in ('<h1>', '<h2>', '<h3>', '<table>', '<li'):
        src_marker = {'<h3>': '### ', '<h2>': '## ', '<h1>': '# ', '<table>': '|', '<li': None}[tag]
        print(f'  {tag:10s} {doc.count(tag):3d}' + (f'   (md markers: {md.count(src_marker)})' if src_marker else ''))


if __name__ == '__main__':
    main()
