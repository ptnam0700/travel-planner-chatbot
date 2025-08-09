# Travel Planner Chatbot

A simple travel planning chatbot built with Python, Streamlit, and OpenAI API that demonstrates function calling and request batching capabilities.

## Features

🔗 **Function Calling**: The chatbot can automatically call functions to:
- Get weather information for destinations
- Find hotel recommendations based on budget
- Suggest activities and attractions

📦 **Request Batching**: Efficiently processes multiple function calls in a single request for comprehensive travel planning.

## Setup

1. Install dependencies:
```bash
pip install -r requirements.txt
```

2. Get your OpenAI API key from [OpenAI Platform](https://platform.openai.com/)

3. Run the application:
```bash
streamlit run travel_chatbot.py
```

4. Enter your OpenAI API key in the sidebar when prompted.

## Usage Examples

Try these example queries:
- "Plan a 3-day trip to Paris"
- "What's the weather in Tokyo tomorrow?"
- "Find medium budget hotels in New York"
- "Suggest activities for 5 days in Barcelona"

## How It Works

- **Function Calling**: OpenAI automatically determines which functions to call based on user requests
- **Request Batching**: Multiple functions are called efficiently in a single API request
- **Mock Data**: Uses sample data for weather, hotels, and activities (replace with real APIs in production)