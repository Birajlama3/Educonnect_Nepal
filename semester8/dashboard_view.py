"""Offline BIT dashboard. This module reads selected inputs and never trains a model."""
import csv
from collections import defaultdict
from datetime import datetime
import json
import math
import os
from pathlib import Path
import tempfile

HERE = Path(__file__).resolve().parent
TEMPLATE = HERE / "bit_dashboard.html"
PREFIX = '<script id="report-data" type="application/json">'
SUFFIX = '</script>'

def rows(path):
    with path.open('r', encoding='utf-8-sig',newline='') as handle:
        yield from csv.DictReader(handle)

def to_json(payload):
    return json.dumps(payload,separators=(',',':'),allow_nan=False,ensure_ascii=False).replace('&',r'\u0026').replace('<',r'\u003c').replace('>',r'\u003e').replace('\u2028',r'\u2028').replace('\u2029',r'\u2029')

def draw(dest, params, scores, demo, current_path):
    marks=defaultdict(lambda:[[],[]])
    for row in rows(current_path):
        if row['attempt'].strip()!='Regular':
            continue
        key=(int(row['batch_year']),row['student_id'].strip(),int(row['semester']))
        for col,exam in enumerate(('pre','final')):
            marks[key][col].append(100*float(row[exam+'_marks'])/float(row[exam+'_full']))
    groups={}
    for year,sid,code,name,pre,final in scores:
        key=(int(year),str(sid))
        if key not in groups:
            trend=[]
            for sem in range(1,8):
                values=marks[key+(sem,)]
                trend.append([math.fsum(v)/len(v) for v in values])
            groups[key]={'year':key[0],'id':key[1],'trend':trend,'rows':[]}
        groups[key]['rows'].append({'code':str(code),'name':str(name),'pre':float(pre),'final':float(final)})
    outliers=defaultdict(int)
    for row in rows(dest/'test_results.csv'):
        if abs(float(row['actual_pct'])-float(row['ridge_pct']))>10:
            outliers[(row['subject_code'],row['exam'])]+=1
    evaluation=[]
    for row in rows(dest/'evaluation.csv'):
        code,exam=row['subject_code'],row['exam']
        evaluation.append({'code':code,'name':row['subject_name'],'exam':exam,'index':len(evaluation)//2,
            'ridge':float(row['ridge_mae_pp']),'base':float(row['baseline_mae_pp']),'over10':outliers[(code,exam)]})
    keys=['train_years','test_year','train_n','test_n','refit_n','model_mae_pp','baseline_mae_pp']
    data={'students':list(groups.values()),'eval':evaluation,'model':{k:params[k] for k in keys},
          'demo':demo,'stamp':datetime.now().astimezone().strftime('%d %b %Y, %H:%M:%S %Z'),'warning':''}
    template=TEMPLATE.read_text(encoding='utf-8')
    from bit_compare import extend
    template=extend(template,data,dest,current_path)
    if template.count('__REPORT_JSON__')!=1:
        raise ValueError("Template data marker is missing or duplicated.")
    (dest/'dashboard.html').write_text(template.replace('__REPORT_JSON__',to_json(data)),encoding='utf-8')

def flag_stale(folder, problem):
    """Update only the notice in a previously successful version 2 report."""
    report=folder/'results'/'dashboard.html'
    if not report.is_file() or report.is_symlink() or report.parent.is_symlink():
        return
    old=report.read_text(encoding='utf-8')
    start,found,rest=old.partition(PREFIX)
    if not found:
        return
    data,found,end=rest.partition(SUFFIX)
    if not found:
        return
    state=json.loads(data)
    msg=str(problem)[:280] if isinstance(problem,ValueError) else 'See the terminal for the cause of the failed update.'
    if not msg or state.get('warning')==msg:
        return
    state['warning']=msg
    with tempfile.NamedTemporaryFile('w',encoding='utf-8',dir=report.parent,delete=False) as fp:
        fp.write(start+PREFIX+to_json(state)+SUFFIX+end)
    try:
        os.replace(fp.name,report)
    finally:
        Path(fp.name).unlink(missing_ok=True)

