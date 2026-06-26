from django.urls import path

from . import views

app_name = 'commerce'

urlpatterns = [
    path('', views.dashboard, name='dashboard'),
    path('categories/', views.CategoryListView.as_view(), name='category_list'),
    path('categories/nouveau/', views.CategoryCreateView.as_view(), name='category_create'),
    path('categories/<int:pk>/modifier/', views.CategoryUpdateView.as_view(), name='category_update'),
    path('categories/<int:pk>/supprimer/', views.CategoryDeleteView.as_view(), name='category_delete'),
    path('produits/', views.ProductListView.as_view(), name='product_list'),
    path('produits/nouveau/', views.ProductCreateView.as_view(), name='product_create'),
    path('produits/<int:pk>/modifier/', views.ProductUpdateView.as_view(), name='product_update'),
    path('produits/<int:pk>/supprimer/', views.ProductDeleteView.as_view(), name='product_delete'),
    path('fournisseurs/', views.SupplierListView.as_view(), name='supplier_list'),
    path('fournisseurs/nouveau/', views.SupplierCreateView.as_view(), name='supplier_create'),
    path('fournisseurs/<int:pk>/modifier/', views.SupplierUpdateView.as_view(), name='supplier_update'),
    path('fournisseurs/<int:pk>/supprimer/', views.SupplierDeleteView.as_view(), name='supplier_delete'),
    path('clients/', views.CustomerListView.as_view(), name='customer_list'),
    path('clients/nouveau/', views.CustomerCreateView.as_view(), name='customer_create'),
    path('clients/<int:pk>/modifier/', views.CustomerUpdateView.as_view(), name='customer_update'),
    path('clients/<int:pk>/supprimer/', views.CustomerDeleteView.as_view(), name='customer_delete'),
    path('achats/commandes/', views.order_list, {'kind': 'purchase'}, name='purchase_order_list'),
    path('achats/commandes/nouveau/', views.save_order, {'kind': 'purchase'}, name='purchase_order_create'),
    path('achats/commandes/<int:pk>/', views.order_detail, {'kind': 'purchase'}, name='purchase_order_detail'),
    path('achats/commandes/<int:pk>/modifier/', views.save_order, {'kind': 'purchase'}, name='purchase_order_update'),
    path('achats/commandes/<int:pk>/confirmer/', views.confirm_order, {'kind': 'purchase'}, name='purchase_order_confirm'),
    path('achats/commandes/<int:pk>/facturer/', views.generate_invoice, {'kind': 'purchase'}, name='supplier_invoice_generate'),
    path('ventes/commandes/', views.order_list, {'kind': 'sales'}, name='sales_order_list'),
    path('ventes/commandes/nouveau/', views.save_order, {'kind': 'sales'}, name='sales_order_create'),
    path('ventes/commandes/<int:pk>/', views.order_detail, {'kind': 'sales'}, name='sales_order_detail'),
    path('ventes/commandes/<int:pk>/modifier/', views.save_order, {'kind': 'sales'}, name='sales_order_update'),
    path('ventes/commandes/<int:pk>/confirmer/', views.confirm_order, {'kind': 'sales'}, name='sales_order_confirm'),
    path('ventes/commandes/<int:pk>/facturer/', views.generate_invoice, {'kind': 'sales'}, name='customer_invoice_generate'),
    path('factures/fournisseurs/', views.invoice_list, {'kind': 'supplier'}, name='supplier_invoice_list'),
    path('factures/fournisseurs/<int:pk>/', views.invoice_detail, {'kind': 'supplier'}, name='supplier_invoice_detail'),
    path('factures/fournisseurs/<int:pk>/imprimer/', views.invoice_print, {'kind': 'supplier'}, name='supplier_invoice_print'),
    path('factures/clients/', views.invoice_list, {'kind': 'customer'}, name='customer_invoice_list'),
    path('factures/clients/<int:pk>/', views.invoice_detail, {'kind': 'customer'}, name='customer_invoice_detail'),
    path('factures/clients/<int:pk>/imprimer/', views.invoice_print, {'kind': 'customer'}, name='customer_invoice_print'),
    path('stocks/mouvements/', views.stock_movements, name='stock_movements'),
]
