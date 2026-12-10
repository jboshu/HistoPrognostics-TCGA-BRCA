"""Verify the manuscript's 27 references against Crossref.

Strategy (per nature-ref-verifier): for entries with a DOI, resolve it first - a 404 means the DOI
itself is wrong, and a 200 whose title/authors disagree means the DOI points at a different paper
(the most common real-world error). For entries without a DOI, search Crossref bibliographically
and compare the top hit field by field.

Output: a structured report with Critical / Warning / Info tiers.
"""
import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request

MD = r'E:\work\HistoPrognostics-main\_workspace\04_manuscript.md'
OUT = r'E:\work\HistoPrognostics-main\_workspace\ref_verification_2026-12-10.md'
UA = 'HistoPrognostics-refcheck/1.0 (mailto:18909024022@163.com)'


def load_refs():
    t = open(MD, encoding='utf-8').read()
    block = t.split('## References')[1].split('## Supplementary')[0]
    refs = {}
    for line in block.splitlines():
        m = re.match(r'^(\d+)\.\s+(.+)$', line.strip())
        if m:
            refs[int(m.group(1))] = m.group(2).strip()
    return refs


def fetch(url, tries=3):
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={'User-Agent': UA})
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.loads(r.read())
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return {'_http': 404}
            time.sleep(1.5 * (i + 1))
        except Exception:
            time.sleep(1.5 * (i + 1))
    return None


def by_doi(doi):
    return fetch('https://api.crossref.org/works/' + urllib.parse.quote(doi))


def by_query(text, rows=3):
    q = urllib.parse.urlencode({'query.bibliographic': text, 'rows': rows,
                                'select': 'DOI,title,author,issued,volume,page,container-title,issue'})
    return fetch('https://api.crossref.org/works?' + q)


def norm(s):
    return re.sub(r'[^a-z0-9]+', ' ', (s or '').lower()).strip()


def first_surname(authors):
    if not authors:
        return ''
    a = authors[0]
    return (a.get('family') or a.get('name') or '').strip()


def parse_ref(txt):
    """Pull DOI, year, volume, page out of the plain-text reference."""
    doi = None
    m = re.search(r'doi:\s*(10\.\S+)', txt, re.I)
    if m:
        doi = m.group(1).rstrip('.')
    year = None
    m = re.search(r'\b(19|20)\d{2}\b', txt)
    if m:
        year = m.group(0)
    vol = page = None
    m = re.search(r'\b\d{4};(\d+)(?:\((\d+)\))?:([\w\.\u2013\-]+)', txt)
    if m:
        vol, page = m.group(1), m.group(3)
    else:
        m = re.search(r'\b(\d+)\((\d+)\):([\w\.\u2013\-]+)', txt)
        if m:
            vol, page = m.group(1), m.group(3)
    return doi, year, vol, page


def main():
    refs = load_refs()
    print(f'loaded {len(refs)} references\n', flush=True)
    results = []

    for n in sorted(refs):
        txt = refs[n]
        doi, year, vol, page = parse_ref(txt)
        rec = dict(n=n, text=txt, doi=doi, year=year, vol=vol, page=page,
                   status='', issues=[], matched=None)

        if doi:
            d = by_doi(doi)
            if d is None:
                rec['status'] = 'UNVERIFIABLE'
                rec['issues'].append(('Critical', 'Crossref 请求失败（网络）', '-', '-'))
            elif d.get('_http') == 404:
                rec['status'] = 'NEEDS FIX'
                rec['issues'].append(('Critical', 'DOI 无法解析（404）', doi, 'DOI 本身错误'))
            else:
                m = d['message']
                rec['matched'] = dict(
                    title=(m.get('title') or [''])[0],
                    vol=m.get('volume'), page=m.get('page'), issue=m.get('issue'),
                    year=str((m.get('issued', {}).get('date-parts') or [['']])[0][0]),
                    author=first_surname(m.get('author')),
                    journal=(m.get('container-title') or [''])[0],
                    doi=m.get('DOI'),
                )
                rec['status'] = 'VERIFIED'
                mm = rec['matched']
                # title overlap check
                tc = norm(mm['title'])
                if tc and not any(w in norm(txt) for w in tc.split()[:3] if len(w) > 4):
                    rec['issues'].append(('Critical', 'DOI 指向的标题与本条不符', tc[:60], norm(txt)[:60]))
                if vol and mm['vol'] and vol != str(mm['vol']):
                    rec['issues'].append(('Warning', '卷号不一致', vol, str(mm['vol'])))
                if page and mm['page'] and norm(page) != norm(mm['page']):
                    rec['issues'].append(('Warning', '页码不一致', page, str(mm['page'])))
                if year and mm['year'] and year != mm['year']:
                    rec['issues'].append(('Warning', '年份不一致', year, mm['year']))
        else:
            # no DOI -> bibliographic search
            q = re.sub(r'\s+\*\(.*?\)\*', '', txt)
            q = re.split(r'\b(?:In:|arXiv|medRxiv)', q)[0]
            d = by_query(q[:220])
            if not d or not d.get('message', {}).get('items'):
                rec['status'] = 'UNVERIFIABLE'
                rec['issues'].append(('Info', 'Crossref 无匹配（会议摘要/预印本常见）', '-', '-'))
            else:
                it = d['message']['items'][0]
                mm = dict(title=(it.get('title') or [''])[0], vol=it.get('volume'),
                          page=it.get('page'), year=str((it.get('issued', {}).get('date-parts') or [['']])[0][0]),
                          author=first_surname(it.get('author')), doi=it.get('DOI'),
                          journal=(it.get('container-title') or [''])[0])
                rec['matched'] = mm
                ok_title = bool(mm['title']) and any(
                    w in norm(txt) for w in norm(mm['title']).split()[:3] if len(w) > 4)
                ok_author = mm['author'] and mm['author'].lower() in norm(txt)
                if ok_title and ok_author:
                    rec['status'] = 'VERIFIED'
                    if vol and mm['vol'] and vol != str(mm['vol']):
                        rec['issues'].append(('Warning', '卷号不一致', vol, str(mm['vol'])))
                    if page and mm['page'] and norm(page) != norm(mm['page']):
                        rec['issues'].append(('Warning', '页码不一致', page, str(mm['page'])))
                    if year and mm['year'] and year != mm['year']:
                        rec['issues'].append(('Warning', '年份不一致', year, mm['year']))
                elif ok_title:
                    rec['status'] = 'CHECK'
                    rec['issues'].append(('Warning', '标题匹配但首作者不符',
                                          mm['author'], '（见稿件）'))
                else:
                    rec['status'] = 'CHECK'
                    rec['issues'].append(('Warning', 'Crossref 首条匹配度低，需人工确认',
                                          mm['title'][:60], '（见稿件）'))
        print(f"[{n}] {rec['status']:12s} {rec['issues'][0][1] if rec['issues'] else 'ok'}", flush=True)
        results.append(rec)
        time.sleep(0.4)

    # ---- report ----
    crit = [r for r in results if any(i[0] == 'Critical' for i in r['issues'])]
    warn = [r for r in results if any(i[0] == 'Warning' for i in r['issues'])]
    unv = [r for r in results if r['status'] == 'UNVERIFIABLE']
    ok = [r for r in results if r['status'] == 'VERIFIED' and not r['issues']]

    lines = ['# 参考文献验证报告（Crossref）', '',
             f'生成时间：2026-12-10 | 条目数：{len(results)}', '',
             '## 汇总', '',
             f'- ✅ Verified（无差异）：{len(ok)}',
             f'- ⚠️ 有 Warning（建议核对）：{len(warn)}',
             f'- ❌ Critical（必须修正）：{len(crit)}',
             f'- ❓ Unverifiable（Crossref 无记录）：{len(unv)}', '']
    if crit:
        lines += ['## ❌ 必须修正', '', '| # | 问题 | 稿件值 | Crossref 值 |', '|---|---|---|---|']
        for r in crit:
            for sev, msg, cur, cor in r['issues']:
                if sev == 'Critical':
                    lines.append(f"| [{r['n']}] | {msg} | {cur} | {cor} |")
        lines.append('')
    if warn:
        lines += ['## ⚠️ 建议核对', '', '| # | 问题 | 稿件值 | Crossref 值 |', '|---|---|---|---|']
        for r in warn:
            for sev, msg, cur, cor in r['issues']:
                if sev == 'Warning':
                    lines.append(f"| [{r['n']}] | {msg} | {cur} | {cor} |")
        lines.append('')
    if unv:
        lines += ['## ❓ 无 Crossref 记录', '']
        for r in unv:
            lines.append(f"- [{r['n']}] {r['text'][:110]}")
        lines.append('')
    lines += ['## 逐条明细', '', '| # | 状态 | 首作者 | 年 | 卷 | 页码 | 匹配到的标题 |', '|---|---|---|---|---|---|---|']
    for r in results:
        m = r['matched'] or {}
        lines.append(f"| {r['n']} | {r['status']} | {m.get('author','-')} | {m.get('year','-')} | "
                     f"{m.get('vol','-')} | {m.get('page','-')} | {str(m.get('title','-'))[:52]} |")

    open(OUT, 'w', encoding='utf-8').write('\n'.join(lines))
    print(f'\n✅ {len(ok)} | ⚠️ {len(warn)} | ❌ {len(crit)} | ❓ {len(unv)}')
    print('report ->', OUT)


if __name__ == '__main__':
    main()
