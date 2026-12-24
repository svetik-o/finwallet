from django.db.models.signals import post_save
from django.dispatch import receiver
from django.core.mail import send_mail
from django.conf import settings
from .models import Transaction
from django.core.cache import cache

@receiver(post_save, sender=Transaction) #В обработчик сигнала
def send_transaction_receipt(sender, instance, created, **kwargs):
    for acc_id in (instance.from_account_id, instance.to_account_id):
        if acc_id:
            ver = cache.get(f"account:{acc_id}:report_ver",1) #читаем текущую версию
            cache.set(f"account:{acc_id}:report_ver", ver + 1,timeout=86400)#записываем новую версию
    # if created and instance.status == "COMPLETED":
    #     recipients=[]
    #     if instance.from_account and instance.from_account.owner.email:
    #         recipients.append(instance.from_account.owner.email)
    #     if recipients:
    #         send_mail(subject="Чек по операции FinWallet",message=f" Операция на сумму {instance.amount} выполнена. Статус: {instance.status}",
    #         from_email = settings.DEFAULT_FROM_EMAIL, recipient_list=recipients)