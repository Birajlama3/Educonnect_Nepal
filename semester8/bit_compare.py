"""Extend BIT Insights with a reproducible model comparison on past cohorts.

Run from StudentPrediction with Python 3. The input CSVs and predict.py are
never written. Run with --restore to remove this dashboard integration.
"""
import argparse
import csv
from pathlib import Path
import os
import subprocess
import sys
import tempfile

NAMES = ['Ridge', 'Random Forest', 'Linear Regression', 'Earlier batch average']

def compare(history_path, evaluation, params, dest):
    """Only a prior cohort may train a model that scores a later cohort."""
    import numpy as np
    import pandas as pd
    from sklearn.ensemble import RandomForestRegressor
    from sklearn.linear_model import LinearRegression
    from sklearn.preprocessing import StandardScaler
    from sklearn.pipeline import make_pipeline
    from predict import read_marks, make_features, fit, KEYS
    history, _ = read_marks(history_path)
    x = make_features(history)
    semester8 = history[history.semester == 8].set_index(KEYS + ['subject_code'])
    targets = pd.DataFrame(index=x.index)
    for j, item in enumerate(evaluation):
        targets[j] = semester8.xs(item['code'],level='subject_code')[item['exam']]
    if targets.isna().any(axis=None):
        raise ValueError('Check semester 8 outcomes before comparing models.')
    batches = x.index.get_level_values('batch_year')
    comparisons = []
    export_rows = []
    for year in sorted(set(batches),reverse=True):
        train = batches < year
        test = batches == year
        if train.sum() < 2:
            continue
        X = x.loc[train]
        Y = targets.loc[train].to_numpy()
        Xtest = x.loc[test]
        actual = targets.loc[test].to_numpy()
        # All methods use the same prior batches and the same eight targets.
        estimates = [
            fit(X,Y).predict(Xtest),
            RandomForestRegressor(n_estimators=200,random_state=42,n_jobs=1).fit(X,Y).predict(Xtest),
            make_pipeline(StandardScaler(),LinearRegression()).fit(X,Y).predict(Xtest),
            np.broadcast_to(Y.mean(axis=0),actual.shape)
        ]
        errors = np.abs(np.clip(np.array(estimates),0,100)-actual)
        values = np.column_stack((errors.mean(axis=(1,2)),errors.mean(axis=1))).T
        if int(year) == int(params['test_year']):
            if not (np.allclose(values[1:,0],[i['ridge'] for i in evaluation],atol=1e-6)
                    and np.allclose(values[1:,3],[i['base'] for i in evaluation],atol=1e-6)):
                raise ValueError('Model comparison does not match the saved holdout results.')
        result = dict(year=int(year),train=int(train.sum()),test=int(test.sum()),
                      years=sorted(set(map(int,batches[train]))), scores=values.tolist())
        comparisons.append(result)
        for j, scores in enumerate(values):
            label = evaluation[j-1]['code'] if j else 'All subjects'
            if label.lstrip().startswith(('=','+','-','@')):
                label="'"+label
            exam = evaluation[j-1]['exam'] if j else 'both'
            export_rows.append([int(year),int(train.sum()),int(test.sum()),label,exam,
                                *[round(float(n),6) for n in scores]])
    if not comparisons:
        raise ValueError('No eligible earlier batch was available.')
    with (dest/'model_comparison.csv').open('w',encoding='utf-8-sig',newline='') as fp:
        writer=csv.writer(fp)
        writer.writerow(['test_batch','training_students','test_students','subject','exam',
                         'ridge_mae_pp','random_forest_mae_pp','linear_mae_pp','baseline_mae_pp'])
        writer.writerows(export_rows)
    return {'names':NAMES,'folds':comparisons}

def extend(template,data,dest,current_path):
    data['comparison']=compare(current_path.parent/'history.csv',data['eval'],data['model'],dest)
    anchor='<div id="checks"></div>'
    if anchor not in template or '</body>' not in template:
        raise ValueError('Update the BIT Insights dashboard template first.')
    return (template.replace('</style>',STYLE+'\n</style>',1)
            .replace(anchor,anchor+SECTION,1)
            .replace('</body>',SCRIPT+'\n</body>',1))

STYLE=r"""
#comparison{padding:22px 24px;margin-bottom:20px}
#comparison .cc-title,#comparison .cc-settings,#comparison .cc-foot{display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap}
#comparison .cc-settings{gap:9px;justify-content:flex-start}
#comparison select{color:var(--ink);background:var(--surface);border:1px solid var(--line);border-radius:8px;max-width:100%;font:inherit;font-size:13px;padding:8px;cursor:pointer}
#cc-conditions{margin:6px 0 17px;color:var(--muted);font-size:13px}
#comparison .cc-line{display:grid;grid-template-columns:178px minmax(26px,1fr) 74px;gap:15px;align-items:center;min-height:38px;font-size:13px}
#comparison .cc-line strong{text-align:right;font-size:15px}
#comparison .cc-track{height:12px;background:var(--soft);border-radius:4px;overflow:hidden}
#comparison .cc-track i{display:block;height:100%;border-radius:4px;background:var(--cc-color)}
#comparison .cc-name{font-weight:700}
#comparison .cc-foot{padding-top:16px;border-top:1px solid var(--line);margin-top:14px}
#cc-note{max-width:74%;font-size:13px;color:var(--muted)}
#comparison summary{cursor:pointer;color:var(--brand);font-weight:700;font-size:13px}
#comparison details{margin-top:14px}
#comparison details p{margin:8px 0;color:var(--muted);font-size:13px}
#comparison option{background:var(--surface);color:var(--ink)}
@media(max-width:680px){#comparison{padding:16px;margin-bottom:14px}#comparison .cc-settings{width:100%}#comparison select{font-size:12px;min-width:0}#cc-which{flex:1}#comparison .cc-line{grid-template-columns:122px minmax(26px,1fr) 52px;gap:8px;min-height:39px;font-size:12px}#comparison .cc-line strong{font-size:13px}#cc-note{max-width:none}#comparison .cc-track{height:9px}#comparison .cc-title{gap:10px}}
"""
SECTION=r"""
<section class="panel" id="comparison" aria-labelledby="cc-head">
<div class="cc-title"><h2 id="cc-head">Model comparison</h2>
<div class="cc-settings"><select id="cc-year" aria-label="Comparison test batch"></select><select id="cc-which" aria-label="Comparison subject and exam"></select></div></div>
<p id="cc-conditions"></p>
<div id="cc-list" role="list"></div>
<div class="cc-foot"><p id="cc-note" role="status"></p><button type="button" class="btn" id="cc-export">Export comparison</button></div>
<details><summary>How this comparison works</summary>
<p>Each model uses the same students from earlier batches. The selected batch stays out of training. Each bar shows mean absolute error in percentage points. Shorter bars mean smaller errors. All subjects gives equal weight to every exam.</p>
<p>Ridge and Linear Regression use standardized features. Random Forest uses 200 trees with a fixed seed of 42. The baseline predicts the earlier batches’ mean for each subject and exam. All methods use the same 0–100% bounds.</p>
<p>These controls change this comparison only. The other panels report the latest test batch. Student predictions still use Ridge fitted on all historical students.</p>
</details></section>
"""
SCRIPT=r"""
<script>
(function(){
const {names,folds}=D.comparison;
const year=byId('cc-year'), which=byId('cc-which'), list=byId('cc-list');
const labels=['All subjects',...D.eval.map(r=>r.code+' · '+displayExam(r.exam))];
folds.forEach((r,i)=>year.add(new Option('Test '+r.year,String(i))));
labels.forEach((title,i)=>which.add(new Option(title,String(i))));
const colors=['var(--accent)','var(--teal)','#ce843d','#8795ac'];
const display=()=>{
 const f=folds[+year.value],j=+which.value,vals=f.scores[j];
 const max=Math.max(1,...vals);
 const ranked=vals.map((n,i)=>({n,i})).sort((a,b)=>a.n-b.n);
 byId('cc-conditions').textContent='Trained on '+f.train+' students ('+f.years.join(', ')+'). Tested on '+f.test+' in '+f.year+'. Lower MAE is better.';
 list.innerHTML=ranked.map(({n,i})=>'<div class="cc-line" role="listitem"><span class="cc-name">'+safe(names[i])+'</span><span aria-hidden="true" class="cc-track"><i style="--cc-color:'+colors[i]+';width:'+100*n/max+'%"></i></span><strong>'+n.toFixed(2)+' pts</strong></div>').join('');
 const best=ranked[0],next=ranked[1];
 const note=best.n.toFixed(2)===next.n.toFixed(2)?'The two lowest errors round to the same value.':names[best.i]+' has the lowest error, '+(next.n-best.n).toFixed(2)+' points below '+names[next.i]+'.';
 byId('cc-note').textContent=note+(D.demo?' These results use fictional marks.':' Check new batches before changing models.');
};
year.onchange=which.onchange=display;display();
byId('cc-export').disabled=!!D.warning;
byId('cc-export').onclick=()=>{
 const f=folds[+year.value],j=+which.value;
 download('BIT_comparison_'+f.year+'_'+j+'.csv',[['data_type','test_year','train_students','test_students','exam_scope','method','mae_pp'],...names.map((n,i)=>[mode,f.year,f.train,f.test,labels[j],n,f.scores[j][i].toFixed(6)])]);
};
})();
</script>
"""

def put(target,contents):
    with tempfile.NamedTemporaryFile(dir=target.parent,delete=False) as temp:
        temp.write(contents)
    try:
        os.replace(temp.name,target)
    finally:
        Path(temp.name).unlink(missing_ok=True)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--restore',action='store_true')
    parser.add_argument('--once',action='store_true')
    parser.add_argument('--no-browser',action='store_true')
    args=parser.parse_args()
    root=Path.cwd().resolve()
    sem=root if root.name=='semester8' else root/'semester8'
    view=sem/'dashboard_view.py'
    template=sem/'bit_dashboard.html'
    module=sem/'bit_compare.py'
    backup=sem/'dashboard_view.before_comparison.bak'
    if not all((sem/p).is_file() for p in ('dashboard_view.py','auto_update.py','predict.py','bit_dashboard.html','sample/history.csv')):
        sys.exit('Open the updated StudentPrediction folder in VS Code and run from its terminal.')
    if any(p.is_symlink() for p in (sem,view,module,backup,template)):
        sys.exit('Use regular project files for the comparison update.')
    old=view.read_bytes()
    src=old.decode('utf-8-sig').replace('\r\n','\n')
    anchor='    template=TEMPLATE.read_text(encoding=\'utf-8\')'
    patch=anchor+'\n    from bit_compare import extend\n    template=extend(template,data,dest,current_path)'
    if args.restore:
        if not backup.is_file() or patch not in src or src.replace(patch,anchor)!=backup.read_text(encoding='utf-8-sig'):
            sys.exit('No matching backup or local edits found. No changes made.')
        put(view,backup.read_bytes())
        print('Previous dashboard restored.',flush=True)
    else:
        page=template.read_text(encoding='utf-8')
        if src.count(anchor)!=1 or 'def draw(dest, params, scores, demo, current_path):' not in src or not all(p in page for p in ('<div id="checks"></div>','function download(', 'const D=JSON.parse','</body>')):
            sys.exit('Unrecognized dashboard version. No changes made.')
        source=Path(__file__).read_bytes()
        if module.exists() and module.read_bytes()!=source:
            sys.exit('A different bit_compare.py exists. Local edits were kept.')
        if patch not in src:
            if backup.exists() and backup.read_bytes()!=old:
                sys.exit('An unrelated backup already exists. No changes made.')
            changed=src.replace(anchor,patch,1)
            compile(changed,str(view),'exec')
            if not backup.exists():put(backup,old)
            if not module.exists():put(module,source)
            put(view,changed.encode('utf-8'))
        elif not module.exists():
            put(module,source)
        print('Model comparison enabled. See Model evaluation in BIT Insights.',flush=True)
    paths=[sem.parent/'.venv'/'Scripts'/'python.exe',sem.parent/'.venv'/'bin'/'python']
    python=next((str(p) for p in paths if p.is_file()),sys.executable)
    command=[python,str(sem/'auto_update.py'),'sample']
    if not args.no_browser:command.append('--open')
    if args.once or args.restore:command.append('--once')
    try:
        return subprocess.call(command,cwd=sem.parent)
    except KeyboardInterrupt:
        return 0

if __name__=='__main__':
    sys.exit(main())

