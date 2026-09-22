from .models import School


def school_info(request):
    return {"school_info": School.objects.order_by("id").first()}