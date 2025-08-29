from django.db import models
from projects.models import Project
class Task(models.Model):
    TASK_TYPES=[('claim','Claim'),('swap','Swap'),('vote','Vote'),('quest','Quest')]
    FREQ=[('once','Once'),('daily','Daily'),('weekly','Weekly')]
    project=models.ForeignKey(Project,related_name='tasks',on_delete=models.CASCADE)
    name=models.CharField(max_length=255)
    type=models.CharField(max_length=50,choices=TASK_TYPES)
    frequency=models.CharField(max_length=50,choices=FREQ,default='once')
    deadline=models.DateField(null=True,blank=True)
    is_done=models.BooleanField(default=False)
    def __str__(self): return f"{self.project.name}-{self.name}"
