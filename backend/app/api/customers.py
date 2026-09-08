from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form, Query
from sqlalchemy.orm import Session
from typing import List, Optional
import os
import shutil
from datetime import datetime

from ..models.database import get_db
from ..models.cheque import Customer, AuditLog, SpecimenSignature
from ..models.schemas import Customer as CustomerSchema

router = APIRouter(prefix="/api/customers", tags=["customers"])

SIGNATURE_DIR = "uploads/signatures"

def ensure_signature_dir():
    os.makedirs(SIGNATURE_DIR, exist_ok=True)

@router.get("", response_model=List[CustomerSchema])
def get_customers(
    search: Optional[str] = Query(None, description="Search by account number or customer name"),
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db)
):
    """List all customers with optional search filtering"""
    query = db.query(Customer)
    if search:
        search_pattern = f"%{search.strip()}%"
        query = query.filter(
            (Customer.account_number.ilike(search_pattern)) | 
            (Customer.name.ilike(search_pattern))
        )
    return query.order_by(Customer.created_at.desc()).offset(skip).limit(limit).all()

@router.get("/{customer_id}", response_model=CustomerSchema)
def get_customer(customer_id: int, db: Session = Depends(get_db)):
    """Fetch single customer by ID"""
    customer = db.query(Customer).filter(Customer.id == customer_id).first()
    if not customer:
        raise HTTPException(status_code=404, detail="Customer not found")
    return customer

@router.get("/account/{account_number}", response_model=CustomerSchema)
def get_customer_by_account(account_number: str, db: Session = Depends(get_db)):
    """Fetch single customer by Account Number"""
    customer = db.query(Customer).filter(Customer.account_number == account_number.strip()).first()
    if not customer:
        raise HTTPException(status_code=404, detail="Customer with this account number not found")
    return customer

@router.post("", response_model=CustomerSchema)
async def create_customer(
    account_number: str = Form(...),
    name: str = Form(...),
    chequebook_issued: bool = Form(False),
    signature: Optional[UploadFile] = File(None),
    db: Session = Depends(get_db)
):
    """Register a new customer with specimen signature upload"""
    account_no = account_number.strip()
    cust_name = name.strip()

    # Check for existing account
    existing = db.query(Customer).filter(Customer.account_number == account_no).first()
    if existing:
        raise HTTPException(status_code=400, detail=f"Customer with account number '{account_no}' already exists")

    sig_file_path = None
    if signature and signature.filename:
        ensure_signature_dir()
        file_ext = os.path.splitext(signature.filename)[1] or ".png"
        saved_filename = f"sig_{account_no}_{int(datetime.utcnow().timestamp())}{file_ext}"
        sig_file_path = os.path.join(SIGNATURE_DIR, saved_filename).replace("\\", "/")

        with open(sig_file_path, "wb") as buffer:
            shutil.copyfileobj(signature.file, buffer)

    customer = Customer(
        account_number=account_no,
        name=cust_name,
        chequebook_issued=chequebook_issued,
        signature_path=sig_file_path
    )
    db.add(customer)

    # Sync with SpecimenSignature table for seamless fraud pipeline verification
    if sig_file_path:
        specimen = db.query(SpecimenSignature).filter(SpecimenSignature.account_number == account_no).first()
        if specimen:
            specimen.specimen_file_path = sig_file_path
            specimen.account_holder_name = cust_name
        else:
            db.add(SpecimenSignature(
                account_number=account_no,
                account_holder_name=cust_name,
                specimen_file_path=sig_file_path
            ))

    # Log to audit trail
    audit_entry = AuditLog(
        action="customer_created",
        details=f"Registered customer '{cust_name}' (A/C: {account_no}) | Chequebook: {'Issued' if chequebook_issued else 'Not Issued'}"
    )
    db.add(audit_entry)
    db.commit()
    db.refresh(customer)
    return customer

@router.put("/{customer_id}", response_model=CustomerSchema)
async def update_customer(
    customer_id: int,
    name: Optional[str] = Form(None),
    chequebook_issued: Optional[bool] = Form(None),
    signature: Optional[UploadFile] = File(None),
    db: Session = Depends(get_db)
):
    """Update customer details, chequebook status, or update specimen signature"""
    customer = db.query(Customer).filter(Customer.id == customer_id).first()
    if not customer:
        raise HTTPException(status_code=404, detail="Customer not found")

    if name is not None:
        customer.name = name.strip()

    if chequebook_issued is not None:
        customer.chequebook_issued = chequebook_issued

    if signature and signature.filename:
        ensure_signature_dir()
        file_ext = os.path.splitext(signature.filename)[1] or ".png"
        saved_filename = f"sig_{customer.account_number}_{int(datetime.utcnow().timestamp())}{file_ext}"
        sig_file_path = os.path.join(SIGNATURE_DIR, saved_filename).replace("\\", "/")

        with open(sig_file_path, "wb") as buffer:
            shutil.copyfileobj(signature.file, buffer)

        customer.signature_path = sig_file_path

        # Also update SpecimenSignature table
        specimen = db.query(SpecimenSignature).filter(SpecimenSignature.account_number == customer.account_number).first()
        if specimen:
            specimen.specimen_file_path = sig_file_path
            specimen.account_holder_name = customer.name
        else:
            db.add(SpecimenSignature(
                account_number=customer.account_number,
                account_holder_name=customer.name,
                specimen_file_path=sig_file_path
            ))

    audit_entry = AuditLog(
        action="customer_updated",
        details=f"Updated customer '{customer.name}' (A/C: {customer.account_number}) | Chequebook: {'Issued' if customer.chequebook_issued else 'Not Issued'}"
    )
    db.add(audit_entry)
    db.commit()
    db.refresh(customer)
    return customer

@router.delete("/{customer_id}")
def delete_customer(customer_id: int, db: Session = Depends(get_db)):
    """Delete a customer record and its specimen entry"""
    customer = db.query(Customer).filter(Customer.id == customer_id).first()
    if not customer:
        raise HTTPException(status_code=404, detail="Customer not found")

    acct = customer.account_number
    c_name = customer.name

    # Remove specimen record if exists
    db.query(SpecimenSignature).filter(SpecimenSignature.account_number == acct).delete()

    db.delete(customer)

    audit_entry = AuditLog(
        action="customer_deleted",
        details=f"Deleted customer '{c_name}' (A/C: {acct})"
    )
    db.add(audit_entry)
    db.commit()

    return {"message": f"Customer '{c_name}' with account {acct} deleted successfully"}
