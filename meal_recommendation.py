# meal_recommendation.py

import sqlite3

def fetch_meals():
    conn = sqlite3.connect('C:\final Year Project\Server\nutrition.db')
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM meal_log")
    meals = cursor.fetchall()
    conn.close()
    
    # Convert fetched data to a list of dictionaries for easier handling
    meal_data = []
    for row in meals:
        meal = {
            "meal_id": row[0],
            "user_id": row[1],
            "breakfast": row[2],
            "lunch": row[3],
            "dinner": row[4],
            "Energy_kcal": row[5],
            "Carbs_g": row[6],
            "Protein_g": row[7],
            "Calcium_mg": row[8]
            # Add additional nutrients if necessary
        }
        meal_data.append(meal)
    return meal_data

def recommend_balanced_meal(user_intake):
    # Fetch stored meals from database
    meals = fetch_meals()
    
    # Nutrient keys we are interested in comparing
    nutrients = ["Energy_kcal", "Carbs_g", "Protein_g", "Calcium_mg"]
    
    # Calculate nutrient differences for comparison
    nutrient_diff = {nutrient: user_intake.get(nutrient, 0) for nutrient in nutrients}
    
    # Initialize closest match tracking
    closest_match = None
    closest_diff = float('inf')
    
    for meal in meals:
        # Calculate total nutrient difference for current meal
        current_diff = sum(abs(meal[nutrient] - nutrient_diff[nutrient]) for nutrient in nutrients)
        
        # Update closest match if the current meal is closer to balance
        if current_diff < closest_diff:
            closest_diff = current_diff
            closest_match = meal
    
    # Return the closest meal recommendation
    recommended_meal = {
        "breakfast": closest_match["breakfast"],
        "lunch": closest_match["lunch"],
        "dinner": closest_match["dinner"]
    } if closest_match else {}
    
    return recommended_meal, nutrient_diff
