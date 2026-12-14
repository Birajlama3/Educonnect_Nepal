"""Run an offline batch-based evaluation, then refit and predict Semester 8."""
from pathlib import Path
import argparse, json
import numpy as np
import pandas as pd
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

ROOT = Path(__file__).resolve().parent
KEYS = ["batch_year","student_id"]
EXAMS = ["pre","final"]
FEATURES = [f"{exam}_{stat}" for exam in EXAMS for stat in ["mean","recent","trend","std"]]

def require(condition, message):
    if not condition:
        raise ValueError(message)

def read_marks(path, current=False):
    df = pd.read_csv(path, dtype=str, keep_default_na=False, encoding="utf-8-sig")
    needed = KEYS + ["semester","subject_code","subject_name","attempt","curriculum"] + [
        f"{e}_{f}" for e in EXAMS for f in ["marks","full","status"]]
    missing = sorted(set(needed)-set(df.columns))
    require(not missing, f"{path.name} missing columns {missing}")
    df = df[needed].apply(lambda col: col.str.strip())
    require(len(df)>0,f"{path.name} has no records")
    require(not df[KEYS+["semester","subject_code","subject_name","attempt","curriculum"]].eq("").any(axis=None),
            "Fill all identifiers and curriculum fields.")
    require(df.attempt.isin(["Regular","Back"]).all(),"Use Regular or Back for attempt.")
    for c in ["batch_year","semester"]:
        require(df[c].str.fullmatch(r"\d+").all(), f"Use integer values for {c}")
        df[c] = df[c].astype(int)
    require(df.semester.between(1,7 if current else 8).all(),f"Invalid semester in {path.name}. Current data may only contain semesters 1–7.")
    require(df.groupby("student_id").batch_year.nunique().max()==1,"Assign each student a unique code across all years.")
    regular = df[df.attempt=="Regular"].copy()
    require(set(df.student_id)==set(regular.student_id),"A student has only back exams. Check for missing first attempts.")
    require(not regular.duplicated(KEYS+["semester","subject_code"]).any(),"Duplicate regular subject row.")
    for exam in EXAMS:
        status = regular[exam+"_status"]
        require(status.isin(["Present","Absent","Pending"]).all(),f"Unexpected {exam} status.")
        full = pd.to_numeric(regular[exam+"_full"],errors="coerce")
        mark = pd.to_numeric(regular[exam+"_marks"],errors="coerce")
        present = status.eq("Present")
        require((np.isfinite(full)&(full>0)).all(),f"Invalid {exam} full marks.")
        require((~present | (mark.ge(0)&mark.le(full))).all(),f"Missing or invalid {exam} mark for a present student.")
        require((present | regular[exam+"_marks"].eq("")).all(),f"Leave {exam} marks blank for absent or pending results.")
        regular[exam] = (100*mark/full).where(present)
    # Strict checks prevent a partly supplied cohort being used silently.
    require(regular[EXAMS].notna().all(axis=None),
            "Regular results are incomplete. Review absences and pending marks before fitting. Never replace missing marks with zero.")
    return regular, len(df)-len(regular)

def make_features(rows):
    sem = rows[rows.semester<=7].groupby(KEYS+["semester"])[EXAMS].mean().unstack()
    require(set(sem.index.get_level_values("student_id"))==set(rows.student_id),"Student missing all prior semesters.")
    x = pd.DataFrame(index=sem.index)
    for exam in EXAMS:
        values = sem[exam].reindex(columns=range(1,8))
        require(values.notna().all(axis=None),"Each student needs all seven prior semesters.")
        x[exam+"_mean"] = values.mean(axis=1)
        x[exam+"_recent"] = values[[6,7]].mean(axis=1)
        x[exam+"_trend"] = values[7]-values[1]
        x[exam+"_std"] = values.std(axis=1,ddof=0)
    return x[FEATURES]

def fit(x,y):
    return make_pipeline(StandardScaler(),Ridge(alpha=1.0)).fit(x,y)

def run(folder, output, codes):
    history, hback = read_marks(folder/"history.csv")
    current, cback = read_marks(folder/"current.csv",True)
    require(not set(history.student_id)&set(current.student_id),"Current students must be distinct from history.")
    require(current.batch_year.min()>history.batch_year.max(),"Current cohort must follow historical cohorts.")
    require(len(set(history.curriculum)|set(current.curriculum))==1,"Use one compatible curriculum at a time.")
    require(len(codes)==len(set(codes))==4,"Provide four distinct target subject codes.")
    # Require the same courses in each prior semester for this simple example.
    prior = pd.concat([history[history.semester<8],current])
    courses = prior.groupby(KEYS+["semester"]).subject_code.apply(lambda s: tuple(sorted(s)))
    require(courses.groupby(level="semester").nunique().eq(1).all(),
            "Check missing courses or electives. This example expects consistent subject lists per semester.")
    x, xc = make_features(history), make_features(current)
    final = history[(history.semester==8)&history.subject_code.isin(codes)]
    require(set(codes)==set(final.subject_code),"Check the four target codes in semester 8 or pass --codes.")
    require(final.groupby("subject_code").subject_name.nunique().eq(1).all(),"Check inconsistent target subject names.")
    names = final.set_index("subject_code").subject_name.to_dict()
    targets = [(s,e) for s in codes for e in EXAMS]
    y = pd.DataFrame(index=x.index)
    for s,e in targets:
        y[s+"_"+e] = final[final.subject_code==s].set_index(KEYS)[e]
    require(y.notna().all(axis=None),"Each historical student needs all eight Semester 8 target marks.")
    years = x.index.get_level_values("batch_year")
    test = years==years.max()
    require(test.any() and (~test).sum()>=2, "Use at least two historical batches and at least two training students.")
    model = fit(x[~test],y[~test])
    actual = y[test].to_numpy()
    estimated = np.clip(model.predict(x[test]),0,100)
    baseline = y[~test].mean().to_numpy()
    mae = np.abs(estimated-actual).mean(axis=0)
    mean_mae = np.abs(baseline-actual).mean(axis=0)
    # Save holdout scores before refitting on all historical students.
    refit = fit(x,y)
    predicted = np.clip(refit.predict(xc),0,100)
    scaler, ridge = refit.steps[0][1], refit.steps[1][1]
    params = {"feature_names":FEATURES,"target_names":list(y.columns),"mean":scaler.mean_.tolist(),
        "scale":scaler.scale_.tolist(),"weights":ridge.coef_.tolist(),"intercept":ridge.intercept_.tolist(),
        "train_years":sorted(set(years[~test].tolist())),"test_year":int(years.max()),
        "train_n":int((~test).sum()),"test_n":int(test.sum()),"refit_n":len(x),"back_rows_ignored":hback+cback,
        "model_mae_pp":float(mae.mean()),"baseline_mae_pp":float(mean_mae.mean())}
    evaluation = [[s,names[s],e,mae[j],mean_mae[j]] for j,(s,e) in enumerate(targets)]
    details = [[*key,s,e,actual[i,j],estimated[i,j],baseline[j]] for i,key in enumerate(x[test].index)
               for j,(s,e) in enumerate(targets)]
    predictions = [[*key,s,names[s],*predicted[i,2*j:2*j+2]] for i,key in enumerate(xc.index)
                   for j,s in enumerate(codes)]
    output.mkdir(parents=True,exist_ok=True)
    def save(name, rows, cols):
        pd.DataFrame(rows,columns=cols).to_csv(output/(name+".csv"),index=False,float_format="%.8f")
    save("evaluation",evaluation,["subject_code","subject_name","exam","ridge_mae_pp","baseline_mae_pp"])
    save("test_results",details,KEYS+["subject_code","exam","actual_pct","ridge_pct","baseline_pct"])
    save("predictions",predictions,KEYS+["subject_code","subject_name","pre_pct","final_pct"])
    pd.concat([x,xc]).to_csv(output/"features.csv",float_format="%.8f")
    (output/"model.json").write_text(json.dumps(params,indent=2),encoding="utf-8")
    print(f"Train {sum(~test)} | Test {sum(test)} in {years.max()} | Refit {len(x)} | Back exams ignored {hback+cback}")
    print(f"Mean absolute error (percentage points): Ridge {mae.mean():.2f}, training mean {mean_mae.mean():.2f}")
    for _,sid,s,_,p,f in predictions:
        print(f"{sid}  {s:5s} pre-final {p:.1f}%   final {f:.1f}%")
    return params, predictions

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data",type=Path,default=ROOT/"sample",help="Folder with history.csv and current.csv")
    parser.add_argument("--out",type=Path,help="Result folder, default DATA/results")
    parser.add_argument("--codes",nargs=4,default=["NLP","DCC","SCA","PME"])
    args=parser.parse_args()
    try:
        run(args.data,args.out or args.data/"results",args.codes)
    except ValueError as exc:
        parser.error(str(exc))

