from rest_framework import permissions, viewsets,generics,mixins
from .models import Account,Transaction
from .serializers import  AccountSerializer,TransactionSerializer
from django.db.models import Q ,Sum
from .services import transfer_money
from rest_framework.decorators import action
from rest_framework.response import Response
from .permissions import IsManagerOrStaff, IsOwnerOrParticipant


class AccountReadOnlyViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = AccountSerializer
    permission_classes = [permissions.IsAuthenticated, IsOwnerOrParticipant]

    def get_queryset(self):
        return Account.objects.filter(owner=self.request.user)


class TransactionViewSet(mixins.ListModelMixin, mixins.CreateModelMixin,
    mixins.RetrieveModelMixin,viewsets.GenericViewSet,):
    serializer_class = TransactionSerializer
    permission_classes = [permissions.IsAuthenticated, IsOwnerOrParticipant]

    def get_queryset(self):
        return (Transaction.objects.select_related("from_account","to_account").filter( Q(from_account__owner=self.request.user) | Q(to_account__owner=self.request.user)).order_by("-created_at"))

    def perform_create(self, serializer):
        from_acc = serializer.validated_data["from_account"]
        to_acc = serializer.validated_data["to_account"]
        amount = serializer.validated_data["amount"]
        tx = transfer_money(from_acc.id, to_acc.id, amount)
        serializer.instance = tx

    @action(detail=False, methods=["get"], url_path="summary")
    def summary(self, request):
        incoming = ( Transaction.objects.filter(
                        to_account__owner=request.user).aggregate(
                        total=Sum("amount")
                    )["total"]
                    or 0  )
        outgoing = (
                    Transaction.objects.filter(
                        from_account__owner=request.user).aggregate(
                        total=Sum("amount")
                    )["total"]
                    or 0
            )
        return Response(
                {
                    "total_incoming": incoming,
                    "total_outgoing": outgoing,
                    "net_flow": incoming - outgoing,
                }
            )


class ManagerTransactionReadOnlyViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = TransactionSerializer
    permission_classes = [permissions.IsAuthenticated, IsManagerOrStaff]
    queryset = Transaction.objects.select_related("from_account", "to_account").order_by("-created_at")


# class TransactionBaseAPIView:
#     serializer_class = TransactionSerializer
#     permission_classes = [permissions.IsAuthenticated]
#     def get_queryset(self):
#         return Transaction.objects.select_related("from_account","to_account").filter (Q(from_account__owner=self.request.user)
#             | Q(to_account__owner=self.request.user)).order_by("-created_at")
#
#
# class TransactionListCreateAPIView(TransactionBaseAPIView, generics.ListCreateAPIView):
#     def perform_create(self, serializer):
#         from_acc = serializer.validated_data["from_account"]#забираем проверенный счёт списания из очищенных данных сериализатора;
#         to_acc = serializer.validated_data["to_account"]#забираем проверенный счёт зачисления;
#         amount = serializer.validated_data["amount"]#забираем проверенную сумму
#         tx = transfer_money(from_acc.id, to_acc.id, amount)#запускаем наш атомарный сервис перевода
#         serializer.instance = tx #прикрепляем созданную сервисом транзакцию tx к сериализатору, чтобы DRF сразу отдал её клиенту в JSON со статусом 201 Created.
#
#
# class TransactionDetailAPIView(TransactionBaseAPIView, generics.RetrieveAPIView):
#     pass