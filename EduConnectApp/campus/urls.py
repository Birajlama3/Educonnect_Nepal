from django.contrib import admin
from django.contrib.auth import views as auth
from django.urls import path
from EduConnectApp.portal import views as v

urlpatterns = [
    path("admin/", admin.site.urls),
    path(
        "accounts/login/",
        auth.LoginView.as_view(
            template_name="login.html", redirect_authenticated_user=True
        ),
        name="login",
    ),
    path("accounts/logout/", auth.LogoutView.as_view(), name="logout"),
    path(
        "accounts/password/",
        auth.PasswordChangeView.as_view(template_name="password.html", success_url="/"),
        name="password",
    ),
    path("", v.home, name="home"),
    path("students/", v.directory, name="directory"),
    path("students/<str:sid>/", v.profile, name="profile"),
    path("predictions/", v.predictions, name="predictions"),
    path("marks/", v.gradebook, name="gradebook"),
    path("marks/<str:sid>/<str:c>/", v.enter, name="enter"),
    path("setup/", v.setup, name="setup"),
    path("new/<str:kind>/", v.create, name="create"),
    path("revoke/<int:pk>/", v.revoke, name="revoke"),
]
urlpatterns += [
    path("models/", v.lab, name="lab"),
    path("template/<str:key>/", v.template),
    path("notices/", v.notices, name="notices"),
    path("class/<int:year>/<str:code>/", v.classroom, name="classroom"),
    path("work/<str:sid>/", v.work, name="work"),
]


def database_error(request):
    from django.http import HttpResponse

    return HttpResponse(
        "Service unavailable. Please retry or contact the administrator.", status=500
    )


handler500 = database_error
