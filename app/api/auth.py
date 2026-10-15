import secrets
import logging
from datetime import datetime, timedelta
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from app.db import get_db
from app.models.models import User, Preference, TelegramAccount, OTPCode
from app.schemas.schemas import (
    UserRegister, UserLogin, Token, UserResponse,
    TelegramOTPRequest, TelegramOTPVerify, TelegramResetPassword, OTPResponse
)
from app.services.security import hash_password, verify_password, create_access_token, get_current_user
from app.services.telegram import send_telegram_message
from app.config import settings

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/auth", tags=["Authentication"])

@router.post("/register", response_model=Token)
def register(user_in: UserRegister, db: Session = Depends(get_db)):
    email_clean = user_in.email.strip().lower()
    existing = db.query(User).filter(User.email == email_clean).first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email is already registered."
        )

    user = User(
        email=email_clean,
        password_hash=hash_password(user_in.password)
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    # Initialize default preferences
    pref = Preference(
        user_id=user.id,
        locations=["Remote"],
        roles=["Software Engineer"],
        preferred_states=["Gujarat", "Karnataka", "Maharashtra"],
        min_score=50,
        daily_limit=10,
        cooldown_days=30,
        mode="auto"
    )
    db.add(pref)
    db.commit()

    token = create_access_token({"sub": str(user.id), "email": user.email})
    return {"access_token": token, "token_type": "bearer"}

@router.post("/login", response_model=Token)
def login(user_in: UserLogin, db: Session = Depends(get_db)):
    email_clean = user_in.email.strip().lower()
    user = db.query(User).filter(User.email == email_clean).first()
    if not user or not verify_password(user_in.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password."
        )

    token = create_access_token({"sub": str(user.id), "email": user.email})
    return {"access_token": token, "token_type": "bearer"}

@router.post("/telegram/request-otp", response_model=OTPResponse)
async def request_telegram_otp(req: TelegramOTPRequest, db: Session = Depends(get_db)):
    """
    Sends a cryptographically secure 6-digit OTP via Telegram Bot
    for either login verification or password reset.
    """
    email_clean = req.email.strip().lower()
    user = db.query(User).filter(User.email == email_clean).first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No account found associated with this email address."
        )

    account = db.query(TelegramAccount).filter(TelegramAccount.user_id == user.id).first()
    if not account or not account.chat_id or not account.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="This account does not have a linked Telegram account yet. Please sign in with password first to link Telegram under Settings."
        )

    # Invalidate previous unused codes for this purpose
    db.query(OTPCode).filter(
        OTPCode.user_id == user.id,
        OTPCode.purpose == req.purpose,
        OTPCode.is_used == False
    ).update({"is_used": True})

    # Generate 6-digit OTP code valid for 5 minutes
    code = f"{secrets.randbelow(900000) + 100000}"
    expires_at = datetime.utcnow() + timedelta(minutes=5)

    otp_record = OTPCode(
        user_id=user.id,
        code=code,
        purpose=req.purpose,
        expires_at=expires_at,
        is_used=False
    )
    db.add(otp_record)
    db.commit()

    target_hint = f"@{account.username}" if account.username else f"Chat ID ***{str(account.chat_id)[-4:]}"

    if req.purpose == "reset_password":
        msg = (
            f"🔑 <b>AutoApply AI — Password Reset OTP</b>\n\n"
            f"Hello {account.first_name or 'there'}!\n"
            f"You requested to reset your password. Here is your single-use verification code:\n\n"
            f"👉 <code>{code}</code>\n\n"
            f"⏱ <b>Valid for 5 minutes.</b>\n"
            f"🛡 If you did not request this password reset, please ignore this message. Your account remains secure."
        )
    else:
        msg = (
            f"🔐 <b>AutoApply AI — Telegram Login OTP</b>\n\n"
            f"Hello {account.first_name or 'there'}!\n"
            f"Your single-use sign-in verification code is:\n\n"
            f"👉 <code>{code}</code>\n\n"
            f"⏱ <b>Valid for 5 minutes.</b>\n"
            f"🛡 Never share this code with anyone."
        )

    sent = await send_telegram_message(account.chat_id, msg)
    if not sent:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to deliver OTP to Telegram. Please ensure you have sent /start to the Telegram Bot."
        )

    return {
        "status": "success",
        "message": f"Verification code sent to your linked Telegram account ({target_hint}).",
        "expires_in_seconds": 300,
        "telegram_target": target_hint
    }

@router.post("/telegram/login-verify", response_model=Token)
async def login_with_telegram_otp(req: TelegramOTPVerify, db: Session = Depends(get_db)):
    """
    Verifies a 6-digit Telegram OTP and generates a JWT access token for instant login.
    """
    email_clean = req.email.strip().lower()
    user = db.query(User).filter(User.email == email_clean).first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No account found associated with this email address."
        )

    otp = db.query(OTPCode).filter(
        OTPCode.user_id == user.id,
        OTPCode.purpose == "login",
        OTPCode.code == req.code.strip(),
        OTPCode.is_used == False,
        OTPCode.expires_at > datetime.utcnow()
    ).order_by(OTPCode.id.desc()).first()

    if not otp:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired verification code. Please request a new code."
        )

    otp.is_used = True
    db.commit()

    # Send brief security confirmation to Telegram
    account = db.query(TelegramAccount).filter(TelegramAccount.user_id == user.id).first()
    if account and account.chat_id and account.is_active:
        login_alert = (
            f"✅ <b>Successful Login via Telegram OTP</b>\n\n"
            f"Signed in to AutoApply AI at {datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S UTC')}."
        )
        await send_telegram_message(account.chat_id, login_alert)

    token = create_access_token({"sub": str(user.id), "email": user.email})
    return {"access_token": token, "token_type": "bearer"}

@router.post("/telegram/reset-password", response_model=Token)
async def reset_password_with_telegram_otp(req: TelegramResetPassword, db: Session = Depends(get_db)):
    """
    Verifies the Telegram reset code and sets a new password, returning a JWT token for instant access.
    """
    email_clean = req.email.strip().lower()
    user = db.query(User).filter(User.email == email_clean).first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No account found associated with this email address."
        )

    otp = db.query(OTPCode).filter(
        OTPCode.user_id == user.id,
        OTPCode.purpose == "reset_password",
        OTPCode.code == req.code.strip(),
        OTPCode.is_used == False,
        OTPCode.expires_at > datetime.utcnow()
    ).order_by(OTPCode.id.desc()).first()

    if not otp:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired reset code. Please request a new code."
        )

    if len(req.new_password) < 6:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="New password must be at least 6 characters long."
        )

    user.password_hash = hash_password(req.new_password)
    otp.is_used = True
    db.commit()

    # Dispatch confirmation to Telegram
    account = db.query(TelegramAccount).filter(TelegramAccount.user_id == user.id).first()
    if account and account.chat_id and account.is_active:
        reset_notice = (
            f"🛡 <b>Password Successfully Reset</b>\n\n"
            f"Your AutoApply AI password has been updated successfully.\n"
            f"You can now sign in with your new password or with Telegram OTP anytime."
        )
        await send_telegram_message(account.chat_id, reset_notice)

    token = create_access_token({"sub": str(user.id), "email": user.email})
    return {"access_token": token, "token_type": "bearer"}

@router.get("/me", response_model=UserResponse)
def get_me(current_user: User = Depends(get_current_user)):
    return current_user

