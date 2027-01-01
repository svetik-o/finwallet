from rest_framework import permissions, viewsets,generics,mixins
from .models import Account,Transaction
from .serializers import  AccountSerializer,TransactionSerializer
from django.db.models import Q ,Sum
from .services import transfer_money
from rest_framework.decorators import action
from rest_framework.response import Response
from .permissions import IsManagerOrStaff, IsOwnerOrParticipant
from rest_framework import filters,status
from rest_framework.pagination import PageNumberPagination
from .services import IdempotencyConflictError
from drf_spectacular.utils import OpenApiExample, OpenApiParameter, extend_schema

@extend_schema(summary="Счета текущего пользователя")
class AccountReadOnlyViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = AccountSerializer
    permission_classes = [permissions.IsAuthenticated, IsOwnerOrParticipant]

    def get_queryset(self):
        return Account.objects.filter(owner=self.request.user)

class Pagin(PageNumberPagination):
    page_size = 10
    page_size_query_param = "page_size"
    max_page_size = 50


class TransactionViewSet(mixins.ListModelMixin, mixins.CreateModelMixin,
    mixins.RetrieveModelMixin,viewsets.GenericViewSet,):
    serializer_class = TransactionSerializer
    permission_classes = [permissions.IsAuthenticated, IsOwnerOrParticipant]
    pagination_class = Pagin
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    search_fields = ["from_account__acc_number", "to_account__acc_number", "status"]
    ordering_fields=["amount", "created_at"]
    ordering= ["-created_at"]


    @extend_schema(
        summary="Создать идемпотентный денежный перевод",
        description="Проводит списание и зачисление средств. При повторном запросе с тем же Idempotency-Key возвращает сохранённый чек со статусом 200.",
        parameters=[
            OpenApiParameter(
                name="Idempotency-Key",
                type=str,
                location=OpenApiParameter.HEADER,
                required=True,
                description="Уникальный ключ идемпотентности операции",
            )
        ],
        responses={
            201: TransactionSerializer,
            200: TransactionSerializer,
            400: OpenApiExample(
                "Ошибка валидации или отсутствие ключа",
                value={"detail": "Заголовок Idempotency-Key обязателен."},
                response_only=True,
                status_codes=["400"],
            ),
            422: OpenApiExample(
                "Конфликт параметров идемпотентности",
                value={"detail": "Этот Idempotency-Key уже использован для операции с другими параметрами."},
                response_only=True,
                status_codes=["422"],
            ),
        },
    )

    def create(self, request, *args, **kwargs):
        idempotency_key = request.headers.get("Idempotency-Key")
        if not idempotency_key:
            return Response({"detail": "Заголовок Idempotency-Key обязателен."},  status=status.HTTP_400_BAD_REQUEST)
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        from_acc = serializer.validated_data["from_account"]
        to_acc = serializer.validated_data["to_account"]
        amount = serializer.validated_data["amount"]
        try:
            tx, created = transfer_money(from_acc.id, to_acc.id, amount,idempotency_key=idempotency_key)
        except IdempotencyConflictError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_422_UNPROCESSABLE_ENTITY)
        except ValueError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        out = self.get_serializer(tx)
        http_status = status.HTTP_201_CREATED if created else status.HTTP_200_OK
        return Response(out.data, status=http_status)

    def get_queryset(self):
        queryset = Transaction.objects.select_related("from_account","to_account").filter( Q(from_account__owner=self.request.user) | Q(to_account__owner=self.request.user))
        date_from = self.request.query_params.get("date_from")
        if date_from:
            queryset = queryset.filter(created_at__date__gte=date_from)
        date_to = self.request.query_params.get("date_to")
        if date_to:
            queryset = queryset.filter(created_at__date__lte=date_to)
        tx_type = self.request.query_params.get("type")
        if tx_type=="incoming":
            queryset = queryset.filter(to_account__owner=self.request.user)
        elif tx_type == "outgoing":
            queryset = queryset.filter(from_account__owner=self.request.user)
        return queryset
    # def perform_create(self, serializer):
    #     from_acc = serializer.validated_data["from_account"]
    #     to_acc = serializer.validated_data["to_account"]
    #     amount = serializer.validated_data["amount"]
    #     tx = transfer_money(from_acc.id, to_acc.id, amount)
    #     serializer.instance = tx


    @extend_schema(summary="Сводка доходов и расходов пользователя")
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

@extend_schema(summary="Реестр всех операций (только для сотрудников)")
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

