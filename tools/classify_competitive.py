#!/usr/bin/env python3
"""Conservative, region-matched exploratory classification, not definitive viral origin."""
import argparse, csv, collections, json
from pathlib import Path

ap=argparse.ArgumentParser()
ap.add_argument('--viral',required=True)
ap.add_argument('--cellular',required=True)
ap.add_argument('--fasta',required=True)
ap.add_argument('--out',required=True)
ap.add_argument('--threshold',type=float,default=20)
ap.add_argument('--overlap',type=float,default=0.8)
a=ap.parse_args()

def read_hits(path):
    d=collections.defaultdict(list)
    with open(path) as f:
        for x in csv.reader(f,delimiter='\t'):
            if len(x)<7: continue
            try: start,end,frame,score = int(x[2]),int(x[3]),int(x[4]),float(x[5])
            except ValueError: continue
            d[x[0]].append((min(start,end),max(start,end),frame,score,x[1]))
    return d

def ids(path):
    names=[]
    for line in open(path):
        if line.startswith('>'): names.append(line[1:].split()[0])
    if len(names)!=len(set(names)): raise ValueError('Nonunique FASTA IDs')
    return names

v=read_hits(a.viral)
c=read_hits(a.cellular)
records=[]
for q in ids(a.fasta):
    vh=sorted(v.get(q,[]),key=lambda z:-z[3]); ch=c.get(q,[])
    if not vh:
        records.append([q,'REVIEW_NO_VIRAL_HIT','','','','',''])
        continue
    top=vh[0]; matched=[]
    for hit in ch:
        if hit[2]!=top[2]: continue
        overlap=max(0,min(top[1],hit[1])-max(top[0],hit[0])+1)
        shorter=min(top[1]-top[0]+1,hit[1]-hit[0]+1)
        if overlap/shorter>=a.overlap: matched.append(hit)
    if not matched:
        records.append([q,'KEEP_PROVISIONAL_NO_REGIONAL_CELLULAR_MATCH',top[3],'','','',top[4]])
        continue
    best=max(matched,key=lambda z:z[3]); delta=best[3]-top[3]
    classification=('EXCLUDE_PROVISIONAL' if delta>a.threshold else
      'KEEP_PROVISIONAL' if delta<-a.threshold else 'REVIEW_CLOSE_SCORE')
    records.append([q,classification,top[3],best[3],round(delta,3),best[4],top[4]])

out=Path(a.out);out.mkdir(parents=True,exist_ok=True)
with (out/'classification.tsv').open('w',newline='') as f:
    w=csv.writer(f,delimiter='\t');w.writerow(['qseqid','classification','viral_bitscore','cellular_bitscore_same_frame_region','cellular_minus_viral','cellular_subject','viral_subject']);w.writerows(records)
summary=dict(sample=a.fasta,queries=len(records),threshold=a.threshold,overlap_fraction_of_shorter=a.overlap,counts=dict(collections.Counter(r[1] for r in records)),caution='Exploratory classification using best viral HSP and comparable cellular HSP. Taxonomic completeness, all ORFs, biological truth and sensitivity not validated.')
(out/'summary.json').write_text(json.dumps(summary,indent=2)+'\n')
print(json.dumps(summary,indent=2))
