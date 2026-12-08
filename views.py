from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.db.models import Q
from django.http import HttpResponseForbidden
from django.shortcuts import get_object_or_404, redirect, render
from accounts.models import User, Department
from .models import Chemical, InventoryRecord, StockTransaction, StorageLocation
from .forms import ChemicalForm, InventoryForm, TransactionForm, StorageLocationForm

def approved(user):
    return user.is_active and user.approval_status == User.Approval.APPROVED

def scoped_records(user, include_archived=False):
    qs = InventoryRecord.objects.all().select_related("chemical", "department", "department__institution", "storage_location")
    if not include_archived:
        qs = qs.filter(is_active=True)
    if user.role == User.Role.WEBSITE_ADMIN:
        return qs
    if user.role in (User.Role.ADMIN, User.Role.HEAD):
        return qs.filter(department__institution_id=user.institution_id)
    return qs.filter(department_id=user.department_id)

def can_manage(user, department):
    if user.role == User.Role.WEBSITE_ADMIN:
        return True
    if user.role == User.Role.ADMIN:
        return department.institution_id == user.institution_id
    if user.role == User.Role.STAFF:
        return department.id == user.department_id
    return False

def available_departments(user):
    if user.role == User.Role.WEBSITE_ADMIN:
        return Department.objects.filter(institution__status="approved").select_related("institution")
    return Department.objects.filter(institution_id=user.institution_id)

@login_required
def inventory_list(request):
    if not approved(request.user):
        return redirect("dashboard")
    query = request.GET.get("q", "").strip()
    records = scoped_records(request.user)
    if query:
        records = records.filter(Q(chemical__name__icontains=query) | Q(chemical__cas_number__icontains=query) | Q(department__name__icontains=query))
    return render(request, "inventory/list.html", {"records": records, "query": query, "can_add": request.user.role in (User.Role.WEBSITE_ADMIN, User.Role.ADMIN, User.Role.STAFF), "can_manage": request.user.role in (User.Role.WEBSITE_ADMIN, User.Role.ADMIN, User.Role.STAFF)})

@login_required
def chemical_catalogue(request):
    if not approved(request.user):
        return HttpResponseForbidden()
    query = request.GET.get("q", "").strip()
    chemicals = Chemical.objects.all().order_by("name")
    if query:
        chemicals = chemicals.filter(Q(name__icontains=query) | Q(cas_number__icontains=query) | Q(formula__icontains=query))
    can_edit = request.user.role in (User.Role.WEBSITE_ADMIN, User.Role.ADMIN, User.Role.STAFF)
    return render(request, "inventory/chemicals.html", {"chemicals": chemicals, "query": query, "can_edit": can_edit})

@login_required
def edit_chemical(request, pk):
    if not approved(request.user) or request.user.role not in (User.Role.WEBSITE_ADMIN, User.Role.ADMIN, User.Role.STAFF):
        return HttpResponseForbidden()
    chemical = get_object_or_404(Chemical, pk=pk)
    form = ChemicalForm(request.POST or None, instance=chemical)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Chemical information updated.")
        return redirect("chemical_catalogue")
    return render(request, "inventory/form.html", {"form": form, "title": "Edit chemical information"})

@login_required
def add_chemical(request):
    if not approved(request.user) or request.user.role not in (User.Role.WEBSITE_ADMIN, User.Role.ADMIN, User.Role.STAFF):
        return HttpResponseForbidden()
    form = ChemicalForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Chemical added to the shared chemical catalogue.")
        return redirect("inventory_list")
    return render(request, "inventory/form.html", {"form": form, "title": "Add chemical to catalogue"})

@login_required
def add_record(request):
    user = request.user
    if not approved(user) or user.role not in (User.Role.WEBSITE_ADMIN, User.Role.ADMIN, User.Role.STAFF):
        return HttpResponseForbidden()
    dept_id = request.GET.get("department") or request.POST.get("department")
    if user.role == User.Role.STAFF:
        department = get_object_or_404(Department, pk=user.department_id)
    else:
        department = available_departments(user).filter(pk=dept_id).first() if dept_id else None
    if not department:
        return render(request, "inventory/select_department.html", {"departments": available_departments(user)})
    form = InventoryForm(request.POST or None, department=department)
    if request.method == "POST" and form.is_valid():
        record = form.save(commit=False)
        record.department = department
        record.save()
        StockTransaction.objects.create(record=record, transaction_type="add", quantity=record.quantity, previous_quantity=0, new_quantity=record.quantity, performed_by=user, note="Opening stock")
        messages.success(request, "Inventory record created.")
        return redirect("inventory_list")
    return render(request, "inventory/form.html", {"form": form, "title": f"Add inventory — {department.name}", "department": department})

@login_required
def edit_record(request, pk):
    record = get_object_or_404(scoped_records(request.user), pk=pk)
    if not can_manage(request.user, record.department):
        return HttpResponseForbidden()
    original_quantity = record.quantity
    form = InventoryForm(request.POST or None, instance=record, department=record.department)
    if request.method == "POST" and form.is_valid():
        updated = form.save(commit=False)
        if updated.quantity != original_quantity:
            messages.error(request, "Use the Stock action to change quantity so the transaction ledger remains accurate.")
            return redirect("edit_record", pk=pk)
        updated.department = record.department
        updated.save()
        messages.success(request, "Inventory details updated.")
        return redirect("inventory_list")
    return render(request, "inventory/form.html", {"form": form, "title": "Edit inventory details", "department": record.department})

@login_required
def remove_record(request, pk):
    record = get_object_or_404(scoped_records(request.user), pk=pk)
    if request.method != "POST" or not can_manage(request.user, record.department):
        return HttpResponseForbidden()
    record.is_active = False
    record.save(update_fields=["is_active", "updated_at"])
    messages.success(request, "Inventory record archived. Its transaction history has been preserved.")
    return redirect("inventory_list")

@login_required
def transact(request, pk):
    record = get_object_or_404(scoped_records(request.user), pk=pk)
    if not approved(request.user) or not can_manage(request.user, record.department):
        return HttpResponseForbidden()
    form = TransactionForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        data = form.cleaned_data
        with transaction.atomic():
            record = InventoryRecord.objects.select_for_update().get(pk=record.pk)
            previous = record.quantity
            amount = data["quantity"]
            if data["transaction_type"] == "add":
                new = previous + amount
            elif data["transaction_type"] == "remove":
                new = previous - amount
            else:
                new = amount
            if new < 0:
                form.add_error("quantity", "Insufficient stock for this removal.")
            else:
                record.quantity = new
                record.save(update_fields=["quantity", "updated_at"])
                StockTransaction.objects.create(record=record, transaction_type=data["transaction_type"], quantity=amount, previous_quantity=previous, new_quantity=new, performed_by=request.user, note=data["note"])
                messages.success(request, "Stock transaction recorded.")
                return redirect("inventory_list")
    return render(request, "inventory/transaction.html", {"form": form, "record": record})

@login_required
def history(request, pk):
    if not approved(request.user):
        return HttpResponseForbidden()
    record = get_object_or_404(scoped_records(request.user, include_archived=True), pk=pk)
    transactions = record.transactions.select_related("performed_by").order_by("-created_at")
    return render(request, "inventory/history.html", {"record": record, "transactions": transactions})

@login_required
def transaction_history(request):
    user = request.user
    if not approved(user):
        return HttpResponseForbidden()
    transactions = StockTransaction.objects.select_related("record", "record__chemical", "record__department", "performed_by").order_by("-created_at")
    if user.role == User.Role.WEBSITE_ADMIN:
        pass
    elif user.role in (User.Role.ADMIN, User.Role.HEAD):
        transactions = transactions.filter(record__department__institution_id=user.institution_id)
    else:
        transactions = transactions.filter(record__department_id=user.department_id)
    return render(request, "inventory/transactions.html", {"transactions": transactions[:300]})

@login_required
def storage_locations(request):
    user = request.user
    if not approved(user):
        return HttpResponseForbidden()
    locations = StorageLocation.objects.select_related("department", "institution")
    if user.role != User.Role.WEBSITE_ADMIN:
        locations = locations.filter(institution_id=user.institution_id)
    if user.role in (User.Role.STAFF, User.Role.STUDENT):
        locations = locations.filter(department_id=user.department_id)
    return render(request, "inventory/storage_locations.html", {"locations": locations, "can_manage": user.role in (User.Role.WEBSITE_ADMIN, User.Role.ADMIN, User.Role.STAFF)})

@login_required
def add_storage_location(request):
    user = request.user
    if not approved(user) or user.role not in (User.Role.WEBSITE_ADMIN, User.Role.ADMIN, User.Role.STAFF):
        return HttpResponseForbidden()
    departments = available_departments(user)
    department = departments.filter(pk=request.GET.get("department") or request.POST.get("department")).first()
    if user.role == User.Role.STAFF:
        department = departments.filter(pk=user.department_id).first()
    if not department:
        return render(request, "inventory/select_department.html", {"departments": departments, "next_url": "add_storage_location"})
    form = StorageLocationForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        location = form.save(commit=False)
        location.department = department
        location.institution = department.institution
        location.save()
        messages.success(request, "Storage location created.")
        return redirect("storage_locations")
    return render(request, "inventory/form.html", {"form": form, "title": f"Add storage location — {department.name}", "department": department})
