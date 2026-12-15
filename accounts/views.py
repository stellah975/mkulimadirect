
from django.shortcuts import render, redirect
from django.contrib.auth import login, logout
from django.contrib.auth.views import LoginView
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.urls import reverse

from .forms import RegistrationForm


def register(request):
    if request.method == 'POST':
        form = RegistrationForm(request.POST)

        if form.is_valid():
            user = form.save()
            login(request, user)
            messages.success(request, 'Your account has been created successfully!')
            return redirect('dashboard')

    else:
        form = RegistrationForm()

    return render(request, 'accounts/register.html', {'form': form})


class CustomLoginView(LoginView):
    template_name = 'accounts/login.html'

    def get_success_url(self):
        return reverse('dashboard')


@login_required
def dashboard(request):
    if request.user.is_staff:
        return redirect('/admin/')

    try:
        profile = request.user.profile
    except Exception:
        messages.error(request, 'Your account profile could not be found.')
        return redirect('home')

    if profile.role == 'seller':
        return redirect('seller_dashboard')

    return redirect('buyer_dashboard')


@login_required
def buyer_dashboard(request):
    if request.user.is_staff:
        return redirect('/admin/')

    try:
        profile = request.user.profile
    except Exception:
        return redirect('home')

    if profile.role != 'buyer':
        return redirect('dashboard')

    return render(request, 'accounts/buyer_dashboard.html')


@login_required
def seller_dashboard(request):
    if request.user.is_staff:
        return redirect('/admin/')

    try:
        profile = request.user.profile
    except Exception:
        return redirect('home')

    if profile.role != 'seller':
        return redirect('dashboard')

    if profile.seller_status == 'pending':
        return render(request, 'accounts/seller_pending.html')

    if profile.seller_status == 'rejected':
        return render(request, 'accounts/seller_rejected.html')

    return render(request, 'accounts/seller_dashboard.html')


@login_required
def logout_view(request):
    if request.method == 'POST':
        logout(request)
        messages.success(request, 'You have logged out successfully.')
        return redirect('home')

    return redirect('home')
