
import sqlite3
import requests  # Add this at the top of your file
import requests
from flask import Flask, render_template, request, jsonify, redirect, url_for, session
from werkzeug.security import generate_password_hash
from werkzeug.security import check_password_hash
from meal_recommendation import recommend_balanced_meal
from flask_sqlalchemy import SQLAlchemy
from datetime import datetime
from difflib import get_close_matches 

import certifi

import pickle
import pandas as pd
import re
import openai
from flask_cors import CORS
import os

API_KEY = "f486a803f3b74cda9bfb7b6fa3eaa8ad"
API_URL = "https://api.spoonacular.com/recipes/random"

SPOONACULAR_API_KEY = '935bd30f49a94a2b958127f497741a6f'
SPOONACULAR_API_URL = 'https://api.spoonacular.com/recipes/complexSearch'

app = Flask(__name__)
CORS(app)
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///meal_planner.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
db = SQLAlchemy(app)


datasetmeal = pd.read_csv("meals.csv")

openai.api_key_path = "config/openai_key.txt"
openai.api_key = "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"
file_path = "Server/datasets/cancer_patient_nutrition_10000_rows.csv"
dataset = pd.read_csv("Server/datasets/cancer_patient_nutrition_data.csv")

df = pd.read_csv(file_path)
print(df.head())

print("Dataset Loaded Successfully!")  # Debugging
print("Dataset Shape:", df.shape)
print("Dataset Columns:", df.columns)

# Load the saved model and label encoders
with open('models/nutrition_model.pkl', 'rb') as model_file:
    nutrition_model = pickle.load(model_file)

with open('models/breakfast_model.pkl', 'rb') as model_file:
    breakfast_model = pickle.load(model_file)

with open('models/lunch_model.pkl', 'rb') as model_file:
    lunch_model = pickle.load(model_file)

with open('models/dinner_model.pkl', 'rb') as model_file:
    dinner_model = pickle.load(model_file)

with open('models/label_encoders.pkl', 'rb') as encoder_file:
    label_encoders = pickle.load(encoder_file)


# ✅ Step 1: API Configuration (Replace with your API Key)

def fetch_meals(meal_type, count=7):
    """Fetch multiple meals from the Spoonacular API for a given meal type."""
    
    params = {
        "apiKey": API_KEY,
        "number": count,  # Fetch multiple meals
        "tags": meal_type  # Specify meal type (e.g., "breakfast", "lunch", "dinner")
    }

    try:
        response = requests.get(API_URL, params=params, verify=False)
         # print(certifi.where())
        if response.status_code == 200:
            data = response.json()
            if "recipes" in data:
                meals = []
                for recipe in data["recipes"]:
                    meals.append({
                        "meal": recipe["title"],
                        "image": recipe.get("image"),
                        "readyInMinutes": recipe.get("readyInMinutes"),
                        "servings": recipe.get("servings"),
                        "sourceUrl": recipe.get("sourceUrl"),
                        "nutrition": {
                            "Calories": recipe.get("healthScore", "N/A"),
                            "Vegetarian": recipe.get("vegetarian", False),
                            "GlutenFree": recipe.get("glutenFree", False),
                            "DairyFree": recipe.get("dairyFree", False),
                        }
                    })
                return meals
            else:
                return None  # No recipes found
        
        elif response.status_code == 403:
            print("🚨 ERROR: Invalid API key or request limit exceeded!")
            return {"error": "Invalid API key or exceeded request limit."}
        
        else:
            print(f"⚠️ API request failed with status code {response.status_code}")
            return None  

    except requests.exceptions.RequestException as e:
        print(f"⚠️ Error fetching meals: {e}")
        return None

# ✅ Step 4: Generate a 7-Day Meal Plan
def generate_unique_meal_plan():
    """Fetch different meals for breakfast, lunch, and dinner each day."""
    
    print("🔄 Fetching meals...")

    breakfasts = fetch_meals("breakfast", 7)
    lunches = fetch_meals("lunch", 7)
    dinners = fetch_meals("dinner", 7)

    if not breakfasts or not lunches or not dinners:
        return {"error": "Failed to fetch meals from API"}

    # ✅ Step 5: Assign Unique Meals to Each Day
    meal_plan = []
    for i in range(7):
        meal_plan.append({
            "Day": i + 1,
            "Breakfast": breakfasts[i],
            "Lunch": lunches[i],
            "Dinner": dinners[i]
        })

    return meal_plan

# ✅ Step 6: API Endpoint to Fetch Meal Plan
@app.route('/get_meal_plan', methods=['GET'])
def get_meal_plan():
    """API endpoint to get a dynamically generated 7-day meal plan."""
    meal_plan = generate_unique_meal_plan()
    return jsonify(meal_plan)


class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    age = db.Column(db.Integer, nullable=False)
    gender = db.Column(db.String(10), nullable=False)
    cancer_type = db.Column(db.String(50), nullable=False)
    cancer_stage = db.Column(db.String(20), nullable=False)
    treatment_type = db.Column(db.String(50), nullable=False)
    treatment_stage = db.Column(db.String(50), nullable=False)
    activity_level = db.Column(db.String(20), nullable=False)
    food_preference = db.Column(db.String(50), nullable=False)
    allergy = db.Column(db.String(50), nullable=True)
    ethnicity = db.Column(db.String(50), nullable=False)
    side_effect = db.Column(db.String(50), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class MealPlan(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    day = db.Column(db.Integer)  # Day 1 to Day 7
    breakfast = db.Column(db.String(255))
    lunch = db.Column(db.String(255))
    dinner = db.Column(db.String(255))

# Create the tables
with app.app_context():
    db.create_all()

# ------------------- Load Dataset ------------------- #
def find_best_meal_plan(user_data):
    """Generate a 7-day meal plan ensuring variety from dataset."""

    print("🔎 Debug: find_best_meal_plan() called with:", user_data)

    # Ensure user input is formatted correctly
    user_data["cancer_type"] = user_data["cancer_type"].strip().lower()
    user_data["food_preference"] = user_data["food_preference"].strip().lower()
    user_data["ethnicity"] = user_data["ethnicity"].strip().lower()

    print("✅ User data cleaned:", user_data)

    # Apply filtering
    filtered_data = dataset[
        (dataset["Gender"] == user_data["gender"]) &  
        (dataset["Cancer_Type"] == user_data["cancer_type"]) &  
        (dataset["Cancer_Stage"] == user_data["cancer_stage"]) &  
        (dataset["Treatment_Type"] == user_data["treatment_type"]) &  
        (dataset["Activity_Level"] == user_data["activity_level"]) &  
        (dataset["Food_Preference"].str.contains(user_data["food_preference"], na=False, case=False)) &  
        (dataset["Ethnicity"].str.contains(user_data["ethnicity"], na=False, case=False))  
    ]

    print("🔎 Filtered Data Shape:", filtered_data.shape)
    print("🔎 Filtered Data Preview:\n", filtered_data.head())

    # If fewer than 7 meals matched, fill with random meals
    if len(filtered_data) < 7:
        print(f"⚠️ Only {len(filtered_data)} meals matched. Adding random meals.")
        extra_meals = dataset.sample(n=(7 - len(filtered_data)), replace=False)
        filtered_data = pd.concat([filtered_data, extra_meals])

    # Shuffle dataset to ensure variety
    filtered_data = filtered_data.sample(frac=1).reset_index(drop=True)

    # Select exactly 7 unique meals
    selected_meals = filtered_data.iloc[:7].reset_index(drop=True)

    print("✅ Selected 7 Unique Meals:", selected_meals)

    # Generate meal plan
    meal_plan = []
    for i in range(7):
        meal = selected_meals.iloc[i]
        meal_plan.append({
            "Breakfast": meal["Breakfast"],
            "Lunch": meal["Lunch"],
            "Dinner": meal["Dinner"]
        })

    print("✅ Generated 7-Day Meal Plan:", meal_plan)  # Debugging
    return meal_plan  # Return list of 7 different meals
 #------------------- API Endpoints ------------------- #


@app.route("/chatbot", methods=["POST"])
def chatbot():
    data = request.get_json()
    user_message = data.get("message", "")

    try:
        response = openai.ChatCompletion.create(
            model="gpt-3.5-turbo",  # or "gpt-4" if you have access
            messages=[
                {"role": "system", "content": "You are a helpful nutritionist AI that gives personalized meal and health advice."},
                {"role": "user", "content": user_message}
            ],
            max_tokens=200,
            temperature=0.7
        )
        reply = response['choices'][0]['message']['content']
        return jsonify({"reply": reply})

    except Exception as e:
        return jsonify({"reply": "Sorry, I couldn't process that request right now."})

@app.route('/add_user', methods=['POST'])
def add_user():
    data = request.json

    new_user = User(
        name=data["name"],
        age=data["age"],
        gender=data["gender"],
        cancer_type=data["cancer_type"],
        cancer_stage=data["cancer_stage"],
        treatment_type=data["treatment_type"],
        treatment_stage=data["treatment_stage"],
        activity_level=data["activity_level"],
        food_preference=data["food_preference"],
        allergy=data.get("allergy"),
        ethnicity=data["ethnicity"],
        side_effect=data.get("side_effect")
    )
    
    db.session.add(new_user)
    db.session.commit()

    # Generate 7-day meal plan based on user data
    meal_plan = find_best_meal_plan(data)
    
    if meal_plan is not None:
        for i, day_meal in enumerate(meal_plan):
            new_meal = MealPlan(
                user_id=new_user.id,
                day=i + 1,
                breakfast=day_meal["Breakfast"],
                lunch=day_meal["Lunch"],
                dinner=day_meal["Dinner"]
            )
            db.session.add(new_meal)
        db.session.commit()
        
    # Redirect the user to the meal plan page instead of returning JSON
    return redirect(url_for('meal_plan', user_id=new_user.id))
@app.route('/generate-meal-plan', methods=['POST'])
def generate_meal_plan():
    # Determine if the request is JSON or Form
    if request.is_json:
        user_data = request.get_json()
    else:
        user_data = request.form

    print("\n🚀 User Data Received:", user_data)

    # Use `.get()` to avoid KeyErrors
    gender = user_data.get('gender')
    cancer_type = user_data.get('cancer_type')
    cancer_stage = user_data.get('cancer_stage')
    activity_level = user_data.get('activity_level')
    food_preference = user_data.get('food_preference')
    treatment_type = user_data.get('treatment_type')
    ethnicity = user_data.get('ethnicity')

    # Normalize cancer stage
    cancer_stage_map = {
        "Stage IV": "Stage 4",
        "Stage III": "Stage 3",
        "Stage II": "Stage 2",
        "Stage I": "Stage 1"
    }
    user_stage = cancer_stage_map.get(cancer_stage, cancer_stage)

    # Normalize food preference
    food_pref_map = {
        "Vegan": "Vegetarian"
    }
    user_pref = food_pref_map.get(food_preference, food_preference)

    # Treatment type fallback (since "Hormone Therapy" isn't in your dataset)
    valid_treatments = dataset["Treatment_Type"].str.lower().unique()
    treatment_match = treatment_type.lower() if treatment_type and treatment_type.lower() in valid_treatments else None

    # Begin filtering
    filtered_data = dataset[
        (dataset["Gender"].str.lower() == gender.lower()) &
        (dataset["Cancer_Type"].str.contains(cancer_type, case=False, na=False)) &
        (dataset["Cancer_Stage"].str.lower() == user_stage.lower()) &
        (dataset["Activity_Level"].str.lower() == activity_level.lower()) &
        (dataset["Food_Preference"].str.lower() == user_pref.lower()) &
        (dataset["Ethnicity"].str.contains(ethnicity, case=False, na=False))
    ]

    if treatment_match:
        filtered_data = filtered_data[
            dataset["Treatment_Type"].str.lower() == treatment_match
        ]
    else:
        print("⚠️ Treatment type not found in dataset. Skipping treatment filter.")

    # Check results
    if filtered_data.empty:
        print("\n⚠️ No matching meals found. Filtered data is empty.")
        return jsonify({"error": "No matching meals found for the given criteria."}), 404

    # Sample and assign days
    weekly_meals = filtered_data.sample(n=7, replace=(len(filtered_data) < 7), random_state=42)
    days_of_week = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']
    weekly_meals = weekly_meals.copy()
    weekly_meals['Day'] = days_of_week

    result = weekly_meals[['Day', 'Breakfast', 'Lunch', 'Dinner']].to_dict(orient='records')
    return jsonify(result)



# SPOONACULAR_API_KEY = " 935bd30f49a94a2b958127f497741a6f"  # Replace with your API key
# SPOONACULAR_API_URL = "https://api.spoonacular.com/recipes/complexSearch"
@app.route('/search_recipe', methods=['GET'])
def search_recipe():
    recipe_name = request.args.get('recipe_name')

    if not recipe_name:
        return jsonify({'error': 'Recipe name is required'}), 400

    params = {
        'apiKey': SPOONACULAR_API_KEY,
        'query': recipe_name,
        'number': 5,
        'minProtein': 10,
        'addRecipeNutrition': True,
        'excludeIngredients': 'spicy,chili,pepper,fried,alcohol,caffeine',
        'intolerances': 'lactose,gluten',
        
    }

    response = requests.get(SPOONACULAR_API_URL, params=params)

    if response.status_code == 200:
        recipes = response.json().get('results', [])
        if recipes:
            detailed_recipes = []

            for recipe in recipes:
                recipe_id = recipe['id']
                details_url = f"https://api.spoonacular.com/recipes/{recipe_id}/information"
                details_params = {'apiKey': SPOONACULAR_API_KEY}
                details_response = requests.get(details_url, params=details_params)

                if details_response.status_code == 200:
                    detailed_recipe = details_response.json()
                    ingredients = [
                        ingredient.get('original') for ingredient in detailed_recipe.get('extendedIngredients', [])
                    ]

                    nutrition = detailed_recipe.get('nutrition', {}).get('nutrients', [])
                    calories = next((item['amount'] for item in nutrition if item['name'] == 'Calories'), 'N/A')
                    protein = next((item['amount'] for item in nutrition if item['name'] == 'Protein'), 'N/A')

                    detailed_recipes.append({
                        'title': detailed_recipe.get('title'),
                        'image': detailed_recipe.get('image'),
                        'ingredients': ingredients,
                        'calories': calories,
                        'protein': protein,
                        'instructions': detailed_recipe.get('instructions'),
                        'sourceUrl': detailed_recipe.get('sourceUrl')
                    })
                else:
                    return jsonify({'error': 'Failed to fetch detailed recipe information'}), 500

            return jsonify(detailed_recipes)
        else:
            return jsonify({'message': 'No recipes found for the given name'}), 404
    else:
        return jsonify({'error': 'Failed to fetch recipes from Spoonacular API'}), 500

# @app.route('/get_meal_plan/<int:user_id>', methods=['GET'])
# def get_meal_plan(user_id):
#     """ Get meal plan for a user """
#     user = User.query.get(user_id)
#     if not user:
#         return jsonify({"error": "User not found"}), 404

#     meal_plans = MealPlan.query.filter_by(user_id=user_id).all()
#     return jsonify([{
#         "day": meal.day,
#         "breakfast": meal.breakfast,
#         "lunch": meal.lunch,
#         "dinner": meal.dinner
#     } for meal in meal_plans])


@app.route('/chat', methods=['POST'])
def chat():
    # Get the user message from the JSON payload
    data = request.get_json()
    user_message = data.get("message")

    if not user_message:
        return jsonify({"error": "No message provided"}), 400

    # Call the OpenAI API to get a response
    try:
        response = openai.ChatCompletion.create(
            model="gpt-3.5-turbo",  # or any available model you prefer
            messages=[
                {"role": "system", "content": "You are a helpful assistant."},
                {"role": "user", "content": user_message}
            ],
            temperature=0.7  # adjust temperature for creativity
        )
        chatbot_reply = response.choices[0].message.content.strip()
        return jsonify({"reply": chatbot_reply})
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route('/meal_plan/<int:user_id>')
def meal_plan(user_id):
    # Retrieve the meal plans for the user ordered by day
    meal_plans = MealPlan.query.filter_by(user_id=user_id).order_by(MealPlan.day).all()
    if not meal_plans:
        return "No meal plan found", 404
    return render_template('meal_plan.html', meal_plans=meal_plans)



# @app.route('/get_meal_recommendation', methods=['POST'])
# def get_meal_recommendation():
#     logged_meal = request.json.get('logged_meal')
#     logged_side_effect = request.json.get('side_effect')

#     # Generate meal based on logged meal (use the nutrition model)
#     # Assuming 'logged_meal' has the required features for prediction
#     generated_meal = nutrition_model.predict([[
#         logged_meal['Energy_kcal'], logged_meal['Carbs_g'], logged_meal['Protein_g'], 
#         logged_meal['Calcium_mg'], logged_meal['Thiamin_mg'], logged_meal['Niacin_mg']
#     ]])

#     # Calculate nutrient deviations
#     deviations = calculate_nutrient_deviation(logged_meal, generated_meal[0])

#     # Suggest a meal to balance nutrient intake
#     possible_meals = []  # This should be populated with meal options from your dataset
#     balanced_meal = suggest_meal_to_balance_nutrients(deviations, possible_meals)

#     store_balanced_meal_in_db(balanced_meal)

#     # Suggest a meal based on side effect (if applicable)
#     if logged_side_effect:
#         side_effect_meal = suggest_meal_based_on_side_effect(logged_side_effect, possible_meals)
#     else:
#         side_effect_meal = None

#     return jsonify({
#         'balanced_meal_suggestion': balanced_meal,
#         'side_effect_meal_suggestion': side_effect_meal,
#         'nutrient_deviations': deviations
#     })


def get_db_connection():
    conn = sqlite3.connect('nutrition.db')
    conn.row_factory = sqlite3.Row  # Access rows as dictionaries
    return conn





app.secret_key = '42dd7f2f3027c1c264e71862ea23df35'

def store_balanced_meal_in_db(balanced_meal):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('''
        INSERT INTO balanced_meal_log (breakfast, lunch, dinner)
        VALUES (?, ?, ?)
    ''', (balanced_meal['Breakfast'], balanced_meal['Lunch'], balanced_meal['Dinner']))
    conn.commit()
    conn.close()

    

    


@app.route('/logout')
def logout():
    session.pop('user_id', None)  # Remove user ID from session
    return redirect(url_for('login'))  # Redirect to login page





# Create table for storing user profiles and meals (if not already created)
def create_tables():
    conn = get_db_connection()

    conn.execute('''CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT UNIQUE,
    password TEXT
)''')
    conn.execute('''CREATE TABLE IF NOT EXISTS user_profile (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        age INTEGER,
                        gender TEXT,
                        cancer_type TEXT,
                        cancer_stage TEXT,
                        treatment_type TEXT,
                        stage_of_treatment TEXT,
                        activity_level TEXT,
                        food_preference TEXT,
                        allergy TEXT,
                        ethnicity TEXT
                    )''')
    
    conn.execute('''CREATE TABLE IF NOT EXISTS meal_log (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        user_id INTEGER,
                        breakfast TEXT,
                        lunch TEXT,
                        dinner TEXT,
                        energy_kcal REAL,
                        carbs_g REAL,
                        protein_g REAL,
                        calcium_mg REAL,
                        thiamin_mg REAL,
                        niacin_mg REAL,
                        riboflavin_mg REAL,
                        vitamin_a_mg REAL,
                        vitamin_c_mg REAL,
                        vitamin_d_mg REAL,
                        vitamin_e_mg REAL,
                        FOREIGN KEY(user_id) REFERENCES user_profile(id)
                    )''')
    
    conn.execute("DROP TABLE IF EXISTS meal_log_new")
    conn.execute('''CREATE TABLE meal_log_new (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER,
    breakfast TEXT,
    lunch TEXT,
    dinner TEXT,
    breakfast_energy_kcal REAL,
    breakfast_carbs_g REAL,
    breakfast_protein_g REAL,
    breakfast_calcium_mg REAL,
    lunch_energy_kcal REAL,
    lunch_carbs_g REAL,
    lunch_protein_g REAL,
    lunch_calcium_mg REAL,
    dinner_energy_kcal REAL,
    dinner_carbs_g REAL,
    dinner_protein_g REAL,
    dinner_calcium_mg REAL
)''')


    conn.commit()
    conn.close()

# Call this function when the app starts
create_tables()



@app.route('/')
def home():
  
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # Check if any users exist in the database
    cursor.execute('SELECT COUNT(*) FROM users')
    user_count = cursor.fetchone()[0]
    
    if user_count == 0:
        return redirect(url_for('register'))  # Redirect to register if no users exist
    elif 'user_id' in session:
        return render_template('home.html')  # Show home page if logged in
    else:
        return redirect(url_for('login'))  # Redirect to login page if users exist but not logged in

  # Redirect to login page if not logged in
    def validate_password(password):
        # Ensure the password has at least one letter, one number, one special character, and is 8+ characters long
        if (len(password) < 8 or
        not re.search(r"[a-zA-Z]", password) or
        not re.search(r"[0-9]", password) or
        not re.search(r"[@$!%*?&]", password)):
            return False
            return True


# Load dataset
df.rename(columns={"Energy (kcal)": "Energy_kcal", "Carbohydrates (g)": "Carbohydrates_g", "Protein (g)": "Protein_g"}, inplace=True)
df["Energy_kcal"] = pd.to_numeric(df["Energy_kcal"], errors="coerce")
df["Carbohydrates_g"] = pd.to_numeric(df["Carbohydrates_g"], errors="coerce")
df["Protein_g"] = pd.to_numeric(df["Protein_g"], errors="coerce")

print(df[(df["Energy_kcal"] >= 300) & (df["Energy_kcal"] <= 400)].head())
print(df[(df["Carbohydrates_g"] >= 30) & (df["Carbohydrates_g"] <= 50)].head())
print(df[(df["Protein_g"] >= 10) & (df["Protein_g"] <= 20)].head())

# Remove NaN values
df.dropna(subset=["Energy_kcal", "Carbohydrates_g", "Protein_g"], inplace=True)

# Debug: Print dataset range
print("Energy Range:", df["Energy_kcal"].min(), "-", df["Energy_kcal"].max())
print("Carbs Range:", df["Carbohydrates_g"].min(), "-", df["Carbohydrates_g"].max())
print("Protein Range:", df["Protein_g"].min(), "-", df["Protein_g"].max())

def get_meal(energy, carbohydrates, protein):
    print(f"Filtering for: Energy {energy-150}-{energy+150}, Carbs {carbohydrates-25}-{carbohydrates+25}, Protein {protein-10}-{protein+10}")

    filtered = df[
        (df["Energy_kcal"] >= energy - 150) & (df["Energy_kcal"] <= energy + 150) &
        (df["Carbohydrates_g"] >= carbohydrates - 25) & (df["Carbohydrates_g"] <= carbohydrates + 25) &
        (df["Protein_g"] >= protein - 10) & (df["Protein_g"] <= protein + 10)
    ]

    print(f"Filtered Meals Found: {len(filtered)}")
    
    if not filtered.empty:
        meal = filtered.sample(n=1).to_dict(orient="records")[0]
        return meal
    else:
        return {"message": f"No suitable meal found. Try adjusting your inputs! (Energy: {energy}, Carbs: {carbohydrates}, Protein: {protein})"}

@app.route('/meal', methods=['POST'])
def meal_recommendation():
    req = request.get_json()
    print("Received Request:", req)  # Debug request payload

    # Extract parameters with debugging
    energy = float(req['queryResult']['parameters'].get('energy', '0'))
    carbohydrates = float(req['queryResult']['parameters'].get('carbohydrates', '0'))
    protein = float(req['queryResult']['parameters'].get('protein', '0'))

    print(f"Received Inputs -> Energy: {energy}, Carbs: {carbohydrates}, Protein: {protein}")

    meal = get_meal(energy, carbohydrates, protein)

    if "Food_Item" in meal:
        response_text = f"Try {meal['Food_Item']} - {meal['Energy_kcal']} kcal, {meal['Carbohydrates_g']}g carbs, {meal['Protein_g']}g protein."
    else:
        response_text = f"No suitable meal found. Try adjusting your inputs! (Energy: {energy}, Carbs: {carbohydrates}, Protein: {protein})"

    return jsonify({"fulfillmentText": response_text})

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']

        # Hash the password
        hashed_password = generate_password_hash(password)

        conn = get_db_connection()
        cursor = conn.cursor()

        cursor.execute('''INSERT INTO users (username, password) VALUES (?, ?)''',
                       (username, hashed_password))
        conn.commit()
        conn.close()

        return redirect(url_for('login'))  # Redirect to login after registration

    return render_template('register.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']

        conn = get_db_connection()
        cursor = conn.cursor()

        # Query the user by username
        cursor.execute('SELECT * FROM users WHERE username = ?', (username,))
        user = cursor.fetchone()

        if user and check_password_hash(user['password'], password):  # Check hashed password
            session['user_id'] = user['id']  # Store user ID in session
            return redirect(url_for('home'))  # Redirect to home page after login
        else:
            return "Invalid username or password"  # Handle login failure

    return render_template('login.html')



# Function to fetch nutrition details
daily_meal_plan = {
    "Breakfast": {
        "meal": "Smoothie",
        "energy_kcal": 216.19,
        "carbs_g": 35.96,
        "protein_g": 6.89,
        "calcium_mg": 412.33
    },
    "Lunch": {
        "meal": "Vegetable Curry, Quinoa",
        "energy_kcal": 672.97,
        "carbs_g": 112.94,
        "protein_g": 30.07,
        "calcium_mg": 779.0
    },
    "Dinner": {
        "meal": "Cereal Rice, Tuna Fish Salad",
        "energy_kcal": 677.43,
        "carbs_g": 80.32,
        "protein_g": 43.33,
        "calcium_mg": 731.1
    }
}

# Sample food database (replace with your actual data)
data = {
    "Food_Item": ["smoothie", "vegetable curry", "quinoa", "cereal rice", "tuna fish salad"],
    "Energy_kcal": [216.19, 672.97, 222.0, 300.0, 400.0],
    "Carbohydrates_g": [35.96, 112.94, 39.0, 60.0, 20.0],
    "Protein_g": [6.89, 30.07, 8.0, 10.0, 25.0],
    "Calcium_mg": [412.33, 779.0, 18.0, 50.0, 200.0]
}
df = pd.DataFrame(data)

# Function to fetch nutrition details
def get_nutrition(Food_Items):
    total_nutrition = {
        "energy_kcal": 0,
        "carbs_g": 0,
        "protein_g": 0,
        "calcium_mg": 0
    }
    
    Food_Items = Food_Items.strip().lower()  # Normalize input
    food_list = [item.strip() for item in Food_Items.split(",")]  # Split multiple items
    
    for food in food_list:
        food_data = df[df["Food_Item"] == food]

        if not food_data.empty:
            total_nutrition["energy_kcal"] += float(food_data["Energy_kcal"].values[0])
            total_nutrition["carbs_g"] += float(food_data["Carbohydrates_g"].values[0])
            total_nutrition["protein_g"] += float(food_data["Protein_g"].values[0])
            total_nutrition["calcium_mg"] += float(food_data["Calcium_mg"].values[0])

    formatted_nutrition = {key: round(value, 2) for key, value in total_nutrition.items()}
    return formatted_nutrition

# Food logging route
@app.route('/food', methods=['GET', 'POST'])
def index():
    if request.method == 'POST':
        breakfast = request.form.get('breakfast_taken')
        lunch = request.form.get('lunch_taken')

        # Store meal details with summed nutrition values
        meals = {
            "Breakfast": get_nutrition(breakfast) if breakfast else None,
            "Lunch": get_nutrition(lunch) if lunch else None
        }

        session['meals'] = meals
        session['meal_plan'] = daily_meal_plan
        session.modified = True  # Ensure session updates persist

        return redirect(url_for('result'))

    return render_template('food.html')

def calculate_totals(meals):
    total_nutrition = {
        "energy_kcal": 0,
        "carbs_g": 0,
        "protein_g": 0,
        "calcium_mg": 0
    }

    for meal in meals.values():
        if meal:
            total_nutrition["energy_kcal"] += meal["energy_kcal"]
            total_nutrition["carbs_g"] += meal["carbs_g"]
            total_nutrition["protein_g"] += meal["protein_g"]
            total_nutrition["calcium_mg"] += meal["calcium_mg"]

    return total_nutrition

def calculate_remaining_nutrition(meals, meal_plan):
    total_nutrition = calculate_totals(meals)

    # Calculate remaining nutrition for lunch and dinner
    remaining_nutrition = {
        "lunch_energy_kcal": meal_plan["Lunch"]["energy_kcal"] - total_nutrition["energy_kcal"],
        "lunch_carbs_g": meal_plan["Lunch"]["carbs_g"] - total_nutrition["carbs_g"],
        "lunch_protein_g": meal_plan["Lunch"]["protein_g"] - total_nutrition["protein_g"],
        "lunch_calcium_mg": meal_plan["Lunch"]["calcium_mg"] - total_nutrition["calcium_mg"],
        "dinner_energy_kcal": meal_plan["Dinner"]["energy_kcal"] - total_nutrition["energy_kcal"],
        "dinner_carbs_g": meal_plan["Dinner"]["carbs_g"] - total_nutrition["carbs_g"],
        "dinner_protein_g": meal_plan["Dinner"]["protein_g"] - total_nutrition["protein_g"],
        "dinner_calcium_mg": meal_plan["Dinner"]["calcium_mg"] - total_nutrition["calcium_mg"]
    }

    return remaining_nutrition
    
def suggest_balanced_lunch(remaining_nutrition):
    suggestions = []

    if remaining_nutrition["lunch_energy_kcal"] < 0:
        suggestions.append(f"You have exceeded your lunch energy needs by {-remaining_nutrition['lunch_energy_kcal']} kcal. Consider lighter options.")
    else:
        suggestions.append(f"Consider adding foods that provide at least {remaining_nutrition['lunch_energy_kcal']} kcal for lunch.")
    
    if remaining_nutrition["lunch_protein_g"] < 0:
        suggestions.append(f"You have exceeded your lunch protein needs by {-remaining_nutrition['lunch_protein_g']} g. Consider lighter options.")
    else:
        suggestions.append(f"Include a protein source to meet your needs, such as chicken or beans.")
    
    if remaining_nutrition["lunch_calcium_mg"] < 0:
        suggestions.append(f"You have exceeded your lunch calcium needs by {-remaining_nutrition['lunch_calcium_mg']} mg. Consider lighter options.")
    else:
        suggestions.append(f"Add dairy or leafy greens to meet your calcium needs for lunch.")

    return suggestions

def suggest_balanced_dinner(remaining_nutrition):
    suggestions = []

    if remaining_nutrition["dinner_energy_kcal"] < 0:
        suggestions.append(f"You have exceeded your dinner energy needs by {-remaining_nutrition['dinner_energy_kcal']} kcal. Consider lighter options.")
    else:
        suggestions.append(f"Consider adding foods that provide at least {remaining_nutrition['dinner_energy_kcal']} kcal for dinner.")
    
    if remaining_nutrition["dinner_protein_g"] < 0:
        suggestions.append(f"You have exceeded your dinner protein needs by {-remaining_nutrition['dinner_protein_g']} g. Consider lighter options.")
    else:
        suggestions.append(f"Include a protein source for dinner, such as chicken or beans.")
    
    if remaining_nutrition["dinner_calcium_mg"] < 0:
        suggestions.append(f"You have exceeded your dinner calcium needs by {-remaining_nutrition['dinner_calcium_mg']} mg. Consider lighter options.")
    else:
        suggestions.append(f"Add dairy or leafy greens to meet your calcium needs for dinner.")

    return suggestions
# Result page to show meal summary
# Result page to show meal summary
# Result page to show meal summary
# Result page to show meal summary
@app.route('/result')
def result():
    meals = session.get('meals', {})
    meal_plan = session.get('meal_plan', {})
    
    # Calculate remaining nutrition for lunch and dinner
    remaining_nutrition = calculate_remaining_nutrition(meals, meal_plan)
    lunch_suggestions = suggest_balanced_lunch(remaining_nutrition)
    dinner_suggestions = suggest_balanced_dinner(remaining_nutrition)

    return render_template('result.html', meals=meals, remaining_nutrition=remaining_nutrition, lunch_suggestions=lunch_suggestions, dinner_suggestions=dinner_suggestions)
@app.route('/profile', methods=['GET', 'POST'])
def profile_form():
    if request.method == 'POST':
        # Collect and normalize user input
        age = int(request.form['age'])
        gender = request.form['gender']
        cancer_type = request.form['cancer_type']
        cancer_stage = request.form['cancer_stage']
        treatment_type = request.form['treatment_type']
        stage_of_treatment = request.form['stage_of_treatment']
        activity_level = request.form['activity_level']
        food_preference = request.form['food_preference']
        allergy = request.form['allergy']
        ethnicity = request.form['ethnicity']

        cancer_stage_map = {
            "Stage IV": "Stage 4",
            "Stage III": "Stage 3",
            "Stage II": "Stage 2",
            "Stage I": "Stage 1"
        }
        food_pref_map = {
            "Vegan": "Vegetarian"
        }

        user_stage = cancer_stage_map.get(cancer_stage, cancer_stage)
        user_pref = food_pref_map.get(food_preference, food_preference)

        user_data = {
            "age": age,
            "gender": gender,
            "cancer_type": cancer_type,
            "cancer_stage": user_stage,
            "treatment_type": treatment_type,
            "stage_of_treatment": stage_of_treatment,
            "activity_level": activity_level,
            "food_preference": user_pref,
            "allergy": allergy,
            "ethnicity": ethnicity
        }

        # Send to meal generation endpoint
        response = requests.post('http://localhost:5000/generate-meal-plan', json=user_data)

        if response.status_code == 200:
            meal_plans = response.json()
            return render_template('meal_plan.html', meal_plans=meal_plans)
        else:
            return "Error generating meal plan", 500

    return render_template('profile_form.html')

    if request.method == 'POST':
        # Collect user input
        age = int(request.form['age'])
        gender = request.form['gender']
        cancer_type = request.form['cancer_type']
        cancer_stage = request.form['cancer_stage']
        treatment_type = request.form['treatment_type']
        stage_of_treatment = request.form['stage_of_treatment']
        activity_level = request.form['activity_level']
        food_preference = request.form['food_preference']
        allergy = request.form['allergy']
        ethnicity = request.form['ethnicity']

        # Create a DataFrame for user input
        input_data = pd.DataFrame({
            'Age': [age],
            'Gender': [gender],
            'Cancer_Type': [cancer_type],
            'Cancer_Stage': [cancer_stage],
            'Treatment_Type': [treatment_type],
            'Stage_of_Treatment': [stage_of_treatment],
            'Activity_Level': [activity_level],
            'Food_Preference': [food_preference],
            'Allergy': [allergy],
            'Ethnicity': [ethnicity],
            'Riboflavin_mg': [0],      # Add default value
            'Vitamin_A_mg': [0],       # Add default value
            'Vitamin_C_mg': [0],       # Add default value
            'Vitamin_D_mg': [0],       # Add default value
            'Vitamin_E_mg': [0],    
        })

        for col in label_encoders:
            if col in input_data.columns:  # Check if column exists
                try:
                    input_data[col] = label_encoders[col].transform(input_data[col].astype(str))
                except ValueError as e:
                    # Handle unseen labels
                    print(f"Warning: {e} - using default value for {col}")
                    input_data[col] = -1 

        # Initialize lists to store meal plans for 7 days
        meal_plans = []

        for day in range(7):  # Loop for 7 days
            # Predict meal plan for the day
            breakfast_pred = breakfast_model.predict(input_data)
            lunch_pred = lunch_model.predict(input_data)
            dinner_pred = dinner_model.predict(input_data)

            # Decode meal predictions
            breakfast_decoded = label_encoders['Breakfast'].inverse_transform(breakfast_pred)[0]
            lunch_decoded = label_encoders['Lunch'].inverse_transform(lunch_pred)[0]
            dinner_decoded = label_encoders['Dinner'].inverse_transform(dinner_pred)[0]

            # Retrieve nutrition info from the dataset
            breakfast_nutrition = get_nutrition(breakfast_decoded)
            lunch_nutrition = get_nutrition(lunch_decoded)
            dinner_nutrition = get_nutrition(dinner_decoded)

            # Store daily meal and nutrition info
            daily_meal = {
                'breakfast': breakfast_decoded,
                'lunch': lunch_decoded,
                'dinner': dinner_decoded,
                'breakfast_nutrition': breakfast_nutrition,
                'lunch_nutrition': lunch_nutrition,
                'dinner_nutrition': dinner_nutrition,
            }
            meal_plans.append(daily_meal)

        # Store user profile in the database
        new_user = User(
            name="Default Name",  # Replace with actual name or session data
            age=age,
            gender=gender,
            cancer_type=cancer_type,
            cancer_stage=cancer_stage,
            treatment_type=treatment_type,
            treatment_stage=stage_of_treatment,
            activity_level=activity_level,
            food_preference=food_preference,
            allergy=allergy,
            ethnicity=ethnicity,
            side_effect=""  # Default value; update as needed
        )
        db.session.add(new_user)
        db.session.commit()  # This gives us new_user.id

        # Store meal logs in the database
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute('''INSERT INTO user_profile 
                          (age, gender, cancer_type, cancer_stage, treatment_type, stage_of_treatment, activity_level, food_preference, allergy, ethnicity)
                          VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)''',
                       (age, gender, cancer_type, cancer_stage, treatment_type, stage_of_treatment, activity_level, food_preference, allergy, ethnicity))
        user_id = cursor.lastrowid

        for daily_meal in meal_plans:
            cursor.execute('''INSERT INTO meal_log 
                              (user_id, breakfast, lunch, dinner, 
                               breakfast_energy_kcal, breakfast_carbs_g, breakfast_protein_g, breakfast_calcium_mg,
                               lunch_energy_kcal, lunch_carbs_g, lunch_protein_g, lunch_calcium_mg,
                               dinner_energy_kcal, dinner_carbs_g, dinner_protein_g, dinner_calcium_mg)
                              VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)''',
                           (user_id, daily_meal['breakfast'], daily_meal['lunch'], daily_meal['dinner'],
                            daily_meal['breakfast_nutrition']['energy_kcal'], daily_meal['breakfast_nutrition']['carbs_g'], 
                            daily_meal['breakfast_nutrition']['protein_g'], daily_meal['breakfast_nutrition']['calcium_mg'],
                            daily_meal['lunch_nutrition']['energy_kcal'], daily_meal['lunch_nutrition']['carbs_g'], 
                            daily_meal['lunch_nutrition']['protein_g'], daily_meal['lunch_nutrition']['calcium_mg'],
                            daily_meal['dinner_nutrition']['energy_kcal'], daily_meal['dinner_nutrition']['carbs_g'], 
                            daily_meal['dinner_nutrition']['protein_g'], daily_meal['dinner_nutrition']['calcium_mg']))

        conn.commit()
        conn.close()
        
        # Render meal plan page
        return render_template('meal_plan.html', meal_plans=meal_plans)

    return render_template('profile_form.html')

# Predict endpoint for external requests (if needed)
@app.route('/predict', methods=['POST'])
def predict():
    data = request.get_json()
    user_input = pd.DataFrame([data])

    # Transform categorical variables using the label encoders
    for column in label_encoders.keys():
        if column in user_input.columns:
            try:
                user_input[column] = label_encoders[column].transform(user_input[column].astype(str))
            except ValueError as e:
                # Handle unseen labels
                print(f"Warning: {e} - using default value for {column}")
                user_input[column] = -1  # Use -1 or another default value for unknowns

    # Make predictions
    nutrition_pred = nutrition_model.predict(user_input)
    print("Nutrition Prediction Output:", nutrition_pred)

    num_features = len(nutrition_pred[0])
    if num_features == 11:
        energy_kcal, carbs_g, protein_g, calcium_mg, thiamin_mg, niacin_mg, riboflavin_mg, \
        vitamin_a_mg, vitamin_c_mg, vitamin_d_mg, vitamin_e_mg = nutrition_pred[0]
    elif num_features == 6:
        energy_kcal, carbs_g, protein_g, calcium_mg, thiamin_mg, niacin_mg = nutrition_pred[0]
        riboflavin_mg, vitamin_a_mg, vitamin_c_mg, vitamin_d_mg, vitamin_e_mg = [0] * 5  # Default values
    else:
        raise ValueError("Unexpected number of output values from the nutrition model.")
        
    breakfast_pred = breakfast_model.predict(user_input)
    lunch_pred = lunch_model.predict(user_input)
    dinner_pred = dinner_model.predict(user_input)

    # Decode predictions for meals
    breakfast_decoded = label_encoders['Breakfast'].inverse_transform(breakfast_pred)
    lunch_decoded = label_encoders['Lunch'].inverse_transform(lunch_pred)
    dinner_decoded = label_encoders['Dinner'].inverse_transform(dinner_pred)

    return jsonify({
        'nutrition': nutrition_pred.tolist(),
        'breakfast': breakfast_decoded.tolist(),
        'lunch': lunch_decoded.tolist(),
        'dinner': dinner_decoded.tolist()
    })
#debug
@app.route('/view_data')
def view_data():
    conn = get_db_connection()
    
    # Fetch user profiles
    users = conn.execute('SELECT * FROM user_profile').fetchall()
    
    # Fetch meal logs
    meals = conn.execute('SELECT * FROM meal_log').fetchall()
    
    conn.close()
    
    return render_template('view_data.html', users=users, meals=meals)
@app.route('/generate_balanced_meal', methods=['POST'])
def generate_balanced_meal():
    # User intake data (assume it's being sent as form data)
    user_intake = {
        "Energy_kcal": float(request.form.get('Energy_kcal', 0)),
        "Carbs_g": float(request.form.get('Carbs_g', 0)),
        "Protein_g": float(request.form.get('Protein_g', 0)),
        "Calcium_mg": float(request.form.get('Calcium_mg', 0)),
        # Add additional nutrients as needed
    }

    print("Energy_kcal",Energy_kcal)
    
    # Get recommended meal based on nutrient balance
    recommended_meal, nutrient_diff = recommend_balanced_meal(user_intake)
    
    # Pass the recommendation and intake data to the template
    return render_template('balanced_meal.html', 
                           recommended_meal=recommended_meal, 
                           nutrient_diff=nutrient_diff,
                           user_intake=user_intake)
create_tables()
print(label_encoders.keys())





if __name__ == '__main__':
     
      app.run(debug=True)