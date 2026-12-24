from django.contrib import admin
from .models import Category, Recipe, Subscriber

admin.site.register(Category)
admin.site.register(Recipe)
admin.site.register(Subscriber)
# Register your models here.
