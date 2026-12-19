from decimal import Decimal as D
from django.contrib.auth.models import User
from django.test import TestCase
from kmodels import Credit, Customer, Payment, Product


class T(TestCase):
    def setUp(self):
        self.c = Customer.objects.create(name='A', mobile='9999999999', previous_balance=500)
        self.p = Product.objects.create(name='Rice', selling_price=60, qty=100, min_qty=10)
        User.objects.create_user('o', password='x')
        self.client.login(username='o', password='x')

    def post_credit(self, qty):
        return self.client.post('/credits/add/', {'customer': self.c.pk, 'product': self.p.pk, 'qty': qty, 'date': '2026-01-01'})

    def test_balance_formula(self):
        Credit.objects.create(customer=self.c, amount=1000)
        Payment.objects.create(customer=self.c, amount=700)
        self.assertEqual(self.c.balance, D(800))

    def test_credit_sale_reduces_stock_and_prices_it(self):
        self.post_credit('5')
        self.p.refresh_from_db()
        self.assertEqual(self.p.qty, 95)
        self.assertEqual(self.c.balance, D(800))

    def test_overselling_rejected(self):
        self.post_credit('500')
        self.p.refresh_from_db()
        self.assertEqual(self.p.qty, 100)
        self.assertEqual(Credit.objects.count(), 0)

    def test_login_required(self):
        self.client.logout()
        self.assertEqual(self.client.get('/').status_code, 302)

    def test_due_list_and_reminder_link(self):
        Credit.objects.create(customer=self.c, amount=100)
        self.assertContains(self.client.get('/dues/'), 'Pending')
        r = self.client.get(f'/remind/{self.c.pk}/whatsapp/')
        self.assertIn('wa.me/919999999999', r['Location'])
        self.assertIn('600', r['Location'])

    def test_history_protected(self):
        Credit.objects.create(customer=self.c, amount=100)
        self.client.post(f'/customers/{self.c.pk}/delete/')
        self.assertTrue(Customer.objects.filter(pk=self.c.pk).exists())

    def test_all_pages_render(self):
        for u in ['/', '/customers/', '/products/', '/credits/', '/payments/', '/credits/add/', '/payments/add/', '/dues/', '/reports/',
                  f'/statement/{self.c.pk}/', '/report/stock/', '/report/credits/', '/password/']:
            self.assertEqual(self.client.get(u).status_code, 200, u)
