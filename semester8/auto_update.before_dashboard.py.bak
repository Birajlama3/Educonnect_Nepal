"""Rebuild a local report when a pair of student mark files changes."""
import argparse, csv, hashlib, os, shutil, sys, tempfile, time, webbrowser
from datetime import datetime
from html import escape
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parent

def render(dest, params, scores, demo):
    title = "Synthetic data" if demo else "College data"
    stamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    cards = {}
    for year,sid,code,name,pre,final in scores:
        key = f"{year} / {sid}"
        cards.setdefault(key,[]).append((code,name,pre,final))
    options, groups = [], []
    for i,(key,rows) in enumerate(cards.items()):
        options.append(f'<option value="{i}">{escape(key)}</option>')
        cells = "".join(f'<tr><td><b>{escape(code)}</b>{escape(name)}</td><td>{pre:.1f}%</td><td>{final:.1f}%</td></tr>' for code,name,pre,final in rows)
        groups.append(f'<tbody id="student{i}"'+(" hidden" if i else "")+">"+cells+"</tbody>")
    with (dest/"evaluation.csv").open(encoding="utf8") as f:
        detail = "".join(f'<tr><td>{escape(row["subject_code"])}</td><td>{"Pre-final" if row["exam"]=="pre" else "Final"}</td><td>{float(row["ridge_mae_pp"]):.2f}</td><td>{float(row["baseline_mae_pp"]):.2f}</td></tr>' for row in csv.DictReader(f))
    page = """<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="referrer" content="no-referrer"><title>BIT | Semester 8</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#eff3f6;color:#142f46;font:16px/1.5 system-ui,sans-serif}
main{max-width:910px;margin:32px auto;padding:0 18px}header,section{border-radius:16px;padding:22px 26px;margin-bottom:16px}
header{background:#17354d;color:white}header strong{color:#9be5d6;letter-spacing:.09em;text-transform:uppercase;font-size:12px}
h1{margin:10px 0;font-size:clamp(25px,4vw,36px);letter-spacing:-.03em}h2{font-size:19px;margin:0}
p{margin:7px 0}header p{color:#dce9ef}section{background:white;border:1px solid #dce5ed}
.row{display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:10px}
select{padding:7px 9px;border-radius:7px;background:#f0f6f7;border:1px solid #bdcfd8;color:#17354d;font:inherit}
table{width:100%;border-collapse:collapse;margin-top:10px}td,th{text-align:right;padding:13px 6px;border-bottom:1px solid #dce5ed;font-variant-numeric:tabular-nums}
td:first-child,th:first-child{text-align:left}th{color:#466471;font-size:13px}td b{color:#07695e;display:inline-block;min-width:58px}
tbody:last-child tr:last-child td{border:0}#pred td:not(:first-child){font-weight:700;color:#07695e}
.bar{display:flex;gap:14px;flex-wrap:wrap;margin:14px 0}.bar div{flex:1 0 155px;background:#edf5f6;border-radius:9px;padding:12px 16px;color:#345762;font-size:14px}
.bar div:first-child{background:#dfefeb}.bar b{display:block;color:#123c49;font-size:26px}
small,section p,footer{color:#506573;font-size:14px}summary{cursor:pointer;color:#09685c;font-weight:600}
@media(max-width:570px){main{margin:14px auto;padding:0 9px}header,section{padding:16px 12px}td,th{font-size:13px;padding:10px 4px}#pred td b{display:block}.bar{gap:7px}.bar div{flex:1 0 115px;padding:9px}}
</style></head><body><main>"""
    note = ("This example uses fictional marks. It cannot establish accuracy for your college." if demo
            else "Keep this report private. It contains all student codes. The selector only changes the view.")
    page += f"""<header><strong>BIT &nbsp; / &nbsp; {title}</strong><h1>Semester 8 estimates</h1><p>{note}</p></header>
<section><div class="row"><h2>Predicted marks</h2><label>Student <select id="pick">{''.join(options)}</select></label></div>
<table id="pred"><thead><tr><th>Subject</th><th>Pre-final</th><th>Final</th></tr></thead>{''.join(groups)}</table>
<small>Each percentage uses the exam’s own full marks. The model uses only semesters 1–7 for this student.</small></section>
<section><h2>How far off were the predictions?</h2><p>Training used {params['train_n']} students. Testing used {params['test_n']} different students from {params['test_year']}.</p>
<div class="bar"><div>Ridge model<b>{params['model_mae_pp']:.2f} pts</b></div><div>Earlier batch average<b>{params['baseline_mae_pp']:.2f} pts</b></div></div>
<p>Mean absolute error measures the average difference in percentage points. A smaller error is better.</p>
<details><summary>View errors by subject</summary><table><thead><tr><th>Subject</th><th>Exam</th><th>Ridge</th><th>Average</th></tr></thead><tbody>{detail}</tbody></table></details></section>
<footer>Last successful run at {stamp} local time. The final fit used {params['refit_n']} past students. Refresh this page after a successful CSV update.</footer>"""
    page += """</main><script>
const pick=document.getElementById('pick');
const select=()=>document.querySelectorAll('#pred tbody').forEach(g=>g.hidden=g.id!=='student'+pick.value);
pick.addEventListener('change',select);select();
</script></body></html>"""
    (dest/"dashboard.html").write_text(page,encoding="utf8")

def fingerprint(folder):
    return tuple(hashlib.sha256((folder/f).read_bytes()).digest() for f in ("history.csv","current.csv"))

def update(folder, mode, codes, before):
    if not folder.is_dir():
        raise ValueError("Input folder not found.")
    # Build in isolation so a failed read cannot replace the previous report.
    with tempfile.TemporaryDirectory(prefix=".run-",dir=folder) as tmp:
        tmp = Path(tmp)
        for name in ("history.csv","current.csv"):
            shutil.copyfile(folder/name,tmp/name)
        if fingerprint(tmp)!=before:
            raise ValueError("Files changed while reading. Save both inputs again.")
        out = tmp/"results"
        if mode in ("demo","real"):
            # Run the project's existing eight-column pipeline against the copy.
            import subprocess
            shutil.copyfile(PROJECT/"predict.py",tmp/"predict.py")
            (tmp/mode).mkdir()
            for name in ("history.csv","current.csv"):
                shutil.copyfile(tmp/name,tmp/mode/name)
            subprocess.run([sys.executable,str(tmp/"predict.py"),mode,"--no-browser"],cwd=tmp,check=True)
            dest = folder/"results"
            outputs=[tmp/mode/n for n in ("predictions.csv","evaluation.csv","dashboard.html")]
        else:
            from predict import run
            params, scores = run(tmp,out,codes)
            render(out,params,scores,mode=="sample")
            dest = folder/"results"
            outputs=list(out.iterdir())
        if fingerprint(folder)!=before:
            raise ValueError("Input changed during calculation. Waiting for the next save.")
        if dest.is_symlink():
            raise ValueError("Choose a regular results folder.")
        dest.mkdir(exist_ok=True)
        for f in sorted(outputs,key=lambda x:x.name=="dashboard.html"):
            os.replace(f,dest/f.name)
        return dest/"dashboard.html"

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode",nargs="?",default="sample",choices=["sample","college","demo","real"])
    parser.add_argument("--once",action="store_true",help="Rebuild once and exit")
    parser.add_argument("--open",action="store_true",help="Open the first successful dashboard locally")
    parser.add_argument("--codes",nargs=4,default=["NLP","DCC","SCA","PME"])
    args=parser.parse_args()
    folder=(PROJECT if args.mode in ("demo","real") else HERE)/args.mode
    old=None
    launched=False
    if not args.once: print(f"Watching {folder} for changes to history.csv and current.csv. Press Ctrl+C to stop.",flush=True)
    while True:
        try:
            now=fingerprint(folder)
            if now!=old:
                if not args.once:
                    time.sleep(.6)
                    if fingerprint(folder)!=now:
                        continue
                old=now
                report=update(folder,args.mode,args.codes,now)
                print("Updated",report,flush=True)
                if args.open and not launched:
                    webbrowser.open(report.as_uri())
                    launched=True
            if args.once: return 0
        except ModuleNotFoundError as e:
            print(f"Missing {e.name}. Run python -m pip install -r requirements.txt from StudentPrediction.",file=sys.stderr)
            return 1
        except Exception as e:
            print(f"No new report. Previous results may be stale. {e}",file=sys.stderr,flush=True)
            if args.once: return 1
            if isinstance(e,OSError):old=None
        time.sleep(1.6)

if __name__=="__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        print("\nStopped watching. All source files are unchanged.")

