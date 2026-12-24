from  celery import shared_task
from django.core.mail import send_mail
from django.conf import settings
from .models import Transaction
from django.core.cache import cache
from django.utils import timezone
from django.db.models import Sum
from decimal import Decimal

@shared_task(bind=True, autoretry_for=(Exception,), retry_backoff=True, max_retries=3)
def send_receipt_email_task(self, transaction_id):
    tx=Transaction.objects.select_related("from_account__owner","to_account__owner").get(id=transaction_id)
    if tx.from_account and tx.from_account.owner.email :
        send_mail(subject="Чек по операции FinWallet",message=f"Сумма {tx.amount}, статус{tx.status}",from_email=settings.DEFAULT_FROM_EMAIL,
                  recipient_list=[tx.from_account.owner.email])
    return "Чек отправлен"

@shared_task
def daily_reconciliation_task():
    lock_acquired = cache.add("lock:daily_reconciliation", "1", timeout=300)
    if not lock_acquired:
        return "Задача уже выполняется"
#записывает ключ только если его ещё нет и возвращает True первому процессу, а всем остальным — False. Если вернулось False (if not lock_acquired:),
# сразу выходим из задачи (return "Задача уже выполняется"
    today_str = timezone.localdate().isoformat()
    done_key = f"reconciliation:done:{today_str}"
    if cache.get(done_key):
        return"Сводка за сегодня уже сформирована"
    qs= Transaction.objects.filter(status="COMPLETED", created_at__date=timezone.localdate())
    tx_count = qs.count()
    total_amount = qs.aggregate(total=Sum("amount"))["total"] or Decimal("0.00")
    cache.set(done_key, "done", timeout=86400)
    return f"Сводка за {today_str}: операций={tx_count}, сумма={total_amount}"
