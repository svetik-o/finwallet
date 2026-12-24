from django.db.models.signals import post_save
from django.dispatch import receiver
from django.core.mail import send_mail
from django.conf import settings
from .models import Subscriber,Recipe

@receiver(post_save, sender=Recipe)
def notify_subscribers_on_new_recipe(sender, instance, created, **kwargs):
    if created:
        recipient_list=list(Subscriber.objects.values_list("email",flat=True))
        if recipient_list:
            send_mail(
        subject=f"Новый рецепт: {instance.title}",
        message = instance.description,
        from_email = settings.DEFAULT_FROM_EMAIL,recipient_list=recipient_list)
