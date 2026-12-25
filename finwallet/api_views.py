from rest_framework import permissions, viewsets,generics
from .models import Account,Transaction
from .serializers import  AccountSerializer,TransactionSerializer
from django.db.models import Q
from .services import transfer_money


class AccountReadOnlyViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = AccountSerializer
    permission_classes = [permissions.IsAuthenticated]
    def get_queryset(self):
        return Account.objects.filter(owner=self.request.user)


class TransactionBaseAPIView:
    serializer_class = TransactionSerializer
    permission_classes = [permissions.IsAuthenticated]
    def get_queryset(self):
        return Transaction.objects.select_related("from_account","to_account").filter (Q(from_account__owner=self.request.user)
            | Q(to_account__owner=self.request.user)).order_by("-created_at")


class TransactionListCreateAPIView(TransactionBaseAPIView, generics.ListCreateAPIView):
    def perform_create(self, serializer):
        from_acc = serializer.validated_data["from_account"]#забираем проверенный счёт списания из очищенных данных сериализатора;
        to_acc = serializer.validated_data["to_account"]#забираем проверенный счёт зачисления;
        amount = serializer.validated_data["amount"]#забираем проверенную сумму
        tx = transfer_money(from_acc.id, to_acc.id, amount)#запускаем наш атомарный сервис перевода
        serializer.instance = tx #прикрепляем созданную сервисом транзакцию tx к сериализатору, чтобы DRF сразу отдал её клиенту в JSON со статусом 201 Created.


class TransactionDetailAPIView(TransactionBaseAPIView, generics.RetrieveAPIView):
    pass