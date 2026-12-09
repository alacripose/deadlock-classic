"""The family prose gate: one rule set, one detector, every project.

This file is the gate of record for the family.  It lives in the fundamentals
project on the owner's instruction of 2026-12-01, so the rules are not restated
per project and cannot drift between them.

Owner decisions of 2026-12-01, recorded here with the conflict they settled:

    sentence        18 words      portal-shell/ui_prose.py enforced 18, four other
                                  gates enforced 24
    paragraph        3 sentences  only one source stated it, no conflict
    ui words        12 words      three gates said 18
    ui characters   56 chars      the two prior values were 72 and 92; the owner
                                  set 56, which is tighter than both
    fixture         scanned       prose_check.py and brass-meridian/prose.mjs
                                  skipped it; the owner confirmed it is prose
    floor           per project   one floor would let a large project hide a
                                  blinded extractor in a small one
    gate of record  this project  neither portal-shell nor popit-shell

Refusals, each named:
    prose-refused              a sentence, paragraph or label broke a budget
    gate-blinded               the extractor read fewer strings than the floor
    project-unreached          the project root is not on this machine
    no-prose-surface           the project carries no document, page or copy dir

A project is read up to MAX_FILES_PER_PROJECT files of at most MAX_FILE_BYTES
each.  Reaching the cap is recorded as capped, never hidden, so a large tree
cannot silently stand for a complete read.
    debian-transport-not-in-this-driver   a Debian project, named not dropped
"""
from __future__ import annotations

import argparse
import json
import os
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parents[1]
INVENTORY = ROOT / 'inventory.json'
OUTPUT = ROOT / 'gate-run.json'
SCHEMA = 'prose-fundamentals.gate/1'
MAX_SENTENCE_WORDS = 18
MAX_PARAGRAPH_SENTENCES = 3
MAX_UI_WORDS = 12
MAX_UI_CHARS = 56
DECIDED = {'decided': '2026-12-01', 'by': 'owner', 'conflicts': 6,
           'sentence': MAX_SENTENCE_WORDS, 'paragraph': MAX_PARAGRAPH_SENTENCES,
           'ui_words': MAX_UI_WORDS, 'ui_chars': MAX_UI_CHARS,
           'fixture': 'scanned', 'floor': 'per-project', 'gate': 'prose-fundamentals'}

TEXT_SUFFIXES = {'.py', '.mjs', '.js', '.ts', '.go', '.html', '.htm', '.json', '.md', '.txt'}
MAX_FILES_PER_PROJECT = 400
MAX_FILE_BYTES = 200000
BANNED_WORDS = (
    'actually basically bespoke carefully comprehensive crucial curated delve easily '
    'effortless elevate embark empower extremely foster harness highly holistic innovative '
    'intentionally intricate landscape leverage literally meticulous myriad navigate '
    'optimize paradigm pivotal plethora powerful profound purposefully quickly really '
    'realm remarkable revolutionary robust seamless simply streamline synergy tapestry '
    'testament thoughtfully transformative truly underscore unleash unlock unparalleled '
    'utilize very vibrant'
).split()
BANNED_PHRASES = (
    'a testament to|a variety of|a wide range of|at its core|at the end of the day|'
    'dive into|embark on|everything you need|if you want to|in order to|in the realm of|'
    'in today s|is not just|it is important to note|it is worth noting|needless to say|'
    'not just|not only|please note|the fact that|the key is|this is where|'
    'when it comes to|without having to|you will find'
).split('|')
BANNED_RE = re.compile('(?<![A-Za-z0-9_])(' + '|'.join(re.escape(word) for word in BANNED_WORDS) + ')(?![A-Za-z0-9_])')
VOICE = ('you can', 'lets you', 'use this to', 'this will', 'so you')
CODE_SPAN = re.compile(r'`[^`]*`')
EM_DASHES = (chr(8212), chr(8211))
PAIRS = (('(', ')'), ('[', ']'), ('{', '}'))
REPEAT = re.compile("[A-Za-z0-9']+")
TOKEN = re.compile('[A-Za-z]+[0-9][A-Za-z0-9]*')
SPACING = re.compile(r' {2,}| [,.;:!?]')
SENTENCE_SPLIT = re.compile(r'(?<=[.!?])\s+')


def read_aloud(text):
    """The read-aloud detector: one issue per rule per string, prose only.

    A code span becomes the word code, which is one atomic token, so a rule never
    sees the spacing a stripped span would leave behind.  A string shorter than
    three words is a label or a fragment, not a sentence read aloud, so it is not
    put through these rules at all.
    """
    prepared = CODE_SPAN.sub('code', text)
    words = REPEAT.findall(prepared)
    if len(words) < 3:
        match = TOKEN.search(prepared)
        return [{'code': 'read-aloud: token', 'detail': match.group(0)}] if match else []
    issues, seen = [], set()

    def add(code, detail):
        if code not in seen:
            seen.add(code)
            issues.append({'code': code, 'detail': detail})

    for index in range(1, len(words)):
        now, before = words[index].lower(), words[index - 1].lower()
        if now == before and len(now) > 1 and now != 'code':
            add('read-aloud: repeated-word', words[index])
    for opener, closer in PAIRS:
        if prepared.count(opener) != prepared.count(closer):
            add('read-aloud: unbalanced', opener + closer)
    symbols = sorted(set(prepared) & set('@#%&*_{}<>|~^='))
    if symbols:
        add('read-aloud: symbol', ' '.join(symbols))
    match = SPACING.search(prepared)
    if match:
        add('read-aloud: spacing', repr(match.group(0)))
    match = TOKEN.search(prepared)
    if match:
        add('read-aloud: token', match.group(0))
    return issues


QUOTED = re.compile(r'"([^"\n]*)"|\'([^\'\n]*)\'|`([^`]*)`')
HTML_COPY = re.compile(r'(?:title|alt|placeholder|aria-label)="([^"]*)"', re.I)


def py_strings(path):
    import ast
    try:
        tree = ast.parse(path.read_text(encoding='utf-8', errors='replace'))
    except (SyntaxError, ValueError):
        return []
    out = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and isinstance(node.value, str) and node.value.strip():
            out.append((getattr(node, 'lineno', 0), node.value, True))
    return out


def quoted_strings(path):
    text = path.read_text(encoding='utf-8', errors='replace')
    text = re.sub(r'/\*.*?\*/', ' ', text, flags=re.S)
    text = re.sub(r'//[^\n]*', ' ', text)
    out = []
    for number, line in enumerate(text.splitlines(), 1):
        for match in QUOTED.finditer(line):
            value = next(group for group in match.groups() if group is not None)
            if value.strip():
                out.append((number, value, True))
    return out


def html_strings(path):
    text = path.read_text(encoding='utf-8', errors='replace')
    text = re.sub(r'(?is)<(script|style)[^>]*>.*?</\1>', ' ', text)
    out = []
    for number, line in enumerate(text.splitlines(), 1):
        for match in HTML_COPY.finditer(line):
            out.append((number, match.group(1), True))
        nodes = re.sub(r'(?s)<[^>]+>', ' ', line)
        if nodes.strip():
            out.append((number, nodes, True))
    return out


def json_strings(path):
    try:
        value = json.loads(path.read_text(encoding='utf-8', errors='replace'))
    except (ValueError, OSError):
        return []
    out = []

    def walk(node):
        if isinstance(node, str):
            if node.strip():
                out.append((0, node, True))
        elif isinstance(node, dict):
            for item in node.values():
                walk(item)
        elif isinstance(node, list):
            for item in node:
                walk(item)

    walk(value)
    return out


def markdown_lines(path):
    """Prose paragraphs, with hard wraps joined and structure markers stripped.

    A line is not a sentence.  Joining a wrapped block before measuring is what
    lets the sentence and paragraph budgets see the paragraph a reader sees.
    """
    out, block, start, fenced = [], [], 0, False

    def flush():
        if block:
            joined = ' '.join(block).strip()
            if joined:
                out.append((start, joined, False))
            block.clear()

    for number, raw in enumerate(path.read_text(encoding='utf-8', errors='replace').splitlines(), 1):
        line = raw.strip()
        if line.startswith('```'):
            fenced = not fenced
            flush()
            continue
        if fenced or not line:
            continue
        if line.startswith('|'):
            flush()
            for cell in line.strip('|').split('|'):
                cell = cell.strip()
                if cell and set(cell) - set('-: '):
                    out.append((number, cell, False))
            continue
        heading = re.match(r'^#{1,6}\s+(.*)$', line)
        if heading:
            flush()
            out.append((number, heading.group(1).strip(), False))
            continue
        item = re.match(r'^(?:[-*+]|\d+[.)]|>)\s+(.*)$', line)
        if item:
            flush()
            block.append(item.group(1).strip())
            start = number
            flush()
            continue
        cleaned = re.sub(r'\[([^\]]+)\]\([^)]+\)', r'\1', line)
        cleaned = cleaned.replace('**', '').replace('__', '')
        if not block:
            start = number
        block.append(cleaned)
    flush()
    return out


def extract(path):
    suffix = path.suffix.lower()
    if suffix == '.py':
        return py_strings(path)
    if suffix in ('.mjs', '.js', '.ts', '.go'):
        return quoted_strings(path)
    if suffix in ('.html', '.htm'):
        return html_strings(path)
    if suffix == '.json':
        return json_strings(path)
    if suffix in ('.md', '.txt'):
        return markdown_lines(path)
    return []


def check_text(number, raw_text, is_copy):
    findings = []
    if len(raw_text.strip()) < 2:
        return findings
    text = CODE_SPAN.sub('code', raw_text)
    low = text.lower()
    if any(dash in text for dash in EM_DASHES):
        findings.append((number, 'no-dash', 'em or en dash'))
    if ';' in text:
        findings.append((number, 'no-semicolon', text[:70]))
    for hit in sorted({match.group(0) for match in BANNED_RE.finditer(low)}):
        findings.append((number, 'word: ' + hit, text[:70]))
    for phrase in BANNED_PHRASES:
        if phrase and phrase in low:
            findings.append((number, 'phrase: ' + phrase, text[:70]))
    for phrase in VOICE:
        if phrase in low:
            findings.append((number, 'voice: ' + phrase, text[:70]))
    sentences = [part for part in SENTENCE_SPLIT.split(text) if part.strip()]
    for sentence in sentences:
        count = len(sentence.split())
        if count > MAX_SENTENCE_WORDS:
            findings.append((number, 'sentence-budget %d' % count, sentence[:70]))
    if len(sentences) > MAX_PARAGRAPH_SENTENCES:
        findings.append((number, 'paragraph-budget %d' % len(sentences), text[:70]))
    if is_copy:
        words = len(text.split())
        if words > MAX_UI_WORDS or len(text) > MAX_UI_CHARS:
            findings.append((number, 'ui-budget %dw/%dc' % (words, len(text)), text[:70]))
    for issue in read_aloud(text):
        findings.append((number, issue['code'], issue['detail']))
    return findings


COPY_DIRS = {'ui', 'cmd', 'templates', 'copy', 'strings', 'web',
             'locales', 'locale', 'i18n', 'lang', 'messages'}
COPY_PREFIXES = ('ui_', 'copy_', 'strings_', 'labels')


def drawn_surface(path):
    """A drawn string is copy on a surface a person sees, not every literal."""
    if path.suffix.lower() in ('.html', '.htm'):
        return True
    return bool({part.lower() for part in path.parts} & COPY_DIRS)


def prose_surface(path):
    """Where prose lives: documents, drawn pages, and declared copy files.

    A string literal in test code or an identifier table is not prose, so the
    gate never reads it.  Reading every literal is what turned a rule set into a
    noise machine, and it also made a pass over 55 projects take minutes.
    """
    suffix = path.suffix.lower()
    if suffix in ('.md', '.txt') or suffix in ('.html', '.htm'):
        return True
    if {part.lower() for part in path.parts} & COPY_DIRS:
        return True
    return path.name.lower().startswith(COPY_PREFIXES)


def scan_file(path):
    """Return the findings, the drawn copy strings, and the prose strings read.

    The floor is applied to prose strings, not to drawn copy.  A project whose
    prose is documents has no labels at all, and calling that a blinded extractor
    was the gate's own error, not the project's.
    """
    if not prose_surface(path):
        return [], 0, 0
    items = extract(path)
    drawn = drawn_surface(path)
    findings, copy_strings = [], 0
    for number, text, is_copy in items:
        if is_copy and drawn:
            copy_strings += 1
        findings.extend(check_text(number, text, is_copy and drawn))
    return findings, copy_strings, len(items)


PRUNE = {'node_modules', '.git', '.venv', 'venv', '__pycache__', 'dist', 'build',
         '.next', 'coverage', 'vendor', 'target', 'runlogs', '.cache', 'tmp',
         'site-packages', '.mypy_cache', '.pytest_cache'}


def project_files(root):
    """Prose surfaces, not build output, dependency trees or run logs.

    os.walk prunes the directory names in place, so a dependency tree is never
    entered at all.  rglob would recurse through it and filter afterwards, which
    is the difference between seconds and minutes on a large project.
    """
    base = pathlib.Path(root)
    if not base.exists():
        return
    for current, dirnames, filenames in os.walk(base):
        dirnames[:] = [name for name in dirnames if name.lower() not in PRUNE]
        for name in filenames:
            if pathlib.Path(name).suffix.lower() in TEXT_SUFFIXES:
                yield pathlib.Path(current) / name


def scan_project(root, floor=1):
    root = pathlib.Path(root)
    if not root.is_dir():
        return {'root': str(root), 'state': 'project-unreached', 'code': 'project-unreached',
                'files': 0, 'prose_files': 0, 'prose_strings': 0,
                'copy_strings': 0, 'findings': 0, 'sample': []}
    files = 0
    prose_files = 0
    copy_strings = 0
    prose_strings = 0
    total = 0
    capped = False
    skipped_large = 0
    sample = []
    for path in project_files(root):
        if files >= MAX_FILES_PER_PROJECT:
            capped = True
            break
        try:
            if path.stat().st_size > MAX_FILE_BYTES:
                skipped_large += 1
                continue
        except OSError:
            continue
        files += 1
        if prose_surface(path):
            prose_files += 1
        found, counted, read = scan_file(path)
        copy_strings += counted
        prose_strings += read
        total += len(found)
        for number, code, detail in found[:6]:
            if len(sample) < 40:
                sample.append({'file': str(path.relative_to(root)).replace(chr(92), '/'),
                               'line': number, 'code': code, 'detail': detail})
    if prose_files == 0:
        return {'root': str(root), 'state': 'no-prose', 'code': 'no-prose-surface',
                'partial': capped or skipped_large > 0,
                'files': files, 'prose_files': 0, 'prose_strings': 0,
                'copy_strings': 0, 'floor': floor,
                'findings': 0, 'sample': [], 'capped': capped,
                'skipped_large': skipped_large}
    partial = capped or skipped_large > 0
    if prose_strings < floor:
        return {'root': str(root), 'state': 'refused', 'code': 'gate-blinded',
                'prose_files': prose_files, 'prose_strings': prose_strings,
                'partial': partial,
                'files': files, 'copy_strings': copy_strings, 'floor': floor,
                'findings': total, 'sample': sample, 'capped': capped,
                'skipped_large': skipped_large}
    return {'root': str(root), 'state': 'pass' if total == 0 else 'refused',
            'code': '' if total == 0 else 'prose-refused', 'prose_files': prose_files,
            'prose_strings': prose_strings, 'partial': partial,
            'files': files, 'copy_strings': copy_strings, 'floor': floor,
            'findings': total, 'sample': sample, 'capped': capped,
            'skipped_large': skipped_large}


EXPAND = {'<drive-F>': 'F:', '<home>': 'C:/Users/ala', '<legacy-home>': 'D:/Users/alacrity'}


def resolve(root):
    text = str(root or '')
    for token, value in EXPAND.items():
        text = text.replace(token, value)
    return text.replace(chr(92), '/')


def family(floors=None):
    inventory = json.loads(INVENTORY.read_text(encoding='utf-8'))
    projects = inventory.get('projects') or []
    rows = []
    partial = ROOT / 'gate-run.partial.json'
    for project in projects:
        root = resolve(project.get('roster_root') or project.get('root') or '')
        floor = int((floors or {}).get(project.get('name'), 1))
        row = scan_project(root, floor)
        row['name'] = project.get('name')
        rows.append(row)
        partial.write_text(json.dumps({'schema': SCHEMA, 'done': len(rows),
                                       'total': len(projects), 'projects': rows},
                                      indent=2, sort_keys=True), encoding='utf-8')
    debian = []
    for item in inventory.get('debian') or []:
        debian.append({'name': item.get('name'), 'root': item.get('root'),
                       'state': 'refused', 'code': 'debian-transport-not-in-this-driver',
                       'files': 0, 'copy_strings': 0, 'findings': 0})
    counts, codes = {}, {}
    for row in rows + debian:
        counts[row['state']] = counts.get(row['state'], 0) + 1
        if row['code']:
            codes[row['code']] = codes.get(row['code'], 0) + 1
    body = {'schema': SCHEMA, 'decided': DECIDED, 'counts': counts, 'codes': codes,
            'capped': [row['name'] for row in rows if row.get('capped')],
            'partial': [row['name'] for row in rows if row.get('partial')],
            'skipped_large': sum(row.get('skipped_large', 0) for row in rows),
            'at': __import__('datetime').datetime.now().astimezone().isoformat(timespec='seconds'),
            'projects': rows, 'debian': debian,
            'projects_total': len(rows) + len(debian),
            'gate': str(pathlib.Path(__file__).resolve())}
    OUTPUT.write_text(json.dumps(body, indent=2, sort_keys=True), encoding='utf-8')
    return body


REWRITES = ((chr(8212), ', '), (chr(8211), ', '), (';', '.'))


def rewrite(text):
    """The rewrite path, merged from the family rewrite tools.

    Only substitutions that cannot change meaning are applied.  A budget breach
    is not rewritten, because cutting a sentence to fit is an author's decision,
    so the caller gets the revised text and the gate still reports the budget.
    """
    after = text
    for old, new in REWRITES:
        after = after.replace(old, new)
    after = re.sub(r'\s+([,.;:!?])', r'\1', after)
    after = re.sub(r' {2,}', ' ', after)
    return {'before': text, 'after': after, 'changed': after != text}


def scan(paths):
    """The devkit seam: hits shaped as rule and text, plus the strings read."""
    hits, seen = [], 0
    for path in paths:
        found, _, read = scan_file(pathlib.Path(path))
        seen += read
        for number, code, detail in found:
            hits.append({'file': str(path), 'line': number, 'rule': code, 'text': detail})
    return hits, seen


SELFTEST_PAGE = ('<p>This label carries fourteen words which is over the twelve word '
                 'budget for a drawn surface</p>')
SELFTEST_DOC = ('This sentence runs across two hard wrapped lines and it keeps going well '
                'past the eighteen word budget here.')
SELFTEST_CODE = 'SQL = "select a from b; delete from c"'


def control_bytes():
    """Bytes below a tab that no source file should carry, the mark of a mangled escape."""
    data = pathlib.Path(__file__).resolve().read_bytes()
    return sorted({byte for byte in data if byte < 9})


def selftest():
    """Three planted cases the gate must get right, plus the code case it must not read."""
    import tempfile
    with tempfile.TemporaryDirectory() as folder:
        base = pathlib.Path(folder)
        (base / 'page.html').write_text(SELFTEST_PAGE, encoding='utf-8')
        (base / 'doc.md').write_text(SELFTEST_DOC + chr(10), encoding='utf-8')
        (base / 'docs').mkdir()
        (base / 'docs' / 'query.py').write_text(SELFTEST_CODE + chr(10), encoding='utf-8')
        page = scan_project(base, 1)
        html_hits, _, _ = scan_file(base / 'page.html')
        md_hits, _, _ = scan_file(base / 'doc.md')
        sql_hits, _, _ = scan_file(base / 'docs' / 'query.py')
    codes = {code.split(' ')[0] for _, code, _ in html_hits + md_hits}
    rewritten = rewrite('One clause here' + chr(8212) + 'another; third')
    banned = check_text(1, 'This is really very robust and seamless and powerful.', False)
    label = [code for _, code, _ in check_text(1, 'CSDK13', False)]
    banned_codes = [code for _, code, _ in banned]
    leftover = control_bytes()
    state = 'pass' if ('ui-budget' in codes and 'sentence-budget' in codes
                       and not sql_hits and page['state'] == 'refused'
                       and rewritten['changed'] and chr(8212) not in rewritten['after']
                       and any(code.startswith('word: robust') for code in banned_codes)
                       and any(code == 'read-aloud: token' for code in label)
                       and not leftover) else 'refused'
    return {'selftest': sorted(codes), 'sql_findings': len(sql_hits),
            'banned': banned_codes, 'label': label, 'control_bytes': leftover,
            'page': page['state'], 'rewrite': rewritten['after'], 'state': state}


def main(argv=None):
    parser = argparse.ArgumentParser(description='the family prose gate')
    parser.add_argument('--root', default='')
    parser.add_argument('--floor', type=int, default=1)
    parser.add_argument('--family', action='store_true')
    parser.add_argument('--selftest', action='store_true')
    parser.add_argument('--rewrite', default='')
    args = parser.parse_args(argv)
    if args.rewrite:
        source = pathlib.Path(resolve(args.rewrite))
        print(json.dumps(rewrite(source.read_text(encoding='utf-8')), indent=2))
        return 0
    if args.selftest:
        body = selftest()
        print(json.dumps(body))
        return 0 if body['state'] == 'pass' else 1
    if args.family:
        body = family()
        print(json.dumps({'counts': body['counts'], 'codes': body['codes'],
                          'total': body['projects_total'],
                          'written': str(OUTPUT)}, indent=2))
        passed = body['counts'].get('pass', 0)
        return 0 if passed == body['projects_total'] else 1
    report = scan_project(resolve(args.root) or str(ROOT), args.floor)
    print(json.dumps(report, indent=2)[:4000])
    return 0 if report['state'] == 'pass' else 1


if __name__ == '__main__':
    raise SystemExit(main())
