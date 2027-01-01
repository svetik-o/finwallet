from decimal import Decimal
from django.db import transaction, IntegrityError
from .models import Account, Transaction
from rest_framework.exceptions import ValidationError


class IdempotencyConflictError(Exception):
    """Исключение: ключ уже использован, но сумма или счета отличаются."""
    pass

def transfer_money(from_acc_id: int, to_acc_id: int, amount: Decimal,idempotency_key: str| None = None) -> tuple[Transaction, bool]:
    """
       Проводит перевод и возвращает кортеж (transaction, created):
       - (tx, True)  -> новый перевод выполнен (во views отдадим 201 Created).
       - (tx, False) -> найден дубль по ключу (во views отдадим 200 OK).
       """
    # ШАГ 1. Быстрая проверка до блокировки счетов
    existing_tx = Transaction.objects.filter(idempotency_key=idempotency_key).first()
    if existing_tx:_validate_same_payload(existing_tx, from_account_id, to_account_id, amount)
        return existing_tx, False

    try:
        # ШАГ 2. Атомарная транзакция БД ("всё или ничего")
        with transaction.atomic():
            # Блокируем оба счёта строго по возрастанию ID (защита от Deadlock)
            account_ids = sorted([from_account_id, to_account_id])
            accounts = {
                acc.id: acc
                for acc in
                Account.objects.select_for_update().filter(id__in=account_ids)
            }

            from_account = accounts.get(from_account_id)
            to_account = accounts.get(to_account_id)

            if not from_account or not to_account:
                raise ValidationError("Один из счетов не найден.")

            if from_account.balance < amount:
                raise ValidationError("Недостаточно средств на счёте.")

            # Двигаем балансы
            from_account.balance -= amount
            to_account.balance += amount
            from_account.save(update_fields=["balance"])
            to_account.save(update_fields=["balance"])

            # Создаём запись транзакции (здесь сработает unique=True при гонке)
            tx = Transaction.objects.create(
                from_account=from_account,
                to_account=to_account,
                amount=amount,
                status="COMPLETED",
                idempotency_key=idempotency_key,
            )
            return tx, True

    except IntegrityError:
        # ШАГ 3. Защита от гонки (два одинаковых запроса пришли в одну миллисекунду)
        existing_tx = Transaction.objects.get(idempotency_key=idempotency_key)
        _validate_same_payload(existing_tx, from_account_id, to_account_id, amount)
        return existing_tx, False


    def _validate_same_payload(tx: Transaction, from_account_id: int, to_account_id: int, amount: Decimal,) -> None:
        """Проверяет, что клиент не подменил данные, отправив старый ключ."""
        if (tx.from_account_id != from_account_id
                or tx.to_account_id != to_account_id
                or tx.amount != amount ):
            raise IdempotencyConflictError( "Этот Idempotency-Key уже использован для операции с другими параметрами.")



    # if amount<=0:
    #     raise ValueError("amount must be positive")
    # if from_acc_id==to_acc_id:
    #     raise ValueError("Нельзя перевести деньги самому себе на тот же счёт")
    # with transaction.atomic():
    #     first_id, second_id = sorted([from_acc_id, to_acc_id])
    #     first_acc = Account.objects.select_for_update().get(id=first_id)
    #     second_acc = Account.objects.select_for_update().get(id=second_id)
    #     if first_acc.id == from_acc_id:
    #         sender, receiver = first_acc, second_acc
    #     else:
    #         sender, receiver = second_acc, first_acc
    #
    #
    #     # sender = Account.objects.select_for_update().get(id=from_acc_id)
    #     # receiver = Account.objects.select_for_update().get(id=to_acc_id)
    #     if sender.balance < amount:
    #         raise ValueError("Недостаточно средств на счёте")
    #     sender.balance -= amount
    #     receiver.balance += amount
    #     sender.save(update_fields=["balance"])
    #     receiver.save(update_fields=["balance"])
    #     return Transaction.objects.create(from_account=sender, to_account=receiver,
    #                                       amount=amount, status="COMPLETED",idempotency_key=idempotency_key)

