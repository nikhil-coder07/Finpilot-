from rest_framework.decorators import api_view
from rest_framework.response import Response
from .db import db, users_collection, expenses_collection, goals_collection
from .auth import get_user_from_token
from bson import ObjectId          # FIX: was imported a second time before delete_goal
from datetime import datetime, timedelta  # FIX: was imported again inside goal_status
import bcrypt
import jwt
from sklearn.linear_model import LinearRegression
import numpy as np
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt

SECRET_KEY = "finpilot_secret"

# ---------------- FOOD DATA ----------------
# FIX: was defined after a return statement inside compare_goals (unreachable dead code).
# Moved to module level so food_cost() can actually access it.

FOOD_DATA = {
    "biryani": {
        "ingredients": {"rice": 100, "chicken": 200, "spices": 50},
        "hotel_price": 250
    },
    "pizza": {
        "ingredients": {"base": 80, "cheese": 120, "toppings": 100},
        "hotel_price": 300
    },
    "burger": {
        "ingredients": {"bun": 30, "patty": 70, "extras": 50},
        "hotel_price": 150
    }
}
# ---------------- AUTH ----------------

@csrf_exempt
@api_view(['POST'])
def register_user(request):
    data = request.data

    name = data.get("name")
    email = data.get("email")
    password = data.get("password")

    if not name or not email or not password:
        return Response({"error": "All fields required"}, status=400)

    if users_collection.find_one({"email": email}):
        return Response({"error": "Email already exists"}, status=400)

    hashed_pw = bcrypt.hashpw(password.encode(), bcrypt.gensalt())

    users_collection.insert_one({
        "name": name,
        "email": email,
        "password": hashed_pw,
        "created_at": datetime.utcnow()
    })

    return Response({"message": "User registered successfully"})
@api_view(['POST'])
def login_user(request):
    data = request.data

    email = data.get("email")
    password = data.get("password")

    user = users_collection.find_one({"email": email})

    if not user:
        return Response({"error": "User not found"}, status=404)

    if not bcrypt.checkpw(password.encode(), user["password"]):
        return Response({"error": "Invalid password"}, status=400)

    payload = {
        "user_id": str(user["_id"]),
        "email": user["email"],
        "exp": datetime.utcnow() + timedelta(days=1)
    }

    token = jwt.encode(payload, SECRET_KEY, algorithm="HS256")

    return Response({"token": token})

# ---------------- EXPENSE ----------------

@api_view(['POST'])
def add_expense(request):
    user, error = get_user_from_token(request)
    if error:
        return error

    data = request.data

    expenses_collection.insert_one({
        "user_id": user["user_id"],
        "amount": data.get("amount"),
        "category": data.get("category"),
        "location": data.get("location"),
        "date": data.get("date"),
        "note": data.get("note")
    })

    return Response({"message": "Expense added"})


@api_view(['POST'])
def get_expenses(request):
    user, error = get_user_from_token(request)
    if error:
        return error

    expenses = list(expenses_collection.find({"user_id": user["user_id"]}))

    for e in expenses:
        e["_id"] = str(e["_id"])

    return Response(expenses)


@api_view(['POST'])
def delete_expense(request):
    user, error = get_user_from_token(request)
    if error:
        return error

    expenses_collection.delete_one({
        "_id": ObjectId(request.data.get("expense_id")),
        "user_id": user["user_id"]
    })

    return Response({"message": "Deleted"})

# ---------------- GOALS ----------------

@api_view(['POST'])
def create_goal(request):
    user, error = get_user_from_token(request)
    if error:
        return error

    data = request.data

    goals_collection.insert_one({
        "user_id": user["user_id"],
        "goal_name": data.get("goal_name"),
        "target_amount": float(data.get("target_amount", 0)),
        "saved_amount": float(data.get("saved_amount", 0)),
        "deadline": data.get("deadline"),
        "created_at": datetime.utcnow()
    })

    return Response({"message": "Goal created"})


@api_view(['POST'])
def goal_status(request):
    user, error = get_user_from_token(request)
    if error:
        return error

    goals = list(goals_collection.find({"user_id": user["user_id"]}))

    if not goals:
        return Response({"message": "No goals found"})

    result = []

    for goal in goals:
        target = goal["target_amount"]
        saved = goal["saved_amount"]
        remaining = target - saved

        deadline = datetime.strptime(goal["deadline"], "%Y-%m-%d")
        today = datetime.utcnow()

        days_left = max((deadline - today).days, 1)
        progress = (saved / target) * 100 if target > 0 else 0
        daily = remaining / days_left

        result.append({
            "_id": str(goal["_id"]),
            "goal_name": goal["goal_name"],
            "saved": saved,
            "target": target,
            "remaining": remaining,
            "days_left": days_left,
            "progress": round(progress, 2),
            "daily": round(daily, 2)
        })

    return Response(result)


@api_view(['POST'])
def add_savings(request):
    user, error = get_user_from_token(request)
    if error:
        return error

    amount = float(request.data.get("amount", 0))

    goal = goals_collection.find_one({"user_id": user["user_id"]})

    if not goal:
        return Response({"error": "No goal found"})

    new_saved = goal["saved_amount"] + amount

    goals_collection.update_one(
        {"user_id": user["user_id"]},
        {"$set": {"saved_amount": new_saved}}
    )

    return Response({"message": "Savings added", "new_saved": new_saved})


@api_view(['POST'])
def delete_goal(request):
    user, error = get_user_from_token(request)
    if error:
        return error

    goal_id = request.data.get("goal_id")

    goals_collection.delete_one({
        "_id": ObjectId(goal_id),
        "user_id": user["user_id"]
    })

    return Response({"message": "Goal deleted"})


@api_view(['POST'])
def update_goal(request):
    user, error = get_user_from_token(request)
    if error:
        return error

    goal_id = request.data.get("goal_id")
    new_amount = float(request.data.get("saved_amount", 0))

    goals_collection.update_one(
        {"_id": ObjectId(goal_id), "user_id": user["user_id"]},
        {"$set": {"saved_amount": new_amount}}
    )

    return Response({"message": "Goal updated"})


@api_view(['POST'])
def compare_goals(request):
    user, error = get_user_from_token(request)
    if error:
        return error

    goals = list(goals_collection.find({"user_id": user["user_id"]}))

    if not goals:
        return Response({"message": "No goals"})

    # FIX: was only returning the single best goal; frontend compare table expects
    # a full list per goal with _id, goal_name, target, saved, progress fields.
    result = []
    for g in goals:
        target = g["target_amount"]
        saved = g["saved_amount"]
        progress = round((saved / target) * 100, 2) if target > 0 else 0

        result.append({
            "_id": str(g["_id"]),
            "goal_name": g["goal_name"],
            "target": target,
            "saved": saved,
            "progress": progress
        })

    return Response(result)

# ---------------- ANALYTICS ----------------

def safe_float(value):
    try:
        v = str(value).strip()
        return float(v) if v else 0
    except Exception:
        return 0


@api_view(['POST'])
def financial_advice(request):
    user, error = get_user_from_token(request)
    if error:
        return error

    expenses = list(expenses_collection.find({"user_id": user["user_id"]}))

    total_spent = 0

    for exp in expenses:
        total_spent += safe_float(exp.get("amount"))

    income = 50000   # you can make dynamic later
    saved = income - total_spent
    remaining = saved

    # 💡 smarter advice
    if total_spent > 0.7 * income:
        advice = "⚠️ You are spending too much"
    else:
        advice = "✅ Spending is under control"

    return Response({
        "total_spent": total_spent,
        "saved": saved,
        "remaining": remaining,
        "advice": advice
    })

@api_view(['POST'])
def location_report(request):
    user, error = get_user_from_token(request)
    if error:
        return error

    expenses = list(expenses_collection.find({"user_id": user["user_id"]}))

    data = {}
    for e in expenses:
        loc = e.get("location", "unknown")
        amt = safe_float(e.get("amount"))
        data[loc] = data.get(loc, 0) + amt

    max_loc = max(data, key=data.get) if data else None

    return Response({
        "location_spending": data,
        "most_expensive_location": max_loc
    })


@api_view(['POST'])
def survival_prediction(request):
    user, error = get_user_from_token(request)
    if error:
        return error

    expenses = list(expenses_collection.find({"user_id": user["user_id"]}))

    if not expenses:
        return Response({"message": "No data"})

    total = sum(safe_float(e.get("amount")) for e in expenses)
    avg = total / len(expenses)

    # FIX: was hardcoded to 5000; now accepts from request with a sensible fallback
    remaining_balance = safe_float(request.data.get("balance", 5000))
    days = remaining_balance / avg if avg > 0 else 0

    return Response({
        "average_daily_spend": round(avg, 2),
        "estimated_days_left": round(days, 2)
    })


@api_view(['POST'])
def spending_insights(request):
    user, error = get_user_from_token(request)
    if error:
        return error

    expenses = list(expenses_collection.find({"user_id": user["user_id"]}))

    total = 0
    data = {}

    for e in expenses:
        cat = e.get("category", "other")
        amt = safe_float(e.get("amount"))
        total += amt
        data[cat] = data.get(cat, 0) + amt

    percent = {
        k: round((v / total) * 100, 2) for k, v in data.items()
    } if total > 0 else {}

    return Response({"total": total, "category": data, "percentage": percent})


@api_view(['POST'])
def budget_alert(request):
    user, error = get_user_from_token(request)
    if error:
        return error

    budget = safe_float(request.data.get("budget"))
    expenses = list(expenses_collection.find({"user_id": user["user_id"]}))
    total = sum(safe_float(e.get("amount")) for e in expenses)

    if total > budget:
        status = "⚠️ Budget exceeded"
    elif total > 0.8 * budget:
        status = "⚠️ Near limit"
    else:
        status = "✅ Safe"

    return Response({"budget": budget, "spent": total, "status": status})

@api_view(['POST'])
def ai_prediction(request):
    user, error = get_user_from_token(request)
    if error:
        return error

    expenses = list(expenses_collection.find({"user_id": user["user_id"]}))

    if len(expenses) < 2:
        return Response({"message": "Not enough data for prediction"})

    # 🔥 Prepare data
    amounts = []
    days = []

    for i, exp in enumerate(expenses):
        amt = safe_float(exp.get("amount"))
        amounts.append(amt)
        days.append(i)

    X = np.array(days).reshape(-1, 1)
    y = np.array(amounts)

    # 🔥 Train model
    model = LinearRegression()
    model.fit(X, y)

    # 🔮 Predict next day spending
    next_day = np.array([[len(days)]])
    prediction = model.predict(next_day)[0]

    # 📊 Category analysis
    category_data = {}
    for e in expenses:
        cat = e.get("category", "other")
        amt = safe_float(e.get("amount"))
        category_data[cat] = category_data.get(cat, 0) + amt

    top_category = max(category_data, key=category_data.get)

    # 💡 Smart suggestion
    if prediction > 500:
        advice = f"⚠️ You may overspend tomorrow. Reduce {top_category}"
    else:
        advice = "✅ Spending looks under control"

    return Response({
        "predicted_spending": round(prediction, 2),
        "top_category": top_category,
        "advice": advice
    })
@api_view(['GET'])
def protected_test(request):
    user, error = get_user_from_token(request)
    if error:
        return error
    return Response({"message": "Access granted", "user": user})

# ---------------- FOOD COST ----------------
# FIX: was defined after a return statement inside compare_goals so it never existed.
# Now correctly defined at module level and can access FOOD_DATA above.

@api_view(['POST'])
def food_cost(request):
    food = request.data.get("food", "").lower()
    people = int(request.data.get("people", 1))

    if food in FOOD_DATA:
        data = FOOD_DATA[food]
        home_cost = sum(data["ingredients"].values()) * people
        hotel_cost = data["hotel_price"] * people

        return Response({
            "type": "simple",
            "food": food,
            "home_cost": home_cost,
            "hotel_cost": hotel_cost,
            "suggestion": "Cook at home 🏠" if home_cost < hotel_cost else "Order online 🍔"
        })

    return Response({
        "type": "ai",
        "message": "Food not in database — AI needed"
    })
from django.shortcuts import render

def serve_index(request):
    return render(request, 'index.html')

def serve_dashboard(request):
    return render(request, 'dashboard.html')

def serve_register(request):
    return render(request, 'register.html')

@api_view(['POST'])
def chart_data(request):
    user, error = get_user_from_token(request)
    if error:
        return error

    expenses = list(expenses_collection.find({"user_id": user["user_id"]}))

    category_data = {}

    for exp in expenses:
        category = exp.get("category", "other")
        amount = safe_float(exp.get("amount"))

        category_data[category] = category_data.get(category, 0) + amount

    return Response({
        "labels": list(category_data.keys()),
        "values": list(category_data.values())
    })
from django.http import JsonResponse

from django.views.decorators.csrf import csrf_exempt
@csrf_exempt
@api_view(['POST'])
def ai_insights(request):
    data = request.data
    spending = float(data.get("spending", 0))

    insights = []

    if spending > 1000:
        insights.append("⚠️ High spending detected")
    else:
        insights.append("✅ Spending is under control")

    if spending > 500:
        insights.append("📉 Try reducing unnecessary expenses")

    if spending < 300:
        insights.append("💰 Great savings habit")

    insights.append("🤖 AI analyzed your financial behavior")

    return JsonResponse({
        "insights": "\n".join(insights)
    })