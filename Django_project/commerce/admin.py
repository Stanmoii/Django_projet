from django.contrib import admin

from .models import (
    Category,
    Customer,
    CustomerInvoice,
    CustomerPayment,
    Product,
    PurchaseOrder,
    PurchaseOrderItem,
    SalesOrder,
    SalesOrderItem,
    StockMovement,
    Supplier,
    SupplierInvoice,
    SupplierPayment,
)


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ('name', 'description')
    search_fields = ('name', 'description')


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = (
        'reference',
        'label',
        'category',
        'purchase_price',
        'sale_price',
        'stock_quantity',
        'stock_minimum',
        'stock_status_label',
    )
    list_filter = ('category',)
    search_fields = ('reference', 'label')
    readonly_fields = ('created_at', 'updated_at')


@admin.register(Supplier)
class SupplierAdmin(admin.ModelAdmin):
    list_display = ('name', 'phone', 'email', 'created_at')
    search_fields = ('name', 'phone', 'email')
    readonly_fields = ('created_at',)


@admin.register(Customer)
class CustomerAdmin(admin.ModelAdmin):
    list_display = ('name', 'first_name', 'phone', 'email', 'created_at')
    search_fields = ('name', 'first_name', 'phone', 'email')
    readonly_fields = ('created_at',)


class PurchaseOrderItemInline(admin.TabularInline):
    model = PurchaseOrderItem
    extra = 1
    autocomplete_fields = ('product',)


@admin.register(PurchaseOrder)
class PurchaseOrderAdmin(admin.ModelAdmin):
    list_display = ('reference', 'supplier', 'order_date', 'status', 'total_amount', 'stock_applied')
    list_filter = ('status', 'order_date')
    search_fields = ('supplier__name',)
    readonly_fields = ('total_amount', 'stock_applied', 'created_at', 'updated_at')
    inlines = [PurchaseOrderItemInline]
    autocomplete_fields = ('supplier',)


class SalesOrderItemInline(admin.TabularInline):
    model = SalesOrderItem
    extra = 1
    autocomplete_fields = ('product',)


@admin.register(SalesOrder)
class SalesOrderAdmin(admin.ModelAdmin):
    list_display = ('reference', 'customer', 'order_date', 'status', 'total_amount', 'stock_applied')
    list_filter = ('status', 'order_date')
    search_fields = ('customer__name', 'customer__first_name')
    readonly_fields = ('total_amount', 'stock_applied', 'created_at', 'updated_at')
    inlines = [SalesOrderItemInline]
    autocomplete_fields = ('customer',)


class SupplierPaymentInline(admin.TabularInline):
    model = SupplierPayment
    extra = 0


@admin.register(SupplierInvoice)
class SupplierInvoiceAdmin(admin.ModelAdmin):
    list_display = ('invoice_number', 'order', 'invoice_date', 'total_amount', 'paid_amount', 'balance_due', 'payment_status')
    list_filter = ('payment_status', 'invoice_date')
    search_fields = ('invoice_number', 'order__supplier__name')
    readonly_fields = ('created_at', 'updated_at')
    inlines = [SupplierPaymentInline]


class CustomerPaymentInline(admin.TabularInline):
    model = CustomerPayment
    extra = 0


@admin.register(CustomerInvoice)
class CustomerInvoiceAdmin(admin.ModelAdmin):
    list_display = ('invoice_number', 'order', 'invoice_date', 'total_amount', 'paid_amount', 'balance_due', 'payment_status')
    list_filter = ('payment_status', 'invoice_date')
    search_fields = ('invoice_number', 'order__customer__name', 'order__customer__first_name')
    readonly_fields = ('created_at', 'updated_at')
    inlines = [CustomerPaymentInline]


@admin.register(SupplierPayment)
class SupplierPaymentAdmin(admin.ModelAdmin):
    list_display = ('invoice', 'payment_date', 'amount', 'method', 'reference')
    list_filter = ('method', 'payment_date')
    search_fields = ('invoice__invoice_number', 'reference')


@admin.register(CustomerPayment)
class CustomerPaymentAdmin(admin.ModelAdmin):
    list_display = ('invoice', 'payment_date', 'amount', 'method', 'reference')
    list_filter = ('method', 'payment_date')
    search_fields = ('invoice__invoice_number', 'reference')


@admin.register(StockMovement)
class StockMovementAdmin(admin.ModelAdmin):
    list_display = ('movement_date', 'product', 'movement_type', 'quantity', 'source')
    list_filter = ('movement_type', 'movement_date')
    search_fields = ('product__reference', 'product__label', 'source')
    readonly_fields = ('created_at',)
    autocomplete_fields = ('product',)
