from django import forms
from django.forms import inlineformset_factory

from .models import (
    Category,
    Customer,
    CustomerPayment,
    MovementType,
    Product,
    PurchaseOrder,
    PurchaseOrderItem,
    SalesOrder,
    SalesOrderItem,
    Supplier,
    SupplierPayment,
)


class StyledModelForm(forms.ModelForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            widget = field.widget
            if isinstance(widget, forms.CheckboxInput):
                widget.attrs.setdefault('class', 'form-check-input')
            elif isinstance(widget, forms.Select):
                widget.attrs.setdefault('class', 'form-select')
            else:
                widget.attrs.setdefault('class', 'form-control')
            if isinstance(widget, forms.Textarea):
                widget.attrs.setdefault('rows', 3)


class DateInput(forms.DateInput):
    input_type = 'date'


class CategoryForm(StyledModelForm):
    class Meta:
        model = Category
        fields = ['name', 'description']


class ProductForm(StyledModelForm):
    class Meta:
        model = Product
        fields = [
            'category',
            'reference',
            'label',
            'purchase_price',
            'sale_price',
            'stock_quantity',
            'stock_minimum',
        ]
        widgets = {
            'purchase_price': forms.NumberInput(attrs={'step': '0.01'}),
            'sale_price': forms.NumberInput(attrs={'step': '0.01'}),
            'stock_quantity': forms.NumberInput(attrs={'step': '0.01'}),
            'stock_minimum': forms.NumberInput(attrs={'step': '0.01'}),
        }


class SupplierForm(StyledModelForm):
    class Meta:
        model = Supplier
        fields = ['name', 'phone', 'email']


class CustomerForm(StyledModelForm):
    class Meta:
        model = Customer
        fields = ['name', 'first_name', 'phone', 'email']


class PurchaseOrderForm(StyledModelForm):
    class Meta:
        model = PurchaseOrder
        fields = ['supplier', 'order_date']
        widgets = {'order_date': DateInput()}


class PurchaseOrderItemForm(StyledModelForm):
    class Meta:
        model = PurchaseOrderItem
        fields = ['product', 'quantity', 'unit_price']
        widgets = {
            'quantity': forms.NumberInput(attrs={'step': '0.01', 'min': '0.01'}),
            'unit_price': forms.NumberInput(attrs={'step': '0.01', 'min': '0'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['unit_price'].required = False

    def clean_unit_price(self):
        unit_price = self.cleaned_data.get('unit_price')
        product = self.cleaned_data.get('product')
        return unit_price or (product.purchase_price if product else unit_price)


PurchaseOrderItemFormSet = inlineformset_factory(
    PurchaseOrder,
    PurchaseOrderItem,
    form=PurchaseOrderItemForm,
    extra=3,
    can_delete=True,
    min_num=1,
    validate_min=True,
)


class SalesOrderForm(StyledModelForm):
    class Meta:
        model = SalesOrder
        fields = ['customer', 'order_date']
        widgets = {'order_date': DateInput()}


class SalesOrderItemForm(StyledModelForm):
    class Meta:
        model = SalesOrderItem
        fields = ['product', 'quantity', 'unit_price']
        widgets = {
            'quantity': forms.NumberInput(attrs={'step': '0.01', 'min': '0.01'}),
            'unit_price': forms.NumberInput(attrs={'step': '0.01', 'min': '0'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['unit_price'].required = False

    def clean_unit_price(self):
        unit_price = self.cleaned_data.get('unit_price')
        product = self.cleaned_data.get('product')
        return unit_price or (product.sale_price if product else unit_price)


SalesOrderItemFormSet = inlineformset_factory(
    SalesOrder,
    SalesOrderItem,
    form=SalesOrderItemForm,
    extra=3,
    can_delete=True,
    min_num=1,
    validate_min=True,
)


class SupplierPaymentForm(StyledModelForm):
    class Meta:
        model = SupplierPayment
        fields = ['payment_date', 'amount', 'method', 'reference', 'notes']
        widgets = {
            'payment_date': DateInput(),
            'amount': forms.NumberInput(attrs={'step': '0.01', 'min': '0.01'}),
        }

    def __init__(self, *args, invoice=None, **kwargs):
        self.invoice = invoice
        super().__init__(*args, **kwargs)
        if invoice:
            self.fields['amount'].help_text = f'Solde restant: {invoice.balance_due}'

    def clean_amount(self):
        amount = self.cleaned_data['amount']
        if self.invoice and amount > self.invoice.balance_due:
            raise forms.ValidationError('Le reglement depasse le solde restant.')
        return amount

    def save(self, commit=True):
        payment = super().save(commit=False)
        payment.invoice = self.invoice
        if commit:
            payment.save()
        return payment


class CustomerPaymentForm(StyledModelForm):
    class Meta:
        model = CustomerPayment
        fields = ['payment_date', 'amount', 'method', 'reference', 'notes']
        widgets = {
            'payment_date': DateInput(),
            'amount': forms.NumberInput(attrs={'step': '0.01', 'min': '0.01'}),
        }

    def __init__(self, *args, invoice=None, **kwargs):
        self.invoice = invoice
        super().__init__(*args, **kwargs)
        if invoice:
            self.fields['amount'].help_text = f'Solde restant: {invoice.balance_due}'

    def clean_amount(self):
        amount = self.cleaned_data['amount']
        if self.invoice and amount > self.invoice.balance_due:
            raise forms.ValidationError('Le reglement depasse le solde restant.')
        return amount

    def save(self, commit=True):
        payment = super().save(commit=False)
        payment.invoice = self.invoice
        if commit:
            payment.save()
        return payment


class StockAdjustmentForm(forms.Form):
    product = forms.ModelChoiceField(label='Produit', queryset=Product.objects.order_by('label'))
    movement_type = forms.ChoiceField(
        label='Type',
        choices=[
            (MovementType.IN, 'Entree'),
            (MovementType.OUT, 'Sortie'),
        ],
    )
    quantity = forms.DecimalField(label='Quantite', min_value=0.01, max_digits=12, decimal_places=2)
    notes = forms.CharField(label='Notes', required=False, widget=forms.Textarea(attrs={'rows': 3}))

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            if isinstance(field.widget, forms.Select):
                field.widget.attrs.setdefault('class', 'form-select')
            else:
                field.widget.attrs.setdefault('class', 'form-control')
        self.fields['quantity'].widget.attrs.update({'step': '0.01', 'min': '0.01'})

    def save(self):
        product = self.cleaned_data['product']
        product.register_movement(
            self.cleaned_data['movement_type'],
            self.cleaned_data['quantity'],
            source='Ajustement manuel',
            notes=self.cleaned_data.get('notes', ''),
        )
        return product
