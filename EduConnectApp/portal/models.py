from django.db import models as m
from django.contrib.auth.models import User
from django.core.validators import MinValueValidator, MaxValueValidator, RegexValidator

code = RegexValidator(
    r"^[A-Za-z0-9_][A-Za-z0-9_-]*\Z", "Use letters, digits, hyphens or underscores."
)


class Batch(m.Model):
    year = m.PositiveIntegerField(
        primary_key=True, validators=[MinValueValidator(1900), MaxValueValidator(2200)]
    )
    archived = m.BooleanField(default=False)

    class Meta:
        ordering = ["-year"]

    def __str__(self):
        return str(self.year)


class Student(m.Model):
    sid = m.CharField(primary_key=True, max_length=36, validators=[code])
    name = m.CharField(max_length=100)
    batch = m.ForeignKey(Batch, on_delete=m.PROTECT)
    account = m.OneToOneField(
        User, null=True, blank=True, on_delete=m.SET_NULL, related_name="learner"
    )

    class Meta:
        ordering = ["-batch_id", "sid"]

    def __str__(self):
        return self.sid + " · " + self.name


class Subject(m.Model):
    code = m.CharField(primary_key=True, max_length=20, validators=[code])
    name = m.CharField(max_length=120)
    semester = m.PositiveSmallIntegerField(
        validators=[MinValueValidator(1), MaxValueValidator(8)]
    )
    credits = m.FloatField(default=3, validators=[MinValueValidator(0.1)])
    core = m.BooleanField(default=False)

    class Meta:
        ordering = ["semester", "code"]

    def __str__(self):
        return f"S{self.semester} · {self.code} · {self.name}"


class Assignment(m.Model):
    teacher = m.ForeignKey(User, on_delete=m.CASCADE, related_name="teaching")
    subject = m.ForeignKey(Subject, on_delete=m.PROTECT)
    batch = m.ForeignKey(Batch, on_delete=m.PROTECT)

    class Meta:
        unique_together = ("teacher", "subject", "batch")

    def __str__(self):
        return f"{self.teacher} · {self.batch} · {self.subject}"


class Mark(m.Model):
    student = m.ForeignKey(Student, on_delete=m.CASCADE, related_name="marks")
    subject = m.ForeignKey(Subject, on_delete=m.PROTECT)
    pre = m.FloatField(null=True, blank=True)
    final = m.FloatField(null=True, blank=True)
    pre_full = m.FloatField(default=40)
    final_full = m.FloatField(default=60)
    attendance = m.FloatField(null=True, blank=True)
    assignment = m.FloatField(null=True, blank=True)
    practical = m.FloatField(null=True, blank=True)

    class Meta:
        unique_together = ("student", "subject")
        constraints = [
            m.CheckConstraint(
                condition=m.Q(
                    pre_full__gt=0,
                    final_full__gt=0,
                    pre__gte=0,
                    pre__lte=m.F("pre_full"),
                    final__gte=0,
                    final__lte=m.F("final_full"),
                    attendance__gte=0,
                    attendance__lte=100,
                    assignment__gte=0,
                    assignment__lte=10,
                    practical__gte=0,
                    practical__lte=20,
                ),
                name="score_ranges",
            )
        ]

    @property
    def pre_pct(self):
        return None if self.pre is None else 100 * self.pre / self.pre_full

    @property
    def final_pct(self):
        return None if self.final is None else 100 * self.final / self.final_full


class Fit(m.Model):
    params = m.JSONField()
    source = m.CharField(max_length=200)
    created = m.DateTimeField(auto_now_add=True)


class Prediction(m.Model):
    student = m.ForeignKey(Student, on_delete=m.CASCADE, related_name="estimates")
    subject = m.ForeignKey(Subject, on_delete=m.PROTECT)
    fit = m.ForeignKey(Fit, on_delete=m.PROTECT)
    pre = m.FloatField()
    final = m.FloatField()

    class Meta:
        unique_together = ("student", "subject", "fit")


class Change(m.Model):
    actor = m.ForeignKey(User, on_delete=m.SET_NULL, null=True)
    student = m.ForeignKey(Student, on_delete=m.CASCADE)
    subject = m.ForeignKey(Subject, on_delete=m.PROTECT)
    before = m.JSONField()
    after = m.JSONField()
    created = m.DateTimeField(auto_now_add=True)


class Family(m.Model):
    parent = m.ForeignKey(User, on_delete=m.CASCADE, related_name="children")
    student = m.ForeignKey(Student, on_delete=m.CASCADE)

    class Meta:
        unique_together = ("parent", "student")


class Notice(m.Model):
    title = m.CharField(max_length=110)
    text = m.TextField(max_length=2000)
    author = m.ForeignKey(User, null=True, on_delete=m.SET_NULL)
    posted = m.DateTimeField(auto_now_add=True)


class Attendance(m.Model):
    student = m.ForeignKey(Student, on_delete=m.CASCADE)
    subject = m.ForeignKey(Subject, on_delete=m.PROTECT)
    date = m.DateField()
    present = m.BooleanField()

    class Meta:
        unique_together = ("student", "subject", "date")


class Task(m.Model):
    batch = m.ForeignKey(Batch, on_delete=m.PROTECT)
    subject = m.ForeignKey(Subject, on_delete=m.PROTECT)
    title = m.CharField(max_length=140)
    instructions = m.TextField(max_length=1500)
    due = m.DateField()


class Submission(m.Model):
    task = m.ForeignKey(Task, on_delete=m.CASCADE)
    student = m.ForeignKey(Student, on_delete=m.CASCADE)
    answer = m.TextField(max_length=4000)
    score = m.FloatField(
        null=True, validators=[MinValueValidator(0), MaxValueValidator(10)]
    )

    class Meta:
        unique_together = ("student", "task")


class Dataset(m.Model):
    fit = m.ForeignKey(Fit, on_delete=m.CASCADE)
    stage = m.CharField(max_length=30)
    years = m.CharField(max_length=32)
    digest = m.CharField(max_length=64)
    rows = m.PositiveIntegerField()


class DatasetRow(m.Model):
    dataset = m.ForeignKey(Dataset, on_delete=m.CASCADE)
    student = m.ForeignKey(Student, on_delete=m.PROTECT)
    subject = m.ForeignKey(Subject, on_delete=m.PROTECT)
    values = m.JSONField()

    class Meta:
        unique_together = ("dataset", "student", "subject")


class Evaluation(m.Model):
    fit = m.ForeignKey(Fit, on_delete=m.CASCADE, related_name="metrics")
    subject = m.CharField(max_length=30)
    metrics = m.JSONField()


class Report(m.Model):
    fit = m.ForeignKey(Fit, on_delete=m.PROTECT)
    created_by = m.ForeignKey(User, null=True, on_delete=m.SET_NULL)
    created = m.DateTimeField(auto_now_add=True)
    rows = m.JSONField()
