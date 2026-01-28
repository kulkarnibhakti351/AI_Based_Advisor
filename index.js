// src/index.js

import React from 'react';
import ReactDOM from 'react-dom';
import LogMeal from './components/LogMeal';
import './index.css';  // Optional, for custom styling if needed

const App = () => {
    return (
        <div>
            <h1>AI Personalized Nutrition Advisor</h1>
            <LogMeal />  {/* Component for logging meals and receiving recommendations */}
        </div>
    );
};

ReactDOM.render(
    <App />,
    document.getElementById('root')  // Renders the app inside the "root" div
);
