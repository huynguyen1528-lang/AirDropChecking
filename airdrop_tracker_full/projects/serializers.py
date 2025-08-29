from rest_framework import serializers
from .models import Project
from tasks.serializers import TaskSerializer
class ProjectSerializer(serializers.ModelSerializer):
    progress=serializers.SerializerMethodField()
    tasks=TaskSerializer(many=True,read_only=True)
    class Meta: model=Project; fields='__all__'
    def get_progress(self,obj): return obj.progress()
