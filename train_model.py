import os
import pandas as pd
import pickle
from sklearn.model_selection import train_test_split
from sklearn.ensemble import RandomForestRegressor, RandomForestClassifier
from sklearn.preprocessing import LabelEncoder
from sklearn.metrics import mean_squared_error, accuracy_score



# Create the 'models' directory if it doesn't exist
if not os.path.exists('models'):
    os.makedirs('models')

# Load the dataset
data = pd.read_csv('Server/datasets/cancer_patient_nutrition_data.csv')

# Display the first few rows of the dataset (optional for debugging)
print("Columns in the dataset:", data.columns.tolist())
print(data.head())

# Encode categorical variables
label_encoders = {}
categorical_columns = ['Gender', 'Cancer_Type', 'Cancer_Stage', 'Treatment_Type', 
                       'Stage_of_Treatment', 'Activity_Level', 'Food_Preference', 
                       'Allergy', 'Ethnicity', 'Breakfast', 'Lunch', 'Dinner']

for column in categorical_columns:
    le = LabelEncoder()
    le.fit(data[column].astype(str))  # Fit on the entire column
    data[column] = le.transform(data[column].astype(str))  # Transform the data
    label_encoders[column] = le  # Store the encoder for future use


# Split the data into features and target variables
X = data.drop(columns=['Energy_kcal', 'Carbs_g', 'Protein_g', 'Calcium_mg', 
                       'Thiamin_mg', 'Niacin_mg', 'Breakfast', 'Lunch', 'Dinner', 'Side_Effect'])
y_nutrition = data[['Energy_kcal', 'Carbs_g', 'Protein_g', 'Calcium_mg', 
                   'Thiamin_mg', 'Niacin_mg']]  # Nutritional information (continuous)
y_breakfast = data['Breakfast']  # Meal category (Breakfast)
y_lunch = data['Lunch']  # Meal category (Lunch)
y_dinner = data['Dinner']  # Meal category (Dinner)

# Check for NaN values in the target variables
print("NaN values in target variables before dropping rows:")
print(y_nutrition.isna().sum())

# Drop rows with NaN values in target variable
y_nutrition = y_nutrition.dropna()

# Align X with the remaining rows in y
X = X.loc[y_nutrition.index]
y_breakfast = y_breakfast.loc[y_nutrition.index]
y_lunch = y_lunch.loc[y_nutrition.index]
y_dinner = y_dinner.loc[y_nutrition.index]

# Split the dataset into training and testing sets for nutrition (regression task)
X_train, X_test, y_train_nutrition, y_test_nutrition = train_test_split(X, y_nutrition, test_size=0.2, random_state=42)

# Split the dataset for meals (classification task)
_, _, y_train_breakfast, y_test_breakfast = train_test_split(X, y_breakfast, test_size=0.2, random_state=42)
_, _, y_train_lunch, y_test_lunch = train_test_split(X, y_lunch, test_size=0.2, random_state=42)
_, _, y_train_dinner, y_test_dinner = train_test_split(X, y_dinner, test_size=0.2, random_state=42)

# Initialize the models
nutrition_model = RandomForestRegressor(n_estimators=100, random_state=42)
breakfast_model = RandomForestClassifier(n_estimators=100, random_state=42)
lunch_model = RandomForestClassifier(n_estimators=100, random_state=42)
dinner_model = RandomForestClassifier(n_estimators=100, random_state=42)

# Train the models
nutrition_model.fit(X_train, y_train_nutrition)
breakfast_model.fit(X_train, y_train_breakfast)
lunch_model.fit(X_train, y_train_lunch)
dinner_model.fit(X_train, y_train_dinner)

# Predict on the test set for nutrition (regression)
y_pred_nutrition = nutrition_model.predict(X_test)

# Predict on the test set for meals (classification)
y_pred_breakfast = breakfast_model.predict(X_test)
y_pred_lunch = lunch_model.predict(X_test)
y_pred_dinner = dinner_model.predict(X_test)

# Evaluate the regression model
mse = mean_squared_error(y_test_nutrition, y_pred_nutrition)
print(f'Mean Squared Error (Nutrition): {mse}')

# Evaluate the classification models
accuracy_breakfast = accuracy_score(y_test_breakfast, y_pred_breakfast)
accuracy_lunch = accuracy_score(y_test_lunch, y_pred_lunch)
accuracy_dinner = accuracy_score(y_test_dinner, y_pred_dinner)
print(f'Accuracy (Breakfast): {accuracy_breakfast}')
print(f'Accuracy (Lunch): {accuracy_lunch}')
print(f'Accuracy (Dinner): {accuracy_dinner}')

# Decode the predicted meal plans (Breakfast, Lunch, Dinner)
for meal_col, meal_model, y_pred, y_test in zip(['Breakfast', 'Lunch', 'Dinner'],
                                                 [breakfast_model, lunch_model, dinner_model],
                                                 [y_pred_breakfast, y_pred_lunch, y_pred_dinner],
                                                 [y_test_breakfast, y_test_lunch, y_test_dinner]):
    le = label_encoders[meal_col]
    y_test_actual = le.inverse_transform(y_test.astype(int))  # Use the correct test set for actual values
    y_pred_decoded = le.inverse_transform(y_pred)
    print(f"{meal_col} - Actual: {y_test_actual[:5]}, Predicted: {y_pred_decoded[:5]}")

# Save the trained models to files
with open('models/nutrition_model.pkl', 'wb') as f:
    pickle.dump(nutrition_model, f)

with open('models/breakfast_model.pkl', 'wb') as f:
    pickle.dump(breakfast_model, f)

with open('models/lunch_model.pkl', 'wb') as f:
    pickle.dump(lunch_model, f)

with open('models/dinner_model.pkl', 'wb') as f:
    pickle.dump(dinner_model, f)

# Save label encoders for future use
with open('models/label_encoders.pkl', 'wb') as f:
    pickle.dump(label_encoders, f)

print("Model training complete and saved successfully.")
def generate_balanced_meal(nutrient_targets):
    # Generate predictions based on target nutrient requirements
    target_features = pd.DataFrame([nutrient_targets])
    
    # Predict meal components based on the target nutrition requirements
    predicted_breakfast = breakfast_model.predict(target_features)[0]
    predicted_lunch = lunch_model.predict(target_features)[0]
    predicted_dinner = dinner_model.predict(target_features)[0]
    
    # Decode the predicted meals to readable labels
    breakfast = label_encoders['Breakfast'].inverse_transform([predicted_breakfast])[0]
    lunch = label_encoders['Lunch'].inverse_transform([predicted_lunch])[0]
    dinner = label_encoders['Dinner'].inverse_transform([predicted_dinner])[0]

    return {
        "Breakfast": breakfast,
        "Lunch": lunch,
        "Dinner": dinner
    }
# Example nutrient targets for a balanced meal
nutrient_targets = {
    'Energy_kcal': 2000,   # Example target value for calories
    'Carbs_g': 300,        # Example target value for carbohydrates
    'Protein_g': 50,       # Example target value for protein
    'Calcium_mg': 1000     # Example target value for calcium
}

# Generate a balanced meal plan
balanced_meal = generate_balanced_meal(nutrient_targets)

# Output the recommended balanced meal
print("Balanced Meal Recommendation:")
print(f"Breakfast: {balanced_meal['Breakfast']}")
print(f"Lunch: {balanced_meal['Lunch']}")
print(f"Dinner: {balanced_meal['Dinner']}")
def adjust_meal(actual_intake, target_intake):
    adjustments = {}

    for nutrient in target_intake:
        if actual_intake[nutrient] < target_intake[nutrient]:
            adjustments[nutrient] = f"Increase intake by {target_intake[nutrient] - actual_intake[nutrient]} units"
        elif actual_intake[nutrient] > target_intake[nutrient]:
            adjustments[nutrient] = f"Decrease intake by {actual_intake[nutrient] - target_intake[nutrient]} units"
        else:
            adjustments[nutrient] = "Sufficient intake"

    return adjustments
# Example actual intake data
actual_intake = {
    'Energy_kcal': 1800,
    'Carbs_g': 250,
    'Protein_g': 45,
    'Calcium_mg': 800
}

# Adjust based on actual intake
adjustments = adjust_meal(actual_intake, nutrient_targets)
print("Meal Adjustments Needed:")
print(adjustments)


# Load the dataset
data = pd.read_excel("cancer_patient_nutrition_10000_rows.xlsx")

# Display column names to verify
print("Columns in the dataset:", data.columns)

# Encode categorical features, if any, and drop unneeded columns
label_encoders = {}
categorical_columns = ['Food_Item']  # Add more if needed
for col in categorical_columns:
    le = LabelEncoder()
    data[col] = le.fit_transform(data[col].astype(str))
    label_encoders[col] = le

# Select features and target variables
features = ['Energy_kcal', 'Carbohydrates_g', 'Protein_g', 'Calcium_mg']  # Adjust based on your dataset structure
target = ['Food_Item']  # Predicting food item for balanced meal recommendation

# Split data into training and testing sets
X_train, X_test, y_train, y_test = train_test_split(data[features], data[target], test_size=0.2, random_state=42)

# Initialize and train the model
model = RandomForestRegressor(n_estimators=100, random_state=42)
model.fit(X_train, y_train.values.ravel())

# Test the model
predictions = model.predict(X_test)
mse = mean_squared_error(y_test, predictions)
print(f"Model Mean Squared Error: {mse:.2f}")

# Save the model and label encoders
model_dir = 'models'
if not os.path.exists(model_dir):
    os.makedirs(model_dir)

with open(os.path.join(model_dir, 'nutrition_model.pkl'), 'wb') as file:
    pickle.dump(model, file)

with open(os.path.join(model_dir, 'label_encoders.pkl'), 'wb') as file:
    pickle.dump(label_encoders, file)

print("Model and encoders saved successfully.")

