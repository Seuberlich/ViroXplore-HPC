#!/usr/bin/env python3
"""Export ViroXplore v1.1 specificity results with the original discovery 3a columns.

Pure Python 3.8+ standard library. TSV is complete; XLSX is native Excel OpenXML.
Never deletes, overwrites or changes the original 3a table or candidate FASTA.
"""
import argparse
import collections
import csv
import io
import json
import re
import sys
import zipfile
from pathlib import Path
from xml.sax.saxutils import escape

OLD=['id','nodelength','nodekmercov','seq','blastx_besthit','blastx_identity','blastx_lengthalignment']
EXTRA=['specificity_group','specificity_classification','viral_bitscore','cellular_bitscore_same_frame_region','cellular_minus_viral','viral_subject','cellular_subject']
COLS=OLD+EXTRA
PAT=re.compile(r'_length_(\d+)_cov_([^\s_]+)')


def fasta(path):
    out=collections.OrderedDict()
    name=None; chunks=[]
    with open(path,encoding='utf-8') as f:
        for line in f:
            if line.startswith('>'):
                if name is not None: out[name]=''.join(chunks)
                name=line[1:].strip().split()[0]
                if not name or name in out: raise ValueError('Duplicate/blank FASTA ID '+repr(name))
                chunks=[]
            elif line.strip():
                if name is None: raise ValueError('Malformed FASTA')
                chunks.append(line.strip())
    if name is not None:out[name]=''.join(chunks)
    if not out:raise ValueError('Empty FASTA')
    return out


def read_table(path,key):
    if not path:return {}
    out={}
    with open(path,encoding='utf-8-sig',newline='') as f:
        reader=csv.DictReader(f,delimiter='\t')
        if not reader.fieldnames or key not in reader.fieldnames:raise ValueError('Missing '+key+' column in '+path)
        for row in reader:
            q=row[key]
            if q in out:raise ValueError('Duplicate table ID '+q)
            out[q]=row
    return out


def group(label):
    if label.startswith('KEEP_'):return 'KEEP'
    if label.startswith('REVIEW_'):return 'REVIEW'
    if label=='EXCLUDE_PROVISIONAL':return 'EXCLUDE'
    raise ValueError('Unknown classification '+repr(label))


def safe_cell(x):
    s=str(x if x is not None else '')
    # Avoid Excel formula injection: source fields and sequence identifiers are untrusted strings.
    if s.lstrip().startswith(('=','+','-','@')):return "'"+s
    return ''.join(ch for ch in s if ch in '\t\n\r' or ord(ch)>=32)


def xl_col(n):
    s=''
    while n:
        n,r=divmod(n-1,26);s=chr(65+r)+s
    return s


def make_xlsx(path,rows,summary):
    # Streaming XLSX OpenXML writer, no openpyxl/XlsxWriter dependency on HPC.
    # Excel per-cell text limit 32,767; TSV + FASTA always contain full sequences.
    import xml.etree.ElementTree as ET
    numcols={'nodelength','nodekmercov','blastx_identity','blastx_lengthalignment',
             'viral_bitscore','cellular_bitscore_same_frame_region','cellular_minus_viral'}
    data=[COLS]+[[r.get(c,'') for c in COLS] for r in rows]
    with zipfile.ZipFile(path,'w',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        z.writestr('[Content_Types].xml','''<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/><Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/><Override PartName="/xl/worksheets/sheet2.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/><Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/></Types>''')
        z.writestr('_rels/.rels','''<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/></Relationships>''')
        z.writestr('xl/workbook.xml','''<?xml version="1.0" encoding="UTF-8"?><workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets><sheet name="Discovery_Specificity" sheetId="1" r:id="rId1"/><sheet name="Summary" sheetId="2" r:id="rId2"/></sheets></workbook>''')
        z.writestr('xl/_rels/workbook.xml.rels','''<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/><Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet2.xml"/><Relationship Id="rId3" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/></Relationships>''')
        z.writestr('xl/styles.xml','''<?xml version="1.0" encoding="UTF-8"?><styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><fonts count="2"><font><sz val="10"/><name val="Aptos"/></font><font><b/><color rgb="FFFFFFFF"/><sz val="10"/><name val="Aptos"/></font></fonts><fills count="2"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="solid"><fgColor rgb="FF244767"/><bgColor indexed="64"/></patternFill></fill></fills><borders count="1"><border><left/><right/><top/><bottom/><diagonal/></border></borders><cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs><cellXfs count="2"><xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/><xf numFmtId="0" fontId="1" fillId="1" borderId="0" xfId="0"/></cellXfs></styleSheet>''')
        def write_sheet(filename,values,filter_cols=None):
            with z.open(filename,'w') as raw:
                raw.write(b'<?xml version="1.0" encoding="UTF-8"?><worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">')
                raw.write(b'<sheetViews><sheetView workbookViewId="0"><pane ySplit="1" topLeftCell="A2" activePane="bottomLeft" state="frozen"/></sheetView></sheetViews>')
                raw.write(b'<cols>')
                for i in range(1,len(values[0])+1):
                    w=43 if i==1 else 34 if i in (5,12,13,14) else 22 if i>7 else 18
                    if i==4:w=42
                    raw.write(('<col min="%s" max="%s" width="%s" customWidth="1"/>'%(i,i,w)).encode())
                raw.write(b'</cols><sheetData>')
                for rownum,row in enumerate(values,1):
                    raw.write(('<row r="%d">'%rownum).encode())
                    for i,val in enumerate(row,1):
                        textval=safe_cell(val)
                        cellref=xl_col(i)+str(rownum)
                        cname=COLS[i-1] if filename.endswith('sheet1.xml') else None
                        if rownum>1 and cname in numcols and val not in ('',None):
                            try:
                                number=str(float(val))
                                raw.write(('<c r="%s"><v>%s</v></c>'%(cellref,escape(number))).encode())
                                continue
                            except ValueError:pass
                        if len(textval)>32767:textval=textval[:32767]
                        style=' s="1"' if rownum==1 else ''
                        raw.write(('<c r="%s"%s t="inlineStr"><is><t xml:space="preserve">%s</t></is></c>'%(cellref,style,escape(textval))).encode('utf-8'))
                    raw.write(b'</row>')
                raw.write(b'</sheetData>')
                if filter_cols:raw.write(('<autoFilter ref="A1:%s%d"/>'%(xl_col(filter_cols),len(values))).encode())
                raw.write(b'</worksheet>')
        write_sheet('xl/worksheets/sheet1.xml',data,len(COLS))
        summary_rows=[['Metric','Value']]+[[k,v] for k,v in summary.items()]
        summary_rows.extend([['Interpretation','EXCLUDE_PROVISIONAL is not proof of nonviral origin.'],
                             ['Sequence limit','For sequences longer than 32767 characters, use TSV or FASTA (complete).']])
        write_sheet('xl/worksheets/sheet2.xml',summary_rows)
    with zipfile.ZipFile(path) as z:
        for entry in ('xl/workbook.xml','xl/worksheets/sheet1.xml','xl/worksheets/sheet2.xml'):
            ET.fromstring(z.read(entry))


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--fasta',required=True)
    p.add_argument('--classification',required=True)
    p.add_argument('--discovery-table',help='Original sample_DMNDtable_viruses_final.xls (tab-delimited), optional')
    p.add_argument('--sample',required=True)
    p.add_argument('--out',required=True)
    a=p.parse_args()
    seqs=fasta(a.fasta)
    classes=read_table(a.classification,'qseqid')
    if set(seqs)!=set(classes):raise ValueError('Classification/FASTA ID mismatch: missing={} extra={}'.format(len(set(seqs)-set(classes)),len(set(classes)-set(seqs))))
    discovery=read_table(a.discovery_table,'id')
    if discovery and not set(seqs).issubset(discovery):
        raise ValueError('Original discovery table missing {} FASTA query IDs'.format(len(set(seqs)-set(discovery))))
    rows=[]
    for q,seq in seqs.items():
        old=discovery.get(q,{})
        m=PAT.search(q)
        v=classes[q]
        row={'id':q,'nodelength':old.get('nodelength') or (m.group(1) if m else len(seq)),
             'nodekmercov':old.get('nodekmercov') or (m.group(2) if m else ''),
             'seq':seq,'blastx_besthit':old.get('blastx_besthit',''),
             'blastx_identity':old.get('blastx_identity',''),
             'blastx_lengthalignment':old.get('blastx_lengthalignment',''),
             'specificity_group':group(v['classification']),
             'specificity_classification':v['classification'],
             'viral_bitscore':v['viral_bitscore'],
             'cellular_bitscore_same_frame_region':v['cellular_bitscore_same_frame_region'],
             'cellular_minus_viral':v['cellular_minus_viral'],
             'viral_subject':v['viral_subject'],'cellular_subject':v['cellular_subject']}
        if old.get('seq') and old['seq'].upper()!=seq.upper():raise ValueError('Sequence differs between discovery table and FASTA for '+q)
        rows.append(row)
    out=Path(a.out);out.mkdir(parents=True,exist_ok=True)
    counters=collections.Counter(r['specificity_group'] for r in rows)
    for name, subset in [('ALL',rows)]+[(g,[r for r in rows if r['specificity_group']==g]) for g in ('KEEP','REVIEW','EXCLUDE')]:
        # Text TSV keeps all sequence characters and can be opened directly in Excel.
        stem=out/(a.sample+'_DMNDtable_specificity_'+name)
        with (Path(str(stem)+'.tsv')).open('w',encoding='utf-8',newline='') as f:
            w=csv.DictWriter(f,fieldnames=COLS,delimiter='\t');w.writeheader();w.writerows(subset)
        make_xlsx(Path(str(stem)+'.xlsx'),subset,{'Sample':a.sample,'Subset':name,'Rows in sheet':len(subset),'Total candidates':len(rows),'KEEP':counters['KEEP'],'REVIEW':counters['REVIEW'],'EXCLUDE':counters['EXCLUDE'],'Original 3a table supplied':bool(a.discovery_table)})
    (out/(a.sample+'_specificity_export_summary.json')).write_text(json.dumps({'sample':a.sample,'n':len(rows),'groups':dict(counters),'discovery_table_included':bool(a.discovery_table),'columns':COLS},indent=2)+'\n')
    print(json.dumps({'sample':a.sample,'counts':dict(counters),'xlsx':str(out/(a.sample+'_DMNDtable_specificity_ALL.xlsx'))},indent=2))

if __name__=='__main__':main()
