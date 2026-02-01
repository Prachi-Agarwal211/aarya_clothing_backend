from pydantic import BaseModel
from typing import Optional
from datetime import datetime


class PaymentOrderCreate(BaseModel):
    order_id: int


class PaymentOrderResponse(BaseModel):
    razorpay_order_id: str
    amount: float
    currency: str
    key_id: str
    order_id: int


class PaymentVerificationRequest(BaseModel):
    razorpay_payment_id: str
    razorpay_order_id: str
    razorpay_signature: str


class PaymentVerificationResponse(BaseModel):
    status: str
    payment_id: str
    order_id: int
    amount: float


class PaymentWebhookEvent(BaseModel):
    event: str
    payload: dict
