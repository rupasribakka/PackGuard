from engine.classify import artifacts_ready


def shell(request):
    ctx = {"model_ready": artifacts_ready()}
    if request.user.is_authenticated:
        ctx["unread_count"] = request.user.notifications.filter(is_read=False).count()
    return ctx
