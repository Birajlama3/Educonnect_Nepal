"""One model per paper. The feature builder never reads a final mark."""

from statistics import mean, pstdev
from math import sqrt, isfinite
from .models import Mark, Subject, Prediction, Fit

PAPERS = ("NLP", "DCC", "SCA", "PME")
FEATURES = [
    "Paper pre-board %",
    "Earlier pre-board mean",
    "Recent pre-board mean",
    "S7 minus S1",
    "Earlier attendance %",
    "Earlier assignment %",
]


def latest():
    return Fit.objects.latest("pk")


def summarize(student):
    rows = list(student.marks.filter(subject__core=True).select_related("subject"))
    out = []
    for sem in range(1, 8):
        good = [
            m
            for m in rows
            if m.subject.semester == sem and m.pre is not None and m.final is not None
        ]
        out.append(
            dict(
                sem=sem,
                count=len(good),
                pre=mean(x.pre_pct for x in good) if len(good) == 5 else None,
                final=mean(x.final_pct for x in good) if len(good) == 5 else None,
            )
        )
    return out


def vector(records, paper):
    prior = [records.get(f"S{sem}0{j}") for sem in range(1, 8) for j in range(1, 6)]
    current = records.get(paper)
    if (
        current is None
        or current.pre is None
        or any(m is None or None in (m.pre, m.attendance, m.assignment) for m in prior)
    ):
        return None
    sem = [mean(m.pre_pct for m in prior[i : i + 5]) for i in range(0, 35, 5)]
    return [
        current.pre_pct,
        mean(sem),
        mean(sem[-2:]),
        sem[-1] - sem[0],
        mean(m.attendance for m in prior),
        10 * mean(m.assignment for m in prior),
    ]


def direct_fit(x, y):
    # Solve (Z'Z + I)w = Z'(y - mean(y)) with partial pivoting.
    mu = list(map(mean, zip(*x)))
    sd = [pstdev(col) or 1.0 for col in zip(*x)]
    z = [[(v - m) / s for v, m, s in zip(row, mu, sd)] for row in x]
    b = mean(y)
    n = len(mu)
    a = [
        [sum(row[i] * row[j] for row in z) + int(i == j) for j in range(n)]
        + [sum(row[i] * (t - b) for row, t in zip(z, y))]
        for i in range(n)
    ]
    for j in range(n):
        k = max(range(j, n), key=lambda i: abs(a[i][j]))
        a[j], a[k] = a[k], a[j]
        a[j] = [v / a[j][j] for v in a[j]]
        for i in range(n):
            if i != j:
                a[i] = [p - a[i][j] * q for p, q in zip(a[i], a[j])]
    return dict(
        center=mu,
        scale=sd,
        coef=[row[-1] for row in a],
        intercept=b,
        engine="Python Ridge",
    )


def fit(x, y):
    try:
        from sklearn.preprocessing import StandardScaler
        from sklearn.linear_model import Ridge
        import sklearn
    except ImportError:
        return direct_fit(x, y)
    scaler = StandardScaler()
    reg = Ridge(alpha=1.0).fit(scaler.fit_transform(x), y)
    return dict(
        center=scaler.mean_.tolist(),
        scale=scaler.scale_.tolist(),
        coef=reg.coef_.tolist(),
        intercept=float(reg.intercept_),
        engine="scikit-learn " + sklearn.__version__,
    )


def predict(model, x):
    y = model["intercept"] + sum(
        w * (v - c) / s
        for w, v, c, s in zip(
            model["coef"], x, model["center"], model["scale"], strict=True
        )
    )
    if not isfinite(y):
        raise ValueError("Invalid model result.")
    return min(100, max(0, y))


def metrics(pairs):
    residual = [p - y for y, p in pairs]
    actual = [y for y, p in pairs]
    avg = mean(actual)
    ss = sum((y - avg) ** 2 for y in actual)
    err = sum(v * v for v in residual)
    return dict(
        n=len(pairs),
        mae=mean(map(abs, residual)),
        rmse=sqrt(err / len(pairs)),
        r2=1 - err / ss if ss else None,
    )


def train(cohorts):
    output = {}
    results = {}
    all_pairs = []
    all_base = []
    for paper in PAPERS:
        rows = [(year, vector(r, paper), r[paper].final_pct) for year, r in cohorts]
        train_rows = [(x, y) for year, x, y in rows if year < 2021]
        test = [(x, y) for year, x, y in rows if year == 2021]
        if len(train_rows) < 2 or len(test) < 2:
            raise ValueError("At least two students per split are required.")
        model = fit(*zip(*train_rows))
        pairs = [(y, predict(model, x)) for x, y in test]
        base = [(y, model["intercept"]) for x, y in test]
        results[paper] = {**metrics(pairs), "baseline": metrics(base)["mae"]}
        all_pairs += pairs
        all_base += base
        output[paper] = fit(*zip(*(train_rows + test)))
    results["Overall"] = {**metrics(all_pairs), "baseline": metrics(all_base)["mae"]}
    params = dict(
        models=output,
        features=FEATURES,
        version="preboard-v1",
        algorithm="StandardScaler + Ridge",
        alpha=1.0,
        train_years=[2019, 2020],
        test_year=2021,
        train_n=len(train_rows),
        test_n=len(test),
        refit_n=len(cohorts),
        engine=model["engine"],
    )
    return params, results


def refresh(student, run=None):
    if student.batch.archived or student.batch_id != 2022:
        return
    run = run or latest()
    rows = {m.subject_id: m for m in student.marks.all()}
    Prediction.objects.filter(student=student, fit=run).delete()
    for code in PAPERS:
        x = vector(rows, code)
        if x is not None:
            Prediction.objects.create(
                student=student,
                subject_id=code,
                fit=run,
                pre=x[0],
                final=predict(run.params["models"][code], x),
            )


def guidance(student):
    out = []
    for p in (
        student.estimates.filter(fit=latest())
        .select_related("subject")
        .order_by("subject_id")
    ):
        tips = []
        if p.final < 60:
            tips.append(
                "Review difficult topics with your teacher and repeat a timed paper."
            )
        if p.pre < 65:
            tips.append("Rework incorrect answers from the pre-board paper.")
        if not tips:
            tips.append("Keep a weekly revision schedule and practise past questions.")
        out.append((p, "Review" if p.final < 60 else "Routine", tips))
    return out
