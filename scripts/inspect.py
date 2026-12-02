import zipfile,re,sys,collections,glob
for f in sorted(glob.glob('public/manuals/*.docx')):
    z=zipfile.ZipFile(f); x=z.read('word/document.xml').decode('utf8')
    c=collections.Counter(re.findall(r'<w:pStyle w:val="([^"]+)"',x))
    print(f.split('/')[-1],dict(c), 'tbl',x.count('<w:tbl>'),'numPr',x.count('<w:numPr>'),'drawing',x.count('<w:drawing>'),'pict',x.count('<w:pict'),'hyper',x.count('<w:hyperlink'))
