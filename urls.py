from django.contrib.auth import views as av
from django.urls import path
import views as v

urlpatterns = [
    path('login/', av.LoginView.as_view(template_name='login.html'), name='login'),
    path('logout/', av.LogoutView.as_view(next_page='/login/')),
    path('password/', av.PasswordChangeView.as_view(template_name='form.html', success_url='/',
                                                    extra_context={'title': 'Change password', 'back': '/'})),
    path('', v.dashboard),
    path('statement/<int:pk>/', v.statement),
    path('dues/', v.dues),
    path('remind/<int:pk>/<str:ch>/', v.remind),
    path('reports/', v.reports),
    path('report/<str:name>/', v.report),
    path('<str:kind>/', v.crud_list),
    path('<str:kind>/add/', v.crud_form),
    path('<str:kind>/<int:pk>/edit/', v.crud_form),
    path('<str:kind>/<int:pk>/delete/', v.crud_delete),
]
