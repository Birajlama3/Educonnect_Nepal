from django.test import TestCase, Client, override_settings
from django.contrib.auth.models import User
from django.db import OperationalError
from unittest.mock import patch
from .models import *
from .seed import load, parse, DATA, ingest
from .forecast import vector, refresh, latest, direct_fit, fit, predict


@override_settings(PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"])
class Acceptance(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.creds = load()
        cls.h = (DATA / "historical.csv").read_bytes()
        cls.c = (DATA / "preboard.csv").read_bytes()

    def login(self, key):
        self.assertTrue(self.client.login(username=key, password=self.creds[key]))

    def test_01_import(self):
        self.login("admin")
        import io

        r = self.client.post(
            "/models/",
            dict(confirm="on", history=io.BytesIO(self.h), current=io.BytesIO(self.c)),
            follow=True,
        )
        self.assertContains(r, "Import complete")
        self.assertEqual(Mark.objects.count(), 2574)
        self.assertEqual(Fit.objects.count(), 2)

    def test_02_columns(self):
        with self.assertRaisesRegex(ValueError, "Missing columns"):
            parse(self.h.replace(b"pre_marks", b"bad", 1), True)

    def test_03_range(self):
        with self.assertRaisesRegex(ValueError, "outside"):
            parse(self.c.replace(b",NLP,28,", b",NLP,45,", 1), False)

    def test_04_duplicate(self):
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            parse(self.c + self.c.splitlines()[1], False)

    def test_05_features(self):
        m = parse(self.c, False)[2022, "101"]
        v = vector(m, "NLP")
        self.assertEqual(len(v), 6)
        self.assertEqual(v[0], 70)
        m["NLP"].final = 59
        self.assertEqual(v, vector(m, "NLP"))
        with self.assertRaisesRegex(ValueError, "blank"):
            parse(self.c.replace(b",NLP,28,,", b",NLP,28,41,"), False)

    def test_06_train(self):
        self.assertEqual(latest().params["train_n"], 42)
        data = parse(self.h, True)
        for c in ["DCC", "NLP", "PME", "SCA"]:
            x = [vector(m, c) for m in data.values()]
            y = [m[c].final_pct for m in data.values()]
            a = fit(x, y)
            b = direct_fit(x, y)
            for row in x:
                self.assertAlmostEqual(predict(a, row), predict(b, row), places=7)

    def test_07_evaluation(self):
        result = Evaluation.objects.get(subject="Overall").metrics
        self.assertEqual(result["n"], 84)
        self.assertAlmostEqual(result["mae"], 4.46, places=2)
        self.assertAlmostEqual(result["rmse"], 5.44, places=2)
        self.assertAlmostEqual(result["r2"], 0.726, places=3)

    def test_08_forecast(self):
        self.assertEqual(Prediction.objects.count(), 12)
        self.assertFalse(
            Mark.objects.filter(
                student__batch_id=2022, subject__semester=8, final__isnull=False
            ).exists()
        )
        p = Prediction.objects.get(student_id="101", subject_id="DCC")
        self.assertAlmostEqual(p.final, 76.1, places=1)

    def test_09_missing(self):
        with self.assertRaisesRegex(ValueError, "missing"):
            ingest(self.h, self.c.replace(b",NLP,28,", b",NLP,,", 1))
        self.assertEqual(Fit.objects.count(), 1)
        m = Mark.objects.get(student_id="101", subject_id="DCC")
        m.pre = None
        m.save()
        refresh(m.student)
        self.assertEqual(m.student.estimates.count(), 3)

    def test_10_report(self):
        self.login("admin")
        self.assertContains(self.client.get("/predictions/"), "76.1%")
        csv = self.client.post("/predictions/").content
        self.assertIn(b"2022,101,DCC", csv)
        self.assertNotIn(b"Student 101", csv)
        self.assertEqual(Report.objects.count(), 1)

    def test_11_outage(self):
        self.login("admin")
        with patch(
            "portal.views.Prediction.objects.filter",
            side_effect=OperationalError("sensitive db detail"),
        ):
            self.client.raise_request_exception = False
            r = self.client.get("/predictions/")
            self.assertEqual(r.status_code, 500)
            self.assertIn(b"Service unavailable", r.content)
            self.assertNotIn(b"sensitive", r.content)

    def test_12_permissions(self):
        self.assertEqual(self.client.get("/models/").status_code, 302)
        for u in ["teacher", "student101", "parent101"]:
            self.login(u)
            for url in [
                "/models/",
                "/predictions/",
                "/students/102/",
                "/template/historical/",
                "/new/teacher/",
            ]:
                self.assertEqual(self.client.get(url).status_code, 403)
            self.client.logout()

    def test_13_family(self):
        self.login("parent101")
        self.assertContains(self.client.get("/"), "Family")
        self.assertContains(self.client.get("/students/101/"), "Study recommendations")
        self.assertEqual(self.client.post("/work/101/").status_code, 403)
        self.assertEqual(self.client.post("/notices/", {"text": "x"}).status_code, 403)

    def test_14_teacher(self):
        self.login("teacher")
        self.assertEqual(
            self.client.post("/marks/101/NLP/", {"pre": 1}).status_code, 403
        )
        self.assertEqual(
            self.client.post("/marks/101/DCC/", {"pre": 30}).status_code, 302
        )
        p = Prediction.objects.get(student_id="101", subject_id="DCC").final
        self.assertNotAlmostEqual(p, 76.1, places=1)
        self.client.post("/marks/101/DCC/", {"pre": 30, "final": 59})
        self.assertEqual(
            p, Prediction.objects.get(student_id="101", subject_id="DCC").final
        )

    def test_15_class(self):
        self.login("teacher")
        url = "/class/2022/DCC/"
        self.client.post(url, dict(action="roll", s101="P"))
        self.assertTrue(Attendance.objects.get().present)
        self.client.post(
            url,
            dict(
                action="task", title="Cloud", instructions="Explain", due="2027-01-01"
            ),
        )
        self.login("student101")
        self.assertContains(self.client.get("/work/101/"), "Explain")
        self.client.post(
            "/work/101/", dict(task=Task.objects.get().pk, answer="Answer")
        )
        self.login("teacher")
        self.client.post(
            url, dict(action="grade", entry=Submission.objects.get().pk, score="8")
        )
        self.assertEqual(Submission.objects.get().score, 8)

    def test_16_notice(self):
        self.login("admin")
        self.client.post(
            "/notices/", dict(title="Exam date", text="See the department.")
        )
        self.login("parent101")
        self.assertContains(self.client.get("/"), "Exam date")
