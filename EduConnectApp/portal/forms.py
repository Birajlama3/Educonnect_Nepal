from django import forms
from django.contrib.auth.models import User
from django.contrib.auth.password_validation import validate_password
from .models import Batch, Student, Assignment, Subject, Mark


class NewStudent(forms.ModelForm):
    class Meta:
        model = Student
        fields = ("sid", "name", "batch")
        labels = {"sid": "Student ID", "name": "Full name"}

    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        self.fields["batch"].queryset = Batch.objects.filter(archived=False)


class NewBatch(forms.ModelForm):
    class Meta:
        model = Batch
        fields = ("year",)
        labels = {"year": "Batch year"}


class NewSubject(forms.ModelForm):
    class Meta:
        model = Subject
        fields = ("code", "name", "semester", "credits")


class NewLogin(forms.Form):
    username = forms.CharField(
        max_length=120, validators=User._meta.get_field("username").validators
    )
    password = forms.CharField(
        widget=forms.PasswordInput,
        strip=False,
        help_text="Use a unique password of 8 or more characters.",
    )

    def clean_username(self):
        name = User.normalize_username(self.cleaned_data["username"])
        if User.objects.filter(username__iexact=name).exists():
            raise forms.ValidationError("Username already exists.")
        return name

    def clean_password(self):
        pwd = self.cleaned_data["password"]
        validate_password(pwd, User(username=self.cleaned_data.get("username", "")))
        return pwd


class TeacherLogin(NewLogin):
    name = forms.CharField(label="Teacher name", max_length=100)


class StudentLogin(NewLogin):
    student = forms.ModelChoiceField(
        Student.objects.filter(account__isnull=True, batch__archived=False)
    )


class AssignTeacher(forms.ModelForm):
    class Meta:
        model = Assignment
        fields = ("teacher", "batch", "subject")

    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        self.fields["batch"].queryset = Batch.objects.filter(archived=False)
        self.fields["teacher"].queryset = User.objects.filter(
            groups__name="Teachers", is_active=True
        )


class MarkForm(forms.ModelForm):
    class Meta:
        model = Mark
        fields = ("pre", "final", "attendance", "assignment", "practical")
        labels = {
            "attendance": "Attendance (%)",
            "assignment": "Assignment / 10",
            "practical": "Practical / 20",
        }

    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        for k, n in dict(
            pre=self.instance.pre_full,
            final=self.instance.final_full,
            attendance=100,
            assignment=10,
            practical=20,
        ).items():
            self.fields[k].widget.attrs.update(min=0, max=n, step="any")
            if k in ("pre", "final"):
                self.fields[k].label = (
                    "Pre-board" if k == "pre" else "Final"
                ) + f" / {n:g}"

    def clean(self):
        data = super().clean()
        for k, n in dict(
            pre=self.instance.pre_full,
            final=self.instance.final_full,
            attendance=100,
            assignment=10,
            practical=20,
        ).items():
            if data.get(k) != None and not 0 <= data[k] <= n:
                self.add_error(k, f"Enter 0 to {n:g}.")
        if not self.instance.pk and all(v is None for v in data.values()):
            raise forms.ValidationError("Enter at least one value.")
        return data


from .models import Notice, Task


class ParentLogin(NewLogin):
    student = forms.ModelChoiceField(Student.objects.filter(batch__archived=False))


class NoticeForm(forms.ModelForm):
    class Meta:
        model = Notice
        fields = ["title", "text"]


class TaskForm(forms.ModelForm):
    class Meta:
        model = Task
        fields = ["title", "instructions", "due"]
        widgets = {"due": forms.DateInput(attrs={"type": "date"})}
