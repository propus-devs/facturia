import logging

from django.contrib import admin, messages
from django.db import transaction
from django.contrib.admin.decorators import register
from clients.models import Client, CustomUser, Role
from django.contrib.auth.admin import UserAdmin

logger = logging.getLogger(__name__)


@register(Client)
class ClientAdmin(admin.ModelAdmin):
    list_display = ('name', 'tax_id', 'is_active')
    search_fields = ('name', 'tax_id')

@admin.register(CustomUser)
class CustomUserAdmin(UserAdmin):
    list_display = ('username', 'client', 'get_roles')
    search_fields = ('client__name', 'username', 'first_name', 'last_name', 'email')

    fieldsets = UserAdmin.fieldsets + (
        ('Client & Roles', {'fields': ('client', 'roles')}),
    )

    # El alta de UserAdmin solo pide usuario y contraseñas; el cliente es
    # obligatorio (FK + CustomUser.clean), así que hay que pedirlo aquí.
    add_fieldsets = (
        (None, {
            'classes': ('wide',),
            'fields': ('client', 'username', 'email', 'usable_password', 'password1', 'password2'),
        }),
    )

    filter_horizontal = ('roles',)  # útil para ManyToMany

    def save_model(self, request, obj, form, change):
        super().save_model(request, obj, form, change)
        if not change and obj.email and obj.is_active:
            transaction.on_commit(lambda: self._queue_welcome(request, obj.pk))

    @staticmethod
    def _queue_welcome(request, user_id):
        from clients.tasks import send_welcome_email

        try:
            send_welcome_email.delay(user_id)
        except Exception:  # broker caído: el usuario ya está creado, solo se avisa
            logger.error("welcome email user=%s: cola no disponible", user_id, exc_info=True)
            messages.warning(request, "Usuario creado, pero no se pudo encolar el correo de bienvenida.")

    def get_roles(self, obj):
        return ", ".join([r.name for r in obj.roles.all()])
    get_roles.short_description = "Roles"


admin.site.register(Role)
