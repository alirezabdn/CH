from django.contrib import admin
from .models import IranianHoliday, HolidayCoverage, Cheque, ChequeDeletion, ChequeStatusChange

@admin.register(IranianHoliday)
class IranianHolidayAdmin(admin.ModelAdmin):
    list_display=('date','title','category','is_public_holiday','updated_at')
    list_filter=('category','is_public_holiday')
    search_fields=('title',)
    ordering=('date',)

@admin.register(HolidayCoverage)
class HolidayCoverageAdmin(admin.ModelAdmin):
    list_display=('year','source_name','updated_at')
    ordering=('-year',)


@admin.register(Cheque)
class ChequeAdmin(admin.ModelAdmin):
    list_display=('id','owner','serial','status','registered_checked','deleted_at')
    list_filter=('status','registered_checked','deleted_at')
    search_fields=('serial','sayad_id','issuer','owner__username')
    readonly_fields=tuple(field.name for field in Cheque._meta.fields)
    def has_add_permission(self, request): return False
    def has_delete_permission(self, request, obj=None): return False

@admin.register(ChequeDeletion)
class ChequeDeletionAdmin(admin.ModelAdmin):
    list_display=('id','cheque','actor','deleted_at')
    readonly_fields=('cheque','actor','deleted_at')
    def has_add_permission(self, request): return False
    def has_delete_permission(self, request, obj=None): return False
    def has_change_permission(self, request, obj=None): return False

@admin.register(ChequeStatusChange)
class ChequeStatusChangeAdmin(admin.ModelAdmin):
    list_display=('cheque','old_status','new_status','changed_at')
    readonly_fields=('cheque','old_status','new_status','changed_at')
    def has_add_permission(self, request): return False
    def has_delete_permission(self, request, obj=None): return False
    def has_change_permission(self, request, obj=None): return False
