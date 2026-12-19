import csv
import datetime as dt
from urllib.parse import quote

from django import forms
from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import F, Max, Q, Sum
from django.db.models.functions import TruncMonth
from django.db.models.deletion import ProtectedError
from django.http import Http404, HttpResponse, HttpResponseRedirect
from django.shortcuts import get_object_or_404, redirect, render
from kmodels import Credit, Customer, Payment, Product, Reminder


class Styled(forms.ModelForm):
    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        for f in self.fields.values():
            if isinstance(f, forms.DateField):
                f.widget = forms.DateInput(attrs={'type': 'date'}, format='%Y-%m-%d')
            f.widget.attrs['class'] = ('form-check-input' if isinstance(f.widget, forms.CheckboxInput)
                                       else 'form-select' if isinstance(f.widget, forms.Select) else 'form-control')


class CustomerForm(Styled):
    class Meta:
        model = Customer
        fields = '__all__'


class ProductForm(Styled):
    class Meta:
        model = Product
        fields = '__all__'


class PaymentForm(Styled):
    class Meta:
        model = Payment
        fields = ['customer', 'amount', 'date', 'mode', 'note']


class CreditForm(Styled):
    class Meta:
        model = Credit
        fields = ['customer', 'product', 'qty', 'amount', 'date', 'note']

    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self.fields['amount'].required = False
        self.fields['amount'].help_text = 'Leave blank to use selling price x quantity'
        self.fields['customer'].queryset = Customer.objects.filter(active=True)

    def clean(self):
        d = super().clean()
        p, q = d.get('product'), d.get('qty')
        if p and q:
            if q > p.qty:
                self.add_error('qty', f'Only {p.qty} in stock')
            if not d.get('amount'):
                d['amount'] = q * p.selling_price
        if not d.get('amount') and 'amount' not in self.errors:
            self.add_error('amount', 'Enter an amount, or pick a product')
        return d


# kind -> (model, form, title, columns, row-fn, search fields, editable)
CFG = {
    'customers': (Customer, CustomerForm, 'Customers', ['Name', 'Mobile', 'Status', 'Balance'],
                  lambda o: [o.name, o.mobile, 'Active' if o.active else 'Inactive'], ('name', 'mobile'), True),
    'products': (Product, ProductForm, 'Products', ['Name', 'Category', 'Qty', 'Price', 'Min', 'Expiry'],
                 lambda o: [o.name, o.category, o.qty, f'₹{o.selling_price}', o.min_qty, o.expiry or '-'],
                 ('name', 'category', 'brand'), True),
    'credits': (Credit, CreditForm, 'Credits', ['Date', 'Customer', 'Item', 'Qty', 'Amount'],
                lambda o: [o.date, o.customer.name, o.product or o.note, o.qty, f'₹{o.amount}'],
                ('customer__name', 'note'), False),
    'payments': (Payment, PaymentForm, 'Payments', ['Date', 'Customer', 'Mode', 'Amount'],
                 lambda o: [o.date, o.customer.name, o.mode, f'₹{o.amount}'], ('customer__name',), False),
}


def cfg(kind):
    if kind not in CFG:
        raise Http404
    return CFG[kind]


def ledger():
    """(customer, balance, last_credit_date, has_paid) for everyone, in 3 queries."""
    c = dict(Credit.objects.order_by().values_list('customer').annotate(s=Sum('amount')))
    p = dict(Payment.objects.order_by().values_list('customer').annotate(s=Sum('amount')))
    l = dict(Credit.objects.order_by().values_list('customer').annotate(m=Max('date')))
    return [(x, x.previous_balance + c.get(x.id, 0) - p.get(x.id, 0), l.get(x.id), x.id in p)
            for x in Customer.objects.all()]


@login_required
def dashboard(request):
    L = ledger()
    today = dt.date.today()

    def monthly(m):
        return {r['m'].strftime('%Y-%m'): float(r['t']) for r in
                m.objects.annotate(m=TruncMonth('date')).values('m').annotate(t=Sum('amount')).order_by('m')}
    cm, pm = monthly(Credit), monthly(Payment)
    labels = sorted(set(cm) | set(pm))[-6:]
    tx = ([(x.date, x.customer.name, 'Credit', x.amount) for x in Credit.objects.select_related('customer').order_by('-id')[:6]]
          + [(x.date, x.customer.name, 'Payment', x.amount) for x in Payment.objects.select_related('customer').order_by('-id')[:6]])
    low = Product.objects.filter(qty__lte=F('min_qty'))
    ctx = {
        'cards': [('Total customers', Customer.objects.count()),
                  ('Total credit given', f"₹{Credit.objects.aggregate(t=Sum('amount'))['t'] or 0}"),
                  ('Payments received', f"₹{Payment.objects.aggregate(t=Sum('amount'))['t'] or 0}"),
                  ('Outstanding balance', f'₹{sum(b for _, b, _, _ in L if b > 0)}'),
                  ('Products', Product.objects.count()), ('Low stock', low.count())],
        'chart': {'labels': labels, 'credit': [cm.get(k, 0) for k in labels], 'payment': [pm.get(k, 0) for k in labels]},
        'tx': sorted(tx, key=lambda r: r[0], reverse=True)[:8],
        'recent': Customer.objects.order_by('-id')[:5],
        'low': low[:8],
        'expiring': Product.objects.filter(expiry__isnull=False, expiry__lte=today + dt.timedelta(days=30))[:8],
        'pending': sorted([(c, b) for c, b, _, _ in L if b > 0], key=lambda r: -r[1])[:5],
    }
    return render(request, 'dashboard.html', ctx)


@login_required
def crud_list(request, kind):
    m, _, title, cols, cells, sf, mut = cfg(kind)
    q = request.GET.get('q', '').strip()
    qs = m.objects.all().order_by('-id')
    if q:
        qs = qs.filter(sum((Q(**{f'{f}__icontains': q}) for f in sf), Q()))
    bals = {c.pk: b for c, b, _, _ in ledger()} if kind == 'customers' else None
    rows = [(o, cells(o) + ([f'₹{bals[o.pk]}'] if bals else [])) for o in qs[:300]]
    return render(request, 'list.html', {'kind': kind, 'title': title, 'cols': cols, 'rows': rows, 'q': q, 'mutable': mut})


@login_required
def crud_form(request, kind, pk=None):
    m, form, title, *_, mut = cfg(kind)
    obj = get_object_or_404(m, pk=pk) if pk else None
    if obj and not mut:
        raise Http404  # ledger entries are immutable: correct a mistake with a new entry
    f = form(request.POST or None, instance=obj)
    if request.method == 'POST' and f.is_valid():
        try:
            f.save()
        except ValueError as e:
            f.add_error(None, str(e))
        else:
            messages.success(request, 'Saved.')
            return redirect(f'/{kind}/')
    return render(request, 'form.html', {'form': f, 'title': f"{'Edit' if obj else 'Add'} {title[:-1]}", 'back': f'/{kind}/'})


@login_required
def crud_delete(request, kind, pk):
    m, *_, mut = cfg(kind)
    if request.method != 'POST' or not mut:
        raise Http404
    try:
        get_object_or_404(m, pk=pk).delete()
        messages.success(request, 'Deleted.')
    except ProtectedError:
        messages.error(request, 'Has transaction history and cannot be deleted. Mark it inactive instead.')
    return redirect(f'/{kind}/')


@login_required
def statement(request, pk):
    c = get_object_or_404(Customer, pk=pk)
    rows = ([(x.date, 'Credit', f'{x.product or ""} {x.note}'.strip(), x.amount, 0) for x in c.credit_set.select_related('product')]
            + [(x.date, 'Payment', f'{x.mode} {x.note}'.strip(), 0, x.amount) for x in c.payment_set.all()])
    rows.sort(key=lambda r: r[0])
    bal, out = c.previous_balance, []
    for d, t, n, cr, pa in rows:
        bal += cr - pa
        out.append((d, t, n, cr, pa, bal))
    if request.GET.get('csv'):
        return as_csv(f'statement-{c.pk}', ['Date', 'Type', 'Detail', 'Credit', 'Payment', 'Balance'], out)
    return render(request, 'statement.html', {'c': c, 'rows': out, 'bal': bal,
                                               'tc': sum(r[3] for r in out), 'tp': sum(r[4] for r in out)})


@login_required
def dues(request):
    today, rows = dt.date.today(), []
    for c, b, last, paid in ledger():
        if b <= 0:
            continue
        due = (last or c.registered) + dt.timedelta(days=settings.DUE_DAYS)
        rows.append((c, b, last, due, 'Overdue' if due < today else 'Partially Paid' if paid else 'Pending'))
    rows.sort(key=lambda r: (r[4] != 'Overdue', -r[1]))
    return render(request, 'dues.html', {'rows': rows})


class Redir(HttpResponseRedirect):
    allowed_schemes = ['http', 'https', 'sms']


@login_required
def remind(request, pk, ch):
    c = get_object_or_404(Customer, pk=pk)
    if ch not in ('whatsapp', 'sms'):
        raise Http404
    Reminder.objects.create(customer=c, channel=ch)
    msg = quote(f'Hello {c.name}! Your {settings.SHOP_NAME} account has an outstanding balance of ₹{c.balance}. '
                f'Kindly make the payment at your convenience. Thank you for shopping with us!')
    n = '91' + c.mobile
    return Redir(f'https://wa.me/{n}?text={msg}' if ch == 'whatsapp' else f'sms:+{n}?body={msg}')


def as_csv(name, head, rows):
    r = HttpResponse(content_type='text/csv; charset=utf-8')
    r['Content-Disposition'] = f'attachment; filename="{name}.csv"'
    r.write('\ufeff')  # BOM so Excel reads the rupee sign correctly
    w = csv.writer(r)
    w.writerow(head)
    w.writerows(rows)
    return r


@login_required
def reports(request):
    return render(request, 'reports.html', {'today': dt.date.today()})


@login_required
def report(request, name):
    try:
        a = dt.date.fromisoformat(request.GET.get('from') or '2000-01-01')
        b = dt.date.fromisoformat(request.GET.get('to') or '2999-12-31')
    except ValueError:
        raise Http404
    if name == 'credits':
        return as_csv(name, ['Date', 'Customer', 'Item', 'Qty', 'Amount'], [(x.date, x.customer.name, x.product or x.note, x.qty, x.amount)
                      for x in Credit.objects.filter(date__range=(a, b)).select_related('customer', 'product').order_by('date')])
    if name == 'payments':
        return as_csv(name, ['Date', 'Customer', 'Mode', 'Amount'], [(x.date, x.customer.name, x.mode, x.amount)
                      for x in Payment.objects.filter(date__range=(a, b)).select_related('customer').order_by('date')])
    if name == 'outstanding':
        return as_csv(name, ['Customer', 'Mobile', 'Balance'], [(c.name, c.mobile, bl) for c, bl, _, _ in ledger() if bl > 0])
    if name in ('stock', 'lowstock'):
        qs = Product.objects.all() if name == 'stock' else Product.objects.filter(qty__lte=F('min_qty'))
        return as_csv(name, ['Product', 'Category', 'Qty', 'Min', 'Price', 'Expiry', 'Supplier'],
                      [(p.name, p.category, p.qty, p.min_qty, p.selling_price, p.expiry or '', p.supplier) for p in qs])
    raise Http404
