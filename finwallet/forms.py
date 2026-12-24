from django import forms
from decimal import Decimal
from .models import Account

class TransferForm(forms.Form):
    from_account=forms.ModelChoiceField(queryset=Account.objects.none(),label="Счёт списания",widget = forms.Select(attrs={"class": "form-select"}))
    to_acc_number=forms.CharField(max_length=20,label="Номер счёта получателя",widget=forms.TextInput(attrs={"class": "form-control", "placeholder": "Например, 4081781000000002"}))
    amount = forms.DecimalField(max_digits=20, decimal_places=2,label="Сумма перевода",widget=forms.NumberInput(attrs={"class": "form-control", "step": "0.01"}))
    def __init__(self, *args, user=None,**kwargs):
        super().__init__(*args, **kwargs)
        if user is not None:
            self.fields["from_account"].queryset = Account.objects.filter(owner=user)

    def clean_amount(self):
        amount = self.cleaned_data.get("amount")
        if amount is not None and amount <= 0:
            raise forms.ValidationError("Сумма перевода должна быть больше нуля.")
        return amount

    def clean(self): #Проверка получателя, запрет перевода на тот же счёт и проверка баланса — метод
        cleaned_data = super().clean()#Первой строчкой вызываем родительскую проверку
        sender = cleaned_data.get("from_account")#Достаём из словаря cleaned_data все три значения
        to_number = (cleaned_data.get("to_acc_number") or "").strip()
        amount = cleaned_data.get("amount")
        if sender and to_number and amount:#Если все три значения заполнены
            if sender.acc_number == to_number:
                raise forms.ValidationError("Нельзя перевести деньги на тот же самый счёт.")

            try:   #проверка существования счёта получателя
                    receiver = Account.objects.get(acc_number=to_number)
            except Account.DoesNotExist:
                    raise forms.ValidationError("Счёт получателя с таким номером не найден.")

            cleaned_data["to_account"] = receiver

            if sender.balance < amount:
                raise forms.ValidationError("Недостаточно средств на счёте списания.")

            return cleaned_data
