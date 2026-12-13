from decimal import Decimal
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APIClient

from .models import Category, MpesaPayment, Product, StockAction, StockBatch


class MpesaPaymentTests(TestCase):
    def setUp(self):
        self.client = APIClient(HTTP_HOST="localhost")
        self.user = get_user_model().objects.create_user(
            username="mpesa-test",
            password="test-password",
        )
        self.client.force_authenticate(self.user)

        category = Category.objects.create(name="Dairy")
        product = Product.objects.create(name="Test Milk", category=category)
        self.batch = StockBatch.objects.create(
            product=product,
            batch_number="TEST-001",
            quantity_received=10,
            quantity_remaining=10,
            cost_per_unit=Decimal("50.00"),
            selling_price=Decimal("70.00"),
            date_received="2026-12-01",
            expiry_date="2026-12-20",
        )
        StockAction.objects.create(
            batch=self.batch,
            action_type=StockAction.DISCOUNTED,
            previous_price=Decimal("80.00"),
            new_price=Decimal("70.00"),
        )

    def callback_payload(
        self,
        checkout_id,
        merchant_id,
        result_code=0,
        result_desc="Success",
        receipt="TESTRECEIPT",
        amount="70",
    ):
        callback_metadata = {}
        if result_code == 0:
            callback_metadata = {
                "CallbackMetadata": {
                    "Item": [
                        {"Name": "MpesaReceiptNumber", "Value": receipt},
                        {"Name": "Amount", "Value": amount},
                        {"Name": "TransactionDate", "Value": "20261207195946"},
                    ]
                }
            }

        return {
            "Body": {
                "stkCallback": {
                    "MerchantRequestID": merchant_id,
                    "CheckoutRequestID": checkout_id,
                    "ResultCode": result_code,
                    "ResultDesc": result_desc,
                    **callback_metadata,
                }
            }
        }

    def test_deleting_category_removes_products_and_stock_but_keeps_payment_history(self):
        payment = MpesaPayment.objects.create(
            stock_batch=self.batch,
            product=self.batch.product,
            customer_phone="254712345678",
            quantity=1,
            unit_price=Decimal("70.00"),
            total_amount=Decimal("70.00"),
        )

        response = self.client.delete(f"/api/categories/{self.batch.product.category_id}/")

        self.assertEqual(response.status_code, 204)
        self.assertFalse(Category.objects.exists())
        self.assertFalse(Product.objects.exists())
        self.assertFalse(StockBatch.objects.exists())
        self.assertFalse(StockAction.objects.exists())
        payment.refresh_from_db()
        self.assertIsNone(payment.product)
        self.assertIsNone(payment.stock_batch)
        payment_response = self.client.get(f"/api/payments/{payment.id}/")
        self.assertEqual(payment_response.status_code, 200)
        self.assertIsNone(payment_response.data["product_name"])
        self.assertIsNone(payment_response.data["batch_number"])

    def test_successful_callback_is_recorded_if_stock_was_deleted(self):
        payment = MpesaPayment.objects.create(
            stock_batch=self.batch,
            product=self.batch.product,
            customer_phone="254712345678",
            quantity=1,
            unit_price=Decimal("70.00"),
            total_amount=Decimal("70.00"),
            merchant_request_id="merchant-deleted-stock",
            checkout_request_id="checkout-deleted-stock",
        )
        self.client.delete(f"/api/categories/{self.batch.product.category_id}/")

        response = self.client.post(
            "/api/payments/callback/",
            self.callback_payload(
                "checkout-deleted-stock",
                "merchant-deleted-stock",
                receipt="RECEIPT-DELETED-STOCK",
            ),
            format="json",
        )

        payment.refresh_from_db()
        self.assertEqual(response.status_code, 200)
        self.assertEqual(payment.status, MpesaPayment.SUCCESSFUL)
        self.assertFalse(payment.stock_deducted)
        self.assertIn("could not be fulfilled", payment.result_description)

    def test_batch_can_be_edited_and_expiry_cannot_precede_received_date(self):
        response = self.client.patch(
            f"/api/batches/{self.batch.id}/",
            {
                "cost_per_unit": "55.00",
                "selling_price": "75.00",
                "expiry_date": "2026-12-25",
            },
            format="json",
        )

        self.assertEqual(response.status_code, 200)
        self.batch.refresh_from_db()
        self.assertEqual(self.batch.cost_per_unit, Decimal("55.00"))
        self.assertEqual(self.batch.selling_price, Decimal("75.00"))
        self.assertEqual(str(self.batch.expiry_date), "2026-12-25")

        invalid_response = self.client.patch(
            f"/api/batches/{self.batch.id}/",
            {"expiry_date": "2026-11-30"},
            format="json",
        )
        self.assertEqual(invalid_response.status_code, 400)

    @patch("inventory.views.initiate_stk_push")
    def test_initiate_creates_pending_payment_and_returns_ids(self, initiate):
        initiate.return_value = {
            "ResponseCode": "0",
            "ResponseDescription": "Success",
            "CustomerMessage": "Prompt sent",
            "MerchantRequestID": "merchant-1",
            "CheckoutRequestID": "checkout-1",
        }

        response = self.client.post(
            "/api/payments/initiate/",
            {
                "stock_batch_id": self.batch.id,
                "quantity": 3,
                "customer_phone": "0712345678",
            },
            format="json",
        )

        self.assertEqual(response.status_code, 201)
        payment = MpesaPayment.objects.get()
        self.assertEqual(payment.status, MpesaPayment.PENDING)
        self.assertEqual(payment.quantity, 3)
        self.assertEqual(payment.total_amount, Decimal("210.00"))
        self.assertEqual(payment.customer_phone, "254712345678")
        self.assertEqual(payment.stock_deducted, False)

    def test_initiate_rejects_insufficient_stock(self):
        response = self.client.post(
            "/api/payments/initiate/",
            {
                "stock_batch_id": self.batch.id,
                "quantity": 11,
                "customer_phone": "0712345678",
            },
            format="json",
        )

        self.assertEqual(response.status_code, 400)
        self.assertFalse(MpesaPayment.objects.exists())

    def test_initiate_rejects_invalid_phone(self):
        response = self.client.post(
            "/api/payments/initiate/",
            {
                "stock_batch_id": self.batch.id,
                "quantity": 1,
                "customer_phone": "123",
            },
            format="json",
        )

        self.assertEqual(response.status_code, 400)
        self.assertFalse(MpesaPayment.objects.exists())

    @patch("inventory.views.initiate_stk_push")
    def test_repeated_initiation_creates_separate_pending_records(self, initiate):
        initiate.return_value = {
            "ResponseCode": "0",
            "ResponseDescription": "Success",
            "CustomerMessage": "Prompt sent",
            "MerchantRequestID": "repeat-merchant",
            "CheckoutRequestID": "repeat-checkout",
        }
        payload = {
            "stock_batch_id": self.batch.id,
            "quantity": 1,
            "customer_phone": "0712345678",
        }

        first = self.client.post("/api/payments/initiate/", payload, format="json")
        initiate.return_value["MerchantRequestID"] = "repeat-merchant-2"
        initiate.return_value["CheckoutRequestID"] = "repeat-checkout-2"
        second = self.client.post("/api/payments/initiate/", payload, format="json")

        self.assertEqual(first.status_code, 201)
        self.assertEqual(second.status_code, 201)
        self.assertEqual(MpesaPayment.objects.count(), 2)

    def test_successful_callback_deducts_stock_once_and_records_sale(self):
        payment = MpesaPayment.objects.create(
            stock_batch=self.batch,
            product=self.batch.product,
            customer_phone="254712345678",
            quantity=2,
            unit_price=Decimal("70.00"),
            total_amount=Decimal("140.00"),
            merchant_request_id="merchant-success",
            checkout_request_id="checkout-success",
        )
        payload = self.callback_payload(
            "checkout-success",
            "merchant-success",
            receipt="RECEIPT-SUCCESS",
            amount="140",
        )

        first = self.client.post("/api/payments/callback/", payload, format="json")
        second = self.client.post("/api/payments/callback/", payload, format="json")

        payment.refresh_from_db()
        self.batch.refresh_from_db()
        self.assertEqual(first.status_code, 200)
        self.assertEqual(second.status_code, 200)
        self.assertEqual(payment.status, MpesaPayment.SUCCESSFUL)
        self.assertTrue(payment.stock_deducted)
        self.assertEqual(payment.mpesa_receipt_number, "RECEIPT-SUCCESS")
        self.assertEqual(self.batch.quantity_remaining, 8)
        self.assertEqual(
            StockAction.objects.filter(
                batch=self.batch,
                action_type=StockAction.SOLD,
                quantity=2,
            ).count(),
            1,
        )

    def test_cancelled_callback_marks_failed_without_deducting_stock(self):
        payment = MpesaPayment.objects.create(
            stock_batch=self.batch,
            product=self.batch.product,
            customer_phone="254712345678",
            quantity=2,
            unit_price=Decimal("70.00"),
            total_amount=Decimal("140.00"),
            merchant_request_id="merchant-cancelled",
            checkout_request_id="checkout-cancelled",
        )
        payload = self.callback_payload(
            "checkout-cancelled",
            "merchant-cancelled",
            result_code=1032,
            result_desc="Request cancelled",
        )

        response = self.client.post("/api/payments/callback/", payload, format="json")

        payment.refresh_from_db()
        self.batch.refresh_from_db()
        self.assertEqual(response.status_code, 200)
        self.assertEqual(payment.status, MpesaPayment.FAILED)
        self.assertFalse(payment.stock_deducted)
        self.assertEqual(self.batch.quantity_remaining, 10)

    def test_callback_amount_mismatch_is_rejected(self):
        payment = MpesaPayment.objects.create(
            stock_batch=self.batch,
            product=self.batch.product,
            customer_phone="254712345678",
            quantity=1,
            unit_price=Decimal("70.00"),
            total_amount=Decimal("70.00"),
            merchant_request_id="merchant-mismatch",
            checkout_request_id="checkout-mismatch",
        )
        payload = self.callback_payload(
            "checkout-mismatch",
            "merchant-mismatch",
            receipt="RECEIPT-MISMATCH",
            amount="1",
        )

        response = self.client.post("/api/payments/callback/", payload, format="json")

        payment.refresh_from_db()
        self.batch.refresh_from_db()
        self.assertEqual(response.status_code, 200)
        self.assertEqual(payment.status, MpesaPayment.FAILED)
        self.assertFalse(payment.stock_deducted)
        self.assertEqual(self.batch.quantity_remaining, 10)

    def test_status_endpoint_never_infers_success_from_frontend(self):
        payment = MpesaPayment.objects.create(
            stock_batch=self.batch,
            product=self.batch.product,
            customer_phone="254712345678",
            quantity=1,
            unit_price=Decimal("70.00"),
            total_amount=Decimal("70.00"),
        )

        response = self.client.get(
            f"/api/payments/{payment.id}/",
            {"status": "SUCCESSFUL"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["status"], "PENDING")
