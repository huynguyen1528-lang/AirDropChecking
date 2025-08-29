from django.contrib import admin
from django.urls import path, include
from rest_framework.routers import DefaultRouter
from projects.views import ProjectViewSet, project_list_view, project_detail_view
from tasks.views import TaskViewSet
router=DefaultRouter()
router.register(r'projects',ProjectViewSet)
router.register(r'tasks',TaskViewSet)
urlpatterns=[path('admin/',admin.site.urls),path('api/',include(router.urls)),path('',project_list_view),path('project/<int:pk>/',project_detail_view)]
