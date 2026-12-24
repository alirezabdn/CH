from django.contrib import admin
from .models import Order,Attempt

class ReadOnly(admin.ModelAdmin):
    def has_add_permission(self,request):return False
    def has_delete_permission(self,request,obj=None):return False
    def has_change_permission(self,request,obj=None):return False
    def get_readonly_fields(self,request,obj=None):return [x.name for x in self.model._meta.fields]

@admin.register(Order)
class OrderAdmin(ReadOnly):
    list_display=('id','user','amount_rial','state','created_at')
    list_filter=('state','created_at')
    search_fields=('id','user__username')

@admin.register(Attempt)
class AttemptAdmin(ReadOnly):
    list_display=('id','order','state','failure_code','created_at','verified_at')
    list_filter=('state','failure_code','created_at')
    search_fields=('id','order__id','authority','ref_id')
