from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from hospital import models


@admin.register(models.User)
class StaffAdmin(UserAdmin):
    fieldsets = UserAdmin.fieldsets + (("Role", {"fields": ("role",)}),)
    list_display = ("username", "first_name", "last_name", "role")


@admin.register(models.Patient)
class PatientAdmin(admin.ModelAdmin):
    list_display = ("id", "first_name", "last_name", "ward", "diagnosis")
    list_filter = ("ward",)


admin.site.register(models.Ward)
admin.site.register(models.Vitals)
admin.site.register(models.Prescription)
admin.site.register(models.MedicationAdministration)
admin.site.register(models.Visit)
admin.site.register(models.TimelineEvent)
