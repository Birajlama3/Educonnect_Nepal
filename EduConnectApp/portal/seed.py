"""Validate and import a complete set of pseudonymous teaching records."""

import csv, io, re, math, secrets, hashlib
from pathlib import Path
from django.conf import settings
from django.db import transaction
from django.contrib.auth.models import User, Group
from .models import (
    Batch,
    Student,
    Subject,
    Mark,
    Fit,
    Assignment,
    Dataset,
    DatasetRow,
    Evaluation,
    Family,
    Notice,
)
from .forecast import train, refresh, PAPERS

DATA = settings.BASE_DIR / "data"
FIELDS = "batch_year student_code subject_code pre_marks final_marks attendance_pct assignment_out_of_10 practical_out_of_20".split()


def courses():
    with (DATA / "courses.csv").open() as f:
        return {
            r["code"]: (r["subject"], int(r["semester"])) for r in csv.DictReader(f)
        }


def parse(raw, history):
    if len(raw) > 4_000_000:
        raise ValueError("Max file size is 4 MB.")
    reader = csv.DictReader(
        io.StringIO(raw.decode("utf-8-sig"), newline=""), strict=True
    )
    header = reader.fieldnames or []
    missing = set(FIELDS) - set(header)
    if missing:
        raise ValueError("Missing columns: " + ", ".join(sorted(missing)))
    if len(header) != len(FIELDS):
        raise ValueError("Use exactly the eight template columns.")
    catalog = courses()
    rows = {}
    seen = {}
    years = {2019, 2020, 2021} if history else {2022}
    for r in reader:

        def valid(ok, why):
            if not ok:
                raise ValueError(f"Row {reader.line_num}: {why}")

        valid(None not in r and None not in r.values(), "Wrong column count.")
        y, s, c = [r[k].strip() for k in FIELDS[:3]]
        valid(y in map(str, years), "Unexpected batch year.")
        valid(
            re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_-]{0,35}", s),
            "Use a pseudonymous student code.",
        )
        valid(c in catalog, "Unknown subject.")
        y = int(y)
        valid(seen.setdefault(s, y) == y, "Student code reused in different years.")
        group = rows.setdefault((y, s), {})
        valid(c not in group, "Duplicate student and paper.")

        def score(field, limit, required=True):
            v = r[field].strip()
            if not v and not required:
                return None
            try:
                n = float(v)
            except ValueError:
                raise ValueError(f"Row {reader.line_num}: missing or invalid {field}.")
            valid(
                math.isfinite(n) and 0 <= n <= limit, field + " outside allowed range."
            )
            return n

        prior = c not in PAPERS
        if not history and not prior:
            valid(
                not r["final_marks"].strip(),
                "Leave semester 8 final marks blank for 2022.",
            )
        group[c] = Mark(
            pre=score("pre_marks", 40),
            final=score("final_marks", 60, history or prior),
            attendance=score("attendance_pct", 100, prior),
            assignment=score("assignment_out_of_10", 10, prior),
            practical=score("practical_out_of_20", 20, False),
            subject_id=c,
            student_id=s,
        )
    if set(seen.values()) != years:
        raise ValueError("Expected batches " + str(sorted(years)))
    for k, g in rows.items():
        if set(g) != set(catalog):
            raise ValueError(
                "Missing courses for "
                + k[1]
                + ": "
                + ", ".join(sorted(set(catalog) - set(g)))
            )
    return rows


def values(m):
    return {
        k: getattr(m, k)
        for k in ("pre", "final", "attendance", "assignment", "practical")
    }


@transaction.atomic
def ingest(h, p, initial=False):
    records = [parse(h, True), parse(p, False)]
    if {s for y, s in records[0]} & {s for y, s in records[1]}:
        raise ValueError("Student overlap between history and pre-board files.")
    if initial:
        for y in range(2019, 2023):
            Batch.objects.create(year=y, archived=y < 2022)
        for c, (name, n) in courses().items():
            Subject.objects.create(code=c, name=name, semester=n, core=True)
    existing = dict(Student.objects.values_list("sid", "batch_id"))
    incoming = {s: y for group in records for y, s in group}
    if any(s in existing and existing[s] != y for s, y in incoming.items()):
        raise ValueError("A student code belongs to another batch.")
    if any(
        y in (2019, 2020, 2021, 2022) and s not in incoming for s, y in existing.items()
    ):
        raise ValueError("Include every existing student in batches 2019–23.")
    params, metrics = train([(y, g) for (y, s), g in records[0].items()])
    run = Fit.objects.create(params=params, source="Synthetic BIT cohorts")
    for code, result in metrics.items():
        Evaluation.objects.create(fit=run, subject=code, metrics=result)
    Student.objects.bulk_create(
        [
            Student(sid=s, name="Student " + s, batch_id=y)
            for s, y in incoming.items()
            if s not in existing
        ]
    )
    for raw, group, stage in zip([h, p], records, ["historical", "preboard"]):
        data = Dataset.objects.create(
            fit=run,
            stage=stage,
            years=", ".join(map(str, sorted({y for y, s in group}))),
            rows=sum(map(len, group.values())),
            digest=hashlib.sha256(raw).hexdigest(),
        )
        marks = [m for g in group.values() for m in g.values()]
        DatasetRow.objects.bulk_create(
            [
                DatasetRow(
                    dataset=data,
                    student_id=m.student_id,
                    subject_id=m.subject_id,
                    values=values(m),
                )
                for m in marks
            ],
            batch_size=400,
        )
        # Keep any separately recorded current final results, never supply them to the estimator.
        if stage == "preboard":
            actual = {
                (m.student_id, m.subject_id): m.final
                for m in Mark.objects.filter(
                    subject_id__in=PAPERS, student__batch_id=2022
                )
            }
            for m in marks:
                if m.subject_id in PAPERS:
                    m.final = actual.get((m.student_id, m.subject_id))
        Mark.objects.bulk_create(
            marks,
            update_conflicts=True,
            unique_fields=["student", "subject"],
            update_fields=["pre", "final", "attendance", "assignment", "practical"],
            batch_size=300,
        )
    for s in Student.objects.filter(batch_id=2022).select_related("batch"):
        refresh(s, run)
    return run


@transaction.atomic
def load():
    if User.objects.exists() or Fit.objects.exists():
        raise ValueError("Existing data found. Seed skipped.")
    ingest(
        (DATA / "historical.csv").read_bytes(),
        (DATA / "preboard.csv").read_bytes(),
        True,
    )
    logins = {
        k: secrets.token_urlsafe(12)
        for k in ("admin", "teacher", "student101", "parent101")
    }
    admin = User.objects.create_superuser("admin", password=logins["admin"])
    teacher = User.objects.create_user("teacher", password=logins["teacher"])
    teacher.groups.add(Group.objects.create(name="Teachers"))
    for c in ("DCC", "S101"):
        Assignment.objects.create(teacher=teacher, subject_id=c, batch_id=2022)
    student = Student.objects.get(pk="101")
    student.account = User.objects.create_user(
        "student101", password=logins["student101"]
    )
    student.save()
    parent = User.objects.create_user("parent101", password=logins["parent101"])
    Family.objects.create(parent=parent, student=student)
    Notice.objects.create(
        title="Pre-board feedback is available",
        text="Check your subject estimates and discuss any revision priorities with your teacher. These are simulated estimates, not official board results.",
        author=admin,
    )
    return logins
