"""Rebuild a local report when a pair of student mark files changes."""
import argparse, csv, hashlib, os, shutil, sys, tempfile, time, webbrowser
from dashboard_view import draw, flag_stale
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parent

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
            draw(out,params,scores,mode=="sample",tmp/"current.csv")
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
            if args.mode in ("sample","college"):
                try:
                    flag_stale(folder,e)
                except (OSError,ValueError,TypeError):
                    print("The dashboard could not show a warning. Check the CSV files.",file=sys.stderr)
            print(f"No new report. Previous results may be stale. {e}",file=sys.stderr,flush=True)
            if args.once: return 1
            if isinstance(e,OSError):old=None
        time.sleep(1.6)

if __name__=="__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        print("\nStopped watching. All source files are unchanged.")

