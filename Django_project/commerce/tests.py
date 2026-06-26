from decimal import Decimal

from django.core.exceptions import ValidationError
from django.test import TestCase

from .models import (
    Category,
    Customer,
    CustomerPayment,
    OrderStatus,
    PaymentStatus,
    Product,
    PurchaseOrder,
    PurchaseOrderItem,
    SalesOrder,
    SalesOrderItem,
    StockMovement,
    Supplier,
    SupplierPayment,
)


class CommercialWorkflowTests(TestCase):
    def setUp(self):
        self.category = Category.objects.create(name='Materiel')
        self.supplier = Supplier.objects.create(name='Fournisseur A')
        self.customer = Customer.objects.create(name='Client', first_name='Test')
        self.product = Product.objects.create(
            category=self.category,
            reference='PROD-1',
            label='Produit test',
            purchase_price=Decimal('100.00'),
            sale_price=Decimal('150.00'),
            stock_quantity=Decimal('0.00'),
            stock_minimum=Decimal('2.00'),
        )

    def test_purchase_invoice_updates_stock_and_accepts_partial_payments(self):
        order = PurchaseOrder.objects.create(supplier=self.supplier)
        PurchaseOrderItem.objects.create(
            order=order,
            product=self.product,
            quantity=Decimal('10.00'),
            unit_price=Decimal('100.00'),
        )

        invoice = order.create_invoice()
        self.product.refresh_from_db()
        order.refresh_from_db()

        self.assertEqual(self.product.stock_quantity, Decimal('10.00'))
        self.assertEqual(order.total_amount, Decimal('1000.00'))
        self.assertEqual(order.status, OrderStatus.BILLED)
        self.assertEqual(invoice.total_amount, Decimal('1000.00'))
        self.assertEqual(StockMovement.objects.count(), 1)

        SupplierPayment.objects.create(invoice=invoice, amount=Decimal('400.00'))
        invoice.refresh_from_db()
        self.assertEqual(invoice.payment_status, PaymentStatus.PARTIAL)
        self.assertEqual(invoice.balance_due, Decimal('600.00'))

        SupplierPayment.objects.create(invoice=invoice, amount=Decimal('600.00'))
        invoice.refresh_from_db()
        self.assertEqual(invoice.payment_status, PaymentStatus.PAID)
        self.assertEqual(invoice.balance_due, Decimal('0.00'))

    def test_sales_invoice_decreases_stock_and_tracks_customer_payment(self):
        self.product.stock_quantity = Decimal('8.00')
        self.product.save(update_fields=['stock_quantity'])
        order = SalesOrder.objects.create(customer=self.customer)
        SalesOrderItem.objects.create(
            order=order,
            product=self.product,
            quantity=Decimal('3.00'),
            unit_price=Decimal('150.00'),
        )

        invoice = order.create_invoice()
        self.product.refresh_from_db()
        order.refresh_from_db()

        self.assertEqual(self.product.stock_quantity, Decimal('5.00'))
        self.assertEqual(order.status, OrderStatus.BILLED)
        self.assertEqual(invoice.total_amount, Decimal('450.00'))

        CustomerPayment.objects.create(invoice=invoice, amount=Decimal('450.00'))
        invoice.refresh_from_db()
        self.assertEqual(invoice.payment_status, PaymentStatus.PAID)

    def test_sales_order_refuses_insufficient_stock(self):
        self.product.stock_quantity = Decimal('1.00')
        self.product.save(update_fields=['stock_quantity'])
        order = SalesOrder.objects.create(customer=self.customer)
        SalesOrderItem.objects.create(
            order=order,
            product=self.product,
            quantity=Decimal('2.00'),
            unit_price=Decimal('150.00'),
        )

        with self.assertRaises(ValidationError):
            order.confirm()

        self.product.refresh_from_db()
        self.assertEqual(self.product.stock_quantity, Decimal('1.00'))

    def test_dashboard_is_available(self):
        response = self.client.get('/')
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Tableau de bord')
