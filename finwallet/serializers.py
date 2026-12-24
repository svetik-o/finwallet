from finwallet.models import Account
from rest_framework import serializers
from .models import Account, Transaction
git add requirements.txt config/settings.py config/urls.py finwallet/serializers.py finwallet/api_views.py
class AccountSerializer(serializers.ModelSerializer):
    class Meta:
        model = Account
        fields = ["id", "owner", "acc_number", "currency", "balance"]
        read_only_fields = ["id", "owner", "acc_number", "currency", "balance"]

class TransactionSerializer(serializers.ModelSerializer):
    class Meta:
        model = Transaction
        fields = ["id", "from_account", "to_account", "amount", "status", "created_at"]
        read_only_fields = ["id", "status", "created_at"]

    def validate_amount(self, value):
        if value <= 0:
            raise serializers.ValidationError("Сумма перевода должна быть больше нуля.")
        return value

    def validate(self, attrs):
        from_account = attrs.get("from_account")
        to_account = attrs.get("to_account")
        amount = attrs.get("amount")
        request = self.context.get("request")
        if request and from_account.owner != request.user:
            raise serializers.ValidationError("Нельзя переводить средства с чужого счёта.")
        if from_account == to_account:
            raise serializers.ValidationError("Счёт списания и счёт зачисления должны различаться.")
        if from_account.balance < amount:
            raise serializers.ValidationError("Недостаточно средств на счёте списания.")
        return attrs