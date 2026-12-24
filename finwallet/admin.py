
from django.contrib import admin
from .models import Account, Transaction

@admin.register(Account)
class AccountAdmin(admin.ModelAdmin):
    list_display=["acc_number", "owner", "balance", "currency"]
    search_fields=["acc_number", "owner__username", "owner__email"]
    list_filter=("currency",)
    readonly_fields = ("balance",)

@admin.register(Transaction)
class TransactionAdmin(admin.ModelAdmin):
    list_display=["id", "from_account", "to_account", "amount", "status", "created_at"]
    search_fields=["from_account__acc_number", "to_account__acc_number", "idempotency_key"]
    list_filter=("status", "created_at")
    readonly_fields = ("created_at", "amount", "from_account", "to_account", "idempotency_key")
