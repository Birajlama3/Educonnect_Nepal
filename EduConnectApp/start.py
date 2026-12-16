"""Start a private, local academic demo. Run with the same Python as Django."""

from pathlib import Path
import os, sys, threading, webbrowser, socket, contextlib

BASE = Path(__file__).resolve().parent
os.umask(0o077)
os.environ["DJANGO_SETTINGS_MODULE"] = "campus.settings"
try:
    import django
except ImportError:
    sys.exit(
        "Django missing. Use the Python environment that ran schoolms or install Django with python3 -m pip install -r requirements.txt"
    )
django.setup()
from django.core.management import call_command
from django.core.wsgi import get_wsgi_application
from django.contrib.staticfiles.handlers import StaticFilesHandler
from django.core.servers.basehttp import ThreadedWSGIServer, WSGIRequestHandler
from EduConnectApp.portal.models import Fit, Student, Mark, Prediction
from EduConnectApp.portal.seed import load
from django.db import connections


def main():
    call_command("check")
    call_command("migrate", interactive=False, verbosity=0)
    if not Fit.objects.exists():
        passwords = load()
        print(
            "\nFIRST LAUNCH  /  Save your four local logins privately. Passwords are shown once."
        )
        for u, p in passwords.items():
            print(f"  {u:18}  {p}")
        print(
            "Forgot a password? Run python3 manage.py changepassword admin from this folder.\n"
        )
    print(
        Fit.objects.latest("pk").source,
        "|",
        Student.objects.count(),
        "students |",
        Mark.objects.count(),
        "marks |",
        Prediction.objects.filter(fit=Fit.objects.latest("pk")).count(),
        "estimates",
    )
    rec = Prediction.objects.filter(
        fit=Fit.objects.latest("pk"), student_id="101", subject_id="DCC"
    ).first()
    if rec:
        print("101  DCC final estimate: %.1f%%" % rec.final)
    if "--init-only" in sys.argv:
        return
    for port in range(8023, 8100):
        try:
            server = ThreadedWSGIServer(("127.0.0.1", port), WSGIRequestHandler)
            break
        except OSError as ex:
            if port == 8099:
                raise
    server.set_app(StaticFilesHandler(get_wsgi_application()))
    address = "http://127.0.0.1:%s/" % port
    print("EduConnect Nepal is running at", address, "  |  Ctrl+C to stop", flush=True)
    if "--no-browser" not in sys.argv:
        threading.Timer(0.6, webbrowser.open, args=(address,)).start()
    with server:
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            print("Stopped. Your changes are saved in", BASE / "local")
        finally:
            connections.close_all()


if __name__ == "__main__":
    from django.db import DatabaseError

    try:
        main()
    except DatabaseError:
        sys.exit(
            "Database unavailable or setup failed. Check the database configuration and service, then retry."
        )
