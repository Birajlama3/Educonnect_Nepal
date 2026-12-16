from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User, Group
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.shortcuts import render, redirect, get_object_or_404
from django.db import transaction
from django.db.models import Avg, Q
from django.contrib import messages
from django.views.decorators.http import require_POST
from django.http import HttpResponse
import csv
from .forms import (
    NewStudent,
    NewSubject,
    NewBatch,
    TeacherLogin,
    StudentLogin,
    AssignTeacher,
    MarkForm,
)
from .models import Batch, Subject, Assignment, Student, Mark, Fit, Prediction, Change
from .forecast import refresh, summarize


def role(u):
    if u.is_superuser:
        return "Admin"
    if u.groups.filter(name="Teachers").exists():
        return "Teacher"
    if u.children.exists():
        return "Parent"
    if hasattr(u, "learner"):
        return "Student"
    raise PermissionDenied


def page(r, t, **kw):
    return render(
        r, t + ".html", dict(role=role(r.user), source=Fit.objects.last(), **kw)
    )


def admin_only(r):
    if role(r.user) != "Admin":
        raise PermissionDenied


@login_required
def home(r):
    who = role(r.user)
    if who == "Parent":
        return page(
            r,
            "parent",
            links=r.user.children.select_related("student"),
            news=Notice.objects.order_by("-posted")[:4],
        )
    if who == "Student":
        return redirect("profile", sid=r.user.learner.pk)
    if who == "Teacher":
        return redirect("gradebook")
    active = Student.objects.filter(batch__archived=False)
    scores = (
        Prediction.objects.filter(fit=latest())
        .values("subject_id", "subject__name")
        .annotate(avg=Avg("final"))
        .order_by("-avg")
    )
    return page(
        r,
        "home",
        nav="home",
        students=active.select_related("account")[:6],
        total=Student.objects.count(),
        active=active.count(),
        nmarks=Mark.objects.count(),
        nsubjects=Subject.objects.count(),
        npred=Prediction.objects.filter(fit=latest()).count(),
        scores=scores,
        changes=Change.objects.select_related("student", "actor").order_by("-created")[
            :6
        ],
    )


@login_required
def directory(r):
    admin_only(r)
    q = r.GET.get("q", "").strip()[:90]
    year = r.GET.get("batch", "active")
    s = Student.objects.select_related("batch", "account")
    if year == "active":
        s = s.filter(batch__archived=False)
    elif year != "all":
        s = s.filter(
            batch_id=year if year.isascii() and year.isdigit() and len(year) <= 4 else 0
        )
    s = s.filter(Q(name__icontains=q) | Q(sid__icontains=q))
    return page(
        r,
        "directory",
        nav="directory",
        students=Paginator(s, 15).get_page(r.GET.get("page")),
        q=q,
        year=year,
        batches=Batch.objects.all(),
    )


@login_required
def profile(r, sid):
    who = role(r.user)
    if who != "Admin" and not (
        who == "Student"
        and r.user.learner.pk == sid
        or who == "Parent"
        and r.user.children.filter(student_id=sid).exists()
    ):
        raise PermissionDenied
    student = get_object_or_404(Student, pk=sid)
    timeline = summarize(student)
    done = sum(x["count"] for x in timeline)
    return page(
        r,
        "profile",
        nav="profile" if who == "Student" else "directory",
        student=student,
        tips=guidance(student),
        roll=Attendance.objects.filter(student=student)
        .select_related("subject")
        .order_by("-date")[:20],
        scores=student.estimates.filter(fit=latest())
        .select_related("subject")
        .order_by("subject_id"),
        done=done,
        marks=student.marks.select_related("subject").order_by(
            "subject__semester", "subject_id"
        ),
        timeline=timeline,
    )


@login_required
def predictions(r):
    admin_only(r)
    data = (
        Prediction.objects.filter(fit=latest())
        .select_related("student", "subject")
        .order_by("student_id", "subject_id")
    )
    if r.method == "POST":
        out = HttpResponse(
            content_type="text/csv",
            headers={
                "Content-Disposition": 'attachment; filename="sample_predictions.csv"'
            },
        )
        w = csv.writer(out)
        Report.objects.create(
            fit=latest(),
            created_by=r.user,
            rows=list(data.values("student_id", "subject_id", "pre", "final")),
        )
        w.writerow(
            [
                "batch_year",
                "student_id",
                "subject_code",
                "pre_pct",
                "final_pct",
                "source",
            ]
        )
        for p in data:
            w.writerow(
                [
                    p.student.batch_id,
                    p.student_id,
                    p.subject_id,
                    round(p.pre, 2),
                    round(p.final, 2),
                    "synthetic",
                ]
            )
        return out
    return page(r, "predictions", nav="predictions", scores=data)


def grants(r):
    who = role(r.user)
    if who == "Admin":
        return [
            (b.pk, s.pk, str(s))
            for b in Batch.objects.filter(archived=False)
            for s in Subject.objects.all()
        ]
    if who == "Teacher":
        return [
            (a.batch_id, a.subject_id, str(a.subject))
            for a in r.user.teaching.filter(batch__archived=False)
            .select_related("subject")
            .order_by("-batch_id", "subject__semester")
        ]
    raise PermissionDenied


@login_required
def gradebook(r):
    options = grants(r)
    key = r.GET.get("class")
    if not options:
        return page(r, "gradebook", nav="gradebook")
    items = [(f"{y}:{c}", f"{y} / {n}") for y, c, n in options]
    if key is None:
        key = items[0][0]
    if key not in dict(items):
        raise PermissionDenied
    batch, c = key.split(":")
    marks = {
        m.student_id: m
        for m in Mark.objects.filter(subject_id=c, student__batch_id=batch)
    }
    roster = [(s, marks.get(s.pk)) for s in Student.objects.filter(batch_id=batch)]
    return page(
        r,
        "gradebook",
        nav="gradebook",
        options=items,
        key=key,
        subject=Subject.objects.get(pk=c),
        roster=roster,
        batch=batch,
    )


@login_required
@transaction.atomic
def enter(r, sid, c):
    student = get_object_or_404(Student, pk=sid)
    if (student.batch_id, c) not in [(b, k) for b, k, n in grants(r)]:
        raise PermissionDenied
    subject = get_object_or_404(Subject, pk=c)
    mark = Mark.objects.filter(student=student, subject=subject).first() or Mark(
        student=student, subject=subject
    )
    old = {k: getattr(mark, k) for k in MarkForm.Meta.fields}
    form = MarkForm(r.POST if r.method == "POST" else None, instance=mark)
    back = "/marks/?class=" + str(student.batch_id) + ":" + c
    if r.method == "POST" and form.is_valid():
        form.save()
        Change.objects.create(
            actor=r.user,
            student=student,
            subject=subject,
            before=old,
            after=form.cleaned_data,
        )
        if subject.core:
            refresh(student)
        messages.success(r, "Saved " + student.sid + " · " + c + ".")
        return redirect(back)
    return page(
        r,
        "form",
        nav="gradebook",
        title="Record marks",
        description=f"{student} / {subject.name}",
        form=form,
        back=back,
        notes="Use zero for a zero score. Leave unavailable values empty. A missing earlier pre-board mark, attendance or assignment score pauses estimates. A semester 8 final never feeds the model.",
    )


@login_required
def setup(r):
    admin_only(r)
    return page(
        r,
        "setup",
        nav="setup",
        batches=Batch.objects.all(),
        subjects=Subject.objects.all(),
        teachers=User.objects.filter(groups__name="Teachers"),
        assignments=Assignment.objects.select_related("teacher", "subject"),
    )


@login_required
@transaction.atomic
def create(r, kind):
    admin_only(r)
    choices = {
        "parent": (
            ParentLogin,
            "Create parent login",
            "Link the new parent account to one student.",
        ),
        "student": (
            NewStudent,
            "Register student",
            "Register a student first. Create their sign-in separately under Setup.",
        ),
        "teacher": (
            TeacherLogin,
            "Register teacher",
            "Create a teacher account, then assign a batch and a subject.",
        ),
        "login": (
            StudentLogin,
            "Create student login",
            "Only active students without an account are listed.",
        ),
        "batch": (NewBatch, "Add batch", "New batches share the BIT curriculum."),
        "subject": (
            NewSubject,
            "Add subject",
            "New subjects are supplemental. The trained model uses the original 35 courses.",
        ),
        "assign": (
            AssignTeacher,
            "Assign teacher",
            "Allow this teacher to record marks for one subject and batch.",
        ),
    }
    if kind not in choices:
        raise PermissionDenied
    cls, title, notes = choices[kind]
    form = cls(r.POST if r.method == "POST" else None)
    if r.method == "POST" and form.is_valid():
        d = form.cleaned_data
        if kind in ("teacher", "login", "parent"):
            user = User.objects.create_user(
                d["username"], password=d["password"], first_name=d.get("name", "")
            )
            if kind == "parent":
                Family.objects.create(parent=user, student=d["student"])
            elif kind == "teacher":
                user.groups.add(Group.objects.get(name="Teachers"))
            else:
                s = d["student"]
                s.account = user
                s.save()
        else:
            form.save()
        messages.success(r, title + " · Saved.")
        return redirect("directory" if kind == "student" else "setup")
    return page(
        r,
        "form",
        nav="setup",
        title=title,
        description=notes,
        form=form,
        back="/setup/",
    )


@login_required
@require_POST
def revoke(r, pk):
    admin_only(r)
    get_object_or_404(Assignment, pk=pk).delete()
    messages.success(r, "Assignment removed.")
    return redirect("setup")


from .forecast import latest, guidance
from .models import Family, Notice, Task, Submission, Attendance, Report
from .forms import ParentLogin, NoticeForm, TaskForm
from .seed import ingest, DATA
from django.db import DatabaseError
from django.utils import timezone
from datetime import date
from django.http import Http404


@login_required
def lab(r):
    admin_only(r)
    error = ""
    if r.method == "POST":
        try:
            if "confirm" not in r.POST:
                raise ValueError("Confirm the import first.")
            if not all(k in r.FILES for k in ("history", "current")):
                raise ValueError("Choose both CSV files.")
            run = ingest(
                r.FILES["history"].read(4000001), r.FILES["current"].read(4000001)
            )
            messages.success(
                r, "Import complete. Model run " + str(run.pk) + " is active."
            )
            return redirect("lab")
        except (ValueError, csv.Error) as exc:
            error = str(exc)
        except DatabaseError:
            error = "Import rolled back. Check the database and unique codes."
    return page(
        r,
        "lab",
        nav="lab",
        error=error,
        runs=Fit.objects.order_by("-pk").prefetch_related("dataset_set", "metrics"),
    )


@login_required
def template(r, key):
    admin_only(r)
    if key not in ("historical", "preboard"):
        raise Http404
    return HttpResponse(
        (DATA / (key + ".csv")).read_bytes(),
        content_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{key}.csv"'},
    )


@login_required
def notices(r):
    form = NoticeForm(r.POST or None)
    if r.method == "POST":
        admin_only(r)
        if form.is_valid():
            n = form.save(commit=False)
            n.author = r.user
            n.save()
            return redirect("notices")
    return page(
        r, "notices", form=form, news=Notice.objects.order_by("-posted"), nav="notices"
    )


@login_required
@transaction.atomic
def classroom(r, year, code):
    if (year, code) not in [(y, c) for y, c, _ in grants(r)]:
        raise PermissionDenied
    group = Student.objects.filter(batch_id=year)
    subject = Subject.objects.get(pk=code)
    tasks = Task.objects.filter(batch_id=year, subject=subject)
    try:
        day = date.fromisoformat(r.GET.get("day", str(timezone.localdate())))
    except ValueError:
        raise Http404
    form = TaskForm(r.POST if r.POST.get("action") == "task" else None)
    if r.method == "POST":
        if r.POST.get("action") == "roll":
            for s in group:
                v = r.POST.get("s" + s.sid)
                if v in ("P", "A"):
                    Attendance.objects.update_or_create(
                        student=s,
                        subject=subject,
                        date=day,
                        defaults={"present": v == "P"},
                    )
            messages.success(
                r,
                "Attendance saved. Daily entries are separate from the term attendance percentage.",
            )
            return redirect(r.get_full_path())
        if r.POST.get("action") == "grade":
            sub = get_object_or_404(Submission, pk=r.POST.get("entry"), task__in=tasks)
            try:
                score = float(r.POST.get("score", ""))
            except ValueError:
                score = -1
            if 0 <= score <= 10:
                sub.score = score
                sub.save()
                messages.success(r, "Score saved.")
            else:
                messages.error(r, "Enter a score between 0 and 10.")
            return redirect(r.get_full_path())
        if form.is_valid():
            t = form.save(commit=False)
            t.subject = subject
            t.batch_id = year
            t.save()
            return redirect(r.get_full_path())
    saved = dict(
        Attendance.objects.filter(
            subject=subject, date=day, student__batch_id=year
        ).values_list("student_id", "present")
    )
    return page(
        r,
        "class",
        subject=subject,
        year=year,
        day=day.isoformat(),
        form=form,
        roster=[(s, saved.get(s.sid)) for s in group],
        tasks=tasks.order_by("-pk").prefetch_related("submission_set"),
    )


@login_required
def work(r, sid):
    who = role(r.user)
    if not (
        who == "Student"
        and r.user.learner.pk == sid
        or who == "Parent"
        and r.user.children.filter(student_id=sid).exists()
    ):
        raise PermissionDenied
    student = get_object_or_404(Student, pk=sid)
    tasks = (
        Task.objects.filter(batch=student.batch)
        .select_related("subject")
        .order_by("due")
    )
    if r.method == "POST":
        if who != "Student":
            raise PermissionDenied
        t = get_object_or_404(tasks, pk=r.POST.get("task"))
        ans = r.POST.get("answer", "").strip()
        if 1 <= len(ans) <= 4000:
            _, added = Submission.objects.get_or_create(
                task=t, student=student, defaults={"answer": ans}
            )
            messages.info(r, "Work submitted." if added else "Already submitted.")
        else:
            messages.error(r, "Enter 1 to 4000 characters.")
        return redirect(r.path)
    answers = {s.task_id: s for s in Submission.objects.filter(student=student)}
    return page(
        r, "work", items=[(t, answers.get(t.pk)) for t in tasks], student=student
    )
