from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import login, authenticate
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import AuthenticationForm
from django.contrib import messages
from django.http import JsonResponse
from django.core.paginator import Paginator
from django.db.models import Q
from .models import User, Department, UserProfile, LoginHistory
from .forms import UserRegistrationForm, UserProfileForm, UserUpdateForm
from .decorators import role_required, level_required


def login_view(request):
    """Custom login view with role-based redirection"""
    if request.user.is_authenticated:
        return redirect('dashboard')
    
    if request.method == 'POST':
        form = AuthenticationForm(request, data=request.POST)
        if form.is_valid():
            username = form.cleaned_data.get('username')
            password = form.cleaned_data.get('password')
            user = authenticate(username=username, password=password)
            
            if user is not None:
                login(request, user)
                
                # Log the login
                LoginHistory.objects.create(
                    user=user,
                    ip_address=get_client_ip(request),
                    user_agent=request.META.get('HTTP_USER_AGENT', '')
                )
                
                # Role-based redirection
                if user.role == User.SUPERADMIN:
                    return redirect('admin_dashboard')
                elif user.role in [User.ADMIN, User.ADMINISTRATOR, User.ACCOUNTANT]:
                    return redirect('management_dashboard')
                else:
                    return redirect('employee_dashboard')
            else:
                messages.error(request, 'Invalid username or password.')
    else:
        form = AuthenticationForm()
    
    return render(request, 'accounts/login.html', {'form': form})


@login_required
def dashboard(request):
    """Main dashboard with role-based content"""
    user = request.user
    context = {
        'user': user,
        'notifications': user.notifications.filter(is_read=False)[:5],
        'unread_count': user.get_unread_notifications_count(),
    }
    
    if user.role == User.SUPERADMIN:
        return render(request, 'accounts/admin_dashboard.html', context)
    elif user.role in [User.ADMIN, User.ADMINISTRATOR, User.ACCOUNTANT]:
        return render(request, 'accounts/management_dashboard.html', context)
    else:
        return render(request, 'accounts/employee_dashboard.html', context)


@login_required
@role_required([User.SUPERADMIN, User.ADMIN, User.ADMINISTRATOR])
def user_management(request):
    """User management view for administrators"""
    users = User.objects.all()
    
    # Filter based on user's level
    if request.user.level != User.LEVEL_1:
        users = users.filter(level__gt=request.user.level)
    
    # Search functionality
    search_query = request.GET.get('search')
    if search_query:
        users = users.filter(
            Q(username__icontains=search_query) |
            Q(first_name__icontains=search_query) |
            Q(last_name__icontains=search_query) |
            Q(email__icontains=search_query) |
            Q(employee_id__icontains=search_query)
        )
    
    # Filter by role
    role_filter = request.GET.get('role')
    if role_filter:
        users = users.filter(role=role_filter)
    
    # Pagination
    paginator = Paginator(users, 20)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)
    
    context = {
        'page_obj': page_obj,
        'search_query': search_query,
        'role_filter': role_filter,
        'role_choices': User.ROLE_CHOICES,
    }
    
    return render(request, 'accounts/user_management.html', context)


@login_required
@role_required([User.SUPERADMIN, User.ADMIN, User.ADMINISTRATOR])
def create_user(request):
    """Create new user"""
    if request.method == 'POST':
        form = UserRegistrationForm(request.POST, request.FILES)
        if form.is_valid():
            user = form.save(commit=False)
            # Ensure user level restrictions
            if request.user.level != User.LEVEL_1 and user.level <= request.user.level:
                messages.error(request, 'You cannot create users with equal or higher privileges.')
                return render(request, 'accounts/create_user.html', {'form': form})
            
            user.save()
            messages.success(request, f'User {user.username} created successfully.')
            return redirect('user_management')
    else:
        form = UserRegistrationForm()
    
    return render(request, 'accounts/create_user.html', {'form': form})


@login_required
def profile_view(request, user_id=None):
    """View user profile"""
    if user_id:
        # Check if user can view other profiles
        if not request.user.can_manage_users() and user_id != request.user.id:
            messages.error(request, 'You do not have permission to view this profile.')
            return redirect('dashboard')
        user = get_object_or_404(User, id=user_id)
    else:
        user = request.user
    
    try:
        profile = user.profile
    except UserProfile.DoesNotExist:
        profile = UserProfile.objects.create(user=user)
    
    context = {
        'profile_user': user,
        'profile': profile,
        'can_edit': request.user == user or request.user.can_manage_users(),
    }
    
    return render(request, 'accounts/profile.html', context)


@login_required
def edit_profile(request, user_id=None):
    """Edit user profile"""
    if user_id:
        if not request.user.can_manage_users() and user_id != request.user.id:
            messages.error(request, 'You do not have permission to edit this profile.')
            return redirect('dashboard')
        user = get_object_or_404(User, id=user_id)
    else:
        user = request.user
    
    try:
        profile = user.profile
    except UserProfile.DoesNotExist:
        profile = UserProfile.objects.create(user=user)
    
    if request.method == 'POST':
        user_form = UserUpdateForm(request.POST, request.FILES, instance=user)
        profile_form = UserProfileForm(request.POST, instance=profile)
        
        if user_form.is_valid() and profile_form.is_valid():
            user_form.save()
            profile_form.save()
            messages.success(request, 'Profile updated successfully.')
            return redirect('profile_view', user_id=user.id)
    else:
        user_form = UserUpdateForm(instance=user)
        profile_form = UserProfileForm(instance=profile)
    
    context = {
        'user_form': user_form,
        'profile_form': profile_form,
        'profile_user': user,
    }
    
    return render(request, 'accounts/edit_profile.html', context)


@login_required
@role_required([User.SUPERADMIN, User.ADMIN, User.ADMINISTRATOR])
def department_management(request):
    """Department management view"""
    departments = Department.objects.all()
    
    context = {
        'departments': departments,
    }
    
    return render(request, 'accounts/department_management.html', context)


def get_client_ip(request):
    """Get client IP address"""
    x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
    if x_forwarded_for:
        ip = x_forwarded_for.split(',')[0]
    else:
        ip = request.META.get('REMOTE_ADDR')
    return ip


@login_required
def notifications_view(request):
    """View all notifications"""
    notifications = request.user.notifications.all()
    
    # Mark as read if requested
    if request.GET.get('mark_read'):
        notifications.update(is_read=True)
        return JsonResponse({'status': 'success'})
    
    # Pagination
    paginator = Paginator(notifications, 20)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)
    
    context = {
        'page_obj': page_obj,
    }
    
    return render(request, 'accounts/notifications.html', context)
