from django.db import models
from recipes.models import User


class Account(models.Model):
    owner = models.ForeignKey(User, on_delete=models.PROTECT,related_name="accounts")
    acc_number = models.CharField(max_length=20, unique=True)
    balance=models.DecimalField(decimal_places=2, max_digits=20,default=0)
    currency = models.CharField(max_length=10, default="RUB")

    class Meta:
        constraints = [models.CheckConstraint(condition=models.Q(balance__gte=0), name="balance_non_negative")]

    def __str__(self):
        return f"Счёт {self.acc_number} ({self.balance} {self.currency})"


class Transaction(models.Model):
    from_account = models.ForeignKey(Account, on_delete=models.PROTECT,related_name="outgoing_transactions", null=True, blank=True)
    to_account = models.ForeignKey(Account, on_delete=models.PROTECT,related_name="incoming_transactions", null=True, blank=True)
    amount = models.DecimalField(decimal_places=2, max_digits=20)
    status=models.CharField(max_length=20, default="COMPLETED")
    idempotency_key=models.CharField(max_length=64,unique=True,null=True,blank=True)
    created_at=models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.CheckConstraint(condition=models.Q(amount__gt=0),
        name="transaction_amount_positive"),models.CheckConstraint(condition=~models.Q(from_account=models.F("to_account")),
        name="different_accounts_transfer")]

    def __str__(self):
        return f" Операция выполнена  ({self.amount} {self.status})"
# Create your models here.
