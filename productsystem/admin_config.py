from django.contrib.admin.apps import AdminConfig


class SuperuserAdminConfig(AdminConfig):
    default_site = "productsystem.admin_site.SuperuserAdminSite"
