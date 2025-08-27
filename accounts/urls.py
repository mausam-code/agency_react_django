from django.urls import path
from django.contrib.auth import views as auth_views
from . import views

app_name = 'accounts'

urlpatterns = [
    # Authentication URLs
    path('login/', views.login_view, name='login'),
    path('logout/', auth_views.LogoutView.as_view(), name='logout'),
    
    # Dashboard URLs
    path('dashboard/', views.dashboard, name='dashboard'),
    
    # User Management URLs
    path('users/', views.user_management, name='user_management'),
    path('users/create/', views.create_user, name='create_user'),
    path('users/<int:user_id>/', views.profile_view, name='profile_view'),
    path('users/<int:user_id>/edit/', views.edit_profile, name='edit_profile'),
    path('profile/', views.profile_view, name='my_profile'),
    path('profile/edit/', views.edit_profile, name='edit_my_profile'),
    
    # Department Management URLs
    path('departments/', views.department_management, name='department_management'),
    
    # Notifications
    path('notifications/', views.notifications_view, name='notifications'),
]
