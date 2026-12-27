from fastapi import FastAPI, Request
from fastapi.templating import Jinja2Templates
from fastapi.staticfiles import StaticFiles
from fastapi.responses import HTMLResponse
from app.routers.optional_charge import router as optional_charge_router
from app.database import Base, engine
from fastapi.openapi.docs import get_swagger_ui_html
from app.models import (
    Student,
    FeeHead,
    AcademicPeriod,
    StudentCharge,
    Invoice,
    InvoiceItem,
    Payment,
    PaymentAllocation,
    User,
    Hostel,
    HostelRoom,
    StudentHostelAllocation,
    Teacher
)
from app.routers.report_analytics import router as report_analytics_router
from app.routers.student import router as student_router
from app.routers.fee_head import router as fee_head_router
from app.routers.academic_period import router as academic_period_router
from app.routers.student_charge import router as student_charge_router
from app.routers.invoice import router as invoice_router
from app.routers.payment import router as payment_router
from app.routers.outstanding import router as outstanding_router
from app.routers.reports import router as reports_router
from app.routers.auth import router as auth_router
from app.routers.receipt import router as receipt_router
from app.routers.hostel import router as hostel_router
from app.routers.parent import router as parent_router
from app.routers.portal_accounts import router as portal_accounts_router
from app.routers.teacher_portal import router as teacher_portal_router
from app.routers.students_portal import router as student_portal_router
from app.routers.reconciliation import router as reconciliation_router
from app.routers.invoice_sync import router as invoice_sync_router

Base.metadata.create_all(bind=engine)


app = FastAPI(
    title="FMS - Fees Management System",
    description="School Fees Management System",
    version="1.0.0",
    docs_url=None
)
@app.get("/docs", include_in_schema=False)
def custom_swagger_docs():
    response = get_swagger_ui_html(
        openapi_url=app.openapi_url,
        title=f"{app.title} - API Documentation"
    )

    html = response.body.decode("utf-8")

    html = html.replace(
        "</head>",
        """
        <style>
            .authorization__btn {
                visibility: hidden !important;
            }
        </style>
        </head>
        """
    )

    return HTMLResponse(content=html)


templates = Jinja2Templates(directory="app/templates")

app.mount(
    "/static",
    StaticFiles(directory="app/static"),
    name="static"
)


app.include_router(student_router)
app.include_router(fee_head_router)
app.include_router(academic_period_router)
app.include_router(student_charge_router)
app.include_router(invoice_router)
app.include_router(payment_router)
app.include_router(outstanding_router)
app.include_router(reports_router)
app.include_router(auth_router)
app.include_router(receipt_router)
app.include_router(hostel_router)
app.include_router(parent_router)
app.include_router(portal_accounts_router)
app.include_router(teacher_portal_router)
app.include_router(student_portal_router)
app.include_router(optional_charge_router)
app.include_router(report_analytics_router)
app.include_router(reconciliation_router)
app.include_router(invoice_sync_router)


@app.get("/", response_class=HTMLResponse)
def login_page(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="login.html",
        context={}
    )


@app.get("/dashboard", response_class=HTMLResponse)
def dashboard_page(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="dashboard.html",
        context={}
    )


@app.get("/parent/dashboard", response_class=HTMLResponse)
def parent_dashboard_page(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="parent_dashboard.html",
        context={}
    )


@app.get("/student/dashboard", response_class=HTMLResponse)
def student_dashboard_page(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="student_dashboard.html",
        context={}
    )


@app.get("/alumni/dashboard", response_class=HTMLResponse)
def alumni_dashboard_page(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="alumni_dashboard.html",
        context={}
    )


@app.get("/teacher/dashboard", response_class=HTMLResponse)
def teacher_dashboard_page(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="teacher_dashboard.html",
        context={}
    )

@app.get("/academic-periods/manage", response_class=HTMLResponse)
def academic_period_management_page(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="academic_period_management.html",
        context={}
    )

@app.get("/admin/accounts", response_class=HTMLResponse)
def account_management_page(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="account_management.html",
        context={}
    )


@app.get("/students/manage", response_class=HTMLResponse)
def student_management_page(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="student_management.html",
        context={}
    )


@app.get("/health")
def health_check():
    return {
        "status": "healthy",
        "database": "SQLite"
    }

@app.get("/fee-heads/manage", response_class=HTMLResponse)
def fee_head_management_page(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="fee_head_management.html",
        context={}
    )

@app.get("/billing/quarterly", response_class=HTMLResponse)
def quarterly_billing_page(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="quarterly_billing.html",
        context={}
    )


@app.get("/optional-charges/manage", response_class=HTMLResponse)
def optional_charge_management_page(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="optional_charge_management.html",
        context={}
    )

@app.get("/outstanding/manage")
def outstanding_management_page(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="outstanding_management.html",
        context={}
    )

@app.get("/reports/analytics")
def reports_analytics_page(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="reports_analytics.html",
        context={}
    )

@app.get("/receipts/manage")
def receipt_management_page(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="receipt_management.html",
        context={}
    )

@app.get("/reconciliation/manage")
def reconciliation_page(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="reconciliation.html",
        context={}
    )

@app.get("/hostels/fees/manage")
def hostel_fee_page(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="hostel_fee_generation.html",
        context={}
    )