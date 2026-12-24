from django.urls import path
from . import views
app_name='payments'
urlpatterns=[
 path('payments/sandbox/',views.page,name='page'),path('payments/sandbox/orders/<uuid:pk>/',views.order_page,name='order'),path('payments/sandbox/orders/<uuid:pk>/reconcile/',views.retry_check,name='retry_check'),path('payments/sandbox/callback/',views.callback,name='callback'),
 path('api/v1/auth/otp/send/',views.api_send,name='api_send'),path('api/v1/auth/otp/token/',views.api_token,name='api_token'),path('api/v1/auth/token/revoke/',views.api_logout,name='api_logout'),
 path('api/v1/payments/orders/',views.api_create,name='api_create'),path('api/v1/payments/orders/history/',views.api_history,name='api_history'),path('api/v1/payments/orders/<uuid:pk>/',views.api_order,name='api_order'),path('api/v1/payments/orders/<uuid:pk>/reconcile/',views.api_reconcile,name='api_reconcile'),
]
