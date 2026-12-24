from django.db import models
from django.contrib.auth import get_user_model
User = get_user_model()

class Category(models.Model):
    name = models.CharField(max_length=100,unique=True)

    def __str__(self):
        return self.name

class Recipe(models.Model):
    title=models.CharField(max_length=100,unique=True)
    description = models.TextField()
    cooking_time=models.PositiveIntegerField(default=30)
    category=models.ForeignKey(Category,on_delete=models.CASCADE,related_name="recipes")
    author=models.ForeignKey(User,on_delete=models.CASCADE)
    created_at=models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.title

class Subscriber(models.Model):
    email=models.EmailField(unique=True)
    created_at=models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.email

