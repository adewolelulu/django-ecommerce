from django.conf import settings
from django.contrib.admin import AdminSite


class SuperuserAdminSite(AdminSite):
    site_header = "Good Things Market"
    site_title = "Good Things Admin"
    index_title = "Store management"

    def has_permission(self, request):
        return (
            request.user.is_active
            and request.user.is_superuser
            and request.user.get_username() == settings.STAFF_MANAGER_USERNAME
        )
