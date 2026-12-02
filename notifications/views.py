from django.contrib.auth.decorators import login_required
from django.shortcuts import render
from django.views.decorators.http import require_POST
from django.shortcuts import get_object_or_404, redirect

from .models import Notification

# Create your views here.


@login_required(login_url='login')
def notification_list(request):
    

    notifications = Notification.objects.filter(
        recipient=request.user
    ).select_related(
        'actor',
        'video',
        'comment'
    ).order_by('-created_at')

    return render(
        request,
        'notifications/list.html',
        {'notifications': notifications}
    )
    
@login_required(login_url='login')
@require_POST
def mark_as_read(request, notification_id):

    notification = get_object_or_404(
        Notification,
        id=notification_id,
        recipient=request.user
    )

    notification.is_read = True
    notification.save(update_fields=['is_read'])

    return redirect('notification_list')