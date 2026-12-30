"""Convert public/manuals/**/*.docx into static JSON (content/manuals/*.json) + extracted images.
Run: python -I scripts/convert-manuals.py
Replace the JSON with a DB/API later; lib/manuals.ts is the only consumer."""
import zipfile, re, json, glob, os, shutil, io
from PIL import Image  # pip install Pillow

MAX_W = 1400
import xml.etree.ElementTree as ET

W = '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'
A = '{http://schemas.openxmlformats.org/drawingml/2006/main}'
R = '{http://schemas.openxmlformats.org/officeDocument/2006/relationships}'
WP = '{http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing}'

PR = 'Requisition'
FIN = 'Finance (Business Central)'

# file (relative to public/manuals, no extension) -> (group, label, description)
MANUALS = {
    'portal/How to Login in the Requisition Portal': (PR, 'How to Login', 'Sign in to the Requisition Portal. Start here before using any role manual.'),
    'Requestor User Manual': (PR, 'Requestor', 'Create and submit purchase requisitions, track their status and manage your requests.'),
    'Request Reviewer User Manual': (PR, 'Request Reviewer', 'Review submitted requisitions and approve, reject or return them for changes.'),
    'Safety Reviewer User Manual': (PR, 'Safety Reviewer', 'Review requisitions for safety compliance before they proceed.'),
    'Approver User Manual': (PR, 'Approver', 'Approve purchase requisitions and manage your approval queue.'),
    'purchasing/Purchasing User Manual-update': (PR, 'Purchasing', 'Process approved requisitions, source items and manage purchase orders.'),
    'Travel Coordinator Manual': (PR, 'Travel Coordinator', 'Handle travel-related requisitions and bookings.'),
    'Travel Coordinator Manual with Purchase Order abilities': (PR, 'Travel Coordinator (with PO)', 'Travel coordination plus the ability to create and manage purchase orders.'),
    'warehouse/Warehouse User Manual': (PR, 'Warehouse', 'Receive goods, manage inventory movements and fulfil requisitions.'),
    'Site User Manual': (PR, 'Site', 'Site-level requisition workflows and receiving.'),
    'IT Department User Manual': (PR, 'IT Department', 'Approve IT requests, request purchases, send requests to Finance and receive items on a PO.'),
    'finance/BC - How to Login': (FIN, 'How to Login', 'Sign in to Business Central and get oriented before you start.'),
    'finance/BC - General Ledger': (FIN, 'General Ledger', 'Journals, postings and general ledger tasks in Business Central.'),
    'finance/BC - Accounts Payable': (FIN, 'Accounts Payable', 'Process purchase invoices and vendor liabilities.'),
    'finance/BC - Vendor Payment': (FIN, 'Vendor Payment', 'Prepare, post and reconcile vendor payments.'),
    'finance/BC - Sales to Collection': (FIN, 'Sales to Collection', 'From sales invoicing through to collecting customer payments.'),
    'finance/BC - Fixed Asset': (FIN, 'Fixed Asset', 'Acquire, depreciate and dispose of fixed assets.'),
    'finance/BC - Intercompany': (FIN, 'Intercompany', 'Handle transactions between group companies.'),
    'finance/BC - Consolidation': (FIN, 'Consolidation', 'Consolidate company financials in Business Central.'),
    'finance/BC - Month End Procedure': (FIN, 'Month End Procedure', 'The month-end closing checklist and steps.'),
    'Inventory Adjustment Manual new': (FIN, 'Inventory Adjustment', 'Adjust inventory quantities in Business Central.'),
    'finance/Finance - How to Check the GL Running Balance': (FIN, 'GL Running Balance', 'Check the running balance of a general ledger account.'),
    'finance/Finance - How to Make a Site and Project Site for Requisition': (FIN, 'Site and Project Site', 'Create a site and a project site for use in requisitions.'),
    'finance/Finance - How to Add a Currency Exchange Rate': (FIN, 'Currency Exchange Rate', 'Add a currency exchange rate in Business Central.'),
    'finance/Finance - How to Approve or Reject an Item Journal': (FIN, 'Approve or Reject an Item Journal', 'Approve or reject an item journal in Business Central.'),
    'finance/Finance - How to Reverse a Posted Prepayment Invoice': (FIN, 'Reverse a Prepayment Invoice', 'Reverse a posted prepayment invoice in Business Central.'),
    'finance/Finance - How to View Outstanding Balance per Vendor': (FIN, 'Outstanding Balance per Vendor', 'View how much is still owed to each vendor.'),
}
# keep the original URL when a manual is replaced by an "-update" file
SLUG_OVERRIDE = {'Inventory Adjustment Manual new': 'inventory-adjustment-manual', 'purchasing/Purchasing User Manual-update': 'purchasing-user-manual'}
# for documents whose title is a plain first paragraph instead of a Heading 1
TITLE_OVERRIDE = {'warehouse/Warehouse - Substituting an Item on Picking List.docx': 'Warehouse: Substituting an Item on a Picking List'}
# (guide, manual[, after_heading]): the guide is added to the manual instead of getting its own page.
# Without after_heading it is appended as a new last section; with it, it is inserted as a subsection
# right after the section whose heading starts with that text.
WH, PU = 'warehouse/Warehouse User Manual', 'purchasing/Purchasing User Manual-update'
ASSET_ID = 'finance/Finance - How to Add Asset ID for Requisition'
CANCEL = 'Purch + Warehouse - How to Cancel an Approved Request'
MERGE_INTO = [
    ('warehouse/Warehouse - Substituting an Item on Picking List.docx', WH),
    ('warehouse/Warehouse - How to Send an Approved Request Back for Correction on Approved Request in Warehouse Role', WH),
    (CANCEL, WH),
    ('warehouse/Warehouse - How to Undo a Purchase Order Receipt', WH),
    ('warehouse/Warehouse - How to Undo a Receipt After the Items Were Issued', WH),
    ('warehouse/Warehouse - Undoing a Packing List Dispatch', WH),
    ('purchasing/Purchasing - How to Reprocess Request Lines from a Worksheet or Purchase Order', PU),
    (CANCEL, PU),
    ('purchasing/Purchasing - How to Post a Prepayment Invoice', PU),
    (ASSET_ID, 'finance/BC - Fixed Asset', 'A. Create a Fixed Asset'),
    ('warehouse/Warehouse - Setting Up Zones and Bins', WH, 'D. Request for Stock'),
]
# per-guide options: 'heading' (section title), 'intro' (lead-in sentence), 'label' (letter; relabels the guide's A./B./C. headings as A.1.1/A.1.2/...)
MERGE_OPTS = {
  'warehouse/Warehouse - Setting Up Zones and Bins': {'heading': 'E. Setting Up Zones and Bins', 'label': 'E', 'level': 'h2'},
  ASSET_ID: {
    'heading': 'A.1 Adding an Asset ID for a Requisition',
    'intro': 'If you want to add a new asset ID so it can be used in a requisition, follow the steps below.',
    'label': 'A.1',
}}
MERGED = {e[0] for e in MERGE_INTO}
# appended guides of these manuals are grouped as subsections under one h2 with this title
SPECIAL_SECTION = {WH: 'Special Scenarios'}
ORDER = list(MANUALS.keys())

IMG_EXT = ('.png', '.jpg', '.jpeg', '.gif', '.webp', '.svg')


def slugify(s):
    return re.sub(r'[^a-z0-9]+', '-', s.lower()).strip('-')


def flag(rpr, tag):
    if rpr is None:
        return False
    e = rpr.find(W + tag)
    return e is not None and e.get(W + 'val') not in ('0', 'false')


def fmt_num(n, fmt):
    if fmt == 'lowerLetter':
        return chr(96 + (n - 1) % 26 + 1) * ((n - 1) // 26 + 1) + '.'
    if fmt == 'upperLetter':
        return chr(64 + (n - 1) % 26 + 1) * ((n - 1) // 26 + 1) + '.'
    if fmt in ('lowerRoman', 'upperRoman'):
        vals = [(1000, 'm'), (900, 'cm'), (500, 'd'), (400, 'cd'), (100, 'c'), (90, 'xc'), (50, 'l'), (40, 'xl'), (10, 'x'), (9, 'ix'), (5, 'v'), (4, 'iv'), (1, 'i')]
        out, k = '', n
        for v, s in vals:
            while k >= v:
                out += s
                k -= v
        return (out.upper() if fmt == 'upperRoman' else out) + '.'
    return f'{n}.'


class Converter:
    def __init__(self, path, slug):
        self.z = zipfile.ZipFile(path)
        self.slug = slug
        z = self.z
        self.rels = {r.get('Id'): (r.get('Target'), r.get('TargetMode')) for r in ET.fromstring(z.read('word/_rels/document.xml.rels'))}
        # numbering: numId -> {ilvl: numFmt}
        self.numfmt = {}
        if 'word/numbering.xml' in z.namelist():
            n = ET.fromstring(z.read('word/numbering.xml'))
            absfmt = {}
            for an in n.findall(W + 'abstractNum'):
                d = {}
                for lv in an.findall(W + 'lvl'):
                    f = lv.find(W + 'numFmt')
                    d[int(lv.get(W + 'ilvl'))] = f.get(W + 'val') if f is not None else 'bullet'
                absfmt[an.get(W + 'abstractNumId')] = d
            for num in n.findall(W + 'num'):
                self.numfmt[num.get(W + 'numId')] = absfmt.get(num.find(W + 'abstractNumId').get(W + 'val'), {})
        # style-level numbering (e.g. ListNumber)
        self.style_num = {}
        if 'word/styles.xml' in z.namelist():
            for st in ET.fromstring(z.read('word/styles.xml')).findall(W + 'style'):
                np_ = st.find(W + 'pPr/' + W + 'numPr') if st.find(W + 'pPr') is not None else None
                if np_ is not None and np_.find(W + 'numId') is not None:
                    lv = np_.find(W + 'ilvl')
                    self.style_num[st.get(W + 'styleId')] = (np_.find(W + 'numId').get(W + 'val'), int(lv.get(W + 'val')) if lv is not None else 0)
        self.counters = {}
        self.imgdir = f'public/manual-images/{slug}'
        shutil.rmtree(self.imgdir, ignore_errors=True)
        os.makedirs(self.imgdir, exist_ok=True)
        self.used = {}
        self.dims = {}

    def runs_of(self, p):
        out = []

        def add(txt, b, i, href):
            if not txt:
                return
            last = out[-1] if out else None
            if last and last.get('b', False) == b and last.get('i', False) == i and last.get('href') == href:
                last['t'] += txt
            else:
                d = {'t': txt}
                if b: d['b'] = True
                if i: d['i'] = True
                if href: d['href'] = href
                out.append(d)

        def run(r, href):
            rpr = r.find(W + 'rPr')
            txt = ''
            for c in r:
                if c.tag == W + 't':
                    txt += c.text or ''
                elif c.tag in (W + 'tab', W + 'br'):
                    txt += ' '
            add(txt, flag(rpr, 'b'), flag(rpr, 'i'), href)

        hl = {}
        for h in p.iter(W + 'hyperlink'):
            rid = h.get(R + 'id')
            if rid in self.rels and self.rels[rid][1] == 'External':
                for r in h.iter(W + 'r'):
                    hl[r] = self.rels[rid][0]
        for r in p.iter(W + 'r'):  # includes runs inside fields (fldSimple), hyperlinks, ins, etc.
            run(r, hl.get(r))
        if out:
            out[0]['t'] = out[0]['t'].lstrip()
            out[-1]['t'] = out[-1]['t'].rstrip()
            out = [o for o in out if o['t']]
        return out

    def images_of(self, p):
        res = []
        for blip in p.iter(A + 'blip'):
            rid = blip.get(R + 'embed')
            if rid not in self.rels:
                continue
            tgt = self.rels[rid][0]
            # relative targets live under word/; absolute ones ("/media/x.png", from some editors) are package-root paths
            src = tgt.lstrip('/') if tgt.startswith('/') and tgt.lstrip('/') in self.z.namelist() else 'word/' + tgt.lstrip('/').replace('word/', '', 1)
            if not src.lower().endswith(IMG_EXT) or src not in self.z.namelist():
                continue
            if src not in self.used:
                fn = os.path.basename(src)
                data = self.z.read(src)
                if fn.lower().endswith(('.png', '.jpg', '.jpeg', '.webp')):
                    # shrink to WebP (max 1400px wide) so the images are small enough to commit
                    im = Image.open(io.BytesIO(data))
                    if im.width > MAX_W:
                        im = im.resize((MAX_W, round(im.height * MAX_W / im.width)), Image.LANCZOS)
                    self.dims[src] = im.size
                    buf = io.BytesIO()
                    im.convert('RGBA' if im.mode in ('RGBA', 'LA', 'P') else 'RGB').save(buf, 'WEBP', quality=80)
                    data, fn = buf.getvalue(), os.path.splitext(fn)[0] + '.webp'
                with open(f'{self.imgdir}/{fn}', 'wb') as f:
                    f.write(data)
                self.used[src] = fn
            alt = ''
            for d in p.iter(WP + 'docPr'):
                alt = (d.get('descr') or '').strip()
                break
            blk = {'type': 'image', 'src': f'/manual-images/{self.slug}/{self.used[src]}', 'alt': alt}
            if src in self.dims:  # width/height let the browser reserve space, so #anchor links land correctly
                blk['w'], blk['h'] = self.dims[src]
            res.append(blk)
        return res

    def list_info(self, p, style):
        ppr = p.find(W + 'pPr')
        np_ = ppr.find(W + 'numPr') if ppr is not None else None
        nid, lvl = None, 0
        if np_ is not None and np_.find(W + 'numId') is not None:
            nid = np_.find(W + 'numId').get(W + 'val')
            l = np_.find(W + 'ilvl')
            lvl = int(l.get(W + 'val')) if l is not None else 0
        elif style in self.style_num:
            nid, lvl = self.style_num[style]
        if nid is None or nid == '0':
            return None
        fmt = self.numfmt.get(nid, {}).get(lvl, 'bullet')
        if fmt in ('bullet', 'none'):
            return {'ordered': False, 'level': lvl, 'label': '•'}
        c = self.counters.setdefault(nid, {})
        c[lvl] = c.get(lvl, 0) + 1
        for k in [k for k in c if k > lvl]:
            del c[k]
        return {'ordered': True, 'level': lvl, 'label': fmt_num(c[lvl], fmt)}

    def para(self, p, h1_is_title, state):
        """Return list of blocks for one paragraph."""
        ppr = p.find(W + 'pPr')
        style = None
        if ppr is not None and ppr.find(W + 'pStyle') is not None:
            style = ppr.find(W + 'pStyle').get(W + 'val')
        if style and (style.startswith('TOC') or style == 'TOCHeading'):
            return []
        runs = self.runs_of(p)
        text = ''.join(r['t'] for r in runs)
        blocks = []
        if runs:
            if style == 'Heading1':
                if h1_is_title and state['title'] is None:
                    state['title'] = text
                else:
                    blocks.append({'type': 'h2' if not h1_is_title else 'h2', 'text': text})
            elif style in ('Heading2', 'Heading3', 'Heading4', 'Heading5'):
                shift = {'Heading2': 'h2', 'Heading3': 'h3', 'Heading4': 'h4', 'Heading5': 'h4'}
                if not h1_is_title:  # H1 are sections, so push everything one level down
                    shift = {'Heading2': 'h3', 'Heading3': 'h4', 'Heading4': 'h4', 'Heading5': 'h4'}
                blocks.append({'type': shift[style], 'text': text})
            elif style == 'Caption':
                blocks.append({'type': 'caption', 'runs': runs})
            elif style == 'Quote':
                blocks.append({'type': 'callout', 'runs': runs})
            else:
                li = self.list_info(p, style)
                if li:
                    blocks.append({'type': 'li', **li, 'runs': runs})
                else:
                    blocks.append({'type': 'p', 'runs': runs})
        blocks += self.images_of(p)
        return blocks

    def table(self, tbl, h1_is_title, state):
        rows = []
        for tr in tbl.findall(W + 'tr'):
            row = []
            for tc in tr.findall(W + 'tc'):
                cell = []
                for p in tc.findall(W + 'p'):
                    rs = self.runs_of(p)
                    if rs:
                        cell.append(rs)
                row.append(cell)
            if any(row):
                rows.append(row)
        return [{'type': 'table', 'rows': rows}] if rows else []


def convert(rel):
    path = f'public/manuals/{rel}.docx'
    name = os.path.basename(rel)
    slug = SLUG_OVERRIDE.get(rel) or slugify(name)
    group, role, desc = MANUALS.get(rel, ('Other', name, ''))
    cv = Converter(path, slug)
    body = ET.fromstring(cv.z.read('word/document.xml')).find(W + 'body')
    h1s = [p for p in body.iter(W + 'p')
           if p.find(W + 'pPr') is not None and p.find(W + 'pPr').find(W + 'pStyle') is not None
           and p.find(W + 'pPr').find(W + 'pStyle').get(W + 'val') == 'Heading1']
    h1_is_title = len(h1s) == 1
    state = {'title': None}
    blocks = []
    for child in body:
        if child.tag == W + 'p':
            blocks += cv.para(child, h1_is_title, state)
        elif child.tag == W + 'tbl':
            blocks += cv.table(child, h1_is_title, state)
        # w:sdt (Word's built-in table of contents) is skipped on purpose
    # a plain "Contents" paragraph followed by TOC lines, before the first heading
    if blocks and blocks[0]['type'] == 'p' and ''.join(r['t'] for r in blocks[0]['runs']).strip().lower() in ('contents', 'table of contents'):
        while blocks and blocks[0]['type'] not in ('h2', 'h3', 'h4'):
            blocks.pop(0)
    # drop a short untitled document-title line sitting right before the first section heading
    if len(blocks) > 1 and blocks[0]['type'] == 'p' and blocks[1]['type'] == 'h2' and len(''.join(r['t'] for r in blocks[0]['runs']).split()) <= 6:
        blocks.pop(0)
    cleaned, skip = [], False
    for b in blocks:
        if b['type'] == 'h2':
            skip = b['text'].strip().lower() in ('table of contents', 'contents')
        if not skip:
            cleaned.append(b)
    blocks = cleaned
    seen = {}
    for b in blocks:
        if b['type'] in ('h2', 'h3', 'h4'):
            s = slugify(b['text']) or 'section'
            seen[s] = seen.get(s, 0) + 1
            b['id'] = s if seen[s] == 1 else f'{s}-{seen[s]}'
    title = TITLE_OVERRIDE.get(rel) or state['title'] or (f'{role} (Business Central)' if group == FIN else name)
    if rel in TITLE_OVERRIDE and blocks and blocks[0]['type'] == 'p' and ''.join(r['t'] for r in blocks[0]['runs']).strip().split(': ')[-1] == title.split(': ')[-1]:
        blocks.pop(0)  # the doc's own title line duplicates the page title
    if group == FIN:
        title = f'Business Central: {role}'
    return {'slug': slug, 'group': group, 'role': role, 'title': title, 'description': desc,
            'source': f'{rel}.docx', 'blocks': blocks}


def build(rel):
    m = convert(rel)
    for entry in MERGE_INTO:
        src, tgt = entry[:2]
        after = entry[2] if len(entry) > 2 else None
        if tgt != rel:
            continue
        sub = convert(src)
        # section heading = guide title without a "Role - " / "Role: " prefix
        opts = MERGE_OPTS.get(src, {})
        heading = opts.get('heading') or re.sub(r'^(Purch \+ Warehouse|Purchasing|Warehouse) - ', '', sub['title'].split(': ', 1)[-1])
        ids = {b.get('id') for b in m['blocks']}
        hid, n = slugify(heading), 1
        while hid in ids:
            n += 1
            hid = f'{slugify(heading)}-{n}'
        blocks = sub['blocks']
        # drop a leading heading that just repeats the guide title
        blocks = [b for b in blocks if not (b['type'] in ('h2', 'h3', 'h4') and not b['text'].strip())]
        if blocks and blocks[0]['type'] == 'h2' and slugify(blocks[0]['text']) == slugify(heading):
            blocks = blocks[1:]
        # appended guide = h2 section; inserted guide = h3 subsection. Its own headings nest beneath.
        grouped = after is None and tgt in SPECIAL_SECTION
        level = opts.get('level') or ('h2' if after is None and not grouped else 'h3')
        demote = {'h2': 'h3', 'h3': 'h4'} if level == 'h2' else {'h2': 'h4', 'h3': 'h4'}
        new = [{'type': level, 'text': heading, 'id': hid}]
        if opts.get('intro'):
            new.append({'type': 'p', 'runs': [{'t': opts['intro']}]})
        k = 0
        for b in blocks:
            b = dict(b)
            if opts.get('label') and b['type'] == 'h2' and re.match(r'^[A-Z]\d*\.\s', b['text']):
                k += 1
                b['text'] = f"{opts['label']}.{k} " + re.sub(r'^[A-Z]\d*\.\s*', '', b['text'])
            if 'id' in b:
                b['id'] = f'{hid}-{b["id"]}'
            b['type'] = demote.get(b['type'], b['type'])
            new.append(b)
        if after is None:
            if grouped and not any(b.get('id') == slugify(SPECIAL_SECTION[tgt]) for b in m['blocks']):
                m['blocks'].append({'type': 'h2', 'text': SPECIAL_SECTION[tgt], 'id': slugify(SPECIAL_SECTION[tgt])})
            m['blocks'] += new
            continue
        # find the anchor heading, then the next heading of the same or higher level (end of that section)
        rank = {'h2': 2, 'h3': 3, 'h4': 4}
        i = next(k for k, b in enumerate(m['blocks']) if b['type'] in rank and b['text'].startswith(after))
        j = next((k for k in range(i + 1, len(m['blocks'])) if m['blocks'][k]['type'] in rank and rank[m['blocks'][k]['type']] <= rank[m['blocks'][i]['type']]), len(m['blocks']))
        m['blocks'][j:j] = new
    return m


if __name__ == '__main__':
    os.makedirs('content/manuals', exist_ok=True)
    for f in glob.glob('content/manuals/*.json'):
        os.remove(f)
    found = {os.path.relpath(f, 'public/manuals').replace('\\', '/')[:-5] for f in glob.glob('public/manuals/**/*.docx', recursive=True)}
    index = []
    for rel in ORDER + sorted(found - set(ORDER)):
        if rel not in found or rel in MERGED:
            continue
        m = build(rel)
        with open(f'content/manuals/{m["slug"]}.json', 'w', encoding='utf8') as fh:
            json.dump(m, fh, indent=2, ensure_ascii=False)
        index.append(m['slug'])
        print(m['slug'], len(m['blocks']), 'blocks')
    with open('content/manuals/_index.json', 'w') as fh:
        json.dump(index, fh, indent=2)
