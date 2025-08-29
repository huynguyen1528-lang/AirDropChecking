from django.shortcuts import render,get_object_or_404
from rest_framework import viewsets
from .models import Project
from .serializers import ProjectSerializer
class ProjectViewSet(viewsets.ModelViewSet):
    queryset=Project.objects.all()
    serializer_class=ProjectSerializer
def project_list_view(request):
    return render(request,'projects_list.html',{'projects':Project.objects.all()})
def project_detail_view(request,pk):
    project=get_object_or_404(Project,pk=pk)
    return render(request,'project_detail.html',{'project':project,'tasks':project.tasks.all()})
