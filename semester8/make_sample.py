"""Generate synthetic BIT marks in a fresh folder. This never reads college data."""
import csv
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parent
SEED = 20261213
FIELDS = ["batch_year","student_id","semester","subject_code","subject_name",
          "pre_marks","pre_full","final_marks","final_full","attempt","pre_status",
          "final_status","curriculum","attendance_pct","assignment_out_of_10",
          "practical_out_of_20","credits"]
COURSES = [
 ["Programming I","Mathematics I","Digital Logic","English","Computer Fundamentals"],
 ["Programming II","Mathematics II","Web Technology","Accounting","Discrete Structures"],
 ["Data Structures","Statistics","Computer Architecture","Database Systems","Communication"],
 ["Algorithms","Operating Systems","Computer Networks","Software Engineering","Numerical Methods"],
 ["Web Development","Information Systems","Artificial Intelligence","Computer Graphics","Research Methods"],
 ["Machine Learning","Network Security","Data Mining","Mobile Development","IT Project Management"],
 ["Deep Learning","Cloud Fundamentals","Business Analytics","Professional Ethics","IT Strategy"],
 ["Natural Language Processing","Distributed and Cloud Computing","Supply Chain Analytics",
  "Principles of Management and Entrepreneurship in IT"]]
TARGETS = ["NLP","DCC","SCA","PME"]

def generate(folder):
    folder.mkdir(parents=True,exist_ok=True)
    paths = [folder / f for f in ["history.csv","current.csv","college_template.csv"]]
    if any(p.exists() for p in paths):
        raise SystemExit("Use an empty folder so existing CSV files stay intact.")
    rng = np.random.default_rng(SEED)
    def score(p,full):
        return int(np.clip(np.rint(p*full/100),0,full))
    def student(year,sid,current=False):
        base, slope = (72,1) if current else (rng.normal(65,11),rng.normal(0.4,1.45))
        pref_bias = rng.normal(-2.2,2.4)
        for sem, names in enumerate(COURSES[:7 if current else 8],1):
            perf = base + (sem-4)*slope + rng.normal(0,2.5)
            for ix, name in enumerate(names):
                code = TARGETS[ix] if sem==8 else f"S{sem}0{ix+1}"
                ability = perf + ([-2,0,2,1][ix] if sem==8 else ix-2) + rng.normal(0,3)
                pre = score(ability+pref_bias+rng.normal(0,4.4),40)
                final = score(ability+rng.normal(0,4.6),60)
                if current:
                    final = [[37,40,38,42,41],[41,39,42,40,42],[41,43,44,39,43],
                             [43,41,45,44,43],[44,42,45,44,47],[43,45,48,45,47],
                             [49,46,51,47,47]][sem-1][ix]
                    pre = [[26,25,28,26,25],[25,29,27,27,26],[26,28,30,27,27],
                           [27,28,29,30,28],[29,29,31,27,30],[30,32,28,31,29],
                           [30,31,33,32,30]][sem-1][ix]
                    ability = (pre/40+final/60)*50
                row = [year,sid,sem,code,name,pre,40,final,60,"Regular","Present","Present",
                       "DEMO-A",score(49+0.51*ability+rng.normal(0,5),100),score(ability+9,10),
                       score(ability+6,20) if sem<8 and ix in (0,2) else "",3]
                yield row
    history = [r for y in (2021,2022,2023) for i in range(1,22)
               for r in student(y,f"B{y%100}-{i:02d}")]
    current = list(student(2024,"101",True))
    for path,rows in zip(paths,[history,current,[]]):
        with path.open("x",encoding="utf-8-sig",newline="") as f:
            writer=csv.writer(f)
            writer.writerow(FIELDS)
            writer.writerows(rows)
    print(f"Created {len(history)} historical rows and {len(current)} current rows in {folder}")

if __name__=="__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--folder",type=Path,default=ROOT/"regenerated")
    generate(parser.parse_args().folder)

