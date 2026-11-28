from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db.models import Count, Max, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from apps.accounts.models import User
from apps.core.utils import paginate
from apps.courses.access import is_enrolled, is_owner, is_supervisor
from apps.courses.models import Course
from apps.learning.services import log_activity

from .forms import MessageForm, ReplyForm, ThreadForm
from .models import ForumPost, ForumThread, Message, Notification
from .services import notify


# ======================= FORUM =======================

def _forum_rights(user, course):
    """Retourne (peut_lire, peut_écrire, modérateur)."""
    owner = is_owner(user, course)
    admin = user.role == User.Role.ADMIN
    coordinator = user.role == User.Role.COORDINATOR
    student = is_enrolled(user, course)
    return (owner or admin or coordinator or student, owner or admin or student, owner or admin)


def _course_forum(request, course_id):
    course = get_object_or_404(Course, pk=course_id)
    read, write, mod = _forum_rights(request.user, course)
    if not read:
        raise PermissionDenied
    return course, write, mod


@login_required
def forum(request, course_id):
    course, write, mod = _course_forum(request, course_id)
    threads = course.threads.select_related("author").annotate(reply_count=Count("posts"), last=Max("posts__created_at")).order_by("-last")
    return render(request, "communication/forum.html", {"course": course, "page": paginate(request, threads, 15), "can_write": write})


@login_required
def thread_create(request, course_id):
    course, write, mod = _course_forum(request, course_id)
    if not write:
        raise PermissionDenied
    form = ThreadForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        thread = ForumThread.objects.create(course=course, author=request.user, title=form.cleaned_data["title"])
        ForumPost.objects.create(thread=thread, author=request.user, content=form.cleaned_data["content"])
        log_activity(request.user, "forum", f"Nouvelle discussion : {thread.title}", course)
        if request.user.id != course.teacher_id:
            notify([course.teacher], "forum", f"Nouvelle discussion dans « {course.title} » : {thread.title}", f"/forum/threads/{thread.pk}/")
        messages.success(request, "Discussion publiée.")
        return redirect("communication:thread", pk=thread.pk)
    return render(request, "communication/thread_form.html", {"course": course, "form": form})


@login_required
def thread_detail(request, pk):
    thread = get_object_or_404(ForumThread.objects.select_related("course", "author"), pk=pk)
    course, write, mod = _course_forum(request, thread.course_id)
    form = ReplyForm(request.POST or None)
    if request.method == "POST":
        if not write:
            raise PermissionDenied
        if form.is_valid():
            ForumPost.objects.create(thread=thread, author=request.user, content=form.cleaned_data["content"])
            targets = {thread.author, course.teacher} - {request.user}
            notify(targets, "forum", f"Nouvelle réponse dans « {thread.title} »", f"/forum/threads/{thread.pk}/")
            log_activity(request.user, "forum", f"Réponse dans : {thread.title}", course)
            messages.success(request, "Réponse publiée.")
            return redirect("communication:thread", pk=thread.pk)
    posts = thread.posts.select_related("author")
    return render(request, "communication/thread.html", {"thread": thread, "course": course, "posts": posts, "form": form, "can_write": write, "mod": mod})


@login_required
@require_POST
def thread_delete(request, pk):
    thread = get_object_or_404(ForumThread.objects.select_related("course"), pk=pk)
    _, _, mod = _forum_rights(request.user, thread.course)
    if not (mod or thread.author_id == request.user.id):
        raise PermissionDenied
    course_id = thread.course_id
    thread.delete()
    messages.success(request, "Discussion supprimée.")
    return redirect("communication:forum", course_id=course_id)


@login_required
@require_POST
def post_delete(request, pk):
    post = get_object_or_404(ForumPost.objects.select_related("thread__course"), pk=pk)
    _, _, mod = _forum_rights(request.user, post.thread.course)
    if not (mod or post.author_id == request.user.id):
        raise PermissionDenied
    if post.thread.posts.first().pk == post.pk:
        messages.error(request, "Le premier message ne peut pas être supprimé seul : supprimez la discussion.")
    else:
        post.delete()
        messages.success(request, "Message supprimé.")
    return redirect("communication:thread", pk=post.thread_id)


# ======================= MESSAGERIE =======================

@login_required
def inbox(request):
    qs = Message.objects.filter(recipient=request.user, deleted_by_recipient=False).select_related("sender")
    return render(request, "communication/inbox.html", {"page": paginate(request, qs, 15), "box": "inbox"})


@login_required
def sent(request):
    qs = Message.objects.filter(sender=request.user, deleted_by_sender=False).select_related("recipient")
    return render(request, "communication/inbox.html", {"page": paginate(request, qs, 15), "box": "sent"})


@login_required
def compose(request):
    initial = {}
    reply_to = request.GET.get("reply_to")
    if reply_to and reply_to.isdigit():
        original = Message.objects.filter(Q(recipient=request.user) | Q(sender=request.user), pk=int(reply_to)).first()
        if original:
            other = original.sender if original.recipient_id == request.user.id else original.recipient
            subject = original.subject if original.subject.lower().startswith("re:") else f"Re: {original.subject}"
            initial = {"recipient": other.pk, "subject": subject}
    elif request.GET.get("to", "").isdigit():
        initial = {"recipient": int(request.GET["to"])}
    form = MessageForm(request.POST or None, user=request.user, initial=initial)
    if request.method == "POST" and form.is_valid():
        msg = form.save(commit=False)
        msg.sender = request.user
        msg.save()
        notify([msg.recipient], "message", f"Nouveau message de {request.user.display_name} : {msg.subject}", f"/messages/{msg.pk}/")
        messages.success(request, "Message envoyé.")
        return redirect("communication:sent")
    return render(request, "communication/compose.html", {"form": form})


@login_required
def message_detail(request, pk):
    msg = get_object_or_404(Message.objects.select_related("sender", "recipient"), pk=pk)
    is_recipient, is_sender = msg.recipient_id == request.user.id, msg.sender_id == request.user.id
    if not (is_recipient or is_sender):
        raise PermissionDenied  # confidentialité : seuls l'expéditeur et le destinataire
    if is_recipient and msg.read_at is None:
        msg.read_at = timezone.now()
        msg.save(update_fields=["read_at"])
    return render(request, "communication/message.html", {"msg": msg, "is_recipient": is_recipient})


@login_required
@require_POST
def message_delete(request, pk):
    msg = get_object_or_404(Message, pk=pk)
    if msg.recipient_id == request.user.id:
        msg.deleted_by_recipient = True
    elif msg.sender_id == request.user.id:
        msg.deleted_by_sender = True
    else:
        raise PermissionDenied
    msg.save(update_fields=["deleted_by_recipient", "deleted_by_sender"])
    messages.success(request, "Message supprimé.")
    return redirect("communication:inbox")


# ======================= NOTIFICATIONS =======================

@login_required
def notifications(request):
    qs = Notification.objects.filter(user=request.user)
    return render(request, "communication/notifications.html", {"page": paginate(request, qs, 20)})


@login_required
def notification_open(request, pk):
    n = get_object_or_404(Notification, pk=pk, user=request.user)
    if not n.is_read:
        n.is_read = True
        n.save(update_fields=["is_read"])
    return redirect(n.url if n.url.startswith("/") else "communication:notifications")


@login_required
@require_POST
def notifications_read_all(request):
    Notification.objects.filter(user=request.user, is_read=False).update(is_read=True)
    messages.success(request, "Toutes les notifications sont marquées comme lues.")
    return redirect("communication:notifications")
