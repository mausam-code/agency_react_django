from django.urls import path
from . import views

app_name = 'core'

urlpatterns = [
    # Dashboard API
    path('api/dashboard-stats/', views.dashboard_stats, name='dashboard_stats'),
    
    # Project Management URLs
    path('projects/', views.project_list, name='project_list'),
    path('projects/create/', views.create_project, name='create_project'),
    path('projects/<int:project_id>/', views.project_detail, name='project_detail'),
    
    # Task Management URLs
    path('tasks/', views.task_list, name='task_list'),
    path('tasks/create/', views.create_task, name='create_task'),
    path('tasks/create/<int:project_id>/', views.create_task, name='create_project_task'),
    
    # Attendance Management URLs
    path('attendance/', views.attendance_list, name='attendance_list'),
    path('attendance/mark/', views.mark_attendance, name='mark_attendance'),
    
    # Leave Management URLs
    path('leaves/', views.leave_request_list, name='leave_request_list'),
    path('leaves/create/', views.create_leave_request, name='create_leave_request'),
    path('leaves/<int:request_id>/approve/', views.approve_leave_request, name='approve_leave_request'),
    
    # Expense Management URLs
    path('expenses/', views.expense_list, name='expense_list'),
    path('expenses/create/', views.create_expense, name='create_expense'),
    
    # Payroll Management URLs
    path('payroll/', views.payroll_list, name='payroll_list'),
    path('payroll/my/', views.my_payroll, name='my_payroll'),
]
