from rest_framework import permissions, viewsets
from .models import Account
from .serializers import  AccountSerializer


class AccountReadOnlyViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = AccountSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return Account.objects.filter(owner=self.request.user)