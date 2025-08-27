from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.http import JsonResponse
from django.core.paginator import Paginator
from django.db.models import Q, Sum, Count
from django.utils import timezone
from datetime import datetime, timedelta
from accounts.decorators import (
    role_required, level_required, management_required,
    financial_access_required, employee_management_required
)
from accounts.models import User
from .models import (
    Company, Project, Task, Attendance, LeaveRequest,
    Payroll, Expense, Notification
)


@login_required
def dashboard_stats(request):
    """Get dashboard statistics based on user role"""
    user = request.user
    stats = {}
    
    if user.role == User.SUPERADMIN:
        stats = {
            'total_users': User.objects.count(),
            'total_projects': Project.objects.count(),
            'active_projects': Project.objects.filter(status='in_progress').count(),
            'pending_expenses': Expense.objects.filter(status='pending').count(),
            'pending_leaves': LeaveRequest.objects.filter(status='pending').count(),
        }
    elif user.level == User.LEVEL_2:
        subordinates = user.get_subordinates()
        stats = {
            'team_members': subordinates.count(),
            'my_projects': Project.objects.filter(manager=user).count(),
            'pending_tasks': Task.objects.filter(assigned_to__in=subordinates, status__in=['todo', 'in_progress']).count(),
            'pending_leaves': LeaveRequest.objects.filter(employee__in=subordinates, status='pending').count(),
        }
    else:
        stats = {
            'my_tasks': Task.objects.filter(assigned_to=user).count(),
            'pending_tasks': Task.objects.filter(assigned_to=user, status__in=['todo', 'in_progress']).count(),
            'my_projects': Project.objects.filter(team_members=user).count(),
            'my_leaves': LeaveRequest.objects.filter(employee=user).count(),
        }
    
    return JsonResponse(stats)


# Project Management Views
@login_required
@management_required
def project_list(request):
    """List all projects"""
    projects = Project.objects.all()
    
    # Filter based on user role
    if request.user.level == User.LEVEL_2 and request.user.role != User.ADMIN:
        projects = projects.filter(Q(manager=request.user) | Q(team_members=request.user))
    
    # Search and filter
    search_query = request.GET.get('search')
    if search_query:
        projects = projects.filter(
            Q(name__icontains=search_query) |
            Q(description__icontains=search_query)
        )
    
    status_filter = request.GET.get('status')
    if status_filter:
        projects = projects.filter(status=status_filter)
    
    # Pagination
    paginator = Paginator(projects, 10)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)
    
    context = {
        'page_obj': page_obj,
        'search_query': search_query,
        'status_filter': status_filter,
        'status_choices': Project.STATUS_CHOICES,
    }
    
    return render(request, 'core/project_list.html', context)


@login_required
@management_required
def create_project(request):
    """Create new project"""
    if request.method == 'POST':
        form = ProjectForm(request.POST, user=request.user)
        if form.is_valid():
            project = form.save(commit=False)
            project.manager = request.user
            project.save()
            form.save_m2m()
            messages.success(request, 'Project created successfully.')
            return redirect('project_detail', project_id=project.id)
    else:
        form = ProjectForm(user=request.user)
    
    return render(request, 'core/create_project.html', {'form': form})


@login_required
def project_detail(request, project_id):
    """Project detail view"""
    project = get_object_or_404(Project, id=project_id)
    
    # Check permissions
    if not (request.user.level <= User.LEVEL_2 or 
            request.user == project.manager or 
            request.user in project.team_members.all()):
        messages.error(request, 'You do not have permission to view this project.')
        return redirect('dashboard')
    
    tasks = project.tasks.all()
    recent_tasks = tasks.order_by('-updated_at')[:5]
    
    context = {
        'project': project,
        'tasks': tasks,
        'recent_tasks': recent_tasks,
        'progress': project.get_progress_percentage(),
        'can_edit': request.user == project.manager or request.user.level <= User.LEVEL_2,
    }
    
    return render(request, 'core/project_detail.html', context)


# Task Management Views
@login_required
def task_list(request):
    """List tasks based on user role"""
    if request.user.level <= User.LEVEL_2:
        tasks = Task.objects.all()
    else:
        tasks = Task.objects.filter(assigned_to=request.user)
    
    # Filters
    status_filter = request.GET.get('status')
    if status_filter:
        tasks = tasks.filter(status=status_filter)
    
    priority_filter = request.GET.get('priority')
    if priority_filter:
        tasks = tasks.filter(priority=priority_filter)
    
    # Pagination
    paginator = Paginator(tasks, 15)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)
    
    context = {
        'page_obj': page_obj,
        'status_filter': status_filter,
        'priority_filter': priority_filter,
        'status_choices': Task.STATUS_CHOICES,
        'priority_choices': Task.PRIORITY_CHOICES,
    }
    
    return render(request, 'core/task_list.html', context)


@login_required
def create_task(request, project_id=None):
    """Create new task"""
    project = None
    if project_id:
        project = get_object_or_404(Project, id=project_id)
        # Check if user can create tasks for this project
        if not (request.user == project.manager or request.user.level <= User.LEVEL_2):
            messages.error(request, 'You do not have permission to create tasks for this project.')
            return redirect('project_detail', project_id=project.id)
    
    if request.method == 'POST':
        form = TaskForm(request.POST, user=request.user, project=project)
        if form.is_valid():
            task = form.save(commit=False)
            task.created_by = request.user
            if project:
                task.project = project
            task.save()
            messages.success(request, 'Task created successfully.')
            return redirect('task_detail', task_id=task.id)
    else:
        form = TaskForm(user=request.user, project=project)
    
    context = {
        'form': form,
        'project': project,
    }
    
    return render(request, 'core/create_task.html', context)


# Attendance Management Views
@login_required
def attendance_list(request):
    """List attendance records"""
    if request.user.level <= User.LEVEL_2:
        attendance_records = Attendance.objects.all()
    else:
        attendance_records = Attendance.objects.filter(employee=request.user)
    
    # Date filter
    date_filter = request.GET.get('date')
    if date_filter:
        attendance_records = attendance_records.filter(date=date_filter)
    
    # Employee filter (for managers)
    if request.user.level <= User.LEVEL_2:
        employee_filter = request.GET.get('employee')
        if employee_filter:
            attendance_records = attendance_records.filter(employee_id=employee_filter)
    
    # Pagination
    paginator = Paginator(attendance_records, 20)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)
    
    context = {
        'page_obj': page_obj,
        'date_filter': date_filter,
        'can_manage': request.user.level <= User.LEVEL_2,
    }
    
    if request.user.level <= User.LEVEL_2:
        context['employees'] = User.objects.filter(role__in=[User.EMPLOYEE, User.ACCOUNTANT])
    
    return render(request, 'core/attendance_list.html', context)


@login_required
def mark_attendance(request):
    """Mark attendance for today"""
    today = timezone.now().date()
    attendance, created = Attendance.objects.get_or_create(
        employee=request.user,
        date=today,
        defaults={'status': 'present'}
    )
    
    if request.method == 'POST':
        form = AttendanceForm(request.POST, instance=attendance)
        if form.is_valid():
            form.save()
            messages.success(request, 'Attendance marked successfully.')
            return redirect('attendance_list')
    else:
        form = AttendanceForm(instance=attendance)
    
    return render(request, 'core/mark_attendance.html', {'form': form, 'attendance': attendance})


# Leave Management Views
@login_required
def leave_request_list(request):
    """List leave requests"""
    if request.user.can_manage_employees():
        leave_requests = LeaveRequest.objects.all()
    else:
        leave_requests = LeaveRequest.objects.filter(employee=request.user)
    
    # Status filter
    status_filter = request.GET.get('status')
    if status_filter:
        leave_requests = leave_requests.filter(status=status_filter)
    
    # Pagination
    paginator = Paginator(leave_requests, 15)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)
    
    context = {
        'page_obj': page_obj,
        'status_filter': status_filter,
        'status_choices': LeaveRequest.STATUS_CHOICES,
        'can_approve': request.user.can_manage_employees(),
    }
    
    return render(request, 'core/leave_request_list.html', context)


@login_required
def create_leave_request(request):
    """Create new leave request"""
    if request.method == 'POST':
        form = LeaveRequestForm(request.POST)
        if form.is_valid():
            leave_request = form.save(commit=False)
            leave_request.employee = request.user
            leave_request.save()
            messages.success(request, 'Leave request submitted successfully.')
            return redirect('leave_request_list')
    else:
        form = LeaveRequestForm()
    
    return render(request, 'core/create_leave_request.html', {'form': form})


@login_required
@employee_management_required
def approve_leave_request(request, request_id):
    """Approve or reject leave request"""
    leave_request = get_object_or_404(LeaveRequest, id=request_id)
    
    if request.method == 'POST':
        action = request.POST.get('action')
        if action == 'approve':
            leave_request.status = 'approved'
            leave_request.approved_by = request.user
            leave_request.approval_date = timezone.now()
            messages.success(request, 'Leave request approved.')
        elif action == 'reject':
            leave_request.status = 'rejected'
            leave_request.approved_by = request.user
            leave_request.approval_date = timezone.now()
            leave_request.rejection_reason = request.POST.get('rejection_reason', '')
            messages.success(request, 'Leave request rejected.')
        
        leave_request.save()
        
        # Create notification for employee
        Notification.objects.create(
            recipient=leave_request.employee,
            title=f'Leave Request {action.title()}',
            message=f'Your leave request from {leave_request.start_date} to {leave_request.end_date} has been {action}d.',
            notification_type='info'
        )
    
    return redirect('leave_request_list')


# Expense Management Views
@login_required
def expense_list(request):
    """List expenses"""
    if request.user.can_view_financial_data():
        expenses = Expense.objects.all()
    else:
        expenses = Expense.objects.filter(submitted_by=request.user)
    
    # Status filter
    status_filter = request.GET.get('status')
    if status_filter:
        expenses = expenses.filter(status=status_filter)
    
    # Pagination
    paginator = Paginator(expenses, 15)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)
    
    context = {
        'page_obj': page_obj,
        'status_filter': status_filter,
        'status_choices': Expense.STATUS_CHOICES,
        'can_approve': request.user.can_view_financial_data(),
    }
    
    return render(request, 'core/expense_list.html', context)


@login_required
def create_expense(request):
    """Create new expense"""
    if request.method == 'POST':
        form = ExpenseForm(request.POST, request.FILES, user=request.user)
        if form.is_valid():
            expense = form.save(commit=False)
            expense.submitted_by = request.user
            expense.save()
            messages.success(request, 'Expense submitted successfully.')
            return redirect('expense_list')
    else:
        form = ExpenseForm(user=request.user)
    
    return render(request, 'core/create_expense.html', {'form': form})


# Payroll Management Views
@login_required
@financial_access_required
def payroll_list(request):
    """List payroll records"""
    payroll_records = Payroll.objects.all()
    
    # Employee filter
    employee_filter = request.GET.get('employee')
    if employee_filter:
        payroll_records = payroll_records.filter(employee_id=employee_filter)
    
    # Date filter
    month_filter = request.GET.get('month')
    if month_filter:
        year, month = month_filter.split('-')
        payroll_records = payroll_records.filter(
            pay_period_start__year=year,
            pay_period_start__month=month
        )
    
    # Pagination
    paginator = Paginator(payroll_records, 15)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)
    
    context = {
        'page_obj': page_obj,
        'employees': User.objects.filter(role__in=[User.EMPLOYEE, User.ACCOUNTANT, User.ADMINISTRATOR]),
        'employee_filter': employee_filter,
        'month_filter': month_filter,
    }
    
    return render(request, 'core/payroll_list.html', context)


@login_required
def my_payroll(request):
    """View own payroll records"""
    payroll_records = Payroll.objects.filter(employee=request.user)
    
    # Pagination
    paginator = Paginator(payroll_records, 10)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)
    
    context = {
        'page_obj': page_obj,
    }
    
    return render(request, 'core/my_payroll.html', context)
