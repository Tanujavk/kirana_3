import datetime
from django.core.validators import MinValueValidator, RegexValidator
from django.db import models, transaction
from django.db.models import F, Sum

today = datetime.date.today
D = dict(max_digits=10, decimal_places=2)
POS = [MinValueValidator(0.01)]


class Base(models.Model):
    class Meta:
        abstract = True
        app_label = 'kirana'


class Customer(Base):
    name = models.CharField(max_length=120)
    mobile = models.CharField(max_length=10, validators=[RegexValidator(r'^\d{10}$', 'Enter a 10-digit mobile number')])
    address = models.TextField(blank=True)
    email = models.EmailField(blank=True)
    registered = models.DateField(default=today)
    previous_balance = models.DecimalField(default=0, **D)
    active = models.BooleanField(default=True)

    def __str__(self):
        return f'{self.name} ({self.mobile})'

    @property
    def balance(self):
        c = self.credit_set.aggregate(t=Sum('amount'))['t'] or 0
        p = self.payment_set.aggregate(t=Sum('amount'))['t'] or 0
        return self.previous_balance + c - p


class Product(Base):
    name = models.CharField(max_length=120)
    category = models.CharField(max_length=60, blank=True, default='')
    brand = models.CharField(max_length=60, blank=True, default='')
    purchase_price = models.DecimalField(default=0, **D)
    selling_price = models.DecimalField(validators=[MinValueValidator(0)], **D)
    qty = models.DecimalField(default=0, max_digits=10, decimal_places=2, validators=[MinValueValidator(0)])
    min_qty = models.DecimalField(default=5, max_digits=10, decimal_places=2)
    expiry = models.DateField(null=True, blank=True)
    supplier = models.CharField(max_length=120, blank=True, default='')

    def __str__(self):
        return self.name


class Credit(Base):
    customer = models.ForeignKey(Customer, on_delete=models.PROTECT)
    product = models.ForeignKey(Product, null=True, blank=True, on_delete=models.PROTECT)
    qty = models.DecimalField(default=1, max_digits=10, decimal_places=2, validators=POS)
    amount = models.DecimalField(validators=POS, **D)
    date = models.DateField(default=today)
    note = models.CharField(max_length=200, blank=True, default='')

    def save(self, *a, **k):
        with transaction.atomic():
            new = self.pk is None
            super().save(*a, **k)
            if new and self.product_id:
                # guarded atomic decrement: stock can never go negative, even under concurrent sales
                n = Product.objects.filter(pk=self.product_id, qty__gte=self.qty).update(qty=F('qty') - self.qty)
                if not n:
                    raise ValueError('Not enough stock')


class Payment(Base):
    MODES = [('Cash', 'Cash'), ('UPI', 'UPI'), ('Bank Transfer', 'Bank Transfer')]
    customer = models.ForeignKey(Customer, on_delete=models.PROTECT)
    amount = models.DecimalField(validators=POS, **D)
    date = models.DateField(default=today)
    mode = models.CharField(max_length=20, choices=MODES, default='Cash')
    note = models.CharField(max_length=200, blank=True, default='')


class Reminder(Base):
    customer = models.ForeignKey(Customer, on_delete=models.CASCADE)
    channel = models.CharField(max_length=10)
    sent = models.DateTimeField(auto_now_add=True)
