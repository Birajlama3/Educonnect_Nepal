from pathlib import Path
import sys,webbrowser,re
import numpy as np
import pandas as pd
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import Ridge

ROOT=Path(__file__).resolve().parent
subjects=['NLP','Distributed and Cloud Computing','Supply Chain Analytics','Management and Entrepreneurship']
exams=['pre','final']
cols=['batch','id','sem','subject','pre','pre_max','final','final_max']
def check(ok,msg):
    if not ok: raise ValueError(msg)

def load(path,historical):
    d=pd.read_csv(path,dtype=str,keep_default_na=False)
    check(set(cols)<=set(d.columns) and len(d)>0,'Check headers or empty file: '+path.name)
    for c in cols:
        d[c]=d[c].str.strip()
        check(d[c].ne('').all(),'Missing '+c)
    check(d.id.str.fullmatch('[A-Za-z0-9_][A-Za-z0-9_-]*').all(),'Use simple anonymous IDs')
    for c in ['batch','sem']:
        check(d[c].str.fullmatch('[0-9]+').all(),'Expected integer '+c)
        d[c]=d[c].astype(int)
    n=8 if historical else 7
    g=d.groupby(['batch','id'])
    check(d['sem'].between(1,n).all() and g['sem'].nunique().eq(n).all(),'Incomplete or unexpected semester')
    check(not d.duplicated(['batch','id','sem','subject']).any(),'Duplicate subject row')
    for e in exams:
        a,b=[pd.to_numeric(d[c]) for c in (e,e+'_max')]
        check((np.isfinite(b)&(b>0)&(a>=0)&(a<=b)).all(),'Invalid '+e+' marks')
        d[e]=100*(a/b)
    past=d[d['sem']<8]
    m=past.groupby(['batch','id','sem'])[exams].mean().unstack()
    features={}
    for e in exams:
        v=m[e]
        features[e+'_avg']=v.mean(axis=1)
        features[e+'_recent']=v[[6,7]].mean(axis=1)
        features[e+'_change']=v[7]-v[1]
        features[e+'_spread']=v.std(axis=1)
    x=pd.DataFrame(features)
    if not historical:return x
    last=d[d['sem']==8]
    check(set(last.subject)==set(subjects),'Match semester 8 subject names to subjects in predict.py')
    y=last.pivot(index=['batch','id'],columns='subject',values=exams)
    y=y.reindex(index=x.index,columns=pd.MultiIndex.from_product([exams,subjects]))
    check(not y.isna().any().any(),'Missing semester 8 subject')
    return x,y

def run(mode):
    check(mode in ('demo','real'),'Choose demo or real')
    folder=ROOT/mode
    x,y=load(folder/'history.csv',True)
    current=load(folder/'current.csv',False)
    batches=x.index.get_level_values(0)
    check(batches.nunique()>=2 and current.index.get_level_values(0).min()>max(batches),'Need two completed batches and a newer current batch')
    test=batches==max(batches)
    model=make_pipeline(StandardScaler(),Ridge(alpha=10))
    model.fit(x[~test],y[~test].values)
    pred=model.predict(x[test]).clip(0,100)
    mae=np.abs(y[test].values-pred).mean(axis=0)
    base=np.abs(y[test].values-y[~test].values.mean(axis=0)).mean(axis=0)
    metrics=pd.DataFrame({'Subject':subjects*2,'Exam':['Pre-final']*4+['Final']*4,'Ridge MAE':mae,'Mean baseline MAE':base})
    model.fit(x,y.values)
    result=model.predict(current).clip(0,100)
    rows=[]
    for (batch,sid),scores in zip(current.index,result):
        for j,s in enumerate(subjects):
            rows.append([batch,sid,s,scores[j],scores[j+4]])
    out=pd.DataFrame(rows,columns=['Batch','Student','Subject','Pre-final %','Final %'])
    for name,df in [('predictions',out),('evaluation',metrics)]:
        df.to_csv(folder/(name+'.csv'),index=False,float_format='%.2f')
    title='Synthetic demo' if mode=='demo' else 'Local estimates'
    def table(df):return df.to_html(index=False,border=0,float_format=lambda v:f'{v:.1f}')
    report=folder/'dashboard.html'
    report.write_text(f"""<!doctype html><meta charset=utf-8><meta name=viewport content="width=device-width, initial-scale=1">
<title>Semester 8 | {title}</title><style>
body{{font:16px system-ui;color:#153245;background:#edf4f5;max-width:960px;margin:5% auto;padding:16px}}
header{{background:#123449;color:white;border-radius:18px;padding:25px}}b{{color:#7fe4cd;letter-spacing:2px}}
table{{width:100%;background:white;border-collapse:collapse}}td,th{{padding:12px;text-align:left;border-bottom:1px solid #dde9ee}}
th{{color:#116957}}details,select{{padding:14px;background:white;border-radius:10px;margin:15px 0}}div{{overflow:auto}}</style>
<header><b>BIT / {title.upper()}</b><h1>Semester 8 estimates</h1>{len(current)} students · 4 subjects · 2 exams per subject</header>
<p>Exploratory estimates only. Keep this report private. It contains all student IDs.</p>
<label>Student <select id=pick></select></label><div id=results>{table(out)}</div>
<details open><summary>Model check · batch {max(batches)} · {sum(test)} students</summary>
<p>Trained on {sum(~test)} earlier students. Average absolute error in percentage points. Lower is better. Compare Ridge with the earlier batch mean for each exam. Predictions above use Ridge refitted on all {len(x)} completed records.</p>
<div>{table(metrics)}</div></details>
<script>
const box=document.querySelector('#pick'), rows=[...document.querySelectorAll('#results tbody tr')];
const key=r=>r.cells[0].textContent+' / '+r.cells[1].textContent;
for(const id of new Set(rows.map(key)))box.add(new Option(id,id));
box.onchange=()=>rows.forEach(r=>r.hidden=key(r)!==box.value);box.onchange();
</script>""",encoding='utf8')
    print(report)
    if '--no-browser' not in sys.argv:webbrowser.open(report.as_uri())
if __name__=='__main__':
    run(sys.argv[1] if len(sys.argv)>1 else 'demo')
