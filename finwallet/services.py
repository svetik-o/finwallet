from decimal import Decimal
from django.db import transaction
from .models import Account, Transaction

def transfer_money(from_acc_id: int, to_acc_id: int, amount: Decimal,idempotency_key: str | None = None) -> Transaction:
    if amount<=0:
        raise ValueError("amount must be positive")
    if from_acc_id==to_acc_id:
        raise ValueError("Нельзя перевести деньги самому себе на тот же счёт")
    with transaction.atomic():
        first_id, second_id = sorted([from_acc_id, to_acc_id])
        first_acc = Account.objects.select_for_update().get(id=first_id)
        second_acc = Account.objects.select_for_update().get(id=second_id)
        if first_acc.id == from_acc_id:
            sender, receiver = first_acc, second_acc
        else:
            sender, receiver = second_acc, first_acc


        # sender = Account.objects.select_for_update().get(id=from_acc_id)
        # receiver = Account.objects.select_for_update().get(id=to_acc_id)
        if sender.balance < amount:
            raise ValueError("Недостаточно средств на счёте")
        sender.balance -= amount
        receiver.balance += amount
        sender.save(update_fields=["balance"])
        receiver.save(update_fields=["balance"])
        return Transaction.objects.create(from_account=sender, to_account=receiver,
                                          amount=amount, status="COMPLETED",idempotency_key=idempotency_key)

