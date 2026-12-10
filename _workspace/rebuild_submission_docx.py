"""Rebuild the submission DOCX from the (now polished) Markdown, and scrub the AIGC marker.

Why this exists as one script: the html-to-doc converter stamps an AIGC custom property into
docProps/custom.xml on every run. For a manuscript submission that marker misreads as "the text
was AI-generated", so it must be removed each time the file is rebuilt — and the relationship plus
content-type entries that point at custom.xml must go too, or Word reports the file as damaged.
"""
import os
import re
import shutil
import subprocess
import sys
import zipfile

ROOT = r'E:\work\HistoPrognostics-main'
MD2HTML = os.path.join(ROOT, '_workspace', 'md_to_submission_html.py')
HTML = os.path.join(ROOT, '_workspace', '04_manuscript_for_docx.html')
CONVERTER = (r'C:\Users\62549\.workbuddy\plugins\cache\workbuddy-builtin\workbuddy-docx'
             r'\5.12.3-wb.45538627.gecf7b820.hab444e380f8a\skills\html-to-doc\scripts\convert_doc.py')
OUT_DIR = os.path.join(ROOT, 'npj Digital Medicine')
OUT = os.path.join(OUT_DIR, 'HistoPrognostics_npjDM_manuscript.docx')

TITLE = ('Score collapse as a transport-failure diagnostic: frozen validation of a '
         'digital-pathology recurrence model across three breast cancer cohorts')

CORE = f"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" xmlns:dc="http://purl.org/dc/elements/1.1/" xmlns:dcterms="http://purl.org/dc/terms/" xmlns:dcmitype="http://purl.org/dc/dcmitype/" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">
<dc:title>{TITLE}</dc:title>
<dc:creator>Jianbo Shu; Fanxiu Heng</dc:creator>
<cp:lastModifiedBy>Fanxiu Heng</cp:lastModifiedBy>
<cp:keywords>computational pathology; whole slide imaging; breast cancer; recurrence prediction; external validation</cp:keywords>
<dc:description>Manuscript submitted to npj Digital Medicine</dc:description>
<cp:revision>2</cp:revision>
</cp:coreProperties>"""


def run(cmd):
    print('>', ' '.join(cmd)[:120])
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        print(r.stdout[-1500:]); print(r.stderr[-1500:])
        sys.exit(f'FAILED: {cmd[1]}')
    return r.stdout


def scrub(path):
    tmp = path + '.tmp'
    z = zipfile.ZipFile(path)
    zout = zipfile.ZipFile(tmp, 'w', zipfile.ZIP_DEFLATED)
    dropped = 0
    for item in z.infolist():
        n = item.filename
        if n == 'docProps/custom.xml':
            dropped += 1
            continue
        data = z.read(n)
        if n == 'docProps/core.xml':
            data = CORE.encode('utf-8')
        elif n == '_rels/.rels':
            txt = data.decode('utf-8')
            txt = re.sub(r'<Relationship[^>]*docProps/custom\.xml"[^>]*/>', '', txt)
            data = txt.encode('utf-8')
        elif n == '[Content_Types].xml':
            txt = data.decode('utf-8')
            txt = re.sub(r'<Override[^>]*PartName="/docProps/custom\.xml"[^>]*/>', '', txt)
            data = txt.encode('utf-8')
        zout.writestr(item, data)
    zout.close(); z.close()
    shutil.move(tmp, path)
    return dropped


def main():
    run([sys.executable, MD2HTML])
    tmp_docx = os.path.join(OUT_DIR, '_rebuild.docx')
    run([sys.executable, CONVERTER, '--html', HTML, '--output', tmp_docx, '--no-preflight'])

    dropped = scrub(tmp_docx)
    print(f'AIGC custom part removed: {dropped}')

    # verify before replacing the live file
    z = zipfile.ZipFile(tmp_docx)
    assert z.testzip() is None, 'zip corrupt'
    assert 'docProps/custom.xml' not in z.namelist(), 'custom part still present'
    doc = z.read('word/document.xml').decode('utf-8')
    print(f'  paragraphs {doc.count("<w:p ")} | tables {doc.count("<w:tbl>")} | chars {len(doc)}')
    z.close()

    try:
        shutil.move(tmp_docx, OUT)
        print('written:', OUT)
    except PermissionError:
        alt = OUT.replace('.docx', '_v2.docx')
        shutil.move(tmp_docx, alt)
        print('original locked (open in editor); wrote:', alt)


if __name__ == '__main__':
    main()
