#!/usr/bin/env python3
"""Create audit-safe FASTA views of exploratory specificity classifications.

Never alters or deletes the candidate FASTA. All query IDs must have exactly one
classification; unexpected/missing/duplicate IDs are fatal.
"""
import argparse
import collections
import csv
import hashlib
import json
import os
from pathlib import Path
import tempfile

p = argparse.ArgumentParser(description=__doc__)
p.add_argument('--fasta', required=True)
p.add_argument('--classification', required=True)
p.add_argument('--out', required=True)
p.add_argument('--high-viral-score', type=float, default=500.0)
a = p.parse_args()

def file_sha256(path):
    h=hashlib.sha256()
    with open(path,'rb') as fh:
        for buf in iter(lambda:fh.read(1024*1024),b''):
            h.update(buf)
    return h.hexdigest()

cls={}
rows={}
with open(a.classification, newline='') as fh:
    r=csv.DictReader(fh, delimiter='\t')
    need={'qseqid','classification','viral_bitscore','cellular_bitscore_same_frame_region','cellular_minus_viral','cellular_subject','viral_subject'}
    if not r.fieldnames or not need.issubset(r.fieldnames):
        raise SystemExit('ERROR: missing classification TSV columns')
    for row in r:
        seqid=row['qseqid']
        if not seqid or seqid in cls:
            raise SystemExit('ERROR: blank or duplicate classification ID: '+repr(seqid))
        label=row['classification']
        if label.startswith('KEEP_'): group='KEEP'
        elif label.startswith('REVIEW_'): group='REVIEW'
        elif label == 'EXCLUDE_PROVISIONAL': group='EXCLUDE'
        else: raise SystemExit('ERROR: unexpected classification: '+label)
        cls[seqid]=group
        rows[seqid]=row

# Read input once; preserve exact sequences and headers (wrapped FASTA accepted).
seqs=[]
seen=set()
with open(a.fasta, encoding='utf-8') as inp:
    current_id=None
    record=[]
    for line in inp:
        if line.startswith('>'):
            if current_id is not None: seqs.append((current_id,record))
            current_id=line[1:].split()[0]
            if not current_id or current_id in seen:
                raise SystemExit('ERROR: blank or duplicate FASTA ID: '+repr(current_id))
            seen.add(current_id)
            record=[line]
        else:
            if current_id is None:
                raise SystemExit('ERROR: malformed FASTA, sequence before header')
            record.append(line)
    if current_id is not None:seqs.append((current_id,record))
if not seqs: raise SystemExit('ERROR: empty FASTA')
if seen != set(cls):
    missing=seen-set(cls); extra=set(cls)-seen
    raise SystemExit('ERROR: ID mismatch. Unclassified FASTA IDs={} / IDs not in FASTA={}. Examples {} {}'.format(len(missing),len(extra),list(sorted(missing))[:3],list(sorted(extra))[:3]))

out=Path(a.out).resolve()
infile=Path(a.fasta).resolve()
# Avoid accidentally writing over input FASTA (paths are fixed and distinct).
out.mkdir(parents=True,exist_ok=True)
counts=collections.Counter(cls.values())
flags=[]
for seqid,record in seqs:
    row=rows[seqid]
    try: vs=float(row['viral_bitscore'])
    except (ValueError,TypeError): vs=None
    if cls[seqid]=='EXCLUDE' and vs is not None and vs>=a.high_viral_score:
        flags.append({'qseqid':seqid,'viral_bitscore':vs,'cellular_bitscore':row['cellular_bitscore_same_frame_region'],'cellular_minus_viral':row['cellular_minus_viral'],'reason':'HIGH_VIRAL_BITSCORE_EXCLUDE_PROVISIONAL'})

# Stage every file before publishing. Retain input files unchanged.
with tempfile.TemporaryDirectory(prefix='.specificity_staging_',dir=out) as td:
    temp=Path(td)
    with (temp/'KEEP.fasta').open('w') as keep, (temp/'REVIEW.fasta').open('w') as review, (temp/'EXCLUDE.fasta').open('w') as exclude:
        writers={'KEEP':keep,'REVIEW':review,'EXCLUDE':exclude}
        for seqid,record in seqs:writers[cls[seqid]].writelines(record)
    with (temp/'audit_flags.tsv').open('w',newline='') as fh:
        w=csv.DictWriter(fh,fieldnames=['qseqid','viral_bitscore','cellular_bitscore','cellular_minus_viral','reason'],delimiter='\t')
        w.writeheader();w.writerows(flags)
    review_no_viral=sum(1 for r in rows.values() if r['classification']=='REVIEW_NO_VIRAL_HIT')
    meta={'input_fasta':str(infile),'input_fasta_sha256':file_sha256(infile),
          'classification_file':str(Path(a.classification).resolve()),'classification_sha256':file_sha256(a.classification),
          'queries':len(seqs),'counts':{g:counts[g] for g in ('KEEP','REVIEW','EXCLUDE')},
          'review_no_viral_hit':review_no_viral,'high_viral_score_exclusions_flagged':len(flags),
          'high_viral_score_threshold':a.high_viral_score,
          'policy':'Exploratory only. EXCLUDE is not a biological absence claim. No query sequence is deleted. Original FASTA unchanged.'}
    (temp/'specificity_summary.json').write_text(json.dumps(meta,indent=2)+'\n')
    for name in ('KEEP.fasta','REVIEW.fasta','EXCLUDE.fasta','audit_flags.tsv','specificity_summary.json'):
        os.replace(temp/name,out/name)
print(json.dumps(meta,indent=2))
