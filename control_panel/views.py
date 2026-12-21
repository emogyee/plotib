from functools import wraps

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Count, Q, Sum
from django.http import HttpResponseBadRequest, HttpResponseForbidden
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from accounts.models import Profile
from social.models import Comment
from videos.forms import YouTubeVideoForm
from videos.models import Category, Video, VideoReport

from .forms import CategoryForm


def superuser_required(view_func):
    @login_required(login_url='login')
    @wraps(view_func)
    def wrapped(request, *args, **kwargs):
        if not request.user.is_active or not request.user.is_superuser:
            return HttpResponseForbidden()
        return view_func(request, *args, **kwargs)

    return wrapped


@superuser_required
@require_GET
def dashboard(request):
    return render(request, 'control_panel/dashboard.html', {
        'active_nav': 'dashboard',
        'total_users': User.objects.count(),
        'total_videos': Video.objects.count(),
        'approved_videos': Video.objects.filter(
            status=Video.STATUS_APPROVED
        ).count(),
        'pending_videos': Video.objects.filter(
            status=Video.STATUS_PENDING
        ).count(),
        'rejected_videos': Video.objects.filter(
            status=Video.STATUS_REJECTED
        ).count(),
        'total_comments': Comment.objects.count(),
        'total_views': Video.objects.aggregate(total=Sum('views'))['total'] or 0,
        'open_reports': VideoReport.objects.filter(
            status=VideoReport.STATUS_OPEN
        ).count(),
        'recent_users': User.objects.order_by('-date_joined')[:8],
        'recent_videos': Video.objects.select_related(
            'uploaded_by',
            'category',
        ).order_by('-uploaded_at')[:8],
    })


def _video_list(request, default_status, active_nav):
    selected_status = request.GET.get('status', '').strip() or default_status
    query = request.GET.get('q', '').strip()
    videos = Video.objects.select_related(
        'uploaded_by',
        'category',
    ).annotate(
        report_count=Count('reports', distinct=True),
    )

    if selected_status == 'reported':
        videos = videos.filter(reports__isnull=False).distinct()
    elif selected_status in dict(Video.STATUS_CHOICES):
        videos = videos.filter(status=selected_status)
    else:
        selected_status = ''

    if query:
        videos = videos.filter(
            Q(title__icontains=query) |
            Q(uploaded_by__username__icontains=query) |
            Q(category__name__icontains=query)
        )

    page_obj = Paginator(videos.order_by('-uploaded_at'), 25).get_page(
        request.GET.get('page')
    )
    return render(request, 'control_panel/video_list.html', {
        'active_nav': active_nav,
        'videos': page_obj.object_list,
        'page_obj': page_obj,
        'selected_status': selected_status,
        'query': query,
        'status_choices': Video.STATUS_CHOICES,
    })


@superuser_required
@require_GET
def video_moderation(request):
    return _video_list(request, Video.STATUS_PENDING, 'video_moderation')


@superuser_required
@require_GET
def all_videos(request):
    return _video_list(request, '', 'all_videos')


@superuser_required
@require_GET
def video_detail(request, video_id):
    video = get_object_or_404(
        Video.objects.select_related(
            'uploaded_by',
            'category',
            'moderated_by',
        ).prefetch_related(
            'reports__reporter',
            'reports__resolved_by',
            'comments__user',
        ),
        id=video_id,
    )
    video_file_available = (
        bool(video.video_file) and
        video.video_file.storage.exists(video.video_file.name)
    )
    return render(request, 'control_panel/video_detail.html', {
        'active_nav': 'video_moderation',
        'video': video,
        'video_file_available': video_file_available,
        'status_choices': Video.STATUS_CHOICES,
    })


@superuser_required
@require_http_methods(['GET', 'POST'])
def edit_youtube_video(request, video_id=None):
    if video_id is None:
        video = Video()
    else:
        video = get_object_or_404(
            Video,
            id=video_id,
            source=Video.SOURCE_YOUTUBE,
        )

    if request.method == 'POST':
        form = YouTubeVideoForm(request.POST, instance=video)
        if form.is_valid():
            video = form.save(commit=False)
            if not video.pk:
                video.uploaded_by = request.user
                video.status = Video.STATUS_APPROVED
                video.moderated_by = request.user
                video.moderated_at = timezone.now()
            video.save()
            messages.success(request, 'YouTube video details saved.')
            return redirect('control_panel:video_detail', video_id=video.id)
    else:
        form = YouTubeVideoForm(instance=video)

    return render(request, 'control_panel/youtube_video_form.html', {
        'active_nav': 'all_videos',
        'form': form,
        'video': video,
    })


@superuser_required
@require_POST
def update_video_status(request, video_id):
    video = get_object_or_404(Video, id=video_id)
    status = request.POST.get('status', '')
    if status not in dict(Video.STATUS_CHOICES):
        return HttpResponseBadRequest('Invalid video status.')

    reason = request.POST.get('reason', '').strip()
    if len(reason) > 2000:
        messages.error(request, 'Moderation reasons cannot exceed 2000 characters.')
        return redirect('control_panel:video_detail', video_id=video.id)
    if status == Video.STATUS_REJECTED and not reason:
        messages.error(request, 'Add a reason before rejecting this video.')
        return redirect('control_panel:video_detail', video_id=video.id)

    video.status = status
    video.moderation_reason = reason
    video.moderated_by = request.user
    video.moderated_at = timezone.now()
    update_fields = [
        'status',
        'moderation_reason',
        'moderated_by',
        'moderated_at',
        'updated_at',
    ]
    if 'listing_controls' in request.POST:
        video.is_featured = request.POST.get('is_featured') == 'on'
        video.is_listed = request.POST.get('is_listed') == 'on'
        update_fields.extend(['is_featured', 'is_listed'])
    video.save(update_fields=update_fields)
    messages.success(request, f'Video status updated to {video.get_status_display()}.')
    return redirect('control_panel:video_detail', video_id=video.id)


@superuser_required
@require_POST
def delete_video(request, video_id):
    video = get_object_or_404(Video, id=video_id)
    is_youtube = video.is_youtube
    file_refs = [
        (uploaded_file.storage, uploaded_file.name)
        for uploaded_file in (video.video_file, video.thumbnail)
        if uploaded_file and uploaded_file.name
    ]

    with transaction.atomic():
        video.delete()

        def delete_files():
            for storage, name in file_refs:
                storage.delete(name)

        transaction.on_commit(delete_files)

    if is_youtube:
        messages.success(
            request,
            'YouTube listing removed from Plotib. The original video was not affected.',
        )
    else:
        messages.success(request, 'Video and its uploaded files were deleted.')
    return redirect('control_panel:video_moderation')


@superuser_required
@require_GET
def users_list(request):
    query = request.GET.get('q', '').strip()
    users = User.objects.annotate(
        video_count=Count('videos', distinct=True),
    )
    if query:
        users = users.filter(
            Q(username__icontains=query) |
            Q(email__icontains=query)
        )

    page_obj = Paginator(users.order_by('-date_joined'), 25).get_page(
        request.GET.get('page')
    )
    return render(request, 'control_panel/users.html', {
        'active_nav': 'users',
        'users': page_obj.object_list,
        'page_obj': page_obj,
        'query': query,
    })


@superuser_required
@require_GET
def user_detail(request, user_id):
    target_user = get_object_or_404(User, id=user_id)
    videos = target_user.videos.select_related(
        'category',
    ).order_by('-uploaded_at')
    profile = Profile.objects.filter(user=target_user).first()
    return render(request, 'control_panel/user_detail.html', {
        'active_nav': 'users',
        'target_user': target_user,
        'profile': profile,
        'videos': videos,
    })


@superuser_required
@require_POST
def update_user_status(request, user_id):
    target_user = get_object_or_404(User, id=user_id)
    requested_state = request.POST.get('active', '')
    if requested_state not in {'true', 'false'}:
        return HttpResponseBadRequest('Invalid account status.')

    should_be_active = requested_state == 'true'
    if not should_be_active and target_user == request.user:
        messages.error(request, 'You cannot suspend your own administrator account.')
        return redirect('control_panel:user_detail', user_id=target_user.id)
    if (
        not should_be_active
        and target_user.is_superuser
        and target_user.is_active
        and User.objects.filter(is_superuser=True, is_active=True).count() <= 1
    ):
        messages.error(request, 'The last active superuser cannot be suspended.')
        return redirect('control_panel:user_detail', user_id=target_user.id)

    target_user.is_active = should_be_active
    target_user.save(update_fields=['is_active'])
    action = 'reactivated' if should_be_active else 'suspended'
    messages.success(request, f'Account @{target_user.username} {action}.')
    return redirect('control_panel:user_detail', user_id=target_user.id)


@superuser_required
@require_POST
def delete_user(request, user_id):
    target_user = get_object_or_404(User, id=user_id)
    if target_user == request.user:
        messages.error(request, 'You cannot delete your own administrator account.')
        return redirect('control_panel:user_detail', user_id=target_user.id)
    if (
        target_user.is_superuser
        and target_user.is_active
        and User.objects.filter(is_superuser=True, is_active=True).count() <= 1
    ):
        messages.error(request, 'The last active superuser account cannot be deleted.')
        return redirect('control_panel:user_detail', user_id=target_user.id)

    file_refs = []
    for video in target_user.videos.all():
        for uploaded_file in (video.video_file, video.thumbnail):
            if uploaded_file and uploaded_file.name:
                file_refs.append((uploaded_file.storage, uploaded_file.name))
    profile = Profile.objects.filter(user=target_user).first()
    if profile and profile.profile_picture and profile.profile_picture.name:
        file_refs.append((
            profile.profile_picture.storage,
            profile.profile_picture.name,
        ))

    username = target_user.username
    with transaction.atomic():
        target_user.delete()

        def delete_files():
            for storage, name in file_refs:
                storage.delete(name)

        transaction.on_commit(delete_files)

    messages.success(request, f'Account @{username} and its uploaded files were deleted.')
    return redirect('control_panel:users')


@superuser_required
@require_GET
def comments_list(request):
    query = request.GET.get('q', '').strip()
    comments = Comment.objects.select_related(
        'user',
        'video',
        'video__uploaded_by',
    )
    if query:
        comments = comments.filter(
            Q(text__icontains=query) |
            Q(user__username__icontains=query) |
            Q(video__title__icontains=query)
        )

    page_obj = Paginator(comments.order_by('-created_at'), 25).get_page(
        request.GET.get('page')
    )
    return render(request, 'control_panel/comments.html', {
        'active_nav': 'comments',
        'comments': page_obj.object_list,
        'page_obj': page_obj,
        'query': query,
    })


@superuser_required
@require_POST
def delete_comment(request, comment_id):
    comment = get_object_or_404(Comment, id=comment_id)
    comment.delete()
    messages.success(request, 'Comment deleted.')
    return redirect('control_panel:comments')


@superuser_required
@require_GET
def reports_list(request):
    query = request.GET.get('q', '').strip()
    selected_status = request.GET.get('status', '').strip()
    reports = VideoReport.objects.select_related(
        'video',
        'video__uploaded_by',
        'reporter',
        'resolved_by',
    )
    if selected_status in dict(VideoReport.STATUS_CHOICES):
        reports = reports.filter(status=selected_status)
    else:
        selected_status = ''
    if query:
        reports = reports.filter(
            Q(video__title__icontains=query) |
            Q(video__uploaded_by__username__icontains=query) |
            Q(reporter__username__icontains=query) |
            Q(reporter__email__icontains=query) |
            Q(details__icontains=query)
        )

    page_obj = Paginator(reports, 25).get_page(request.GET.get('page'))
    return render(request, 'control_panel/reports.html', {
        'active_nav': 'reports',
        'reports': page_obj.object_list,
        'page_obj': page_obj,
        'query': query,
        'selected_status': selected_status,
        'status_choices': VideoReport.STATUS_CHOICES,
    })


@superuser_required
@require_POST
def resolve_report(request, report_id):
    report = get_object_or_404(VideoReport, id=report_id)
    report.status = VideoReport.STATUS_RESOLVED
    report.resolved_at = timezone.now()
    report.resolved_by = request.user
    report.save(update_fields=['status', 'resolved_at', 'resolved_by'])
    messages.success(request, 'Report marked as resolved.')
    return redirect('control_panel:reports')


@superuser_required
@require_GET
def categories_list(request):
    categories = Category.objects.annotate(
        video_count=Count('videos', distinct=True),
    )
    return render(request, 'control_panel/categories.html', {
        'active_nav': 'categories',
        'categories': categories,
    })


@superuser_required
@require_http_methods(['GET', 'POST'])
def edit_category(request, category_id=None):
    category = None
    if category_id is not None:
        category = get_object_or_404(Category, id=category_id)

    form = CategoryForm(request.POST or None, instance=category)
    if request.method == 'POST' and form.is_valid():
        saved_category = form.save()
        messages.success(request, f'Category "{saved_category.name}" saved.')
        return redirect('control_panel:categories')

    return render(request, 'control_panel/category_form.html', {
        'active_nav': 'categories',
        'form': form,
        'category': category,
    })


@superuser_required
@require_POST
def toggle_category(request, category_id):
    category = get_object_or_404(Category, id=category_id)
    category.is_active = not category.is_active
    category.save(update_fields=['is_active', 'updated_at'])
    state = 'activated' if category.is_active else 'deactivated'
    messages.success(request, f'Category "{category.name}" {state}.')
    return redirect('control_panel:categories')


@superuser_required
@require_GET
def settings_page(request):
    database_engine = settings.DATABASES['default']['ENGINE'].rsplit('.', 1)[-1]
    static_storage = settings.STORAGES['staticfiles']['BACKEND'].rsplit('.', 1)[-1]
    return render(request, 'control_panel/settings.html', {
        'active_nav': 'settings',
        'safe_settings': [
            ('Debug mode', 'Enabled' if settings.DEBUG else 'Disabled'),
            ('Database engine', database_engine),
            ('Static file storage', static_storage),
            ('Static URL', settings.STATIC_URL),
            ('Media URL', settings.MEDIA_URL),
        ],
    })
