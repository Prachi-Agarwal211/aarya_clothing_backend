import razorpay
import hmac
import hashlib
import json
from fastapi import HTTPException, status
from app.core.config import settings
from app.core.logger import logger
from app.crud.payment import PaymentCrud
from app.crud.order import OrderCrud
from app.models.order import Order


# Initialize Razorpay client
razorpay_client = razorpay.Client(auth=(settings.RAZORPAY_KEY_ID, settings.RAZORPAY_KEY_SECRET))


class PaymentService:
    def __init__(self, db):
        self.db = db
        self.payment_crud = PaymentCrud(db)
        self.order_crud = OrderCrud(db)

    def create_payment_order(self, user_id: int, order_id: int):
        """Create a Razorpay order for the given order"""
        # get order
        order = self.order_crud.get_order_by_id(user_id, order_id)
        if not order:
            raise HTTPException(status_code=404, detail="Order not found")

        if order.payment_status == "success":
            raise HTTPException(status_code=400, detail="Order already paid")

        # Create Razorpay Order
        try:
            razorpay_order_data = {
                "amount": int(order.total_amount * 100),  # Amount in paise (INR)
                "currency": "INR",
                "receipt": f"order_{order.id}",
                "notes": {
                    "order_id": order.id,
                    "user_id": user_id,
                    "order_number": order.order_number
                }
            }
            razorpay_order = razorpay_client.order.create(data=razorpay_order_data)
        except razorpay.errors.BadRequestError as e:
            raise HTTPException(status_code=400, detail=str(e))
        except Exception as e:
            logger.error(f"Razorpay order creation failed: {e}")
            raise HTTPException(status_code=500, detail="Payment initialization failed")

        # Create local Payment record with razorpay_order_id
        self.payment_crud.create_payment(
            order_id=order.id,
            amount=order.total_amount,
            transaction_id=razorpay_order["id"],
            payment_method="razorpay",
        )

        return {
            "razorpay_order_id": razorpay_order["id"],
            "amount": order.total_amount,
            "currency": "INR",
            "key_id": settings.RAZORPAY_KEY_ID,
            "order_id": order.id,
        }

    def verify_payment(self, user_id: int, razorpay_payment_id: str, razorpay_order_id: str, razorpay_signature: str):
        """Verify Razorpay payment signature"""
        # Verify signature
        message = f"{razorpay_order_id}|{razorpay_payment_id}"
        generated_signature = hmac.new(
            settings.RAZORPAY_KEY_SECRET.encode(),
            message.encode(),
            hashlib.sha256
        ).hexdigest()

        if generated_signature != razorpay_signature:
            raise HTTPException(status_code=400, detail="Invalid payment signature")

        # Fetch payment details from Razorpay
        try:
            payment_details = razorpay_client.payment.fetch(razorpay_payment_id)
        except razorpay.errors.BadRequestError as e:
            raise HTTPException(status_code=400, detail=str(e))

        # Update payment status
        payment = self.payment_crud.get_payment_by_transaction_id(razorpay_order_id)
        if not payment:
            raise HTTPException(status_code=404, detail="Payment record not found")

        if payment_details["status"] == "captured":
            self.payment_crud.update_payment_status(payment, "completed")

            # Update Order Status
            order = self.db.get(Order, payment.order_id)
            if order:
                order.payment_status = "success"
                order.status = "paid"
                self.db.commit()

            return {
                "status": "success",
                "payment_id": razorpay_payment_id,
                "order_id": payment.order_id,
                "amount": payment_details["amount"] / 100,
            }
        else:
            self.payment_crud.update_payment_status(payment, "failed")
            raise HTTPException(status_code=400, detail="Payment not captured")

    def handle_webhook(self, payload: bytes, signature: str):
        """Handle Razorpay webhook events"""
        # Verify webhook signature
        if settings.RAZORPAY_WEBHOOK_SECRET:
            generated_signature = hmac.new(
                settings.RAZORPAY_WEBHOOK_SECRET.encode(),
                payload,
                hashlib.sha256
            ).hexdigest()

            if not hmac.compare_digest(generated_signature, signature):
                raise HTTPException(status_code=400, detail="Invalid webhook signature")

        try:
            event = json.loads(payload)
        except json.JSONDecodeError:
            raise HTTPException(status_code=400, detail="Invalid JSON payload")

        event_type = event.get("event")
        payload_data = event.get("payload", {}).get("payment", {}).get("entity", {})

        if event_type == "payment.captured":
            self._handle_successful_payment(payload_data)
        elif event_type == "payment.failed":
            self._handle_failed_payment(payload_data)

        return {"status": "success"}

    def _handle_successful_payment(self, payment_data):
        """Handle successful payment webhook"""
        razorpay_order_id = payment_data.get("order_id")
        if not razorpay_order_id:
            return

        payment = self.payment_crud.get_payment_by_transaction_id(razorpay_order_id)
        if payment and payment.status != "completed":
            self.payment_crud.update_payment_status(payment, "completed")

            # Update Order Status
            order = self.db.get(Order, payment.order_id)
            if order:
                order.payment_status = "success"
                order.status = "paid"
                self.db.commit()
                logger.info(f"Order {order.id} marked as paid via webhook")

    def _handle_failed_payment(self, payment_data):
        """Handle failed payment webhook"""
        razorpay_order_id = payment_data.get("order_id")
        if not razorpay_order_id:
            return

        payment = self.payment_crud.get_payment_by_transaction_id(razorpay_order_id)
        if payment:
            self.payment_crud.update_payment_status(payment, "failed")

            # Update Order Status
            order = self.db.get(Order, payment.order_id)
            if order:
                order.payment_status = "failed"
                self.db.commit()
                logger.info(f"Order {order.id} marked as failed via webhook")
