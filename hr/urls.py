from django.urls import path
from . import views

urlpatterns = [
    path("", views.my_attendance, name="my_attendance"),
    path("leaves/", views.my_leaves, name="my_leaves"),
    path("manage/dashboard/", views.dashboard, name="dashboard"),
    path("manage/leaves/", views.manage_leaves, name="manage_leaves"),
    path("manage/leaves/<int:pk>/decide/", views.decide_leave, name="decide_leave"),
]