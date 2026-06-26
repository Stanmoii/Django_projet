from decimal import Decimal

from django.core.management.base import BaseCommand
from django.db import transaction

from commerce.models import (
    Category,
    Customer,
    CustomerPayment,
    Product,
    PurchaseOrder,
    PurchaseOrderItem,
    SalesOrder,
    SalesOrderItem,
    Supplier,
    SupplierPayment,
)


class Command(BaseCommand):
    help = 'Cree un jeu de donnees de demonstration pour la gestion commerciale.'

    @transaction.atomic
    def handle(self, *args, **options):
        informatique, _ = Category.objects.get_or_create(
            name='Informatique',
            defaults={'description': 'Materiel informatique et reseau'},
        )
        bureautique, _ = Category.objects.get_or_create(
            name='Bureautique',
            defaults={'description': 'Equipements de bureau'},
        )

        laptop, _ = Product.objects.get_or_create(
            reference='PC-ELITE-14',
            defaults={
                'category': informatique,
                'label': 'Ordinateur portable Elite 14',
                'purchase_price': Decimal('350000'),
                'sale_price': Decimal('520000'),
                'stock_minimum': Decimal('5'),
            },
        )
        router, _ = Product.objects.get_or_create(
            reference='RTR-PRO-AX',
            defaults={
                'category': informatique,
                'label': 'Routeur professionnel AX',
                'purchase_price': Decimal('25000'),
                'sale_price': Decimal('42000'),
                'stock_minimum': Decimal('8'),
            },
        )
        Product.objects.get_or_create(
            reference='IMP-LASER-A4',
            defaults={
                'category': bureautique,
                'label': 'Imprimante laser A4',
                'purchase_price': Decimal('80000'),
                'sale_price': Decimal('125000'),
                'stock_quantity': Decimal('2'),
                'stock_minimum': Decimal('3'),
            },
        )

        supplier, _ = Supplier.objects.get_or_create(
            name='Global Tech Supply',
            defaults={'phone': '+241 01 22 33 44', 'email': 'contact@globaltech.example'},
        )
        customer, _ = Customer.objects.get_or_create(
            name='Ondo',
            first_name='Marie',
            defaults={'phone': '+241 07 11 22 33', 'email': 'marie.ondo@example.com'},
        )

        if not PurchaseOrder.objects.exists():
            purchase = PurchaseOrder.objects.create(supplier=supplier)
            PurchaseOrderItem.objects.create(
                order=purchase,
                product=laptop,
                quantity=Decimal('20'),
                unit_price=laptop.purchase_price,
            )
            PurchaseOrderItem.objects.create(
                order=purchase,
                product=router,
                quantity=Decimal('30'),
                unit_price=router.purchase_price,
            )
            supplier_invoice = purchase.create_invoice()
            SupplierPayment.objects.create(
                invoice=supplier_invoice,
                amount=Decimal('2500000'),
                method='bank',
                reference='VIR-ACHAT-001',
            )

        if not SalesOrder.objects.exists():
            sale = SalesOrder.objects.create(customer=customer)
            SalesOrderItem.objects.create(
                order=sale,
                product=laptop,
                quantity=Decimal('3'),
                unit_price=laptop.sale_price,
            )
            SalesOrderItem.objects.create(
                order=sale,
                product=router,
                quantity=Decimal('10'),
                unit_price=router.sale_price,
            )
            customer_invoice = sale.create_invoice()
            CustomerPayment.objects.create(
                invoice=customer_invoice,
                amount=Decimal('800000'),
                method='mobile',
                reference='MM-VENTE-001',
            )

        self.stdout.write(self.style.SUCCESS('Donnees de demonstration pretes.'))
