from django.db import models
# Create your models here.
from django.db import models
from django.contrib.auth.models import User

class Expense(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    amount = models.IntegerField()
    category = models.CharField(max_length=100)
    location = models.TextField(blank=True, null=True)
    date = models.DateTimeField(auto_now_add=True)