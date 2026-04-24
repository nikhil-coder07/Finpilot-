from django.contrib import admin
from django.urls import path
from core.views import (
    compare_goals, register_user, login_user,
    protected_test, add_expense, get_expenses, delete_expense,
    create_goal, financial_advice, location_report, survival_prediction,
    spending_insights, budget_alert, ai_prediction, goal_status,
    add_savings, delete_goal, update_goal, food_cost,
    serve_index, serve_dashboard, serve_register, chart_data,ai_insights
)


urlpatterns = [
    path('', serve_index),
    path('dashboard/', serve_dashboard),
    path('register/', serve_register),
    path('admin/', admin.site.urls),
    path('login/', login_user),
    path('protected/', protected_test),
    path('add-expense/', add_expense),
    path('my-expenses/', get_expenses),
    path('delete-expense/', delete_expense),
    path('create-goal/', create_goal),
    path('financial-advice/', financial_advice),
    path('location-report/', location_report),
    path('survival-prediction/', survival_prediction),
    path('spending-insights/', spending_insights),
    path('budget-alert/', budget_alert),
    path('ai-prediction/', ai_prediction),
    path('goal-status/', goal_status),
    path('add-savings/', add_savings),
    path('delete-goal/', delete_goal),
    path('update-goal/', update_goal),
    path('compare-goals/', compare_goals),
    path('food-cost/', food_cost),
     path('ai-insights/', ai_insights),
    # ✅ FIXED LINE
    path('chart-data/', chart_data),
]
