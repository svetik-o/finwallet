from django.db import connection
from finwallet.services import transfer_money
from django.test.utils import CaptureQueriesContext
from django.test import TestCase
from django.contrib.auth import get_user_model
User = get_user_model()
from decimal import Decimal
from django.db import IntegrityError
from django.db.models import ProtectedError
from finwallet.forms import TransferForm
from .models import Account, Transaction
from unittest.mock import patch
from django.urls import reverse
from django.test import RequestFactory
from finwallet.serializers import TransactionSerializer
from django.contrib.auth.models import Group
from rest_framework.test import APIClient
from datetime import timedelta
from rest_framework_simplejwt.tokens import AccessToken



class FinWalletNegativeTests(TestCase):
    def setUp(self):
        self.user_a=User.objects.create_user(username='alice', password='Password123!')
        self.user_b=User.objects.create_user(username='bob', password='Password123!')
        manager_group, _=Group.objects.get_or_create(name="Manager")
        self.manager = User.objects.create_user(username="manager",
                                                password="StrongPassword123!")
        self.manager.groups.add(manager_group)

        self.acc_a=Account.objects.create(owner=self.user_a,acc_number="4081781000000001",balance=Decimal("1000.00"))
        self.acc_b=Account.objects.create(owner=self.user_b,acc_number="4081781000000002",balance=Decimal("500.00"))

    def test_cannot_view_foreign_account(self):
        self.client.force_login(self.user_a)
        response = self.client.get(f"/accounts/{self.acc_b.id}/")
        self.assertEqual(response.status_code, 404)

    def test_transfer_form_rejects_invalid_operations(self):
        data_negative = {"from_account": self.acc_a.id,
                         "to_acc_number": "4081781000000002",
                         "amount": "-50.00"}
        data_negative_1={"from_account": self.user_a.id,"to_acc_number": "4081781000000001","amount": "5000.00"}
        data_same_account= {"from_account": self.acc_a.id,"to_acc_number": "4081781000000001","amount": "100.00"}

        form = TransferForm(data=data_negative, user=self.user_a)
        form_1 = TransferForm(data=data_negative_1, user=self.user_a)

        self.assertFalse(form.is_valid())
        self.assertFalse(form_1.is_valid())
        self.assertFalse(
            TransferForm(data=data_same_account, user=self.user_a).is_valid())

    def test_client_cannot_access_manager_transactions(self):
        self.client.force_login(self.user_a)
        response = self.client.get("/manager/transactions/")
        self.assertEqual(response.status_code, 403)

    def test_n_plus_1_optimization_and_save_report(self):
        self.user_a.is_superuser = True
        self.user_a.save()
        self.client.force_login(self.user_a)
        # Создаём 10 операций для наглядного замера N+1
        for i in range(10):
            Transaction.objects.create(from_account=self.acc_a,to_account=self.acc_b,amount=Decimal("10.00"), status="COMPLETED",)

        with (CaptureQueriesContext(connection) as queries_before):
            txs=list(Transaction.objects.all())
            for tx in txs:
                tx.from_account.acc_number
                tx.to_account.acc_number
        count_before = len(queries_before)

        with CaptureQueriesContext(connection) as queries_after:
            response = self.client.get("/manager/transactions/")
        count_after = len(queries_after)
        self.assertLess(count_after,count_before)
        self.assertNumQueries(count_after, self.client.get,
                                  "/manager/transactions/")
        with open("n_plus_1_report.md", "w", encoding="utf-8") as f:
            f.write(f"До оптимизации:{count_before},После оптимизации:{count_after}\n")


    def test_db_financial_constraints(self):
        with self.assertRaises(IntegrityError):
            Account.objects.create(owner=self.user_a,acc_number="ACC-NEG-01",currency="RUB",balance=Decimal("-10.00"))
            Account.objects.create(from_account=self.acc_a,to_account=self.acc_b,amount=Decimal("0.00"),status="COMPLETED")


    def test_zapret_nehvatka(self):
        balance_a = self.acc_a.balance
        balance_b = self.acc_b.balance
        with self.assertRaises(ValueError):
            transfer_money(self.acc_a.id, self.acc_b.id, Decimal("999999.00"))
        self.acc_a.refresh_from_db()
        self.acc_b.refresh_from_db()
        self.assertEqual(self.acc_a.balance, balance_a)
        self.assertEqual(self.acc_b.balance, balance_b)


    def test_transaction_rollback_on_error(self):
        balance_a = self.acc_a.balance
        balance_b = self.acc_b.balance
        with self.assertRaises(RuntimeError):
            with patch("finwallet.services.Transaction.objects.create",side_effect=RuntimeError("Сбой БД")):
                transfer_money(self.acc_a.id, self.acc_b.id, Decimal("100.00"))
        self.acc_a.refresh_from_db()
        self.acc_b.refresh_from_db()
        self.assertEqual(self.acc_a.balance, balance_a)
        self.assertEqual(self.acc_b.balance, balance_b)

    def test_anonymous_access(self):
        self.client.logout()
        response = self.client.get(reverse("account_list"))
        self.assertEqual(response.status_code, 302)

    def test_client_role_access(self):
        self.client.force_login(self.user_a)
        response=self.client.get(reverse("account_list"))
        self.assertEqual(response.status_code, 200)
        response = self.client.get(reverse("account_detail", args=[self.acc_a.id]))
        self.assertEqual(response.status_code, 200)
        response = self.client.get(reverse("account_detail", args=[self.acc_b.id]))
        self.assertEqual(response.status_code, 404)
        response = self.client.get(reverse("manager_transactions"))
        self.assertEqual(response.status_code, 403)

    def test_manager_role_access(self):
        self.client.force_login(self.manager)
        response=self.client.get(reverse("manager_transactions"))
        self.assertEqual(response.status_code, 200)
        response=self.client.get(reverse("account_detail", args=[self.acc_a.id]))
        self.assertEqual(response.status_code, 404)


    def test_transaction_serializer_structured_errors(self):
        request = RequestFactory().post("/api/transactions/")
        request.user = self.user_a

        # 1. Сумма <= 0 -> ошибка в поле amount
        s_zero = TransactionSerializer(
            data={"from_account": self.acc_a.id, "to_account": self.acc_b.id, "amount": "0.00"},
            context={"request": request}, )
        self.assertFalse(s_zero.is_valid())
        self.assertIn("amount", s_zero.errors)

        # 2. Нехватка средств -> ошибка в поле amount
        s_insufficient = TransactionSerializer(
            data={"from_account": self.acc_a.id, "to_account": self.acc_b.id, "amount": "999999.00"},
            context={"request": request},
        )
        self.assertFalse(s_insufficient.is_valid())
        self.assertIn("amount", s_insufficient.errors)

        # 3. Перевод самому себе -> ошибка в поле to_account
        s_same = TransactionSerializer(
            data={"from_account": self.acc_a.id, "to_account": self.acc_a.id, "amount": "100.00"},
            context={"request": request},
        )
        self.assertFalse(s_same.is_valid())
        self.assertIn("to_account", s_same.errors)

        # 4. Попытка перевода с чужого счёта -> ошибка в поле from_account
        s_foreign = TransactionSerializer(
            data={"from_account": self.acc_b.id, "to_account": self.acc_a.id, "amount": "100.00"},
            context={"request": request},
        )
        self.assertFalse(s_foreign.is_valid())
        self.assertIn("from_account", s_foreign.errors)

    def test_api_role_permissions_and_object_isolation(self):
        api = APIClient()
         # Создаём транзакцию между user_a и user_b и отдельную закрытую транзакцию только для user_b
        tx_ab = Transaction.objects.create(from_account=self.acc_a, to_account=self.acc_b,
                amount=Decimal("50.00"), status="COMPLETED" )
        acc_b2 = Account.objects.create(owner=self.user_b,acc_number="4081781000000099",  balance=Decimal("300.00"))
        tx_only_b = Transaction.objects.create(from_account=self.acc_b, to_account=acc_b2, amount=Decimal("20.00"), status="COMPLETED")

            # 1. Клиент user_a: свой счёт (200), чужой счёт по ID (404), реестр менеджера (403)
        api.force_authenticate(user=self.user_a)
        self.assertEqual(api.get(f"/api/accounts/{self.acc_a.id}/").status_code, 200)
        self.assertEqual(api.get(f"/api/accounts/{self.acc_b.id}/").status_code, 404)
        self.assertEqual(api.get(f"/api/transactions/{tx_ab.id}/").status_code, 200)
        self.assertEqual(api.get(f"/api/transactions/{tx_only_b.id}/").status_code, 404)
        self.assertEqual(api.get("/api/manager/transactions/").status_code,403)
# 2. Сотрудник manager: реестр всех операций (200), прямой доступ к клиентскому счёту по ID (404)
        api.force_authenticate(user=self.manager)
        self.assertEqual(api.get("/api/manager/transactions/").status_code, 200)
        self.assertEqual(api.get(f"/api/accounts/{self.acc_a.id}/").status_code, 404)

        def test_jwt_lifecycle_and_invalid_tokens(self):
            api = APIClient()

            # 1. Получение пары токенов (access и refresh)
            token_resp = api.post(
                "/api/token/",
                {"username": self.user_a.username, "password": "password123"},
                format="json",
            )
            self.assertEqual(token_resp.status_code, 200)
            access_token = token_resp.data["access"]
            refresh_token = token_resp.data["refresh"]

            # 2. Доступ с рабочим access-токеном -> 200 OK
            api.credentials(HTTP_AUTHORIZATION=f"Bearer {access_token}")
            self.assertEqual(api.get("/api/accounts/").status_code, 200)

            # 3. Обновление токена через /api/token/refresh/ -> 200 OK
            refresh_resp = api.post("/api/token/refresh/",
                                    {"refresh": refresh_token}, format="json")
            self.assertEqual(refresh_resp.status_code, 200)
            self.assertIn("access", refresh_resp.data)

            # 4. Отсутствующий токен -> 401 Unauthorized
            api.credentials()  # очищаем заголовок Authorization
            self.assertEqual(api.get("/api/accounts/").status_code, 401)

            # 5. Недействительный (битый/поддельный) токен -> 401 Unauthorized
            api.credentials(HTTP_AUTHORIZATION="Bearer invalid.fake.token123")
            self.assertEqual(api.get("/api/accounts/").status_code, 401)

            # 6. Истёкший токен (срок жизни -1 минута) -> 401 Unauthorized
            expired_token = AccessToken.for_user(self.user_a)
            expired_token.set_exp(lifetime=timedelta(minutes=-1))
            api.credentials(HTTP_AUTHORIZATION=f"Bearer {str(expired_token)}")
            self.assertEqual(api.get("/api/accounts/").status_code, 401)


    def test_api_idempotent_transfer_statuses(self):
        api = APIClient()
        api.force_authenticate(user=self.user_a)
        payload = {
            "from_account": self.acc_a.id,
            "to_account": self.acc_b.id,
            "amount": "100.00",
        }

        # 1. Запрос без заголовка Idempotency-Key -> 400 Bad Request
        resp_no_key = api.post("/api/transactions/", payload, format="json")
        self.assertEqual(resp_no_key.status_code, 400)

        # 2. Первый запрос с уникальным ключом -> 201 Created, баланс уменьшился на 100
        resp_first = api.post(
            "/api/transactions/",
            payload,
            format="json",
            HTTP_IDEMPOTENCY_KEY="idem-key-001",
        )
        self.assertEqual(resp_first.status_code, 201)
        self.acc_a.refresh_from_db()
        balance_after_first = self.acc_a.balance

        # 3. Повторный дубль с тем же ключом и данными -> 200 OK, баланс НЕ изменился
        resp_repeat = api.post(
            "/api/transactions/",
            payload,
            format="json",
            HTTP_IDEMPOTENCY_KEY="idem-key-001",
        )
        self.assertEqual(resp_repeat.status_code, 200)
        self.assertEqual(resp_repeat.data["id"], resp_first.data["id"])
        self.acc_a.refresh_from_db()
        self.assertEqual(self.acc_a.balance, balance_after_first)

        # 4. Повтор с тем же ключом, но другой суммой -> 422 Unprocessable Entity
        conflict_payload = {
            "from_account": self.acc_a.id,
            "to_account": self.acc_b.id,
            "amount": "200.00",
        }
        resp_conflict = api.post(
            "/api/transactions/",
            conflict_payload,
            format="json",
            HTTP_IDEMPOTENCY_KEY="idem-key-001",
        )
        self.assertEqual(resp_conflict.status_code, 422)
    def test_api_success_and_pagination(self):
        # 1. Подготовка (кто стучится и какие данные отправляет)
        api = APIClient()
        api.force_authenticate(user=self.user_a)

        # 2. Действие (отправляем GET или POST запрос)
        resp = api.post("/api/transactions/",{"from_account": self.acc_a.id, "to_account":self.acc_b.id ,
         "amount": "10.00"}, format = "json", HTTP_IDEMPOTENCY_KEY = "success-key-001")

        # 3. Проверка (какой код ответа и какие данные ждём)
        self.assertEqual(resp.status_code, 201)
        for i in range(2):
            Transaction.objects.create(from_account=self.acc_a, to_account=self.acc_b, amount=Decimal("10.00"),status="COMPLETED",)

        resp_page1=api.get("/api/transactions/?page_size=2")
        self.assertEqual(resp_page1.status_code, 200)
        self.assertEqual(resp_page1.data["count"], 3)
        self.assertEqual(len(resp_page1.data["results"]), 2)
        self.assertIsNotNone(resp_page1.data["next"])




