from django.shortcuts import render,redirect
from django.core.mail import send_mail
from django.conf import settings
from .models import Category,Recipe,Subscriber


@login_required
def create_recipe(request):
    if request.method == "GET":
        categories=Category.objects.all()
        return render(request,"recipes/recipe_form.html", {"categories": categories})

    if request.method=="POST":
        title=request.POST["title"]
        description=request.POST["description"]
        cooking_time=request.POST["cooking_time"]
        category=request.POST["category"]
        author=request.user
        recipe=Recipe.objects.create(title=title,description=description,
                                     cooking_time=cooking_time,сategory=category,author=author)
        recipient_list=list(Subscriber.objects.values_list("email",flat=True))
        # if recipient_list:
        #     send_mail(subject="Recipe",message=description,
                      recipient_list=recipient_list,from_email=settings.DEFAULT_FROM_EMAIL)
        return redirect("recipe_list")
