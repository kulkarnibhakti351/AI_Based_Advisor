// LogMeal.js (React Component)

import React, { useState } from 'react';
import axios from 'axios';

const LogMeal = () => {
    const [mealLog, setMealLog] = useState({
        Energy_kcal: '',
        Carbs_g: '',
        Protein_g: '',
        Calcium_mg: '',
        Thiamin_mg: '',
        Niacin_mg: ''
    });
    const [sideEffect, setSideEffect] = useState('');
    const [recommendations, setRecommendations] = useState({});

    const handleChange = (e) => {
        setMealLog({ ...mealLog, [e.target.name]: e.target.value });
    };

    const handleSubmit = (e) => {
        e.preventDefault();
        axios.post('/get_meal_recommendation', {
            logged_meal: mealLog,
            side_effect: sideEffect
        })
        .then(response => setRecommendations(response.data))
        .catch(error => console.error(error));
    };

    return (
        <div>
            <h2>Log Your Meal</h2>
            <form onSubmit={handleSubmit}>
                <input name="Energy_kcal" placeholder="Energy kcal" onChange={handleChange} />
                <input name="Carbs_g" placeholder="Carbs (g)" onChange={handleChange} />
                <input name="Protein_g" placeholder="Protein (g)" onChange={handleChange} />
                <input name="Calcium_mg" placeholder="Calcium (mg)" onChange={handleChange} />
                <input name="Thiamin_mg" placeholder="Thiamin (mg)" onChange={handleChange} />
                <input name="Niacin_mg" placeholder="Niacin (mg)" onChange={handleChange} />
                
                <input name="side_effect" placeholder="Side Effect (Optional)" onChange={(e) => setSideEffect(e.target.value)} />
                
                <button type="submit">Submit Meal</button>
            </form>

            {recommendations.balanced_meal_suggestion && (
                <div>
                    <h3>Meal Recommendations</h3>
                    <pre>{JSON.stringify(recommendations.balanced_meal_suggestion, null, 2)}</pre>
                </div>
            )}

            {recommendations.side_effect_meal_suggestion && (
                <div>
                    <h3>Meal Suggestion for Side Effect</h3>
                    <pre>{JSON.stringify(recommendations.side_effect_meal_suggestion, null, 2)}</pre>
                </div>
            )}
        </div>
    );
};

export default LogMeal;
