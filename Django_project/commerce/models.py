from decimal import Decimal

from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models, transaction
from django.db.models import Sum
from django.urls import reverse
from django.utils import timezone


ZERO = Decimal('0.00')
MONEY_QUANT = Decimal('0.01')


class OrderStatus(models.TextChoices):
    DRAFT = 'draft', 'Brouillon'
    CONFIRMED = 'confirmed', 'Confirmee'
    BILLED = 'billed', 'Facturee'
    CANCELLED = 'cancelled', 'Annulee'


class PaymentStatus(models.TextChoices):
    UNPAID = 'unpaid', 'Non reglee'
    PARTIAL = 'partial', 'Partielle'
    PAID = 'paid', 'Reglee'
    CANCELLED = 'cancelled', 'Annulee'


class MovementType(models.TextChoices):
    IN = 'in', 'Entree'
    OUT = 'out', 'Sortie'
    ADJUSTMENT = 'adjustment', 'Ajustement'


class PaymentMethod(models.TextChoices):
    CASH = 'cash', 'Especes'
    MOBILE = 'mobile', 'Mobile money'
    BANK = 'bank', 'Virement'
    CHECK = 'check', 'Cheque'
    OTHER = 'other', 'Autre'


def money(value):
    return (value or ZERO).quantize(MONEY_QUANT)


def generate_invoice_number(prefix, model_class):
    today = timezone.localdate()
    sequence = model_class.objects.filter(invoice_date__year=today.year).count() + 1
    while True:
        number = f'{prefix}-{today:%Y%m%d}-{sequence:04d}'
        if not model_class.objects.filter(invoice_number=number).exists():
            return number
        sequence += 1


class Category(models.Model):
    name = models.CharField('nom', max_length=120, unique=True)
    description = models.TextField('description', blank=True)

    class Meta:
        ordering = ['name']
        verbose_name = 'categorie'
        verbose_name_plural = 'categories'

    def __str__(self):
        return self.name

    def get_absolute_url(self):
        return reverse('commerce:category_list')


class Product(models.Model):
    category = models.ForeignKey(
        Category,
        verbose_name='categorie',
        related_name='products',
        on_delete=models.PROTECT,
    )
    reference = models.CharField('reference', max_length=60, unique=True)
    label = models.CharField('libelle', max_length=160)
    purchase_price = models.DecimalField(
        'prix achat',
        max_digits=12,
        decimal_places=2,
        validators=[MinValueValidator(ZERO)],
    )
    sale_price = models.DecimalField(
        'prix vente',
        max_digits=12,
        decimal_places=2,
        validators=[MinValueValidator(ZERO)],
    )
    stock_quantity = models.DecimalField(
        'quantite en stock',
        max_digits=12,
        decimal_places=2,
        default=ZERO,
        validators=[MinValueValidator(ZERO)],
    )
    stock_minimum = models.DecimalField(
        'stock minimum',
        max_digits=12,
        decimal_places=2,
        default=ZERO,
        validators=[MinValueValidator(ZERO)],
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['label']
        verbose_name = 'produit'
        verbose_name_plural = 'produits'

    def __str__(self):
        return f'{self.reference} - {self.label}'

    def clean(self):
        if self.sale_price < self.purchase_price:
            raise ValidationError({
                'sale_price': 'Le prix de vente doit etre superieur ou egal au prix d achat.'
            })

    @property
    def is_low_stock(self):
        return self.stock_quantity <= self.stock_minimum

    @property
    def stock_status_label(self):
        return 'Alerte' if self.is_low_stock else 'Disponible'

    @property
    def stock_status_css(self):
        return 'danger' if self.is_low_stock else 'success'

    @property
    def inventory_value(self):
        return money(self.stock_quantity * self.purchase_price)

    def register_movement(self, movement_type, quantity, source, notes=''):
        quantity = Decimal(quantity)
        if quantity <= 0:
            raise ValidationError('La quantite du mouvement doit etre positive.')

        with transaction.atomic():
            product = Product.objects.select_for_update().get(pk=self.pk)
            if movement_type == MovementType.OUT and product.stock_quantity < quantity:
                raise ValidationError(
                    f'Stock insuffisant pour {product.label}. Disponible: {product.stock_quantity}.'
                )

            if movement_type == MovementType.OUT:
                product.stock_quantity = money(product.stock_quantity - quantity)
            else:
                product.stock_quantity = money(product.stock_quantity + quantity)

            product.save(update_fields=['stock_quantity', 'updated_at'])
            StockMovement.objects.create(
                product=product,
                movement_type=movement_type,
                quantity=quantity,
                source=source,
                notes=notes,
            )
            self.stock_quantity = product.stock_quantity
            self.updated_at = product.updated_at

    def get_absolute_url(self):
        return reverse('commerce:product_update', args=[self.pk])


class Supplier(models.Model):
    name = models.CharField('nom', max_length=160)
    phone = models.CharField('telephone', max_length=40, blank=True)
    email = models.EmailField('email', blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['name']
        verbose_name = 'fournisseur'
        verbose_name_plural = 'fournisseurs'

    def __str__(self):
        return self.name

    def get_absolute_url(self):
        return reverse('commerce:supplier_list')


class Customer(models.Model):
    name = models.CharField('nom', max_length=120)
    first_name = models.CharField('prenom', max_length=120, blank=True)
    phone = models.CharField('telephone', max_length=40, blank=True)
    email = models.EmailField('email', blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['name', 'first_name']
        verbose_name = 'client'
        verbose_name_plural = 'clients'

    def __str__(self):
        full_name = f'{self.name} {self.first_name}'.strip()
        return full_name or self.email

    def get_absolute_url(self):
        return reverse('commerce:customer_list')


class PurchaseOrder(models.Model):
    supplier = models.ForeignKey(
        Supplier,
        verbose_name='fournisseur',
        related_name='purchase_orders',
        on_delete=models.PROTECT,
    )
    order_date = models.DateField('date commande', default=timezone.localdate)
    status = models.CharField(
        'statut',
        max_length=20,
        choices=OrderStatus.choices,
        default=OrderStatus.DRAFT,
    )
    total_amount = models.DecimalField(
        'montant total',
        max_digits=12,
        decimal_places=2,
        default=ZERO,
    )
    stock_applied = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-order_date', '-id']
        verbose_name = 'commande achat'
        verbose_name_plural = 'commandes achat'

    def __str__(self):
        return f'CA-{self.pk or "nouvelle"} - {self.supplier}'

    @property
    def reference(self):
        return f'CA-{self.pk:05d}' if self.pk else 'CA-nouvelle'

    @property
    def status_css(self):
        return {
            OrderStatus.DRAFT: 'muted',
            OrderStatus.CONFIRMED: 'success',
            OrderStatus.BILLED: 'primary',
            OrderStatus.CANCELLED: 'danger',
        }.get(self.status, 'muted')

    def sync_total(self):
        total = sum((item.line_total for item in self.items.all()), ZERO)
        self.total_amount = money(total)
        self.save(update_fields=['total_amount', 'updated_at'])

    def confirm(self):
        if self.status == OrderStatus.CANCELLED:
            raise ValidationError('Une commande annulee ne peut pas etre confirmee.')
        if not self.items.exists():
            raise ValidationError('Ajoutez au moins une ligne de commande.')

        self.sync_total()
        if self.stock_applied:
            if self.status == OrderStatus.DRAFT:
                self.status = OrderStatus.CONFIRMED
                self.save(update_fields=['status', 'updated_at'])
            return

        for item in self.items.select_related('product'):
            item.product.register_movement(
                MovementType.IN,
                item.quantity,
                source=self.reference,
                notes='Entree issue d une commande fournisseur.',
            )
        self.stock_applied = True
        self.status = OrderStatus.CONFIRMED
        self.save(update_fields=['stock_applied', 'status', 'updated_at'])

    def create_invoice(self):
        with transaction.atomic():
            order = PurchaseOrder.objects.select_for_update().get(pk=self.pk)
            if not order.stock_applied:
                order.confirm()
            order.sync_total()
            invoice = SupplierInvoice.objects.filter(order=order).first()
            if invoice:
                return invoice
            invoice = SupplierInvoice.objects.create(
                order=order,
                invoice_number=generate_invoice_number('FF', SupplierInvoice),
                invoice_date=timezone.localdate(),
                total_amount=order.total_amount,
            )
            order.status = OrderStatus.BILLED
            order.save(update_fields=['status', 'updated_at'])
            return invoice

    def get_absolute_url(self):
        return reverse('commerce:purchase_order_detail', args=[self.pk])


class PurchaseOrderItem(models.Model):
    order = models.ForeignKey(
        PurchaseOrder,
        related_name='items',
        on_delete=models.CASCADE,
    )
    product = models.ForeignKey(Product, verbose_name='produit', on_delete=models.PROTECT)
    quantity = models.DecimalField(
        'quantite',
        max_digits=12,
        decimal_places=2,
        validators=[MinValueValidator(Decimal('0.01'))],
    )
    unit_price = models.DecimalField(
        'prix unitaire',
        max_digits=12,
        decimal_places=2,
        validators=[MinValueValidator(ZERO)],
    )

    class Meta:
        verbose_name = 'ligne commande achat'
        verbose_name_plural = 'lignes commande achat'
        constraints = [
            models.UniqueConstraint(fields=['order', 'product'], name='unique_purchase_product_per_order')
        ]

    def __str__(self):
        return f'{self.product} x {self.quantity}'

    @property
    def line_total(self):
        return money(self.quantity * self.unit_price)

    def save(self, *args, **kwargs):
        if self.product_id and not self.unit_price:
            self.unit_price = self.product.purchase_price
        super().save(*args, **kwargs)


class SalesOrder(models.Model):
    customer = models.ForeignKey(
        Customer,
        verbose_name='client',
        related_name='sales_orders',
        on_delete=models.PROTECT,
    )
    order_date = models.DateField('date commande', default=timezone.localdate)
    status = models.CharField(
        'statut',
        max_length=20,
        choices=OrderStatus.choices,
        default=OrderStatus.DRAFT,
    )
    total_amount = models.DecimalField(
        'montant total',
        max_digits=12,
        decimal_places=2,
        default=ZERO,
    )
    stock_applied = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-order_date', '-id']
        verbose_name = 'commande client'
        verbose_name_plural = 'commandes client'

    def __str__(self):
        return f'CC-{self.pk or "nouvelle"} - {self.customer}'

    @property
    def reference(self):
        return f'CC-{self.pk:05d}' if self.pk else 'CC-nouvelle'

    @property
    def status_css(self):
        return {
            OrderStatus.DRAFT: 'muted',
            OrderStatus.CONFIRMED: 'success',
            OrderStatus.BILLED: 'primary',
            OrderStatus.CANCELLED: 'danger',
        }.get(self.status, 'muted')

    def sync_total(self):
        total = sum((item.line_total for item in self.items.all()), ZERO)
        self.total_amount = money(total)
        self.save(update_fields=['total_amount', 'updated_at'])

    def confirm(self):
        if self.status == OrderStatus.CANCELLED:
            raise ValidationError('Une commande annulee ne peut pas etre confirmee.')
        if not self.items.exists():
            raise ValidationError('Ajoutez au moins une ligne de commande.')

        self.sync_total()
        if self.stock_applied:
            if self.status == OrderStatus.DRAFT:
                self.status = OrderStatus.CONFIRMED
                self.save(update_fields=['status', 'updated_at'])
            return

        for item in self.items.select_related('product'):
            if item.product.stock_quantity < item.quantity:
                raise ValidationError(
                    f'Stock insuffisant pour {item.product.label}. Disponible: {item.product.stock_quantity}.'
                )

        for item in self.items.select_related('product'):
            item.product.register_movement(
                MovementType.OUT,
                item.quantity,
                source=self.reference,
                notes='Sortie issue d une commande client.',
            )
        self.stock_applied = True
        self.status = OrderStatus.CONFIRMED
        self.save(update_fields=['stock_applied', 'status', 'updated_at'])

    def create_invoice(self):
        with transaction.atomic():
            order = SalesOrder.objects.select_for_update().get(pk=self.pk)
            if not order.stock_applied:
                order.confirm()
            order.sync_total()
            invoice = CustomerInvoice.objects.filter(order=order).first()
            if invoice:
                return invoice
            invoice = CustomerInvoice.objects.create(
                order=order,
                invoice_number=generate_invoice_number('FC', CustomerInvoice),
                invoice_date=timezone.localdate(),
                total_amount=order.total_amount,
            )
            order.status = OrderStatus.BILLED
            order.save(update_fields=['status', 'updated_at'])
            return invoice

    def get_absolute_url(self):
        return reverse('commerce:sales_order_detail', args=[self.pk])


class SalesOrderItem(models.Model):
    order = models.ForeignKey(
        SalesOrder,
        related_name='items',
        on_delete=models.CASCADE,
    )
    product = models.ForeignKey(Product, verbose_name='produit', on_delete=models.PROTECT)
    quantity = models.DecimalField(
        'quantite',
        max_digits=12,
        decimal_places=2,
        validators=[MinValueValidator(Decimal('0.01'))],
    )
    unit_price = models.DecimalField(
        'prix unitaire',
        max_digits=12,
        decimal_places=2,
        validators=[MinValueValidator(ZERO)],
    )

    class Meta:
        verbose_name = 'ligne commande client'
        verbose_name_plural = 'lignes commande client'
        constraints = [
            models.UniqueConstraint(fields=['order', 'product'], name='unique_sales_product_per_order')
        ]

    def __str__(self):
        return f'{self.product} x {self.quantity}'

    @property
    def line_total(self):
        return money(self.quantity * self.unit_price)

    def clean(self):
        if self.product_id and self.quantity and self.product.stock_quantity < self.quantity:
            if not self.order_id or not self.order.stock_applied:
                raise ValidationError({
                    'quantity': f'Stock disponible: {self.product.stock_quantity}.'
                })

    def save(self, *args, **kwargs):
        if self.product_id and not self.unit_price:
            self.unit_price = self.product.sale_price
        super().save(*args, **kwargs)


class SupplierInvoice(models.Model):
    order = models.OneToOneField(
        PurchaseOrder,
        verbose_name='commande achat',
        related_name='invoice',
        on_delete=models.PROTECT,
    )
    invoice_number = models.CharField('numero facture', max_length=40, unique=True)
    invoice_date = models.DateField('date facture', default=timezone.localdate)
    total_amount = models.DecimalField('montant total', max_digits=12, decimal_places=2)
    payment_status = models.CharField(
        'statut paiement',
        max_length=20,
        choices=PaymentStatus.choices,
        default=PaymentStatus.UNPAID,
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-invoice_date', '-id']
        verbose_name = 'facture fournisseur'
        verbose_name_plural = 'factures fournisseurs'

    def __str__(self):
        return self.invoice_number

    @property
    def paid_amount(self):
        return money(self.payments.aggregate(total=Sum('amount'))['total'] or ZERO)

    @property
    def balance_due(self):
        return max(money(self.total_amount - self.paid_amount), ZERO)

    @property
    def payment_status_css(self):
        return {
            PaymentStatus.UNPAID: 'danger',
            PaymentStatus.PARTIAL: 'warning',
            PaymentStatus.PAID: 'success',
            PaymentStatus.CANCELLED: 'muted',
        }.get(self.payment_status, 'muted')

    def refresh_payment_status(self):
        if self.payment_status == PaymentStatus.CANCELLED:
            return
        paid = self.paid_amount
        if paid <= ZERO:
            self.payment_status = PaymentStatus.UNPAID
        elif paid >= self.total_amount:
            self.payment_status = PaymentStatus.PAID
        else:
            self.payment_status = PaymentStatus.PARTIAL
        self.save(update_fields=['payment_status', 'updated_at'])

    def get_absolute_url(self):
        return reverse('commerce:supplier_invoice_detail', args=[self.pk])


class SupplierPayment(models.Model):
    invoice = models.ForeignKey(
        SupplierInvoice,
        verbose_name='facture fournisseur',
        related_name='payments',
        on_delete=models.CASCADE,
    )
    payment_date = models.DateField('date reglement', default=timezone.localdate)
    amount = models.DecimalField(
        'montant',
        max_digits=12,
        decimal_places=2,
        validators=[MinValueValidator(Decimal('0.01'))],
    )
    method = models.CharField(
        'mode paiement',
        max_length=20,
        choices=PaymentMethod.choices,
        default=PaymentMethod.CASH,
    )
    reference = models.CharField('reference', max_length=80, blank=True)
    notes = models.TextField('notes', blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-payment_date', '-id']
        verbose_name = 'reglement fournisseur'
        verbose_name_plural = 'reglements fournisseurs'

    def __str__(self):
        return f'{self.invoice} - {self.amount}'

    def clean(self):
        if self.invoice_id:
            already_paid = self.invoice.payments.exclude(pk=self.pk).aggregate(total=Sum('amount'))['total'] or ZERO
            if already_paid + self.amount > self.invoice.total_amount:
                raise ValidationError({'amount': 'Le reglement depasse le solde restant.'})

    def save(self, *args, **kwargs):
        self.full_clean()
        super().save(*args, **kwargs)
        self.invoice.refresh_payment_status()

    def delete(self, *args, **kwargs):
        invoice = self.invoice
        result = super().delete(*args, **kwargs)
        invoice.refresh_payment_status()
        return result


class CustomerInvoice(models.Model):
    order = models.OneToOneField(
        SalesOrder,
        verbose_name='commande client',
        related_name='invoice',
        on_delete=models.PROTECT,
    )
    invoice_number = models.CharField('numero facture', max_length=40, unique=True)
    invoice_date = models.DateField('date facture', default=timezone.localdate)
    total_amount = models.DecimalField('montant total', max_digits=12, decimal_places=2)
    payment_status = models.CharField(
        'statut paiement',
        max_length=20,
        choices=PaymentStatus.choices,
        default=PaymentStatus.UNPAID,
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-invoice_date', '-id']
        verbose_name = 'facture client'
        verbose_name_plural = 'factures clients'

    def __str__(self):
        return self.invoice_number

    @property
    def paid_amount(self):
        return money(self.payments.aggregate(total=Sum('amount'))['total'] or ZERO)

    @property
    def balance_due(self):
        return max(money(self.total_amount - self.paid_amount), ZERO)

    @property
    def payment_status_css(self):
        return {
            PaymentStatus.UNPAID: 'danger',
            PaymentStatus.PARTIAL: 'warning',
            PaymentStatus.PAID: 'success',
            PaymentStatus.CANCELLED: 'muted',
        }.get(self.payment_status, 'muted')

    def refresh_payment_status(self):
        if self.payment_status == PaymentStatus.CANCELLED:
            return
        paid = self.paid_amount
        if paid <= ZERO:
            self.payment_status = PaymentStatus.UNPAID
        elif paid >= self.total_amount:
            self.payment_status = PaymentStatus.PAID
        else:
            self.payment_status = PaymentStatus.PARTIAL
        self.save(update_fields=['payment_status', 'updated_at'])

    def get_absolute_url(self):
        return reverse('commerce:customer_invoice_detail', args=[self.pk])


class CustomerPayment(models.Model):
    invoice = models.ForeignKey(
        CustomerInvoice,
        verbose_name='facture client',
        related_name='payments',
        on_delete=models.CASCADE,
    )
    payment_date = models.DateField('date reglement', default=timezone.localdate)
    amount = models.DecimalField(
        'montant',
        max_digits=12,
        decimal_places=2,
        validators=[MinValueValidator(Decimal('0.01'))],
    )
    method = models.CharField(
        'mode paiement',
        max_length=20,
        choices=PaymentMethod.choices,
        default=PaymentMethod.CASH,
    )
    reference = models.CharField('reference', max_length=80, blank=True)
    notes = models.TextField('notes', blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-payment_date', '-id']
        verbose_name = 'reglement client'
        verbose_name_plural = 'reglements clients'

    def __str__(self):
        return f'{self.invoice} - {self.amount}'

    def clean(self):
        if self.invoice_id:
            already_paid = self.invoice.payments.exclude(pk=self.pk).aggregate(total=Sum('amount'))['total'] or ZERO
            if already_paid + self.amount > self.invoice.total_amount:
                raise ValidationError({'amount': 'Le reglement depasse le solde restant.'})

    def save(self, *args, **kwargs):
        self.full_clean()
        super().save(*args, **kwargs)
        self.invoice.refresh_payment_status()

    def delete(self, *args, **kwargs):
        invoice = self.invoice
        result = super().delete(*args, **kwargs)
        invoice.refresh_payment_status()
        return result


class StockMovement(models.Model):
    product = models.ForeignKey(
        Product,
        verbose_name='produit',
        related_name='stock_movements',
        on_delete=models.PROTECT,
    )
    movement_date = models.DateTimeField('date mouvement', default=timezone.now)
    movement_type = models.CharField(
        'type mouvement',
        max_length=20,
        choices=MovementType.choices,
    )
    quantity = models.DecimalField(
        'quantite',
        max_digits=12,
        decimal_places=2,
        validators=[MinValueValidator(Decimal('0.01'))],
    )
    source = models.CharField('source', max_length=120)
    notes = models.TextField('notes', blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-movement_date', '-id']
        verbose_name = 'mouvement stock'
        verbose_name_plural = 'mouvements stock'

    def __str__(self):
        return f'{self.get_movement_type_display()} - {self.product} ({self.quantity})'

    @property
    def movement_css(self):
        return {
            MovementType.IN: 'success',
            MovementType.OUT: 'danger',
            MovementType.ADJUSTMENT: 'warning',
        }.get(self.movement_type, 'muted')
