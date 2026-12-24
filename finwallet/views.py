from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from decimal import Decimal, InvalidOperation
from django.db.models import Q,Sum
from .models import Account, Transaction
from django.contrib import messages
from django.shortcuts import render, redirect
from .services import transfer_money
from .forms import TransferForm
from django.contrib.auth.mixins import LoginRequiredMixin,UserPassesTestMixin
from django.views.generic import ListView, DetailView, CreateView, UpdateView
from django.urls import reverse_lazy
from django.core.cache import cache
from django.contrib import messages
from .tasks import send_receipt_email_task
from django.http import JsonResponse
from django.db import connection


class AllTransactionsView(LoginRequiredMixin, UserPassesTestMixin, ListView):
    model = Transaction
    template_name = "finwallet/manager_transactions.html"
    context_object_name = "transactions" #имя списка операций в эштимиэль

    def test_func(self):
        return self.request.user.groups.filter(name="Manager").exists() or self.request.user.is_superuser

    def get_queryset(self):
        # return Transaction.objects.all().order_by("-created_at")
        return Transaction.objects.select_related("from_account", "to_account").order_by("-created_at")


class AccountListView(LoginRequiredMixin, ListView):#Просмотр списка счетов Атрибуты класса:
    model = Account
    template_name = "finwallet/account_list.html" #(«имя шаблона»)
    context_object_name = "accounts"#(«имя переменной списка для шаблона»

    def get_queryset(self):#
        return Account.objects.filter(owner=self.request.user)

    def get_context_data(self, **kwargs):#(get context data — «получить дополнительные данные для шаблона») — вызывает context =
        context = super().get_context_data(**kwargs)
        context["form"] = TransferForm(user=self.request.user)

        return context

class AccountDetailView(LoginRequiredMixin, DetailView):#Просмотр одного счёта
    model = Account
    template_name = "finwallet/account_detail.html"
    context_object_name = "account"
    def get_queryset(self):
        return Account.objects.filter( owner=self.request.user)  # (именно это гарантирует автоматический ответ 404 при попытке открыть чужой счёт).

    def get_context_data(self,**kwargs):# добавляет в контекст историю операций по этому счёту (self.object — текущий открытый счёт)
        context = super().get_context_data(**kwargs)
        transactions = Transaction.objects.select_related("from_account", "to_account").filter(Q(from_account=self.object) | Q(to_account=self.object)).order_by("-created_at")
        tx_type = self.request.GET.get("type")
        status = self.request.GET.get("status")
        date_from = self.request.GET.get("date_from")
        date_to = self.request.GET.get("date_to")

        if tx_type == "in":
            transactions = transactions.filter(to_account=self.object)
        elif tx_type == "out":
            transactions = transactions.filter(from_account=self.object)
        if status:
            transactions = transactions.filter(status=status)
        if date_from:
            transactions = transactions.filter(created_at__date__gte=date_from)
        if date_to:
            transactions = transactions.filter(created_at__date__lte=date_to)
            # Получение текущей версии кэша для этого счёта:
        version_key = (f"account:"
                       f"\
{self.object.id}:report_ver")
        version = cache.get(version_key, 1)  # Достаём номер версии из кэша
        report_cache_key = f"account:{self.object.id}:report:v{version}:{date_from or 'all'}:{date_to or 'all'}"  # Собираем ключ из id счёта, его версии и выбранных дат:Формирование уникального ключа самого отчёта
        report_data = cache.get(report_cache_key)  # Пробуем достать готовый словарь отчёта:
        # Если report_data is None (в кэше ещё пусто или данные обновились): Если report_data нашёлся в кэше: запросы aggregate(Sum) в базу вообще не выполняются — цифры берутся мгновенно из памяти!
        if report_data is None:
            period_tx = Transaction.objects.filter(
                Q(from_account=self.object) | Q(to_account=self.object),
                status="COMPLETED", )
            if date_from:
                period_tx = period_tx.filter(created_at__date__gte=date_from)
            if date_to:
                period_tx = period_tx.filter(created_at__date__lte=date_to)
            total_income = period_tx.filter(to_account=self.object).aggregate(
                total=Sum("amount"))["total"] or Decimal("0.00")
            total_expense = \
            period_tx.filter(from_account=self.object).aggregate(
                total=Sum("amount"))["total"] or Decimal("0.00")

            report_data = {"total_income": total_income, "total_expense": total_expense,
                               "net_flow": total_income - total_expense }  # Упаковываем эти три числа в словарь
            cache.set(report_cache_key, report_data,
                      timeout=300)  # (set — «записать в кэш», timeout — «время жизни в секундах»).
        context["total_income"] = report_data["total_income"]
        context["total_expense"] = report_data["total_expense"]
        context["net_flow"] = report_data["net_flow"]
        context["transactions"] = transactions
        context["selected_type"] = tx_type or ""
        context["selected_status"] = status or ""
        context["selected_date_from"] = date_from or ""
        context["selected_date_to"] = date_to or ""
        return context

class AccountCreateView(LoginRequiredMixin, CreateView):#Создание нового счёта
    model = Account
    fields = ["acc_number", "currency"]#(fields — «список разрешённых полей для  заполнения  клиентом»; важно  не  включать сюда owner и  balance, чтобы  пользователь не мог назначить чужого владельца или нарисовать  себе  миллион при открытии счёта!);
    template_name = "finwallet/account_form.html"#(«общий шаблон формы счёта»);
    success_url = reverse_lazy("account_list") #(success URL — «адрес перехода после успешного создания»

    def form_valid(self, form):
        form.instance.owner = self.request.user #Подставляем владельцем текущего  пользователя: ( form.instance — «создаваемый  объект  счёта»).
        return super().form_valid(form)#Возвращаем работу родительского метода

class AccountUpdateView(LoginRequiredMixin, UpdateView):#Изменение разрешённых полей счёта
    model = Account
    fields = ["currency"]# («разрешаем менять только валюту или название счёта, запрещая менять номер счёта и баланс»);
    template_name = "finwallet/account_form.html"
    success_url = reverse_lazy("account_list")

    def get_queryset(self):
        return Account.objects.filter(owner=self.request.user)


def home(request):
    context = {}
    if request.user.is_authenticated:
        owner = request.user
        accounts=Account.objects.filter(owner=owner)
        accounts_count=accounts.count()
        total_balance=accounts.aggregate(total=Sum("balance"))["total"] or Decimal("0.00")
        context={"accounts_count":accounts.count, "total_balance":total_balance}
        # context["accounts_count"] = accounts.count()
    return render(request, "finwallet/home.html", context)


@login_required
def account_list(request):
    owner = request.user
    accounts=Account.objects.filter(owner=request.user)
    form = TransferForm(user=request.user)
    return render(request, "finwallet/account_list.html", {"accounts":accounts,"form": form})

@login_required
def account_detail(request,pk):
    account = get_object_or_404(Account, pk=pk, owner=request.user)
    transactions = Transaction.objects.filter(Q(from_account=account)|Q(to_account=account)).order_by("-created_at")
    return render(request, "finwallet/account_detail.html", {"account":account,"transactions": transactions})


# старый код
# @login_required
# def wallet_dashboard(request):
#     accounts = Account.objects.filter(owner=request.user)
#     transactions = Transaction.objects.filter(Q(from_account__owner=request.user)
#     | Q(to_account__owner=request.user)).order_by("-created_at")
#     return render(request,"finwallet/dashboard.html",{"accounts":accounts,"transactions":transactions})
#
@login_required
def make_transfer(request):
    if request.method == "POST":
        form = TransferForm(request.POST, user=request.user)
        if form.is_valid():
            sender = form.cleaned_data["from_account"]
            receiver = form.cleaned_data["to_account"]
            amount = form.cleaned_data["amount"]
            tx = transfer_money(sender.id, receiver.id, amount)
            task = send_receipt_email_task.delay(tx.id)
            messages.success(request, f"Перевод выполнен! Отправка чека запущена в фоне (ID задачи: {task.id}, статус: {task.status})")
        else:
            return render(request, "finwallet/account_list.html",
                      {"accounts": Account.objects.filter(owner=request.user),
                        "form": form})
        # from_acc_id = request.POST.get("from_account")
        # to_acc_number = (request.POST.get("to_account") or "").strip()
        # amount_raw = request.POST.get("amount")
        # try:
        #     amount = Decimal(amount_raw)
        #     sender = Account.objects.get(id=from_acc_id, owner=request.user)
        #     receiver = Account.objects.get(acc_number=to_acc_number)
        #     transfer_money(sender.id, receiver.id, amount)
        #     messages.success(request, "Перевод успешно выполнен!")
        #
        # except (Account.DoesNotExist,InvalidOperation):
        #     messages.error(request,"Проверьте номер счёта и корректность суммы.")
        # except ValueError as error:
        #     messages.error(request, str(error))
    return redirect("account_list")


def health_check(request):
    try:
        connection.ensure_connection()
        cache.set("health:ping", "ok", timeout=5)
        return JsonResponse({"status": "ok", "db": "ok", "redis": "ok"}, status=200)
    except Exception as exc:
        return JsonResponse({"status": "error", "detail": str(exc)}, status=503)
