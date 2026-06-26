from datetime import timedelta
from decimal import Decimal

from django.contrib import messages
from django.contrib.messages.views import SuccessMessageMixin
from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import F, Q, Sum
from django.db.models.functions import TruncMonth
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse, reverse_lazy
from django.views.decorators.http import require_POST
from django.views.generic import CreateView, DeleteView, ListView, UpdateView
from django.utils import timezone

from .forms import (
    CategoryForm,
    CustomerForm,
    CustomerPaymentForm,
    ProductForm,
    PurchaseOrderForm,
    PurchaseOrderItemFormSet,
    SalesOrderForm,
    SalesOrderItemFormSet,
    StockAdjustmentForm,
    SupplierForm,
    SupplierPaymentForm,
)
from .models import (
    Category,
    Customer,
    CustomerInvoice,
    CustomerPayment,
    PaymentStatus,
    Product,
    PurchaseOrder,
    SalesOrder,
    SalesOrderItem,
    StockMovement,
    Supplier,
    SupplierInvoice,
    SupplierPayment,
)


ZERO = Decimal('0.00')


def validation_message(error):
    return ' '.join(getattr(error, 'messages', [str(error)]))


def decimal_sum(values):
    return sum((value or ZERO for value in values), ZERO)


def dashboard(request):
    customer_invoices = CustomerInvoice.objects.select_related('order__customer')
    supplier_invoices = SupplierInvoice.objects.select_related('order__supplier')
    total_sales = customer_invoices.aggregate(total=Sum('total_amount'))['total'] or ZERO
    total_purchases = supplier_invoices.aggregate(total=Sum('total_amount'))['total'] or ZERO
    customer_due = decimal_sum(invoice.balance_due for invoice in customer_invoices)
    supplier_due = decimal_sum(invoice.balance_due for invoice in supplier_invoices)
    inventory_value = decimal_sum(product.inventory_value for product in Product.objects.all())
    products_by_key = {}
    for item in SalesOrderItem.objects.select_related('product'):
        key = (item.product.reference, item.product.label)
        current = products_by_key.setdefault(key, {'quantity': ZERO, 'revenue': ZERO})
        current['quantity'] += item.quantity
        current['revenue'] += item.line_total
    top_products = sorted(
        [
            {
                'product__reference': reference,
                'product__label': label,
                'quantity': values['quantity'],
                'revenue': values['revenue'],
            }
            for (reference, label), values in products_by_key.items()
        ],
        key=lambda item: item['revenue'],
        reverse=True,
    )[:5]
    max_revenue = max([item['revenue'] for item in top_products] or [ZERO])
    top_products = [
        {
            **item,
            'width': int((item['revenue'] / max_revenue) * 100) if max_revenue else 0,
        }
        for item in top_products
    ]
    six_months_ago = timezone.localdate() - timedelta(days=180)

    monthly_sales = (
        CustomerInvoice.objects.filter(invoice_date__gte=six_months_ago)
        .annotate(month=TruncMonth('invoice_date'))
        .values('month')
        .annotate(total=Sum('total_amount'))
        .order_by('month')
    )
    monthly_purchases = (
        SupplierInvoice.objects.filter(invoice_date__gte=six_months_ago)
        .annotate(month=TruncMonth('invoice_date'))
        .values('month')
        .annotate(total=Sum('total_amount'))
        .order_by('month')
    )
    monthly_max = max(
        [item['total'] for item in monthly_sales] + [item['total'] for item in monthly_purchases] + [ZERO]
    )

    context = {
        'product_count': Product.objects.count(),
        'customer_count': Customer.objects.count(),
        'supplier_count': Supplier.objects.count(),
        'purchase_order_count': PurchaseOrder.objects.count(),
        'sales_order_count': SalesOrder.objects.count(),
        'total_sales': total_sales,
        'total_purchases': total_purchases,
        'gross_margin': total_sales - total_purchases,
        'customer_due': customer_due,
        'supplier_due': supplier_due,
        'inventory_value': inventory_value,
        'low_stock_products': Product.objects.select_related('category')
        .filter(stock_quantity__lte=F('stock_minimum'))
        .order_by('stock_quantity', 'label')[:8],
        'unpaid_customer_invoices': customer_invoices.exclude(payment_status=PaymentStatus.PAID)[:6],
        'unpaid_supplier_invoices': supplier_invoices.exclude(payment_status=PaymentStatus.PAID)[:6],
        'recent_movements': StockMovement.objects.select_related('product')[:8],
        'top_products': top_products,
        'monthly_sales': [
            {
                'month': item['month'],
                'total': item['total'],
                'width': int((item['total'] / monthly_max) * 100) if monthly_max else 0,
            }
            for item in monthly_sales
        ],
        'monthly_purchases': [
            {
                'month': item['month'],
                'total': item['total'],
                'width': int((item['total'] / monthly_max) * 100) if monthly_max else 0,
            }
            for item in monthly_purchases
        ],
    }
    return render(request, 'commerce/dashboard.html', context)


class SearchListView(ListView):
    paginate_by = 20
    search_fields = []
    title = ''
    create_url_name = ''
    create_label = 'Nouveau'

    def get_queryset(self):
        queryset = super().get_queryset()
        query = self.request.GET.get('q', '').strip()
        if query and self.search_fields:
            lookup = Q()
            for field in self.search_fields:
                lookup |= Q(**{f'{field}__icontains': query})
            queryset = queryset.filter(lookup)
        return queryset

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update({
            'title': self.title,
            'query': self.request.GET.get('q', '').strip(),
            'create_url_name': self.create_url_name,
            'create_label': self.create_label,
        })
        return context


class CategoryListView(SearchListView):
    model = Category
    template_name = 'commerce/category_list.html'
    search_fields = ['name', 'description']
    title = 'Categories'
    create_url_name = 'commerce:category_create'
    create_label = 'Nouvelle categorie'


class ProductListView(SearchListView):
    model = Product
    template_name = 'commerce/product_list.html'
    search_fields = ['reference', 'label', 'category__name']
    title = 'Produits'
    create_url_name = 'commerce:product_create'
    create_label = 'Nouveau produit'

    def get_queryset(self):
        queryset = super().get_queryset().select_related('category')
        if self.request.GET.get('stock') == 'low':
            queryset = queryset.filter(stock_quantity__lte=F('stock_minimum'))
        return queryset

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['stock_filter'] = self.request.GET.get('stock', '')
        return context


class SupplierListView(SearchListView):
    model = Supplier
    template_name = 'commerce/supplier_list.html'
    search_fields = ['name', 'phone', 'email']
    title = 'Fournisseurs'
    create_url_name = 'commerce:supplier_create'
    create_label = 'Nouveau fournisseur'


class CustomerListView(SearchListView):
    model = Customer
    template_name = 'commerce/customer_list.html'
    search_fields = ['name', 'first_name', 'phone', 'email']
    title = 'Clients'
    create_url_name = 'commerce:customer_create'
    create_label = 'Nouveau client'


class FormPageMixin(SuccessMessageMixin):
    template_name = 'commerce/object_form.html'
    success_message = 'Enregistrement effectue.'
    cancel_url = ''
    page_title = ''

    def get_success_url(self):
        return self.success_url

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update({
            'title': self.page_title,
            'cancel_url': self.cancel_url,
        })
        return context


class CategoryCreateView(FormPageMixin, CreateView):
    model = Category
    form_class = CategoryForm
    success_url = reverse_lazy('commerce:category_list')
    cancel_url = reverse_lazy('commerce:category_list')
    page_title = 'Nouvelle categorie'


class CategoryUpdateView(FormPageMixin, UpdateView):
    model = Category
    form_class = CategoryForm
    success_url = reverse_lazy('commerce:category_list')
    cancel_url = reverse_lazy('commerce:category_list')
    page_title = 'Modifier la categorie'


class ProductCreateView(FormPageMixin, CreateView):
    model = Product
    form_class = ProductForm
    success_url = reverse_lazy('commerce:product_list')
    cancel_url = reverse_lazy('commerce:product_list')
    page_title = 'Nouveau produit'


class ProductUpdateView(FormPageMixin, UpdateView):
    model = Product
    form_class = ProductForm
    success_url = reverse_lazy('commerce:product_list')
    cancel_url = reverse_lazy('commerce:product_list')
    page_title = 'Modifier le produit'


class SupplierCreateView(FormPageMixin, CreateView):
    model = Supplier
    form_class = SupplierForm
    success_url = reverse_lazy('commerce:supplier_list')
    cancel_url = reverse_lazy('commerce:supplier_list')
    page_title = 'Nouveau fournisseur'


class SupplierUpdateView(FormPageMixin, UpdateView):
    model = Supplier
    form_class = SupplierForm
    success_url = reverse_lazy('commerce:supplier_list')
    cancel_url = reverse_lazy('commerce:supplier_list')
    page_title = 'Modifier le fournisseur'


class CustomerCreateView(FormPageMixin, CreateView):
    model = Customer
    form_class = CustomerForm
    success_url = reverse_lazy('commerce:customer_list')
    cancel_url = reverse_lazy('commerce:customer_list')
    page_title = 'Nouveau client'


class CustomerUpdateView(FormPageMixin, UpdateView):
    model = Customer
    form_class = CustomerForm
    success_url = reverse_lazy('commerce:customer_list')
    cancel_url = reverse_lazy('commerce:customer_list')
    page_title = 'Modifier le client'


class ProtectedDeleteView(DeleteView):
    template_name = 'commerce/confirm_delete.html'

    def post(self, request, *args, **kwargs):
        try:
            return super().post(request, *args, **kwargs)
        except Exception as exc:
            messages.error(request, f'Suppression impossible: {exc}')
            return redirect(self.success_url)


class CategoryDeleteView(ProtectedDeleteView):
    model = Category
    success_url = reverse_lazy('commerce:category_list')


class ProductDeleteView(ProtectedDeleteView):
    model = Product
    success_url = reverse_lazy('commerce:product_list')


class SupplierDeleteView(ProtectedDeleteView):
    model = Supplier
    success_url = reverse_lazy('commerce:supplier_list')


class CustomerDeleteView(ProtectedDeleteView):
    model = Customer
    success_url = reverse_lazy('commerce:customer_list')


def order_list(request, kind):
    is_purchase = kind == 'purchase'
    model = PurchaseOrder if is_purchase else SalesOrder
    relation = 'supplier' if is_purchase else 'customer'
    queryset = model.objects.select_related(relation)
    query = request.GET.get('q', '').strip()
    status = request.GET.get('status', '').strip()
    if query:
        if is_purchase:
            queryset = queryset.filter(supplier__name__icontains=query)
        else:
            queryset = queryset.filter(Q(customer__name__icontains=query) | Q(customer__first_name__icontains=query))
    if status:
        queryset = queryset.filter(status=status)

    return render(request, 'commerce/order_list.html', {
        'orders': queryset,
        'query': query,
        'status': status,
        'is_purchase': is_purchase,
        'title': 'Commandes fournisseurs' if is_purchase else 'Commandes clients',
        'create_url': reverse('commerce:purchase_order_create' if is_purchase else 'commerce:sales_order_create'),
    })


def save_order(request, kind, pk=None):
    is_purchase = kind == 'purchase'
    model = PurchaseOrder if is_purchase else SalesOrder
    form_class = PurchaseOrderForm if is_purchase else SalesOrderForm
    formset_class = PurchaseOrderItemFormSet if is_purchase else SalesOrderItemFormSet
    detail_name = 'commerce:purchase_order_detail' if is_purchase else 'commerce:sales_order_detail'
    list_name = 'commerce:purchase_order_list' if is_purchase else 'commerce:sales_order_list'

    order = get_object_or_404(model, pk=pk) if pk else model()
    if order.pk and order.stock_applied:
        messages.error(request, 'Cette commande a deja impacte le stock et ne peut plus etre modifiee.')
        return redirect(detail_name, order.pk)

    if request.method == 'POST':
        form = form_class(request.POST, instance=order)
        formset = formset_class(request.POST, instance=order)
        if form.is_valid() and formset.is_valid():
            with transaction.atomic():
                order = form.save()
                formset.instance = order
                formset.save()
                order.sync_total()
            messages.success(request, 'Commande enregistree.')
            return redirect(detail_name, order.pk)
    else:
        form = form_class(instance=order)
        formset = formset_class(instance=order)

    return render(request, 'commerce/order_form.html', {
        'form': form,
        'formset': formset,
        'order': order,
        'is_purchase': is_purchase,
        'title': 'Commande fournisseur' if is_purchase else 'Commande client',
        'cancel_url': reverse(list_name),
    })


def order_detail(request, kind, pk):
    is_purchase = kind == 'purchase'
    model = PurchaseOrder if is_purchase else SalesOrder
    relation = 'supplier' if is_purchase else 'customer'
    order = get_object_or_404(model.objects.select_related(relation), pk=pk)
    invoice_model = SupplierInvoice if is_purchase else CustomerInvoice
    invoice = invoice_model.objects.filter(order=order).first()
    return render(request, 'commerce/order_detail.html', {
        'order': order,
        'items': order.items.select_related('product'),
        'invoice': invoice,
        'is_purchase': is_purchase,
        'title': order.reference,
    })


@require_POST
def confirm_order(request, kind, pk):
    model = PurchaseOrder if kind == 'purchase' else SalesOrder
    detail_name = 'commerce:purchase_order_detail' if kind == 'purchase' else 'commerce:sales_order_detail'
    order = get_object_or_404(model, pk=pk)
    try:
        order.confirm()
        messages.success(request, 'Commande confirmee et stock mis a jour.')
    except ValidationError as error:
        messages.error(request, validation_message(error))
    return redirect(detail_name, pk=order.pk)


@require_POST
def generate_invoice(request, kind, pk):
    model = PurchaseOrder if kind == 'purchase' else SalesOrder
    detail_name = 'commerce:purchase_order_detail' if kind == 'purchase' else 'commerce:sales_order_detail'
    invoice_detail = 'commerce:supplier_invoice_detail' if kind == 'purchase' else 'commerce:customer_invoice_detail'
    order = get_object_or_404(model, pk=pk)
    try:
        invoice = order.create_invoice()
        messages.success(request, f'Facture {invoice.invoice_number} generee.')
        return redirect(invoice_detail, pk=invoice.pk)
    except ValidationError as error:
        messages.error(request, validation_message(error))
        return redirect(detail_name, pk=order.pk)


def invoice_list(request, kind):
    is_supplier = kind == 'supplier'
    model = SupplierInvoice if is_supplier else CustomerInvoice
    relation = 'order__supplier' if is_supplier else 'order__customer'
    queryset = model.objects.select_related(relation)
    query = request.GET.get('q', '').strip()
    status = request.GET.get('status', '').strip()
    if query:
        if is_supplier:
            queryset = queryset.filter(
                Q(invoice_number__icontains=query) | Q(order__supplier__name__icontains=query)
            )
        else:
            queryset = queryset.filter(
                Q(invoice_number__icontains=query)
                | Q(order__customer__name__icontains=query)
                | Q(order__customer__first_name__icontains=query)
            )
    if status:
        queryset = queryset.filter(payment_status=status)

    return render(request, 'commerce/invoice_list.html', {
        'invoices': queryset,
        'query': query,
        'status': status,
        'is_supplier': is_supplier,
        'title': 'Factures fournisseurs' if is_supplier else 'Factures clients',
    })


def invoice_detail(request, kind, pk):
    is_supplier = kind == 'supplier'
    model = SupplierInvoice if is_supplier else CustomerInvoice
    form_class = SupplierPaymentForm if is_supplier else CustomerPaymentForm
    invoice = get_object_or_404(model.objects.select_related('order'), pk=pk)

    if request.method == 'POST':
        form = form_class(request.POST, invoice=invoice)
        if form.is_valid():
            form.save()
            messages.success(request, 'Reglement enregistre.')
            return redirect(
                'commerce:supplier_invoice_detail' if is_supplier else 'commerce:customer_invoice_detail',
                pk=invoice.pk,
            )
    else:
        form = form_class(invoice=invoice)

    payments = SupplierPayment.objects.filter(invoice=invoice) if is_supplier else CustomerPayment.objects.filter(invoice=invoice)
    return render(request, 'commerce/invoice_detail.html', {
        'invoice': invoice,
        'order': invoice.order,
        'items': invoice.order.items.select_related('product'),
        'payments': payments,
        'form': form,
        'is_supplier': is_supplier,
        'title': invoice.invoice_number,
    })


def invoice_print(request, kind, pk):
    is_supplier = kind == 'supplier'
    model = SupplierInvoice if is_supplier else CustomerInvoice
    invoice = get_object_or_404(model.objects.select_related('order'), pk=pk)
    return render(request, 'commerce/invoice_print.html', {
        'invoice': invoice,
        'order': invoice.order,
        'items': invoice.order.items.select_related('product'),
        'is_supplier': is_supplier,
    })


def stock_movements(request):
    if request.method == 'POST':
        form = StockAdjustmentForm(request.POST)
        if form.is_valid():
            try:
                product = form.save()
                messages.success(request, f'Stock de {product.label} mis a jour.')
                return redirect('commerce:stock_movements')
            except ValidationError as error:
                form.add_error(None, validation_message(error))
    else:
        form = StockAdjustmentForm()

    query = request.GET.get('q', '').strip()
    movements = StockMovement.objects.select_related('product')
    if query:
        movements = movements.filter(
            Q(product__reference__icontains=query) | Q(product__label__icontains=query) | Q(source__icontains=query)
        )
    return render(request, 'commerce/stock_movements.html', {
        'form': form,
        'movements': movements[:80],
        'query': query,
        'title': 'Mouvements de stock',
    })
