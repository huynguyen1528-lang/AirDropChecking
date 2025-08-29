from django.db import models
from tasks.models import Task
class Project(models.Model):
    CATEGORY_CHOICES=[('defi','DeFi'),('gamefi','GameFi'),('ai','AI'),('l2','Layer2')]
    STATUS_CHOICES=[('active','Active'),('closed','Closed'),('draft','Draft')]
    name=models.CharField(max_length=255)
    chain=models.CharField(max_length=50)
    category=models.CharField(max_length=50,choices=CATEGORY_CHOICES)
    start_date=models.DateField()
    end_date=models.DateField(null=True,blank=True)
    official_links=models.JSONField(default=list)
    potential_score=models.IntegerField(default=0)
    status=models.CharField(max_length=20,choices=STATUS_CHOICES,default='active')
    def progress(self):
        total=self.tasks.count()
        return 0 if total==0 else round(self.tasks.filter(is_done=True).count()/total*100,2)
    def __str__(self): return self.name
