# # from flask import Flask, request, jsonify, render_template
# import pandas as pd

# app = Flask(__name__)

# # Load the dataset
# file_path = "Server/datasets/cancer_patient_nutrition_10000_rows.csv"
# df = pd.read_csv(file_path)

# # Function to get nutrition values for a given food item
# def get_nutrition(food_item):
#     food_data = df[df['Food_Item'].str.lower() == food_item.lower()]
#     if not food_data.empty:
#         return {
#             "carbohydrates": food_data["Carbohydrates_g"].values[0],
#             "protein": food_data["Protein_g"].values[0],
#             "vitamins": food_data["Calcium_mg"].values[0]  # Assuming calcium as vitamins
#         }
#     return {"carbohydrates": 0, "protein": 0, "vitamins": 0}

# # API to fetch nutrition data
# @app.route('/get_nutrition', methods=['GET', 'POST'])
# def get_nutrition_api():
#     food_item = request.args.get('food_item') or request.form.get('food_item')
#     if food_item:
#         nutrition = get_nutrition(food_item)
#         return jsonify(nutrition)
#     return jsonify({"error": "Food item not found"}), 400
# # Route to render the HTML form
# @app.route('/')
# def index():
#     return render_template('food_log.html')

# if __name__ == '__main__':
#     app.run(debug=True)



from flask import Flask, request, jsonify, render_template, redirect, url_for, session
import pandas as pd

app = Flask(__name__)
app.secret_key = "your_secret_key"  # Required for session management

# Load the dataset
file_path = "Server/datasets/cancer_patient_nutrition_10000_rows.csv"
df = pd.read_csv(file_path)

# Function to get nutrition values for a given food item
def get_nutrition(food_item):
    food_data = df[df['Food_Item'].str.lower().str.contains(food_item.lower(), na=False)]
    if not food_data.empty:
        return {
            "food": food_item,
            "carbs": float(food_data["Carbohydrates_g"].values[0]),
            "protein": float(food_data["Protein_g"].values[0]),
            "vitamins": float(food_data["Calcium_mg"].values[0])  # Assuming calcium as vitamins
        }
    return {"food": food_item, "carbs": 0, "protein": 0, "vitamins": 0}


# Route to fetch nutrition data
@app.route("/get_nutrition", methods=["POST"])
def get_nutrition():
    data = request.json
    food_item = data.get("food", "").strip().lower()

    print(f"Searching for: {food_item}")  # Debugging

    food_data = df[df["Food_Item"] == food_item]

    if not food_data.empty:
        print(f"Found: {food_item}, Calories: {food_data['Energy_kcal'].values[0]}")
        return jsonify({
            "food": food_item,
            "energy_kcal": float(food_data["Energy_kcal"].values[0]),
            "carbs_g": float(food_data["Carbohydrates_g"].values[0]),
            "protein_g": float(food_data["Protein_g"].values[0]),
            "calcium_mg": float(food_data["Calcium_mg"].values[0])
        })

    print(f"Not Found: {food_item}")  # Debugging
    return jsonify({"error": "Food item not found"}), 404
# Route to render the HTML form
@app.route('/', methods=['GET', 'POST'])
def index():
    if request.method == 'POST':
        breakfast = request.form.get('breakfast_taken')
        lunch = request.form.get('lunch_taken')
        dinner = request.form.get('dinner_taken')

        # Fetch nutrition details
        meals = {
            "Breakfast": get_nutrition(breakfast) if breakfast else None,
            "Lunch": get_nutrition(lunch) if lunch else None,
            "Dinner": get_nutrition(dinner) if dinner else None
        }

        # Store in session for next page
        session['meals'] = meals
        return redirect(url_for('results'))

    return render_template('food_log.html')

# Route to display logged meal results
@app.route('/results')
def results():
    meals = session.get('meals', {})
    return render_template('results.html', meals=meals)

if __name__ == '__main__':
    app.run(debug=True)
