from typing import Annotated
from fastapi import APIRouter, Depends, Request, Header, HTTPException
from sqlalchemy.orm import Session
from app.dependencies import get_db, get_payment_service_dep, get_current_user
from app.schema.user_schema import UserPublic
from app.services.payment_service import PaymentService
from app.schema.payment_schema import (
    PaymentOrderCreate,
    PaymentOrderResponse,
    PaymentVerificationRequest,
    PaymentVerificationResponse,
)

router = APIRouter(tags=["payments"])

user_dependency = Annotated[UserPublic, Depends(get_current_user)]
payment_service_dep = Annotated[PaymentService, Depends(get_payment_service_dep)]


@router.post("/create-order", response_model=PaymentOrderResponse)
def create_payment_order(
    payment_data: PaymentOrderCreate,
    payment_service: payment_service_dep,
    current_user: user_dependency,
):
    """Create a Razorpay order for payment"""
    return payment_service.create_payment_order(current_user.id, payment_data.order_id)


@router.post("/verify", response_model=PaymentVerificationResponse)
def verify_payment(
    verification_data: PaymentVerificationRequest,
    payment_service: payment_service_dep,
    current_user: user_dependency,
):
    """Verify Razorpay payment after client-side completion"""
    return payment_service.verify_payment(
        current_user.id,
        verification_data.razorpay_payment_id,
        verification_data.razorpay_order_id,
        verification_data.razorpay_signature,
    )


@router.post("/webhook")
async def razorpay_webhook(
    request: Request,
    payment_service: payment_service_dep,
    x_razorpay_signature: str = Header(None, alias="X-Razorpay-Signature"),
):
    """Handle Razorpay webhook events"""
    if not x_razorpay_signature:
        raise HTTPException(status_code=400, detail="Missing Razorpay signature")

    payload = await request.body()
    return payment_service.handle_webhook(payload, x_razorpay_signature)
