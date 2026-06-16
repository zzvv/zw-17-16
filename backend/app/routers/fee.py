from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from typing import List, Optional
from datetime import datetime
from decimal import Decimal
from app.core.database import get_db
from app.models.models import FeeItem, Bill, PaymentRecord, PrepayBalance, BillStatus
from app.schemas.schemas import (
    FeeItemOut, FeeItemCreate, BillOut, BillCreate,
    PaymentCreate, PaymentRecordOut, PrepayBalanceOut, PrepayCreate
)
from app.routers.auth import get_current_user, require_role

router = APIRouter()

@router.get("/items", response_model=List[FeeItemOut])
def list_fee_items(db: Session = Depends(get_db)):
    return db.query(FeeItem).filter(FeeItem.is_active == True).all()

@router.post("/items", response_model=FeeItemOut)
def create_fee_item(data: FeeItemCreate, db: Session = Depends(get_db), _: FeeItem = require_role("admin", "manager")):
    item = FeeItem(**data.dict()); db.add(item); db.commit(); db.refresh(item); return item

@router.get("/bills", response_model=List[BillOut])
def list_bills(status: Optional[str] = None, house_id: Optional[int] = None, db: Session = Depends(get_db)):
    q = db.query(Bill).order_by(Bill.created_at.desc())
    if status: q = q.filter(Bill.status == status)
    if house_id: q = q.filter(Bill.house_id == house_id)
    return q.all()

@router.get("/bills/{bill_id}", response_model=BillOut)
def get_bill(bill_id: int, db: Session = Depends(get_db)):
    bill = db.query(Bill).filter(Bill.id == bill_id).first()
    if not bill:
        raise HTTPException(status_code=404, detail="账单不存在")
    return bill

@router.post("/bills", response_model=BillOut)
def create_bill(data: BillCreate, db: Session = Depends(get_db), _: Bill = require_role("admin", "manager")):
    bill = Bill(
        bill_no=f"ZD{datetime.now().strftime('%Y%m%d%H%M%S')}",
        **data.dict()
    )
    db.add(bill); db.commit(); db.refresh(bill); return bill

@router.post("/bills/{bill_id}/pay")
def pay_bill(bill_id: int, data: PaymentCreate, db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    bill = db.query(Bill).filter(Bill.id == bill_id).first()
    if not bill:
        raise HTTPException(status_code=404, detail="账单不存在")
    if bill.status == BillStatus.PAID:
        raise HTTPException(status_code=400, detail="账单已缴清")

    total_due = float(bill.amount) + float(bill.late_fee)
    remaining = round(total_due - float(bill.paid_amount), 2)
    pay_amount = float(data.amount)
    use_prepay = float(data.use_prepay) if data.use_prepay else 0.0

    if pay_amount + use_prepay <= 0:
        raise HTTPException(status_code=400, detail="缴费金额必须大于0")

    if use_prepay > 0:
        prepay = db.query(PrepayBalance).filter(PrepayBalance.house_id == bill.house_id).first()
        if not prepay or float(prepay.balance) < use_prepay:
            raise HTTPException(status_code=400, detail="预存余额不足")

    total_input = pay_amount + use_prepay
    overpay = round(total_input - remaining, 2) if total_input > remaining else 0.0

    actual_deduct_prepay = use_prepay
    actual_pay_amount = pay_amount

    if overpay > 0:
        if use_prepay >= overpay:
            actual_deduct_prepay = round(use_prepay - overpay, 2)
        else:
            actual_deduct_prepay = use_prepay
            actual_pay_amount = round(pay_amount - overpay, 2)

    if use_prepay > 0:
        prepay = db.query(PrepayBalance).filter(PrepayBalance.house_id == bill.house_id).first()
        prepay.balance = Decimal(str(round(float(prepay.balance) - actual_deduct_prepay, 2)))

    if overpay > 0:
        prepay = db.query(PrepayBalance).filter(PrepayBalance.house_id == bill.house_id).first()
        if not prepay:
            prepay = PrepayBalance(house_id=bill.house_id, balance=Decimal("0"))
            db.add(prepay)
        prepay.balance = Decimal(str(round(float(prepay.balance) + overpay, 2)))

    effective_pay = round(actual_deduct_prepay + actual_pay_amount, 2)

    record = PaymentRecord(
        bill_id=bill.id,
        amount=Decimal(str(effective_pay)),
        payment_method=data.payment_method,
        from_prepay=Decimal(str(round(actual_deduct_prepay, 2))),
        remark=data.remark,
        operator_id=current_user.id
    )
    db.add(record)

    bill.paid_amount = Decimal(str(round(float(bill.paid_amount) + effective_pay, 2)))

    if float(bill.paid_amount) >= total_due:
        bill.status = BillStatus.PAID
        bill.paid_at = datetime.now()
    elif float(bill.paid_amount) > 0:
        bill.status = BillStatus.PARTIAL

    db.commit()

    result = {"message": "缴费成功", "paid": effective_pay}
    if overpay > 0:
        result["overpay"] = overpay
        result["message"] += f"，超缴 {overpay} 元已转入预存余额"
    return result

@router.get("/bills/{bill_id}/records", response_model=List[PaymentRecordOut])
def list_payment_records(bill_id: int, db: Session = Depends(get_db)):
    bill = db.query(Bill).filter(Bill.id == bill_id).first()
    if not bill:
        raise HTTPException(status_code=404, detail="账单不存在")
    return db.query(PaymentRecord).filter(PaymentRecord.bill_id == bill_id).order_by(PaymentRecord.paid_at).all()

@router.get("/prepay/{house_id}", response_model=PrepayBalanceOut)
def get_prepay_balance(house_id: int, db: Session = Depends(get_db)):
    prepay = db.query(PrepayBalance).filter(PrepayBalance.house_id == house_id).first()
    if not prepay:
        return {"id": 0, "house_id": house_id, "balance": Decimal("0"), "updated_at": datetime.now()}
    return prepay

@router.post("/prepay/{house_id}")
def add_prepay(house_id: int, data: PrepayCreate, db: Session = Depends(get_db), _=require_role("admin", "manager")):
    if data.amount <= 0:
        raise HTTPException(status_code=400, detail="充值金额必须大于0")
    prepay = db.query(PrepayBalance).filter(PrepayBalance.house_id == house_id).first()
    if not prepay:
        prepay = PrepayBalance(house_id=house_id, balance=Decimal("0"))
        db.add(prepay)
    prepay.balance = Decimal(str(round(float(prepay.balance) + float(data.amount), 2)))
    db.commit()
    db.refresh(prepay)
    return {
        "message": f"预存充值成功",
        "house_id": house_id,
        "amount": float(data.amount),
        "balance": float(prepay.balance)
    }
