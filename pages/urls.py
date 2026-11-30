from django.urls import path

from . import staff, views

urlpatterns = [
    path("staff/login/", staff.LoginView.as_view()),
    path("staff/logout/", staff.LogoutView.as_view()),
    path("staff/me/", staff.MeView.as_view()),
    path("staff/orders/", staff.OrderListView.as_view()),
    path("staff/orders/<str:reference>/", staff.OrderDetailView.as_view()),
    path("staff/orders/<str:reference>/create-page/", staff.CreatePageView.as_view()),
    path("staff/pages/<slug:slug>/publish/", staff.PublishView.as_view()),
    path("staff/pages/<slug:slug>/", staff.PageEditView.as_view()),
    path("staff/pages/<slug:slug>/music/", staff.MusicView.as_view()),
    path("staff/pages/<slug:slug>/preview-link/", staff.PreviewLinkView.as_view()),
    path("staff/pages/<slug:slug>/media/<str:kind>/", staff.MediaUploadView.as_view()),
    path("staff/pages/<slug:slug>/media/<str:kind>/order/", staff.MediaOrderView.as_view()),
    path("staff/media/<str:kind>/<int:pk>/", staff.MediaItemView.as_view()),
    path("health/", views.HealthView.as_view()),
    path("tiers/", views.TierListView.as_view()),
    path("options/", views.OptionsView.as_view()),
    path("orders/", views.OrderCreateView.as_view()),
    path("orders/<str:reference>/photos/", views.OrderPhotoUploadView.as_view()),
    path("orders/<str:reference>/videos/", views.OrderVideoUploadView.as_view()),
    path("pages/", views.PageCreateView.as_view()),
    path("pages/<slug:slug>/", views.PageDetailView.as_view()),
    path("pages/<slug:slug>/photos/", views.PhotoUploadView.as_view()),
    path("pages/<slug:slug>/photos/<int:photo_id>/", views.PhotoDeleteView.as_view()),
]
